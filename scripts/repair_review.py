"""Immutable alternatives. Named, world-space witness for one owner in two exports."""
from pathlib import Path
import copy,json,subprocess
import numpy as np
from PIL import Image
import exposure,field_lab,field_review,performance,workshop,surface_review
from scene_proof import signature,streams,changes,load

def render(folder,blender):
    subprocess.run([str(blender),'-b','--factory-startup','-t','5','--python-exit-code','1','-P',
        str(Path(__file__).with_name('section_views.py')),'--',str(folder.resolve())],check=True)

def score(folder,owner,goal):
    spec=load(folder/'Design.json')
    camera=next(c for c in spec['views'] if c['name']==goal['camera'])
    station=np.asarray(goal['station'],float)
    if station.shape!=(3,) or not np.isfinite(station).all():raise ValueError('Invalid station')
    out={}
    for file in ('World.glb','Sections.glb'):
        sig=signature(folder,file)
        if owner not in sig:raise ValueError('Unknown owner '+owner)
        groups=list(streams(folder,file))
        own=np.concatenate([x for o,_,_,_,x,_,_ in groups if o==owner])
        allpos=np.concatenate([x for _,_,_,_,x,_,_ in groups])
        labels=np.repeat([o for o,*_ in groups],[len(g[4]) for g in groups])
        visible,_=surface_review.visible(allpos,camera,240,135)
        ids=np.where(visible<0,'',labels[visible])
        if goal['kind']=='sight':
            eye=np.asarray(camera['eye'],float)
            if np.linalg.norm(eye-station)<.1:raise ValueError('Camera at target')
            error=1-field_review.hit(eye,station,own)
        elif goal['kind']=='placement':
            axis=int(goal.get('axis',0))
            error=abs(float((own[:,:,axis].min()+own[:,:,axis].max())*.5)-station[axis])
        elif goal['kind']=='density':
            audit=surface_review.audit(folder,file)
            regions=[x for x in audit['regions'] if x['owner']==owner and x['role']==goal['role']]
            if not regions:raise ValueError('No measured region')
            error=max(max(0,goal['minimum']-q['p10_50_90'][1]) for q in regions)
        else:raise ValueError('Use sight, placement or density')
        out[file]=dict(error=float(error),cost=sig[owner]['count'],ids=ids,signature=sig)
    return out

def compare(base,candidate,owner,limit=0):
    reasons=[]
    for file,a in base.items():
        z=candidate[file]
        if not z['error']<a['error']-1e-7:reasons.append(file+' target did not improve')
        if changes(a['signature'],z['signature'])!=[owner]:reasons.append(file+' ownership or protected change')
        if file=='Sections.glb' and z['cost']>a['cost']*1.05:reasons.append('local growth above 5%')
        outside=(a['ids']!=owner)&(z['ids']!=owner)
        if int(((a['ids']!=z['ids'])&outside).sum())>limit:reasons.append(file+' visibility changed outside mask')
    return reasons

def proof(folder,base,spec,owner,goal):
    cam=goal['camera']
    file=folder/'Views'/(cam+'-neutral.png')
    if not file.exists():return False
    shot=Image.open(file).convert('RGB')
    mask=spec['World.glb']['ids']==owner
    if base:mask|=base['World.glb']['ids']==owner
    y,x=np.where(mask)
    if not len(x):return False
    w,h=shot.size
    box=(max(0,int((x.min()-3)*w/240)),max(0,int((y.min()-3)*h/135)),
        min(w,int((x.max()+4)*w/240)),min(h,int((y.max()+4)*h/135)))
    shot.crop(box).save(folder/'Detail.png')
    return True

def run(data,owner,key,values,folder,goal=None,blender=None,renderer=render):
    from surface_trials import versions
    folder=Path(folder)
    folder.mkdir(exist_ok=False,parents=True)
    log=dict(owner=owner,factor=key,target=goal,approved=False,attempts=[],locks=data.get('locked',[]))
    def finish(reason):
        log['stop']=reason
        workshop.save(folder/'Decision.json',log)
        return log
    log['locks']=sorted(set(log['locks'])|{o['id'] for o in data['operations'] if o.get('locked')}|set(data.get('surfaces',{}).get('protected',[])))
    choices=[o for o in data['operations'] if o.get('id')==owner]
    if len(choices)!=1:return finish('uncertain ownership')
    if owner in log['locks'] or exposure.resolve(data.get('surfaces',{}),choices[0],owner).get('locked'):return finish('locked')
    if not goal:return finish('missing target')
    if not 1<=len(values)<=4:return finish('supply one to four alternatives')
    seen=set();meshes=set();base=None
    for i,value in enumerate([None]+list(values)):
        row=dict(index=i,value=value,eligible=False)
        log['attempts'].append(row)
        try:
            design=copy.deepcopy(data)
            if i and key=='at':
                if choices[0]['type'] not in ('box','grove','awning','crane') or len(value)!=3 or not np.isfinite(value).all():raise ValueError('Invalid prop translation')
                next(o for o in design['operations'] if o['id']==owner)['at']=value
            elif i:
                variants=list(versions(data,owner,key,[value]))
                if len(variants)<2:return finish('duplicate input')
                design=variants[-1]
            mark=workshop.fingerprint(design)
            if mark in seen:return finish('duplicate input')
            seen.add(mark)
            path=folder/str(i)
            result=workshop.build(design,path,design['quality'],True)
            row['mesh']=result['glb']
            if row['mesh'] in meshes:return finish('duplicate mesh')
            meshes.add(row['mesh'])
            scores=score(path,owner,goal)
            row['exports']={k:dict(error=z['error'],triangles=z['cost']) for k,z in scores.items()}
            gate=field_review.inspect(path)
            reasons=[*field_lab.issues(result),*gate['bearings'],*list(gate['blocked'])]
            limits=performance.profile(data['profile'])
            if result['sectionTransfer']['triangles']>limits['scene']:reasons.append('triangle budget')
            for file in scores:
                audit=surface_review.audit(path,file)
                if audit['textureMiB_RGBA8Mips']>limits['textureMiB']:reasons.append('texture budget')
                row[file]=sorted(set(str(a[1:3]) for a in audit['issues']))
            if blender:renderer(path,blender)
            if not (path/'Views/Cameras.json').is_file():return finish('missing comparison frame or invisible owner')
            if i:
                if load(path/'Views/Cameras.json')!=load(folder/'0/Views/Cameras.json'):return finish('camera mismatch')
            if not proof(path,base,scores,owner,goal):return finish('missing comparison frame or invisible owner')
            if not i:
                base=scores
                fixed=result
                row['blockers']=reasons
                continue
            for k in ('navigation','collision','cameras'):
                if result[k]!=fixed[k]:reasons.append(k+' changed')
            for file in scores:
                if set(row[file])-set(log['attempts'][0][file]):reasons.append('new surface finding')
            reasons+=compare(base,scores,owner)
            row['blockers']=reasons
            if not reasons:
                row['eligible']=True
                return finish('first eligible')
        except Exception as e:
            row['reason']=str(e) or type(e).__name__
            return finish('build or inspection failure')
    return finish('exhausted choices')

