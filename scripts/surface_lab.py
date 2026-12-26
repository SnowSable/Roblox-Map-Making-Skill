"""Regenerate portable studies, texture proofs and controlled variants in an empty directory."""
from pathlib import Path
import sys,math,hashlib,json,copy,itertools
import numpy as np
import mineral,materials,field_materials,field_lab,workshop,sections,field_review

def seam(array):
    ratios=[]
    for a in [array.astype(float),array.astype(float).swapaxes(0,1)]:
        interior=np.abs(np.diff(a,axis=0)).mean()
        edge=np.abs(a[0]-a[-1]).mean()
        ratios.append(round(float(edge/max(interior,.5)),3))
    return ratios

def inspect_mips(pixels,channel):
    data=np.asarray(pixels,dtype=float)/255.
    if channel=='color':data=np.where(data<=.04045,data/12.92,((data+.055)/1.055)**2.4)
    if channel=='normal':data=data*2-1
    ratios=[]
    while min(data.shape[:2])>=4:
        if channel=='normal':data=data/np.maximum(np.linalg.norm(data,axis=-1,keepdims=True),1e-10)
        ratios.append(seam(data*255))
        h,w,c=data.shape
        if h%2 or w%2:break
        data=data.reshape(h//2,2,w//2,2,c).mean((1,3))
    return ratios

def flags(row):
    return [dict(space=s,channel=k,mip=i,axis='VU'[j],ratio=v)
            for s in ('seams','decoded') for k,a in row[s].items()
            for i,pair in enumerate(a) for j,v in enumerate(pair) if v>2]

def bakes(folder,hero=()):
    from PIL import Image
    import io
    if set(hero)-set(mineral.SPAN):raise ValueError("Unknown hero finish")
    rows=[];seen={}
    code=hashlib.sha256(b''.join(Path(m.__file__).read_bytes() for m in (field_materials,mineral,materials))).hexdigest()
    for tile,span in mineral.SPAN.items():
        for n in [256,512,1024]+([2048] if tile in hero else []):
            d=folder/str(n);d.mkdir(exist_ok=True,parents=True)
            proof={}
            images=field_materials.tile(tile,n,materials.encode,proof)
            data=dict(material=tile,resolution=n,span=span,source=code,channels={},convention="RGB tangent +Y, ORM, sRGB pigment",seams={})
            for channel,content in zip(('color','normal','orm'),images):
                f=d/(tile+'_'+channel+'.png')
                h=hashlib.sha256(content).hexdigest()
                if h in seen:f.hardlink_to(seen[h])
                else:f.write_bytes(content);seen[h]=f
                data['channels'][channel]=h
                pixels=np.asarray(Image.open(io.BytesIO(content)),dtype=float)
                data.setdefault('decoded',{})[channel]=inspect_mips(pixels,channel)
                data['seams'][channel]=[]
                while len(pixels)>=4:
                    data['seams'][channel].append(seam(pixels))
                    pixels=pixels.reshape(len(pixels)//2,2,-1,2,3).mean((1,3))
            if n==1024:
                orm=Image.open(io.BytesIO(images[-1]))
                for i,suffix in enumerate(('occlusion','roughness','metalness')):
                    orm.getchannel(i).save(d/f'{tile}_{suffix}.png')
                (d/f'{tile}_height.png').write_bytes(materials.encode(128+192*proof['height']))
            data['flags']=flags(data)
            data['review']=bool(data['flags'])
            rows.append(data)
        print(tile,flush=True)
    workshop.save(folder/'Surface bake.json',rows)

def plate(k):
    return dict(name=k,seed=453,profile='desktop',quality='high',rig=dict(width=3.3,height=7,grade=.36),raking=True,
        operations=[dict(id='Ground',type='box',params=dict(role='Soil',p=[0,-.55,0],sz=[48,1,32],color=[144,131,114])),
        dict(id='Mass',type='bank',at=[-5,-.16,0],params=dict(w=14,d=9,h=11,kind=k)),
        dict(id='Block',type='bank',at=[6,-.12,2],yaw=23,params=dict(w=6,d=5,h=4,kind=k)),
        dict(id='Toe',type='scree',at=[.5,.01,6.8],yaw=86,params=dict(length=13,spread=1.35,count=18,kind=k))],
        views=[dict(name='Approach',eye=[11,7,24],target=[-1,5.4,0],fov=64),dict(name='Reverse',eye=[-7,8,-21],target=[0,4,1],fov=65),dict(name='Overview',eye=[20,23,17],target=[0,3,1],fov=59)])

def studies():
    for k in mineral.FAMILIES:
        for season in ('summer','snow' if k in ('granite','glacial','alpine') else 'wet'):
            v=plate(k)
            v['surfaces']=dict(season=season,climate='freezing' if season=='snow' else 'dry' if season=='summer' else 'salt' if k=='coastal' else 'humid',age='new' if season=='summer' else 'aged')
            yield k+'-'+season,v
    for mode,stage,size in [(False,1,512),(False,2,512),(False,2,1024),(False,3,1024),(False,4,1024),(True,4,1024)]:
        v=field_lab.site_trials.canyon(mode)
        v.update(textureSize=size,surfaces=dict(stage=stage))
        yield ('River' if mode else 'Wash')+f'-{stage}-{size}',v
    for width in (.36,1.4,3.2):
        v=plate('basalt');v['surfaces']=dict(width=width,waterline=.75,climate='salt',age='aged')
        yield f'Edge-{width}',v
    for age in ('maintained','abandoned'):
        v=field_lab.quay()
        v['surfaces']=dict(climate='salt',age=age,waterline=-3.10,protected=['Pier','Aisle'])
        yield 'Wharf-'+age,v

def variation():
    import visual_quality as vq,field_matrix
    checks={}
    for scene in ('River','Quay','HighPass'):
        for seed in (403,763):
            rows=[]
            for quality in vq.MODES[1:]:
                recipe=field_matrix.cases()[scene]
                model=sections.Section(quality,seed).build(recipe['operations'])
                rows.append(dict(quality=quality,anchors=workshop.fingerprint([model.collision,model.links,recipe['views']]),
                    contacts=field_review.contacts(model.parts,recipe.get('bearings',[])),triangles=sum(map(len,model.k.groups.values()))))
            checks[scene+str(seed)]=dict(variants=rows,stable=len(set(r['anchors'] for r in rows))==1 and not any(r['contacts'] for r in rows))
    return checks
if __name__=='__main__':
    folder=Path(sys.argv[2]);folder.mkdir(exist_ok=False,parents=True)
    if sys.argv[1]=='bake':bakes(folder,sys.argv[3:])
    elif sys.argv[1]=='seeds':workshop.save(folder/'Variation.json',variation())
    elif sys.argv[1]=='build':
        for k,v in studies():
            if sys.argv[3:] and k not in sys.argv[3:]:continue
            r=workshop.build(v,folder/k,'high',True)
            print(k,r['triangles'],field_lab.issues(r)[:3],flush=True)
    else:raise ValueError("Use bake, seeds or build")

