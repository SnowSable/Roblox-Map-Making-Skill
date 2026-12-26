"""Probe the actual bindings, owner transforms and grid used by serialized exports."""
import math
import numpy as np
import scene_proof as sp,surface_review

def reconcile(folder,production=False,file='World.glb'):
    read=lambda f:sp.load(folder/f)
    if production:
        m=read('manifest.json')
        bindings={obj['id']:m['catalog'][obj['asset']]['surfaceBindings'] for obj in m['instances'] if obj['id']!='Landscape'}
        boxes={x['group']:dict(center=(np.array(x['base'])+[0,x['size'][1]/2,0]).tolist(),size=x['size'],yaw=x['yaw']) for x in read('plan.json')['objects'] if x.get('solid')}
    else:
        bindings={o:[x] for x in read('surfaces.json')['bindings'] for o in x['owners']}
        boxes={x['owner']:dict(center=x['center'],size=x['size'],yaw=math.degrees(math.atan2(-x['axes'][0][2],x['axes'][0][0]))) for x in read('collision.json')}
    result={}
    for owner,role,node,images,xyz,attrs,mat in sp.streams(folder,file,production):
        if owner=='Landscape':continue
        record=next(x for x in bindings[owner] if x['role']==role)
        uv=attrs['TEXCOORD_0'].astype(float)
        row=result.setdefault(owner,dict(tile=record['exported'],box=boxes[owner],pieces=[]))
        maps=[x[0] if x else None for x in images[:3]]
        row['pieces'].append(dict(node=node,binding=maps==record['images'],maps=maps,
            tangentErrors=int(surface_review.incorrect_tangents(attrs['POSITION'],uv,attrs['NORMAL'],attrs['TANGENT']).sum()),
            bounds=np.array([xyz.min((0,1)),xyz.max((0,1))]).round(5).tolist(),
            attributes={k:sp.digest(v.tobytes()) for k,v in attrs.items()},
            uvOrigin=uv.min((0,1)).tolist(),uvSpan=np.ptp(uv,(0,1)).tolist()))
    return result

def check(rows,expected):
    errors=[]
    for owner in set(rows)|set(expected):
        if owner not in rows or owner not in expected:
            errors.append([owner,'owner']);continue
        row=rows[owner];e=expected[owner]
        if row['tile']!=e['tile'] or any(not p['binding'] for p in row['pieces']):errors.append([owner,'binding'])
        if any(not np.allclose(row['box'][k],e['box'][k],atol=1e-5) for k in ('size','center','yaw')):errors.append([owner,'collision'])
        bounds=np.array([p['bounds'] for p in row['pieces']])
        if not np.allclose([bounds[:,0].min(0),bounds[:,1].max(0)],e['bounds'],atol=1e-4):errors.append([owner,'geometry'])
        if any(p['tangentErrors'] or not {'POSITION','NORMAL','COLOR_0','TANGENT','TEXCOORD_0'}<=set(p['attributes']) for p in row['pieces']):errors.append([owner,'attributes'])
        if 'pieces' in e:
            for key in ('maps','uvOrigin','uvSpan','attributes','node'):
                if [x[key] for x in row['pieces']]!=[x[key] for x in e['pieces']]:errors.append([owner,key])
    return errors

def pitch(folder,file,roles):
    from collections import defaultdict
    tiles={m['name']:m['tile'] for m in sp.load(folder/'materials.json')}
    groups=defaultdict(list)
    physical=defaultdict(int)
    for o,r,node,images,x,attrs,mat in sp.streams(folder,file):
        # The workshop reserves StudRelief_<role> for separately modelled heads.
        if r.startswith('StudRelief_'):
            physical[o+'/'+r[len('StudRelief_'):]]+=len(x)
            continue
        if r not in roles:continue
        tile=tiles.get(mat['name'])
        if tile not in ('route_studs','square_stud') or not images[0]:raise ValueError('Missing stud material')
        uv=attrs['TEXCOORD_0'].astype(float)*(8 if tile=='route_studs' else 1)
        du=uv[:,1:]-uv[:,:1]
        ok=abs(np.linalg.det(du))>1e-8
        if not ok.all():raise ValueError('Degenerate stud patch')
        axes=np.linalg.inv(du)@(x[:,1:]-x[:,:1])
        groups[o+'/'+r].append((axes,x,uv))
    out={}
    for key,items in groups.items():
        if physical[key]:raise ValueError('Double relief on '+key)
        axes,x,uv=[np.concatenate(v) for v in zip(*items)]
        spans=np.linalg.norm(axes,axis=2)
        direction=axes/spans[:,:,None]
        # Compare circular phase at original corners independently of converter splits.
        phases=defaultdict(list)
        for tri,coords,basis in zip(x,uv,direction):
            for point,coord in zip(tri,coords):
                idx=tuple(np.round(np.r_[point,basis.flatten()],3))
                phases[idx].append(coord)
        out[key]=(dict(triangles=len(x),ranges=np.percentile(spans,[0,50,100],axis=0).round(5).tolist(),
            atlas=True,physicalStudTriangles=physical[key]),phases)
    return out

def grid(folder,roles):
    a,b=[pitch(folder,f,roles) for f in ('World.glb','Sections.glb')]
    if not a or set(a)!=set(b) or set(roles)!={key.rsplit('/',1)[1] for key in a}:raise ValueError('Missing owner')
    rows={}
    for k in a:
        native,points=a[k];converted,hits=b[k]
        missed=0
        for point,coords in points.items():
            if point not in hits or any(not np.any(np.max(abs((np.array(hits[point])-c+.5)%1-.5),axis=1)<.002) for c in coords):missed+=1
        rows[k]=dict(native=native,converted=converted,anchors=len(points),phaseOrAxisMisses=missed)
    return rows

