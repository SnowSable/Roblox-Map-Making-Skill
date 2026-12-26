"""Inspect actual transformed scene triangles, including split meshes and nested placements."""
from pathlib import Path
import io,sys,json,hashlib,math
import numpy as np
from PIL import Image
import performance,studio_mesh as sm,materials,workshop

def measure(x,uv):
    a,b=(x[:,1]-x[:,0]),(x[:,2]-x[:,0])
    n=np.cross(a,b)
    area=np.linalg.norm(n,axis=1)
    length=np.maximum(1e-15,np.linalg.norm(a,axis=1))
    dv=uv[:,1:]-uv[:,:1]
    det=np.linalg.det(dv)
    d=np.sqrt(abs(det)/np.maximum(area,1e-15))
    # Full local UV derivative, including shear.
    axis=dv[:,0]/length[:,None]
    side=(length[:,None]*dv[:,1]-axis*np.sum(a*b,axis=1)[:,None])/np.maximum(1e-15,area[:,None])
    sv=np.linalg.svd(np.stack((axis,side),1),compute_uv=False)
    return area/2,d,sv[:,0]/np.maximum(sv[:,1],1e-12),n/np.maximum(area[:,None],1e-15),det

def pct(x,w):
    order=np.argsort(x)
    c=np.cumsum(w[order])
    return [round(float(x[order[np.searchsorted(c,c[-1]*q)]]),2) for q in (.1,.5,.9)]
def visible(x,cam,w=192,h=108):
    eye=np.array(cam['eye']);axis=np.array(cam['target'])-eye
    axis=axis/np.linalg.norm(axis)
    u=np.cross(axis,[0,1,0])
    if np.linalg.norm(u)<1e-7:u=np.cross(axis,[1,0,0])
    u/=np.linalg.norm(u)
    f=w*.5/math.tan(math.radians(cam['fov'])*.5)
    proj=(x-eye)@np.array([u,np.cross(axis,u),axis]).T
    # Clip only straddlers. Keep the ID of the original face for every clipped sample.
    near=.06
    inside=proj[:,:,2]>=near
    source=np.flatnonzero(inside.all(1))
    extra=[];ids2=[]
    for i in np.flatnonzero(inside.any(1)&~inside.all(1)):
        clip=[]
        for a,b in zip(proj[i][[2,0,1]],proj[i]):
            if (a[2]<near)!=(b[2]<near):clip.append(a+(b-a)*(near-a[2])/(b[2]-a[2]))
            if b[2]>=near:clip.append(b)
        for j in range(1,len(clip)-1):
            extra.append([clip[0],clip[j],clip[j+1]])
            ids2.append(i)
    proj=proj[source]
    if extra:
        proj=np.concatenate((proj,np.array(extra)))
        source=np.append(source,ids2)
    z=proj[:,:,2];xy=proj[:,:,:2]*f/np.maximum(.001,z[:,:,None])+[w/2,h/2]
    lo=np.maximum(0,np.ceil(xy.min(1)-.5)).astype(int)
    hi=np.minimum([w-1,h-1],np.floor(xy.max(1)-.5)).astype(int)
    ids=np.full((h,w),-1,int);depth=np.zeros((h,w))
    for i in np.flatnonzero((lo<=hi).all(1)&(z.min(1)>.035)):
        x0,y0=lo[i];x1,y1=hi[i]+1
        a,b,c=xy[i];r,s=b-a,c-a
        det=r[0]*s[1]-s[0]*r[1]
        if abs(det)<1e-10:continue
        X=np.arange(x0,x1)+.5-a[0];Y=np.arange(y0,y1)[:,None]+.5-a[1]
        p=(X*s[1]-Y*s[0])/det;q=(r[0]*Y-r[1]*X)/det
        Z=(1-p-q)/z[i,0]+p/z[i,1]+q/z[i,2]
        d=depth[y0:y1,x0:x1]
        keep=(p>=0)&(q>=0)&(p+q<=1)&(Z>d)
        d[keep]=Z[keep];ids[y0:y1,x0:x1][keep]=source[i]
    return ids,depth*f


