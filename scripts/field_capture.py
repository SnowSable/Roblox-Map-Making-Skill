"""Offline path replay and per-camera inspection contracts. No changes to live lighting."""
import math, json
from pathlib import Path

def number(v):
    return type(v) in (int,float) and math.isfinite(v) and v>0

def replay(stops, fps=12):
    if not number(fps) or fps>120 or len(stops)<2: raise ValueError('Provide at least two timed camera stops')
    last=-1
    for s in stops:
        t=s['time']
        if not (t==0 or number(t)) or t<=last or t>3600: raise ValueError('Camera times must increase from zero')
        if not 1<s['fov']<179:raise ValueError('Horizontal FOV')
        for k in ('eye','target'):
            if len(s[k])!=3 or not all(map(math.isfinite,s[k])): raise ValueError(k)
        last=t
    if stops[0]['time']!=0:raise ValueError('Start at zero')
    times=sorted({i/fps for i in range(math.ceil(last*fps))}|{p['time'] for p in stops})
    j=0
    for n,t in enumerate(times):
        while stops[j+1]['time']<t:j+=1
        a,b=stops[j:j+2]
        u=(t-a['time'])/(b['time']-a['time'])
        def mix(x,y):return x*(1-u)+y*u
        v={k:list(map(mix,a[k],b[k])) for k in ('eye','target')}
        if math.dist(v['eye'],v['target'])<1e-5:raise ValueError('Degenerate camera during turn')
        yield dict(v,name='Walk%05d'%n,time=t,fov=mix(a['fov'],b['fov']),stop=next((s.get('name') for s in (a,b) if t==s['time']),None))

def record(data):
    target=data.get('target') or {}
    rig=data.get('rig') or data.get('avatar') or {}
    if not isinstance(rig,dict):rig={}
    if not isinstance(target,dict):target={}
    missing=[]
    for k in ('graphics','devices','frameMs','memoryMiB','display','speeds','track'):
        if not target.get(k):missing.append(k)
    for k in ('frameMs','memoryMiB'):
        if k in target and not number(target[k]):raise ValueError(k)
    for k in ('width','height','cameraClearance'):
        if not number(rig.get(k)):missing.append('rig.'+k)
    speeds=target.get('speeds',{})
    if not isinstance(speeds,dict):speeds={}
    for k in ('walk','sprint'):
        if not number(speeds.get(k)):missing.append('speeds.'+k)
    display=target.get('display')
    if display and (not isinstance(display,(list,tuple)) or len(display)!=2 or not all(number(i) for i in display)):raise ValueError('display')
    track=target.get('track') or []
    timed=isinstance(track,list) and any(isinstance(s,dict) and 'time' in s for s in track)
    if timed:
        for _ in replay(track,1):pass
    elif track:missing.append('timed stops')
    return dict(settings=target,unspecified=missing,deviceTest='unmeasured',timed=timed,
                routeLocks=target.get('routeLocks',[]),objectLocks=(data.get('surfaces') or {}).get('protected',[]),
                finishLocks=data.get('finishLocks',{}),priority=(data.get('texturePlan') or {}).get('priorityViews',{}))

def check_view(plan,name,seen,issues):
    rules=plan.get('priorityViews',{})
    requested=rules.get(name,rules.get('*',[]))
    if not isinstance(requested,list) or any(not isinstance(k,str) or '/' not in k for k in requested):
        raise ValueError('Use owner/role strings in texturePlan.priorityViews')
    for k in requested:
        if not seen.get(k,0):issues.append([-1,name,'missing or hidden priority surface',k])
    if rules and not requested and not plan.get('exclusions',{}).get(name):
        issues.append([-1,name,'no priority assigned'])
    return requested

def study_plan(k):
    if k in ('Wash','Ridge','River'):
        p=['Floor/EarthCut','Trail/SweepPaver0' if k=='Ridge' else 'Trail/SweepTrail0']
        if k=='River':p+=['Floor/EarthFlow']
        rules={view:p+['Cliff-1x%d/CragSandstone'%i] for view,i in zip(('Approach','Reverse','Overview'),[2,1,3])}
    elif k=='HighPass':rules={'*':['SnowShed/Wall','Ice-1/CragGlacial','Way/SweepTrail0']}
    elif k=='Market':rules={'*':['Arcade/Wall','Way/SweepPaver0']}
    else:
        rules={n:['Landing/Beam','Landing/Plank','Landing/Post']+(['Landing/TideMark'] if n=='Overview' else []) for n in ['Approach','Reverse','Overview']}
    import mineral
    tiles=['oak'] if k in ('Signal','Salvage','Quay') else ['ashlar','cobble'] if k in ('Market','HighPass') else ['cobble'] if k=='Ridge' else []
    return dict(priorityViews=rules,priority=list(mineral.SPAN)+tiles,screenWidth=1920,targetPixelsPerStud=128)


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument('record',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--fps',type=int,default=12)
    a=p.parse_args()
    frames=list(replay(json.loads(a.record.read_bytes())['cameraTrack'],a.fps))
    with a.output.open('x',encoding='utf8') as f:json.dump(frames,f,indent=1)
