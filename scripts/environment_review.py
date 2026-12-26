"""Verify exported prototype materials and sample actual triangle coverage from playable routes."""
import math
from collections import Counter,defaultdict
import numpy as np
import performance

def array(doc,raw,i):
    a=doc['accessors'][i]
    b=doc['bufferViews'][a['bufferView']]
    cols={'VEC4':4,'VEC3':3,'VEC2':2,'SCALAR':1}[a['type']]
    dtype=np.dtype({5126:'<f4',5125:'<u4',5123:'<u2',5121:'u1'}[a['componentType']])
    return np.ndarray((a['count'],cols),dtype,raw,b.get('byteOffset',0)+a.get('byteOffset',0),
                      (b.get('byteStride',cols*dtype.itemsize),dtype.itemsize))

def inspect(folder,scene):
    result={}
    errors=[]
    wraps=[]
    counts=Counter(o['asset'] for o in scene['instances'])
    for key,obj in scene['catalog'].items():
        doc,raw=performance.read(folder/'library'/(key+'.glb'))
        entry=result[key]=dict(kind=obj['kind'],instances=counts[key],roles={},primitives={},
            treatment=obj['recipe'].get('_depth','authored'),simplifiedSides=obj['recipe'].get('_bakedSides',[]))
        byRole=defaultdict(list)
        for mesh in doc['meshes']:
            for p in mesh['primitives']:
                m=doc['materials'][p['material']]
                name=m['name']
                batch=obj.get('chunks',{}).get(name,name)
                attrs=p['attributes']
                uv='TEXCOORD_0' in attrs
                tangent='TANGENT' in attrs
                normal='normalTexture' in m
                painted='baseColorTexture' in m.get('pbrMetallicRoughness',{})
                finish=obj['finishes'].get(name,obj['finishes'].get(batch))
                double=m.get('doubleSided',False)
                def fail(reason):errors.append([key,name,reason])
                if (painted or normal) and not uv:fail('missing UV')
                if normal and not tangent:fail('normal map without tangent')
                if finish and not (normal and painted):fail('incomplete material')
                if batch in ('Sprig','Shingle','Foam','Foliage') and not double:fail('single-sided sheet')
                row=dict(finish=finish,uv=uv,normal=normal,tangent=tangent,doubleSided=double,alpha=m.get('alphaMode','OPAQUE'))
                if uv:
                    xy=array(doc,raw,attrs['TEXCOORD_0'])
                    if not np.isfinite(xy).all():fail('nonfinite UV')
                    elif xy.min()<-.0001 or xy.max()>1.0001:
                        row['range']=[round(float(xy.min()),3),round(float(xy.max()),3)]
                        wraps.append([key,name])
                entry['primitives'][name]=row
                for role in obj['merged'].get(batch,[batch]):
                    byRole[role].append(name)
                    expected=obj.get('expected',{}).get(role)
                    if expected and finish!=expected:fail('lost '+role+' finish '+expected)
        for role,n in obj['sourceTriangles'].items():
            if not byRole[role]:errors.append([key,role,'missing primitive'])
            entry['roles'][role]=dict(targets=byRole[role],triangles=n,placed=n*counts[key])
        recipe=obj['recipe']
        entry['reason']='declared hidden faces' if entry['simplifiedSides'] else {
            'bake':'far or relief disabled','edges':'tier, profile or projected size',
            'built':'eligible for close geometry','authored':'native shape or other tier'
        }[entry['treatment']]
        if recipe.get('masonry') and entry['treatment']=='built' and recipe.get('relief') is False:
            entry['reason']='masonry relief disabled'
    return dict(assets=result,errors=errors,verifyTilingInStudio=wraps)

def samples(plan,views,limit):
    cams=[v for v in views if v.get('player',True)][:limit]
    routes=[r for r in plan['routes'] if r['kind']=='walk' and len(r['points'])>1]
    for side in (1,-1):
        for route in routes:
            pts=route['points'][::side]
            if math.dist(*pts[:2])<.05:continue
            cams.append(dict(id=route['id']+('/forward' if side==1 else '/reverse'),
                eye=np.add(pts[0],[0,5,0]),target=np.add(pts[1],[0,5,0]),fov=80))
            if len(cams)>=limit*2:break
        if len(cams)>=limit*2:break
    return cams

