"""Transfer known Workshop members, separating each owner and preserving organic shells."""
import json,copy,math,hashlib
from pathlib import Path
from collections import defaultdict
import numpy as np
import studio_mesh as sm, performance, materials

def tiles(part,fields,span):
    # Interpolate all attributes but pin the geometry to a common edge lattice.
    xyz=fields['POSITION']
    p=part.reshape(6,6,-1)
    if len(np.unique(part[:,xyz],axis=0))!=8 or not np.array_equal(p[:,0,xyz],p[:,3,xyz]) or not np.array_equal(p[:,2,xyz],p[:,4,xyz]):
        raise ValueError('Expected an intact six-face solid')
    uv=fields.get('TEXCOORD_0')
    if uv is None:return part
    out=[]
    for face in p:
        a,b,c,d=face[[0,1,2,5]].astype(float)
        ex,ey=b-a,d-a
        nx,ny=[max(1,math.ceil(np.linalg.norm(axis[xyz])/span-1e-5)) for axis in (ex,ey)]
        if nx*ny>8192:raise ValueError("Split long members before transfer")
        u,v=np.meshgrid(np.arange(nx)/nx,np.arange(ny)/ny)
        u=u.reshape(-1,1)+np.array([0,1,1,0,1,0])/nx
        v=v.reshape(-1,1)+np.array([0,0,1,0,1,1])/ny
        points=(1-u[...,None])*((1-v[...,None])*a+v[...,None]*d)+u[...,None]*((1-v[...,None])*b+v[...,None]*c)
        # Integer weights give the identical float32 result on oppositely wound edges,
        # even when the true point is precisely halfway between consecutive floats.
        i=np.rint(u[...,None]*nx);j=np.rint(v[...,None]*ny)
        points[:,:,xyz]=(((nx-i)*a[xyz]+i*b[xyz])*(ny-j)+((nx-i)*d[xyz]+i*c[xyz])*j)/(nx*ny)
        # Each repeat is independent. Keep the original orientation of its tangent basis.
        tile=(np.array([0,1,1,0,1,0])[:,None]*ex[uv]/nx+np.array([0,0,1,0,1,1])[:,None]*ey[uv]/ny)
        tile-=tile.min(0)
        points[:,:,uv]=tile/max(1,tile.max())
        out.append(points.reshape(-1,part.shape[1]))
    return np.concatenate(out)

def packets(values,xyz,separate=False):
    # Keep each connected solid together so a streaming boundary cannot dissect a tree.
    if not separate and len(values)<=6000*3:
        yield values
        return
    ids=np.round(values[:,xyz]*1e6).astype('int64')
    triangles=values.reshape(-1,3,values.shape[1])
    parent=list(range(len(triangles)))
    def root(i):
        while i!=parent[i]:
            parent[i]=parent[parent[i]]
            i=parent[i]
        return i
    seen={}
    for i,p in enumerate(ids):
        j=i//3
        k=seen.setdefault(p.tobytes(),j)
        parent[root(j)]=root(k)
    parts=defaultdict(list)
    for i in range(len(triangles)):parts[root(i)].append(i)
    # Loose fragments may overlap the wall and two buried cap faces can be
    # coplanar. Keep distinct shells in separate batches if their bounds overlap.
    if separate:
        batches=[]
        for component in parts.values():
            if len(component)>sm.LIMIT:raise ValueError('Split overlarge geological component')
            if len(component)<180:
                # Small local charts fit a single tile and cannot introduce shared cuts.
                for total,group,boxes in batches:
                    if not boxes and len(group)+len(component)<=4500:break
                else:
                    group=[]
                    batches.append((0,group,[]))
            else:
                points=triangles[component][:,:,xyz].reshape(-1,3)
                lo,hi=points.min(0),points.max(0)
                for _,group,boxes in batches:
                    if boxes and len(group)+len(component)<=4500 and all(np.any((hi<a)|(lo>b)) for a,b in boxes):break
                else:
                    group,boxes=[],[]
                    batches.append((0,group,boxes))
                boxes.append((lo,hi))
            group.extend(component)
        for _,group,_ in batches:yield triangles[group].reshape(-1,values.shape[1])
        return
    chunk=[]
    for component in parts.values():
        if len(component)>sm.LIMIT:raise ValueError('Subdivide oversized organic solid before export')
        if chunk and len(chunk)+len(component)>6000:
            yield triangles[chunk].reshape(-1,values.shape[1])
            chunk=[]
        chunk.extend(component)
    if chunk:yield triangles[chunk].reshape(-1,values.shape[1])

