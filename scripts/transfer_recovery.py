"""Conservative second pass for generated, static, expanded Studio candidates.
Preserve materials, pivots, openings and split normals. Never patch a perimeter
on an unknown sheet. Only add a foundation under a complete rectangular site.
"""
import copy,json,re,sys,tempfile,hashlib
from pathlib import Path
from collections import defaultdict
import numpy as np
import materials,performance,studio_mesh as sm,studio_repair as sr

def edges(x):
    keys=np.ascontiguousarray(np.rint(x.reshape(-1,3)*1e6),dtype='<i8')
    _,idx,rev=np.unique(keys.view('V24').ravel(),return_index=True,return_inverse=True)
    t=rev.reshape(-1,3)
    b=np.roll(t,-1,axis=1)
    k=(np.minimum(t,b)*len(idx)+np.maximum(t,b)).ravel()
    order=np.argsort(k)
    i=np.flatnonzero(np.r_[True,np.diff(k[order])!=0])
    n=np.diff(np.r_[i,len(k)])
    return t,b,idx,order[i[n==1]],order[i[n==2]],order[i[n==2]+1]

def fix_orientation(x):
    t,b,_,_,i,j=edges(x)
    same=t.ravel()[i]==t.ravel()[j]
    if not same.any():return []
    graph=defaultdict(list)
    for a,d,m in zip((i//3).tolist(),(j//3).tolist(),same.tolist()):
        graph[a].append((d,m));graph[d].append((a,m))
    seen={};flip=[]
    for root in i[same]//3:
        if root in seen:continue
        stack=[int(root)];seen[root]=False;group=[];ok=True
        while stack:
            a=stack.pop();group.append(a)
            for d,m in graph[a]:
                flag=seen[a]!=m
                if d in seen:ok &= seen[d]==flag
                else:seen[d]=flag;stack.append(d)
        if not ok:continue
        # Keep dominant area facing the same way. Skip ambiguous equal sides.
        p=x[group];areas=np.linalg.norm(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]),axis=1)
        mask=np.array([seen[g] for g in group])
        balance=areas[mask].sum()/max(areas.sum(),1e-15)
        if .42<balance<.58:continue
        flip.extend(g for g in group if seen[g]!=(balance>.5))
    return flip

def foundation(x):
    t,b,idx,free,_,_=edges(x)
    if len(free)<4 or len(free)*3>sm.LIMIT:return
    a=x.reshape(-1,3)[idx[t.ravel()[free]]]
    d=x.reshape(-1,3)[idx[b.ravel()[free]]]
    lo=x.min(axis=(0,1));hi=x.max(axis=(0,1))
    # Every free edge must lie on the same outer rectangle. No internal holes.
    match=lambda v:np.isclose(v,lo,atol=.00005,rtol=0)|np.isclose(v,hi,atol=.00005,rtol=0)
    if not (match(a)&match(d))[:,[0,2]].any(axis=1).all():return
    if np.max(np.min(np.abs((a-d)[:,[0,2]]),axis=1))>.00001:return
    if abs(np.linalg.norm((a-d)[:,[0,2]],axis=1).sum()-2*sum((hi-lo)[[0,2]]))>.002:return
    c=a.copy();e=d.copy();c[:,1]=e[:,1]=lo[1]-.35
    mid=np.broadcast_to(c.mean(axis=0),c.shape)
    f=np.stack((d,a,c,d,c,e,e,c,mid),axis=1).reshape(-1,3,3)
    # Edges on skirt bottom go c -> e. Cap runs e -> c.
    result=sm.topology(np.concatenate([x,f.astype('<f4').astype(float)]))
    if any(result[k] for k in sr.PROBLEMS) or result['signedVolume']<=0:return
    return f