def coverage(folder,cams):
    """Small independent two-sided opaque depth buffer. Ignore triangles crossing the eye."""
    doc,raw=performance.read(folder/'World.glb')
    groups=[]
    labels=[]
    for root in doc['scenes'][doc.get('scene',0)]['nodes']:
        n=doc['nodes'][root]
        _,s,_,c=n.get('rotation',[0,0,0,1])
        mat=np.array([[1-2*s*s,0,-2*c*s],[0,1,0],[2*c*s,0,1-2*s*s]],np.float32)
        for node in n.get('children',[]):
            child=doc['nodes'][node]
            if 'mesh' not in child:continue
            for prim in doc['meshes'][child['mesh']]['primitives']:
                p=array(doc,raw,prim['attributes']['POSITION'])
                if 'indices' in prim:p=p[array(doc,raw,prim['indices']).ravel()]
                points=(p*np.array(n.get('scale',[1]*3),np.float32))@mat+np.array(n.get('translation',[0]*3),np.float32)
                groups.append(points.reshape(-1,3,3))
                labels.append(child['name'])
    if not groups:return {}
    xyz=np.concatenate(groups)
    ids=np.repeat(np.arange(len(groups)),[len(g) for g in groups])
    def unit(x):return x/max(1e-8,np.linalg.norm(x))
    results={}
    w,h=80,45
    for cam in cams:
        eye=np.array(cam['eye'],np.float32)
        ahead=unit(cam['target']-eye)
        right=unit(np.cross(ahead,[0,1,0]))
        if np.linalg.norm(right)<.01:right=np.array([1,0,0])
        f=w/2/math.tan(math.radians(cam.get('fov',65))/2)
        rot=np.array([right*f,np.cross(right,ahead)*f,ahead],np.float32)
        v=(xyz-eye)@rot.T
        ok=np.flatnonzero(v[:,:,2].min(1)>.03)
        if not ok.size:continue
        x,y,z=v[ok].transpose(2,0,1)
        x=x/z+w/2-.5
        y=y/z+h/2-.5
        x0=np.maximum(0,np.ceil(x.min(1))).astype(int)
        y0=np.maximum(0,np.ceil(y.min(1))).astype(int)
        dx=np.maximum(0,np.minimum(w-1,np.floor(x.max(1))).astype(int)-x0+1)
        dy=np.maximum(0,np.minimum(h-1,np.floor(y.max(1))).astype(int)-y0+1)
        owners=np.full(w*h,-1)
        depth=np.zeros(w*h)
        candidates=np.flatnonzero(dx*dy)
        for start in range(0,len(candidates),500):
            j=candidates[start:start+500]
            sizes=dx[j]*dy[j]
            a=np.repeat(j,sizes)
            k=np.arange(len(a))-np.repeat(sizes.cumsum()-sizes,sizes)
            u=x0[a]+k%dx[a]
            b=y0[a]+k//dx[a]
            i0,i1,i2=x[a].T
            j0,j1,j2=y[a].T
            det=(j1-j2)*(i0-i2)+(i2-i1)*(j0-j2)
            valid=abs(det)>1e-7
            det[~valid]=1
            t=((j1-j2)*(u-i2)+(i2-i1)*(b-j2))/det
            r=((j2-j0)*(u-i2)+(i0-i2)*(b-j2))/det
            iz=t/z[a,0]+r/z[a,1]+(1-t-r)/z[a,2]
            pix=b*w+u
            valid&=(t>=0)&(r>=0)&(t+r<=1)&(iz>depth[pix])
            np.maximum.at(depth,pix[valid],iz[valid])
            hit=valid&(iz==depth[pix])
            owners[pix[hit]]=ids[ok[a[hit]]]
        results[cam['id']]={labels[i]:int(n) for i,n in Counter(owners).items() if i>=0}
    return results

def audit(folder,brief,scene,plan):
    result=inspect(folder,scene)
    result['buildId']=scene['buildId']
    cost=sum(scene['catalog'][o['asset']]['triangles'] for o in scene['instances'])
    default=brief.get('quality') in ('high','studhigh') and cost<350000 and len(scene['instances'])<=200
    if brief.get('measureSurfaces',default) or brief.get('production'):
        result['visiblePixels']=coverage(folder,samples(plan,scene['views'],12))
        result['sampling']='80x45 pixels per view, opaque geometry proxy, near-plane crossings excluded. Check glass, edges and motion in Studio.'
        totals=Counter()
        treatments=Counter()
        # Count identifiable surface families only. Undifferentiated custom shapes require visual review.
        relief={'BrickFace','LimestoneFace','TileFace','GraniteFace','CobbleFace','Shingle','Ridge','Plank','Kerbstone','Setts','Paver',
                'Vent','Fold','Cladding','Expansion','Reinforcement','RootFlare','Fieldstone','BankRock'}
        other={'Wall','Mortar','Floor','Paving','Curb','Roof','Road','DistantBrick','DistantLimestone','DistantTile'}
        for image in result['visiblePixels'].values():
            for label,count in image.items():
                owner,_,role=label.rpartition('__')
                totals[owner]+=count
                role=role.split('_')[0]
                treatments['relief' if role in relief else 'base' if role in other else 'other']+=count
        result['sampledPixels']=dict(treatments)
        result['routeCost']={i['id']:dict(pixels=totals[i['id']],triangles=scene['catalog'][i['asset']]['triangles'],
            far=i.get('far',False)) for i in scene['instances']}
        for name in brief.get('design',{}).get('heroViews',[]):
            if name in result['visiblePixels'] and not any(k.startswith(brief['design']['hero']+'__') for k in result['visiblePixels'][name]):
                result.setdefault('inspect',[]).append('Inspect landmark occlusion in '+name)
    return result