def hierarchy(doc,roots=None,parent=None,stack=()):
    import grass_domains as gd
    if roots is None:
        roots=doc['scenes'][doc.get('scene',0)]['nodes']
        parent=np.eye(4)
    for i in roots:
        if i in stack:raise ValueError('Cyclic node hierarchy')
        node=doc['nodes'][i]
        mat=parent@gd.matrix(node)
        if not np.isfinite(mat).all() or abs(np.linalg.det(mat[:3,:3]))<1e-12:raise ValueError('Singular placement')
        if 'mesh' in node:yield node,doc['meshes'][node['mesh']],mat
        yield from hierarchy(doc,node.get('children',[]),mat,stack+(i,))

def incorrect_tangents(pos,uv,normals,t):
    # Compare against an independent tangent frame on the local triangle. A mirrored
    # node reverses winding and the runtime changes handedness with the determinant.
    a,b=pos[:,1]-pos[:,0],pos[:,2]-pos[:,0]
    u,v=uv[:,1]-uv[:,0],uv[:,2]-uv[:,0]
    det=u[:,0]*v[:,1]-u[:,1]*v[:,0]
    expected=(a*v[:,1:]-b*u[:,1:])*np.sign(det[:,None])
    second=(b*u[:,:1]-a*v[:,:1])*np.sign(det[:,None])
    axis=t[:,:,:3]
    along=(expected[:,None]*axis).sum(2)
    across=(np.cross(normals,axis)*second[:,None]).sum(2)*t[:,:,3]
    return ((along<=0)|(across<=0)|(abs(abs(t[:,:,3])-1)>.01)).any(1)&(abs(det)>1.e-10)

def station(alignments,point,owner):
    best=None
    for line in alignments:
        if line['owner']!=owner:continue
        for a,b in zip(line['rows'],line['rows'][1:]):
            v=np.subtract(b[2],a[2]);x=point-a[2]
            t=np.clip(x@v/max(v@v,1e-10),0,1)
            key=(np.linalg.norm(x-t*v),a[0]+t*(b[0]-a[0]))
            if best is None or key<best:best=key
    return round(float(best[1]),3) if best else None