def recover(src,dst,allow_foundation=False):
    src,dst=Path(src),Path(dst)
    if dst.exists() or dst.suffix.lower()!='.glb':raise ValueError('Use a new GLB output')
    before=sm.inspect(src)
    doc,raw=performance.read(src)
    if doc.get('animations') or doc.get('skins'):raise ValueError('Static sites only')
    nodes=doc['nodes']
    roots=doc['scenes'][doc.get('scene',0)]['nodes']
    families={}
    for n in roots:
        ids=[];todo=[n]
        while todo:
            child=todo.pop()
            node=nodes[child]
            if child!=n and set(node)&{'matrix','translation','rotation','scale'}:continue
            if 'mesh' in node:ids.append(node['mesh'])
            todo.extend(node.get('children',[]))
        families[n]=ids
    occurrences=defaultdict(int)
    for n in nodes:
        if 'mesh' in n:occurrences[n['mesh']]+=1
    changed={};footings={};work=[]
    for n,ids in families.items():
        name=nodes[n].get('name')
        if not ids or any(occurrences[i]>1 for i in ids):continue
        old=before['topology'].get(name)
        if not old or not any(old[k] for k in sr.PROBLEMS):continue
        fields={};values={};prims={};blocks=[]
        for i in ids:
            p,=doc['meshes'][i]['primitives']
            if 'indices' in p:raise ValueError('Convert first')
            layout={};streams=[];j=0
            for key,accessor in p['attributes'].items():
                v=sm.attribute(doc,raw,accessor)
                layout[key]=slice(j,j+v.shape[1]);streams.append(v);j+=v.shape[1]
            fields[i]=layout
            values[i]=np.concatenate(streams,axis=1).reshape(-1,3,j).astype(float)
            blocks.append(values[i][:,:,layout['POSITION']])
        x=np.concatenate(blocks)
        if len(x)!=old['triangles']:continue
        area=np.linalg.norm(np.cross(x[:,1]-x[:,0],x[:,2]-x[:,0]),axis=1)
        collapsed=(area<1e-12)|(np.round(x*1e6)==np.round(np.roll(x,1,axis=1)*1e6)).all(axis=2).any(axis=1)
        mask=~collapsed
        if not mask.any():continue
        rev=np.zeros(len(x),bool)
        if old['windingErrors']:
            rev[np.flatnonzero(mask)[fix_orientation(x[mask])]]=True
        x[rev]=x[rev,::-1]
        cap=foundation(x[mask]) if allow_foundation and name=='Landscape' and old['boundaryEdges'] else None
        if cap is None and not rev.any() and not collapsed.any():continue
        y=x[mask] if cap is None else np.concatenate([x[mask],cap])
        result=sm.topology(y)
        if any(result[k]>old[k] for k in sr.PROBLEMS) or not any(result[k]<old[k] for k in sr.PROBLEMS):continue
        start=0;edits={}
        for i in ids:
            a=values[i];end=start+len(a)
            flip=rev[start:end]
            if flip.any():a[flip]=sr.frames(a[flip,::-1].copy(),fields[i])
            a=a[mask[start:end]]
            if len(a)==0:break
            edits[i]=(fields[i],a)
            start=end
        else:
            changed.update(edits)
            if cap is not None:footings[n]=cap
            work.append(dict(root=name,removed=int(collapsed.sum()),reversed=int(rev.sum()),foundation=cap is not None))
    out=copy.deepcopy(doc);buf=bytearray(raw)
    for i,(fields,a) in changed.items():
        mesh=doc['meshes'][i];sm.write_part(out,buf,fields,a.reshape(-1,a.shape[-1]),mesh['primitives'][0],mesh['name'])
        out['meshes'][i]=out['meshes'].pop()
    for n,cap in footings.items():
        pos=cap.reshape(-1,3)
        normals=np.cross(cap[:,1]-cap[:,0],cap[:,2]-cap[:,0])
        normals/=np.linalg.norm(normals,axis=1)[:,None]
        role=nodes[n]['name']+'__FoundationReturn'
        mid=sm.write_part(out,buf,{'POSITION':slice(0,3),'NORMAL':slice(3,6),'COLOR_0':slice(6,9)},
            np.column_stack((pos,np.repeat(normals,3,axis=0),np.tile([.12,.09,.06],(len(pos),1)))),{},role)
        out['nodes'][n].setdefault('children',[]).append(len(out['nodes']))
        out['nodes'].append(dict(mesh=mid,name=role))
    dst.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dst.parent) as td:
        f=Path(td)/'test.glb'
        f.write_bytes(materials.pack(out,buf) if work else src.read_bytes())
        after=sm.inspect(f)
        failures=sr.problems(before,after)
        if failures:
            f.write_bytes(src.read_bytes());after=before;work=[]
        f.replace(dst)
    return dict(source=hashlib.sha256(src.read_bytes()).hexdigest(),changes=work,rollback=failures,
        before={k:before[k] for k in sr.PROBLEMS},after={k:after[k] for k in sr.PROBLEMS},
        issues=after['issues'],geometryReady=after['geometryReady'],studioVerified=False,
        review=[k for k,v in after['topology'].items() if any(v[i] for i in sr.PROBLEMS)])
if __name__=='__main__':
    target=Path(sys.argv[2])
    report=recover(Path(sys.argv[1]),target,"--foundation" in sys.argv[3:])
    target.with_suffix('.recovery.json').write_text(json.dumps(report,indent=1))
    print(report['issues'])
    sys.exit(int(not report['geometryReady']))

