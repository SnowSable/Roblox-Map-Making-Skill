"""Read serialized geometry, not estimates from placement recipes."""
from pathlib import Path
from collections import defaultdict, Counter
import json,hashlib
import numpy as np
import binding_proof,performance,studio_mesh as sm,surface_review

def load(f):return json.loads(Path(f).read_bytes())
def digest(data):return hashlib.sha256(data).hexdigest()
def stamp(value):return digest(json.dumps(value,sort_keys=True,allow_nan=False).encode())

def streams(folder,file='World.glb',production=False):
    folder=Path(folder)
    doc,raw=performance.read(folder/file)
    hashes=[]
    for img in doc.get('images',[]):
        v=doc['bufferViews'][img['bufferView']]
        start=v.get('byteOffset',0)
        hashes.append(digest(raw[start:start+v['byteLength']]))
    def texture(binding):
        if not binding:return None
        t=doc['textures'][binding['index']]
        sampler=doc['samplers'][t['sampler']] if 'sampler' in t else {}
        return [hashes[t['source']],sampler,{k:v for k,v in binding.items() if k!='index'}]
    spans={};owners={}
    if not production:
        if file=='World.glb':spans=binding_proof.ranges(load(folder/'surfaces.json'),doc)
        else:owners=load((folder/file).with_suffix('.json'))['owners']
    for node,mesh,T in surface_review.hierarchy(doc):
        name=node.get('name',mesh['name'])
        for prim in mesh['primitives']:
            mat=doc['materials'][prim['material']]
            pbr=mat['pbrMetallicRoughness']
            images=[texture(x) for x in [pbr.get('baseColorTexture'),mat.get('normalTexture'),pbr.get('metallicRoughnessTexture'),mat.get('occlusionTexture')]]
            def get(k):
                x=sm.attribute(doc,raw,prim['attributes'][k])
                if 'indices' in prim:x=x[sm.attribute(doc,raw,prim['indices']).ravel()]
                return x.reshape(-1,3,x.shape[-1])
            attrs={k:get(k) for k in prim['attributes']}
            xyz=attrs['POSITION']@T[:3,:3].T+T[:3,3]
            role,slices=spans.get(mesh['name'],(mat['name'],[(name.split('__')[0] if production else owners.get(name),0,len(xyz))]))
            if sum(b-a for _,a,b in slices)!=len(xyz):raise ValueError('Incomplete ownership '+name)
            for owner,a,b in slices:
                if not owner:raise ValueError('Uncertain owner '+name)
                if b<=a:continue
                yield owner,role,name,images,xyz[a:b],{k:x[a:b] for k,x in attrs.items()},mat

def signature(folder,file,production=False):
    result={}
    for owner,role,node,images,pos,attrs,mat in streams(folder,file,production):
        entry=result.setdefault(owner,dict(count=0,pieces=[],bounds=None))
        entry['count']+=len(pos)
        low,high=pos.min((0,1)),pos.max((0,1))
        if entry['bounds']:
            low=np.minimum(low,entry['bounds'][0]);high=np.maximum(high,entry['bounds'][1])
        entry['bounds']=[low.round(5).tolist(),high.round(5).tolist()]
        f={k:digest(x.tobytes()) for k,x in attrs.items()}
        f['world']=digest(np.round(pos,6).tobytes())
        entry['pieces'].append(dict(role=role,maps=images,attributes=f,style=stamp([mat.get('alphaMode'),mat.get('doubleSided'),mat['pbrMetallicRoughness'].get('baseColorFactor')])))
    return result

def changes(a,b):
    return sorted(k for k in set(a)|set(b) if a.get(k)!=b.get(k))

def transfer(folder):
    a,b=[signature(folder,f) for f in ('World.glb','Sections.glb')]
    if set(a)!=set(b):raise ValueError('Transfer lost owners')
    return {k:dict(native=v['count'],converted=b[k]['count'],growth=round(b[k]['count']/v['count'],4),
              review=b[k]['count']>1.5*v['count'],batches=len(b[k]['pieces'])) for k,v in a.items()}

def residency(folder,regions,spans,locks=()):
    """Keep edit handles separate. Submit a batch only within a common lifetime."""
    payloads={};batches=defaultdict(list);groups=defaultdict(set)
    for owner,role,node,images,pos,attrs,mat in streams(folder):
        region,life=regions[owner]
        keys=[]
        for enc,image in zip(('sRGB','normal','ORM','occlusion'),images):
            if image:
                key=stamp([image,enc,spans[role]])
                payloads[key]=dict(encoding=enc,span=spans[role],binding=image)
                groups[region].add(key);keys.append(key)
        locked=owner in locks
        key=(region,life,role,tuple(keys),owner if locked or mat.get('alphaMode','OPAQUE')!='OPAQUE' else '')
        batches[key].append(dict(owner=owner,locked=locked,node=node,triangles=len(pos),uv=digest(attrs.get('TEXCOORD_0',np.array([])).tobytes())))
    return dict(payloads=payloads,resident={k:sorted(v) for k,v in groups.items()},
        batches=[dict(region=k[0],life=k[1],role=k[2],sources=rows) for k,rows in batches.items()])

def admit_saving(before,after,metric,proof):
    required={'route','grass','silhouette','bearings','closed','underside','locks'}
    if metric not in ('triangles','bytes','batches','overdraw'):raise ValueError('Unknown bottleneck')
    failed=sorted(k for k in required if proof.get(k) is not True)
    if proof.get('hidden') and not proof.get('allReachableViews'):failed.append('visibility')
    delta=before[metric]-after[metric]
    if not np.isfinite([before[metric],after[metric]]).all() or after[metric]<0:raise ValueError('Invalid measurement')
    return dict(metric=metric,saved=delta,failures=failed,eligible=bool(delta>0 and not failed),approved=False)

