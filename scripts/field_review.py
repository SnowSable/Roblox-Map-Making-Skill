"""Inspect actual sightlines and bearing points. Try only named alternatives in new directories."""
import argparse,copy,subprocess,json
from pathlib import Path
import numpy as np
import performance,studio_mesh,workshop,section_review

def contacts(parts,tests):
    errors=[]
    for item in tests:
        for owner,role in item['members']:
            gaps=[]
            for p in parts:
                if (p['owner'],p['role'])!=(owner,role):continue
                local=np.array(p['axes'])@(np.array(item['at'])-p['center'])
                gaps.append(np.linalg.norm(np.maximum(0,abs(local)-np.array(p['size'])/2)))
            if not gaps or min(gaps)>item.get('tolerance',.06)+1e-7:
                errors.append([item['id'],'unsupported',owner,role,float(min(gaps)) if gaps else 'missing'])
    return errors

def hit(origin,end,tris):
    # Double sided, finite segment, ignore the intended endpoint.
    D=end-origin
    a,b,c=tris.transpose(1,0,2)
    x=b-a;y=c-a
    h=np.cross(D,y)
    dot=lambda v,w:(v*w).sum(axis=1)
    det=dot(h,x)
    inv=np.divide(1.,det,out=np.zeros_like(det),where=abs(det)>1e-10)
    s=origin-a
    u=dot(h,s)*inv
    q=np.cross(s,x)
    v=dot(q,D)*inv
    f=dot(y,q)*inv
    return float(f[(u>=0)&(v>=0)&(u+v<=1)&(f>.0001)&(f<1-.08/np.linalg.norm(D))].min(initial=1.))

def sight(folder):
    load=section_review.load
    data=load(folder/'Design.json')
    out={}
    if not data.get('sightlines'):return out
    views={v['name']:v for v in data['views']}
    doc,raw=performance.read(folder/'World.glb')
    surfaces=[]
    for m in doc['meshes']:
        for p in m['primitives']:
            verts=studio_mesh.attribute(doc,raw,p['attributes']['POSITION'])
            if 'indices' in p:verts=verts[studio_mesh.attribute(doc,raw,p['indices']).reshape(-1)]
            surfaces.append((m['name'],verts.reshape(-1,3,3).astype(float)))
    for test in data['sightlines']:
        cam=views[test['view']]
        a=np.array(cam['eye'],float)
        axis=np.array(cam['target'])-a
        axis/=np.linalg.norm(axis)
        right=np.cross(axis,[0,1,0])
        if np.linalg.norm(right)<1e-8:raise ValueError('Use a nonvertical inspection camera')
        right/=np.linalg.norm(right)
        up=np.cross(right,axis)
        for i,target in enumerate(test['targets']):
            key=test['view']+'/'+test['id']+'/'+str(i)
            d=np.array(target)-a
            span=np.dot(d,axis)*np.tan(np.radians(cam['fov']/2))
            if span<=0 or abs(d@right)>span or abs(d@up)>span*9/16:
                out[key]='outside frame'
                continue
            frac,role=min((hit(a,np.array(target),t),role) for role,t in surfaces)
            if frac<1:out[key]=role
    return out

def inspect(folder):
    data=section_review.load(folder/'Design.json')
    parts=section_review.load(folder/'parts.json')
    return dict(bearings=contacts(parts,data.get('bearings',[])),blocked=sight(folder))

def choose(base,trial,limit):
    if trial['failures'] or not trial['views'] or not base['views']:return False
    if trial['cost']>base['cost']*limit:return False
    return set(trial['blocked'])<set(base['blocked']) and set(trial['warnings'])<=set(base['warnings'])

def repair(data,root,plan,blender):
    from field_lab import issues
    owner=plan['owner']
    if not 1<=len(plan['locations'])<=4:raise ValueError('Supply one to four candidate anchors')
    ops=[op for op in data['operations'] if op.get('id')==owner]
    if len(ops)!=1 or ops[0]['type'] not in ('box','grove','awning','crane'):raise ValueError("Only movable props")
    if owner in data.get('locked',[]):raise ValueError("Owner is locked")
    root.mkdir(parents=True,exist_ok=False)
    scores=[];best=0
    for i,loc in enumerate([None]+plan['locations']):
        design=copy.deepcopy(data)
        if i:
            if not isinstance(loc,list) or len(loc)!=3 or not np.isfinite(loc).all():raise ValueError('Expected xyz')
            next(op for op in design['operations'] if op['id']==owner)['at']=loc
        d=root/str(i)
        r=workshop.build(design,d,design['quality'],True)
        subprocess.run([str(blender),'--background','--factory-startup','--threads','8','--python-exit-code','1',
            '--python',str(Path(__file__).with_name('section_views.py')),'--',str(d.resolve())],check=True)
        review=section_review.review(d,root/'0' if i else None,[owner])
        workshop.save(d/'Review.json',review)
        proof=inspect(d)
        score=dict(blocked=proof['blocked'],cost=r['sectionTransfer']['triangles'],
             failures=issues(r)+proof['bearings']+review['findings'],
             views=bool(review['frames']['comparisons']) and not review['frames']['missing'],
             warnings=[f['view']+'/'+f['mood'] for f in review['frames']['comparisons'] if f['flag']])
        scores.append(score)
        if i and choose(scores[best],score,1.05) and score['cost']<=1.05*scores[0]['cost']:best=i
        if not scores[best]['blocked']:break
    report=dict(owner=owner,trials=scores,recommended=best if best else None,approved=False)
    workshop.save(root/'Decision.json',report)
    return report
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    p.add_argument('--design',type=Path)
    p.add_argument('--plan',type=Path)
    p.add_argument('--blender',type=Path)
    a=p.parse_args()
    if a.design:
        if not a.plan or not a.blender:p.error('Give --plan and --blender')
        print(repair(section_review.load(a.design),a.folder,section_review.load(a.plan),a.blender))
    else:
        r=inspect(a.folder)
        print(r)
        raise SystemExit(int(any(r.values())))