def audit(folder,filename='World.glb',out=None,width=192,views=None,texture_plan=None):
    import binding_proof
    load=lambda f:json.loads((folder/f).read_bytes())
    source=folder/filename
    d,buf=performance.read(source)
    workshop_mode=(folder/'Design.json').is_file()
    spans={};owners={};alignments=[];bindings={}
    if workshop_mode:
        spec=load('Design.json')
        tiles={m['name']:m['tile'] for m in load('materials.json')}
        table=load('surfaces.json')
        if filename=='World.glb':spans=binding_proof.ranges(table,d)
        elif source.with_suffix('.json').is_file():owners=load(source.with_suffix('.json').name).get('owners',{})
        if (folder/'alignment.json').is_file():alignments=load('alignment.json')
        bindings={chunk:r for r in table['bindings'] for chunk in r.get('chunks',[r['role']])}
    else:
        spec=load('blueprint.json')
        scene=load('manifest.json')
        spec['views']=scene['views']
        tiles={}
        for obj in scene['instances']:
            rec=scene['catalog'][obj['asset']]
            for tag,tile in rec.get('finishes',{}).items():tiles[obj['id'],tag]=tile
            for row in rec.get('surfaceBindings',[]):
                for tag in row.get('chunks',[]):bindings[obj['id'],tag]=row
    content={};images=[];storage=0;hashes=[]
    for image in d.get('images',[]):
        v=d['bufferViews'][image['bufferView']];i=v.get('byteOffset',0)
        blob=buf[i:i+v['byteLength']];key=hashlib.sha256(blob).hexdigest()
        size=Image.open(io.BytesIO(blob)).size
        hashes.append(key);images.append(size)
        if key not in content:storage+=size[0]*size[1]*4*4/3
        content.setdefault(key,[]).append(image.get('name',len(images)-1))
    X=[];D=[];N=[];R=[];issues=[];regions=[];wet=[];worst=[];bad=[]
    heroes=set(spec.get('heroRoles',[]))
    import field_capture
    plan=texture_plan if texture_plan is not None else spec.get('texturePlan') or {}
    rules=plan.get('priorityViews',{}) if texture_plan is not None or spec.get('quality','high')=='high' else {}
    display=(spec.get('target') or {}).get('display') if isinstance(spec.get('target'),dict) else None
    if display:plan={'screenWidth':display[0],**plan}
    for value in [plan.get('screenWidth',1920),*plan.get('roleTargets',{}).values()]:
        if not field_capture.number(value):raise ValueError('Invalid texture target')
    for node,m,transform in hierarchy(d):
        node_id=node.get('name',m['name'])
        M=transform[:3,:3]
        flip=bool(np.linalg.det(M)<0)
        for p in m['primitives']:
            mat=d['materials'][p['material']]
            name=mat.get('name',m['name'])
            def get(key,size):
                a=sm.attribute(d,buf,p['attributes'][key])
                if 'indices' in p:a=a[sm.attribute(d,buf,p['indices']).ravel()]
                return a.astype(float).reshape(-1,3,size)
            local=get('POSITION',3)
            x=local@M.T+transform[:3,3]
            pbr=mat['pbrMetallicRoughness']
            bc=pbr.get('baseColorTexture')
            res=images[d['textures'][bc['index']]['source']] if bc else (0,0)
            uv=get('TEXCOORD_0',2)*res if bc else np.zeros((len(x),3,2))
            area,density,ratio,n,det=measure(x,uv)
            if flip:n=-n
            faults=np.zeros(len(x),bool)
            if mat.get('normalTexture'):
                if not {'NORMAL','TANGENT'}.issubset(p['attributes']):faults[:]=True
                else:faults=incorrect_tangents(local,uv,get('NORMAL',3),get('TANGENT',4))
            maps=[hashes[d['textures'][s['index']]['source']] if s else None for s in
                  (bc,mat.get('normalTexture'),pbr.get('metallicRoughnessTexture'))]
            base=node_id.split('__')[0]
            role,windows=spans.get(m['name'],(name,[(owners.get(node_id,base),0,len(x))]))
            for owner,start,end in windows:
                if start==end:continue
                key=name if workshop_mode else (owner,name)
                tile=tiles.get(key)
                record=bindings.get(key,{})
                role=record.get('role',role)
                hero=role in heroes or bool(record.get('hero')) or bool(spec.get('requiredSurfaces',{}).get(owner,{}).get(role))
                j=slice(start,end)
                idx=len(regions)
                aa=area[j];dd=density[j];rr=ratio[j];ee=det[j]
                row=dict(material=name,role=role,owner=owner,node=node_id,tile=tile,hero=hero,mirroredPlacement=flip,
                    resolution=res[0],triangles=len(aa),area=round(float(aa.sum()),2),
                    p10_50_90=pct(dd,aa),mirrored=int((ee<0).sum()),collapsed=int((abs(ee)<1e-9).sum()) if bc else 0,
                    tangentFailures=int(faults[j].sum()),stretchArea=round(float(aa[rr>4.001].sum()/max(1e-9,aa.sum())),5) if bc else 0)
                if row['collapsed'] or row['stretchArea']>.01:issues.append([idx,name,'inspect collapsed or stretched UV',row['collapsed'],row['stretchArea']])
                if row['tangentFailures']:issues.append([idx,name,'tangent orientation',row['tangentFailures']])
                if record.get('images') and maps!=record['images']:issues.append([idx,name,'embedded texture mismatch',owner])
                if tile and tile.startswith('geo_') and row['p10_50_90'][1]<.6*res[0]/materials.repeat_span(tile):issues.append([idx,name,'low density'])
                regions.append(row)
                D.append(dd);X.append(x[j]);N.append(n[j]);R.append(np.full(len(aa),idx))
                # Geometric mean can disguise one stretched axis. Test the weaker singular value.
                worst.append(dd/np.sqrt(np.maximum(1,rr)))
                bad.append(faults[j]|(rr>4.001)|((abs(ee)<1e-9)&bool(bc)))
                wet.append(np.full(len(aa),int(tile in ('wet_rock','wet_sand','salt_oak','tidal_silt','flow'))))
    X,D,N,R,W,L,fail=map(np.concatenate,(X,D,N,R,wet,worst,bad))
    shots={};points=[];stats={}
    cap=float(plan.get('targetPixelsPerStud',128))
    if not math.isfinite(cap) or cap<=0 or not 16<=width<=3840:raise ValueError('Invalid screen audit settings')
    for cam in (views if views is not None else spec['views']):
        ids,screen=visible(X,cam,width,round(width*(display[1]/display[0] if display else 9/16)));mask=ids>=0
        indices=R[ids];name=cam.get('name',cam.get('id'))
        if name in shots:raise ValueError('Duplicate camera '+str(name))
        shots[name]={}
        requested=rules.get(name,rules.get('*',[]))
        seen={}
        priority=np.zeros(ids.shape,bool)
        demand=screen*(plan.get('screenWidth',1920)/width)
        heroes_in_view=ok=above=0
        for i in np.unique(indices[mask]):
            active=(indices==i)&mask
            q=ids[active];row=regions[i]
            px=demand[active]
            target=np.minimum(float(plan.get('roleTargets',{}).get(row['role'],cap)),px)
            good=L[q]>=.75*target
            over=L[q]>2*target
            key=row['owner']+'/'+row['role']
            marked=key in requested if rules else row['hero']
            if marked:
                priority[active]=True
                seen[key]=seen.get(key,0)+len(q)
                heroes_in_view+=len(q);ok+=int(good.sum());above+=int(over.sum())
            shots[name][str(i)]=dict(pixels=len(q),pxPerStud=round(float(np.median(D[q])),2),
                below1080p=int((D[q]<px).sum()),sufficient=int(good.sum()),overDouble=int(over.sum()),
                lowAxisP10=round(float(np.percentile(L[q],10)),1),targetP90=round(float(np.percentile(target,90)),1))
            hit=fail[q]|(~good&marked)
            if hit.any():
                v=np.flatnonzero(hit)[len(np.flatnonzero(hit))//2]
                iy,ix=np.argwhere(active)[v]
                point=X[q[v]].mean(0)
                points.append(dict(view=name,region=int(i),role=row['role'],owner=row['owner'],station=station(alignments,point,row['owner']),
                    pixel=[int(ix),int(iy)],triangleCentre=point.round(4).tolist(),pixels=int(hit.sum()),defect='mapping' if fail[q[v]] else 'density'))
        coverage=round(ok/heroes_in_view,5) if heroes_in_view else None
        if rules:field_capture.check_view(plan,name,seen,issues)
        if not rules and not heroes_in_view and (any(r['hero'] for r in regions) or plan.get('requireCoverage')):
            issues.append([-1,name,'missing priority evidence'])
        stats[name]=dict(subjects=seen,state='measured' if heroes_in_view else 'excluded' if plan.get('exclusions',{}).get(name) else 'unmeasured',pixels=heroes_in_view,sufficient=ok,overDouble=above,coverage=coverage)
        if heroes_in_view and ok*10<9*heroes_in_view:issues.append([-1,name,'under 90% hero coverage',coverage])
        if out:
            out.mkdir(exist_ok=True,parents=True)
            if Path(name).name!=name or '/' in name or '\\' in name:raise ValueError('Unsafe camera ID')
            for suffix,values in [('priority',priority[...,None]*[255,255,255]),('id',((indices[...,None]+1)*[73,127,53])%255),('normal',127+127*N[ids]),
                ('density',np.stack([255-L[ids],L[ids],L[ids]*.5],2)),('wet-finish',W[ids,None]*[35,170,255]),
                ('mapping-error',fail[ids,None]*[255,52,20])]:
                values[~mask]=0
                (out/f'{source.stem}-{name}-{suffix}.png').write_bytes(materials.encode(values))
    if views is None:
        for k in sorted(set(rules)-set(stats)-{'*'}):issues.append([-1,k,'missing camera'])
    if (rules or plan.get('requireCoverage') or any(r['hero'] for r in regions)) and not any(r['pixels'] for r in stats.values()):issues.append([-1,'views','no visible designated surface'])
    return dict(sha256=hashlib.sha256(source.read_bytes()).hexdigest(),regions=regions,views=shots,issues=issues,
        texturePlan=plan,heroCoverage=stats,locations=points,textureMiB_RGBA8Mips=round(storage/2**20,2),duplicateContent=[v for v in content.values() if len(v)>1],
        scope=f'Opaque {width}x{round(width*(display[1]/display[0] if display else 9/16))} sample, horizontal FOV, near clip 0.06. Density uses the weaker axis. Shared tiles at distant views can exceed twice demand. Wet pass labels finishes. Inspect transparency and animated detail separately.')
if __name__=='__main__':
    for arg in sys.argv[1:]:
        path=Path(arg);out=path/'Diagnostics'
        for file in ('World.glb','Sections.glb'):
            if not (path/file).exists():continue
            result=audit(path,file,out)
            workshop.save(out/(Path(file).stem+'.json'),result)
            print(path,file,len(result['issues']),result['textureMiB_RGBA8Mips'],flush=True)