def export(folder,destination=None):
    destination=Path(destination or folder/'Sections.glb')
    if destination.resolve()==(folder/'World.glb').resolve() or destination.suffix.lower()!='.glb':
        raise ValueError('Choose a separate .glb')
    rawpath=folder/'World.glb'
    result=json.loads((folder/'Result.json').read_bytes())
    if hashlib.sha256(rawpath.read_bytes()).hexdigest()!=result['glb']:raise ValueError('Native source changed')
    src,raw=performance.read(rawpath)
    tileset={m['name']:m['tile'] for m in json.loads((folder/'materials.json').read_bytes())}
    if any('mesh' not in n or set(n)-{'name','mesh'} for n in src['nodes']):raise ValueError('Expected workshop-local coordinates')
    doc={k:copy.deepcopy(v) for k,v in src.items() if k not in ('buffers','bufferViews','accessors','meshes','nodes','scenes')}
    doc.update(scene=0,nodes=[],meshes=[],scenes=[dict(nodes=[])],accessors=[],bufferViews=[])
    buf=bytearray()
    for image in doc.get('images',[]):
        v=src['bufferViews'][image['bufferView']]
        pos=v.get('byteOffset',0)
        image['bufferView']=sm.append_view(doc,buf,raw[pos:pos+v['byteLength']])
    import binding_proof
    ownership={}
    spans=binding_proof.ranges(json.loads((folder/'surfaces.json').read_bytes()),src)
    def emit(fields,values,p,role,owner):
        idx=len(doc['nodes'])
        label=role+'_'+str(idx)
        ownership[label]=owner
        mesh=sm.write_part(doc,buf,fields,np.array(values,dtype='<f4'),p,label)
        doc['nodes'].append(dict(name=label,mesh=mesh))
        doc['scenes'][0]['nodes'].append(idx)
    groups=defaultdict(list)
    for m in src['meshes']:
        role,windows=spans[m['name']]
        p,=m['primitives']
        if 'indices' in p:raise ValueError('indexed source')
        fields={};data=[];j=0
        for name,idx in p['attributes'].items():
            a=sm.attribute(src,raw,idx)
            fields[name]=slice(j,j+a.shape[1]);j+=a.shape[1];data.append(a)
        values=np.hstack(data)
        for owner,a,b in windows:
            part=values[3*a:3*b]
            if (role=='TideMark' and json.loads((folder/'Design.json').read_bytes()).get('surfaces',{}).get('tide') is not None) or role.startswith(('Wood','Canopy','Dial','Sweep','Crag','Earth','ReturnRoof','ReturnGable','SnowBed')):
                for piece in packets(part,fields['POSITION'],role.startswith('Crag')):emit(fields,piece,p,role,owner)
            else:groups[(role,owner)].append((fields,part,p))
    for (role,owner),items in groups.items():
        fields,_,p=items[0]
        values=np.concatenate([item[1] for item in items])
        if any(f!=fields for f,_,_ in items):raise ValueError('attribute mismatch')
        # Neighbouring but distinct closed parts can share edges. Group only disjoint ones.
        sets=[]
        span=8 if tileset.get(role)=='route_studs' else materials.repeat_span(tileset.get(role)) if tileset.get(role)!='square_stud' else 1
        for part in values.reshape(-1,36,values.shape[1]):
            # Preserve whole-stud phase until the converter clips at true UV boundaries.
            arr=part if tileset.get(role) in ('square_stud','route_studs') and role not in ('Root','Stratum') else tiles(part,fields,span)
            if len(arr)>sm.LIMIT*3:raise ValueError('Oversized block')
            # UV clipping creates vertices along edges after packing. Two closed
            # members with no shared corner may therefore touch after conversion.
            stud=tileset.get(role) in ('square_stud','route_studs')
            xyz=arr[:,fields['POSITION']]
            lo,hi=xyz.min(0),xyz.max(0)
            keys=set(map(bytes,np.round(xyz*1e6).astype('int64')))
            for pack in sets:
                if pack[2]+len(arr)>sm.LIMIT*3 or not pack[0].isdisjoint(keys):continue
                if stud and any(np.all(lo<=b+1e-5) and np.all(hi>=a-1e-5) for a,b in pack[3]):continue
                break
            else:
                pack=[set(),[],0,[]];sets.append(pack)
            pack[0].update(keys);pack[1].append(arr);pack[2]+=len(arr)
            if stud:pack[3].append((lo,hi))
        for _,packs,_,_ in sets:emit(fields,np.concatenate(packs),p,role,owner)
    import tempfile
    with tempfile.TemporaryDirectory() as t:
        intermediate=Path(t)/'Sections.glb'
        intermediate.write_bytes(materials.pack(doc,buf))
        report=sm.convert(intermediate,destination)
    report['owners']={child:ownership[label] for label,children in report['nodes'].items() for child in children}
    report.update(source='World.glb',output=destination.name,method='workshop members',sourceSHA256=result['glb'],sourceTriangles=result['triangles'],
        tradeoff='Stud UVs follow the source lattice except for independently tiled Root and Stratum shells. Other per-member tiles restart at seams. Check repeat density and normal joins in Studio.',
        conversionRatio=report['triangles']/result['triangles'],growthReview=report['triangles']>1.5*result['triangles'])
    destination.with_suffix('.json').write_text(json.dumps(report,allow_nan=False,indent=1),encoding='utf8')
    return report
if __name__=='__main__':
    import sys
    for f in sys.argv[1:]:
        r=export(Path(f))
        print(f,r['triangles'],r['issues'],flush=True)


