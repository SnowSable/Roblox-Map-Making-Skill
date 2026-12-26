"""Local review contracts. A missing measurement stays missing. No automatic release."""
from pathlib import Path
import json,math
import numpy as np
from PIL import Image
def segment_hit(eye,point,box):
    axes=np.array(box['axes'])
    o=axes@(np.array(eye)-box['center'])
    d=axes@(np.array(point)-eye)
    lo,hi=0,1
    for a,b,s in zip(o,d,box['size']):
        if abs(b)<1e-9:
            if abs(a)>s/2:return False
        else:
            l,r=sorted(((-s/2-a)/b,(s/2-a)/b))
            lo=max(lo,l);hi=min(hi,r)
    return lo<hi and hi<1-1e-5
def check(row):
    failures=[]
    def mark(code,owner,fix):
        failures.append(dict(code=code,object=row['object'],view=row['view'],owner=owner,repair=fix))
    def fail(cond,*args):
        if cond:mark(*args)
    if 'eye' in row and not row.get('hiddenReveal'):
        rays=row['targets']
        fail(not rays or all(any(segment_hit(row['eye'],p,b) for b in row['occluders']) for p in rays),'occluded','layout','Move the blocker outside the marked sight cone')
    if 'camera' in row:fail(row['camera']!=row['lockedCamera'],'camera','camera','Restore eye, framing and field of view before comparing images')
    if 'alpha' in row:fail(not .04<=row['alpha']<=.96,'glass','materials','Check pane normals and alpha in side light')
    if 'dialBasis' in row:fail(np.linalg.det(row['dialBasis'])<=0,'mirrored dial','tower','Restore a right handed dial frame')
    for role,seam in row.get('joints',{}).items():
        fail(math.dist(*seam)>row.get('tolerance',.035),role,'assembly','Snap endpoints in the parent frame and recheck the neighbouring bay')
    for role,value in row.get('support',{}).items():
        fail(value<row.get('minBearing',.15),role,'structure','Extend the support into its seat')
    if 'opening' in row:fail(any(x<y for x,y in zip(row['opening'],row['rig'])),'sealed entrance','access','Clear the jamb, swing and headroom')
    if 'curb' in row:fail(row['curb']<=0,'buried curb','pavement','Resample both road and walk at the same chainage')
    if 'root' in row:fail(row['root']-row['grade']>.05,'floating root','botanical','Fit the flare to local grade')
    if 'damage' in row:fail(len(row['damage'])>=3 and len(set(row['damage']))==1,'repeated damage','finishes','Follow runoff and change the wear footprint')
    if 'grass' in row:
        fail(bool(set(row['grass'])-set(row['blades'])),'missing grass','grass','Restore required patches at every distance')
        fail(bool(set(row['grass'])&set(row.get('exclude',[]))),'false exclusion','grass','Correct the ground mask')
    if 'water' in row:
        levels=row['water']
        fail(not row.get('pump') and any(a<b for a,b in zip(levels,levels[1:])),'uphill water','hydrology','Follow the downstream gradient')
        fail(not row.get('outlet') and not row.get('intentionalPool'),'trapped water','hydrology','Connect the outlet or classify a closed basin')
    if 'region' in row:
        p=np.asarray(row['region'])
        fail(p.mean()<10,'black threshold','lighting','Recover local fill')
        fail((p>248).mean()>.33,'clipped face','lighting','Reduce nearby emission')
        fail(row.get('snow') and np.ptp(p)<9,'washed path','lighting','Restore edge contrast')
    fail(row.get('lightLeak'),'lamp leak','lighting','Seat the luminaire on the visible side')
    if 'perimeter' in row:
        expected=row.get('intendedPerimeter',0) if row.get('openSheet') and row.get('twoSided') else 0
        fail(row['perimeter']!=expected,'unexpected boundary','mesh','Restore the return or provide the measured perimeter and sidedness of the intentional sheet')
    if 'depth' in row:fail(row['depth']<=0 and row.get('depthRequired'),'missing relief','materials','Extrude the specified profile')
    return failures
def frames(root):
    views=root/'Views'
    if not (views/'Cameras.json').exists():return dict(missing=['all'],comparisons=[])
    records=json.loads((views/'Cameras.json').read_bytes())
    spec=json.loads((root/'Design.json').read_bytes())
    by={(r['name'],r['mood']):r for r in records}
    out=dict(missing=[],comparisons=[],reviewRequired=True)
    for v in spec['views']:
        name=v['name']
        high=spec['quality']=='high'
        if not high and name not in ('Approach','Reverse'):continue
        for mood in (['neutral','clay','target'] if high and name not in ('Underside','Overview') else ['neutral']):
            m=by.get((name,mood))
            if not m or any(m[k]!=x for k,x in v.items()) or not (views/m['file']).exists():
                out['missing'].append([name,mood]);continue
            with Image.open(views/m['file']) as im:
                a=np.asarray(im.convert('L'))
            out['comparisons'].append(dict(view=name,mood=mood,dark=float((a<10).mean()),white=float((a>=248).mean()),contrast=float(a.std()),flag=bool(a.std()<12 or (a<10).mean()>.35 or (a>=248).mean()>.25)))
    return out
def delta(before,after,editable):
    def byid(rows):return {r['id']:r for r in rows}
    a,b=byid(before['operations']),byid(after['operations'])
    unexpected=[k for k in (set(a)|set(b))-set(editable) if a.get(k)!=b.get(k)]
    if before['views']!=after['views']:unexpected.append('cameras')
    if before['seed']!=after['seed']:unexpected.append('seed')
    return sorted(unexpected)
def release(evidence):
    required=['construction','appearance','navigation','import','device','review','rights','rollback']
    return {key:evidence.get(key,'unverified') for key in required}

