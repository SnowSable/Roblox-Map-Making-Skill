"""Owner-local alternatives, habitat reservations, ranking, and device evidence."""
from pathlib import Path
import csv,copy,json,math,random,statistics
import numpy as np
import surface_review,workshop,field_lab,field_review,performance,exposure

def habitat(seed,samples,excluded=(),keep=()):
    """Input samples come from the final ground surface. Exclusion volumes are XZ bounds."""
    placements=[];r=random.Random(seed)
    accepted=list(keep)
    for sample in sorted(samples,key=lambda row:tuple(row['point'])):
        x,y,z=sample['point'];h=sample['height'];species=sample['species']
        if not all(map(math.isfinite,(x,y,z,h))) or h<=0:raise ValueError('Invalid sample')
        rad=max(1,1.21 if sample.get('age')=='old' else 1)*h*(.21 if species=='fir' else .31)
        if sample.get('material') not in ('soil','grass','sand','silt'):continue
        if sample.get('water',-1e5)>y or sample.get('up',1)<.74:continue
        if any(x+rad>a and x-rad<b and z+rad>c and z-rad<d for a,b,c,d in excluded):continue
        if any(math.hypot(x-a,z-b)<rad+radius for a,b,radius in accepted):continue
        if .52+.25*math.sin(.16*x+seed)+.16*math.cos(z*.32)+.16*math.cos(.22*x+z*.13)<r.random():continue
        accepted.append((x,z,rad))
        placements.append(dict(type='grove',id='Stand'+str(len(placements)),at=[x,y-.04,z],yaw=r.choice((0,90,180,270)),
           params=dict(species=species,age=sample.get('age','adult'),wind=sample.get('wind',0),h=h)))
    return placements

def populate(section,candidates,excluded=(),keep=()):
    """Snap prospective root bases to real upward triangles before spacing and exclusions."""
    from ground_field import Ground,clear
    field=Ground(section.k)
    water=Ground(section.k,('Water','Flow','RiverWater'))
    hard=Ground(section.k,[k for k in section.k.groups if k.startswith(('Crag','BankRock','Stratum','Talus','Floor','Road','Plank','Step','Wall'))],up=.01)
    mapping=dict(EarthCut='soil',Soil='soil',Grass='grass',Sand='sand',WashBed='silt',Ground='soil')
    rows=[]
    for row in candidates:
        x,_,z=row['point']
        floor=field.sample(x,z);top=hard.sample(x,z);channel=water.sample(x,z)
        if not floor or top and top[0]>floor[0]-.02:continue
        if not clear(section.keep,x,z,max(.5,row['height']*.12)):continue
        rows.append(dict(row,point=(x,floor[0],z),material=mapping[floor[1]],up=floor[2],
            water=max(row.get('water',-1e5),channel[0] if channel else -1e5)))
    return habitat(section.seed,rows,excluded,keep)

def repeats(design):
    seen={}
    for op in design['operations']:
        if op['type'] not in ('bank','grove') or op.get('repeatIntent'):continue
        key=workshop.fingerprint((op['type'],op.get('params'),op.get('yaw',0)))
        seen.setdefault(key,[]).append(op.get('id'))
    return [v for v in seen.values() if len(v)>=4]

def versions(data,owner,key,values):
    if not 1<=len(values)<=4:raise ValueError('Provide one to four alternatives')
    if key not in ('age','width','season','wind','kind','species'):raise ValueError('Unsupported intervention')
    rows=[o for o in data['operations'] if o.get('id')==owner]
    if len(rows)!=1 or owner in data.get('locked',[]) or exposure.resolve(data.get('surfaces',{}),rows[0],owner).get('locked'):
        raise ValueError('Missing or locked owner')
    if key=='kind' and rows[0]['type']!='bank' or key in ('wind','species') and rows[0]['type']!='grove':raise ValueError('Incompatible operation')
    seen={workshop.fingerprint(data)}
    yield data
    for val in values:
        candidate=copy.deepcopy(data)
        row=next(op for op in candidate['operations'] if op.get('id')==owner)
        row.setdefault('params' if key in ('kind','wind','species') else 'surfaces',{})[key]=val
        stamp=workshop.fingerprint(candidate)
        if stamp in seen:break
        seen.add(stamp)
        yield candidate

def trial(data,owner,key,values,folder,goal=None,blender=None):
    import repair_review
    return repair_review.run(data,owner,key,values,folder,goal,blender)

def devices(path):
    # One row per captured frame. Aggregate independently by build, physical device and graphics setting.
    groups={}
    for r in csv.DictReader(Path(path).open(encoding='utf-8-sig')):
        key=tuple(r[k] for k in ('build','device','quality','entry','run'))
        ms=float(r['frameMs']);memory=float(r['memoryMiB'])
        if not all(key) or not 0<ms<60000 or not math.isfinite(memory) or memory<=0:raise ValueError('Invalid frame')
        groups.setdefault(key,[]).append((ms,memory,r['motion']))
    out=[]
    for key,values in groups.items():
        ms,mem,mode=zip(*values)
        if sum(ms)<59999 or not {'walk','sprint','rotate'}<=set(mode):raise ValueError('Incomplete route')
        out.append(dict(group=key,percentiles=np.percentile(ms,[50,95,99]).tolist(),hitch=max(ms),peakMiB=max(mem)))
    if not out:raise ValueError('No device evidence')
    for device in set(k[:3] for k in groups):
        for entry in ('warm','cold'):
            if len([k for k in groups if k[:4]==device+(entry,)])<3:raise ValueError('Three entries required for each condition')
    return out

def rank(report,profile,importance=None,reserve=.35,durations=None):
    if not 0<=reserve<1:raise ValueError('Reserve fraction')
    limit=performance.profile(profile)['textureMiB']*(1-reserve)
    scores={}
    for view,shot in report['views'].items():
        seconds=float((durations or {}).get(view,1))
        if not math.isfinite(seconds) or seconds<0:raise ValueError('Invalid view duration')
        for key,row in shot.items():
            tile=report['regions'][int(key)]['tile']
            if tile:
                # Screen demand is inversely proportional to eye distance at locked FOV.
                demand=max(0,float(row.get('targetP90',64)))
                weight=(importance or {}).get(tile,1)
                if not math.isfinite(weight) or weight<0:raise ValueError('Invalid priority')
                scores[tile]=scores.get(tile,0)+seconds*(row['pixels']+row['below1080p'])*weight*(1+demand/128)
    return dict(limitMiB=limit,estimate=report['textureMiB_RGBA8Mips'],over=report['textureMiB_RGBA8Mips']>limit,priority=sorted(scores,key=scores.get,reverse=True))

if __name__=='__main__':
    import sys
    if sys.argv[1]=='timings':print(json.dumps(devices(sys.argv[2]),indent=2))
    elif sys.argv[1]=='trial':
        load=lambda i:json.loads(Path(sys.argv[i]).read_bytes())
        trial(load(2),folder=Path(sys.argv[4]),**load(3))
    else:raise ValueError('Use timings CSV or trial design.json variants.json out')

