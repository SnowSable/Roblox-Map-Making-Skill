"""Offline checks for the client handoff. No inferred performance figures."""
import math
import numpy as np

def transitions(cells):
    from grass_stream import poses
    from grass_mesh import level
    if not cells:raise ValueError('No grass cells')
    def valid(k,t):
        items=cells[k]['levels'].get(t,[])
        return bool(items) and all(p['verified'] and p['triangles']>0 for p in items)
    if any(not valid(k,'far') for k in cells):raise ValueError('Hold back region until far is ready')
    current=dict.fromkeys(cells,'far')
    pending={}
    failed=set()
    log=[]
    cancels=retries=swaps=0
    actions=list(poses(cells))
    actions.extend([('reverse',p,y) for _,p,y in reversed(actions[:40])])
    for n,(action,eye,yaw) in enumerate(actions):
        changes=0
        for k,c in cells.items():
            dx,dy,dz=np.abs(np.subtract(eye,c['center']))
            d=math.hypot(max(0,dx-16),dy,max(0,dz-16))
            want=level(min(.101,.145*c['rise'])*771/max(1,d),current[k],dy<2.5)
            if k in pending and pending[k][0]!=want:
                del pending[k]
                cancels+=1
            if want==current[k]:continue
            if k not in pending:pending[k]=(want,n+(0 if want=='far' else 3))
            if n<pending[k][1] or changes>=3:continue
            if (k,want) not in failed and want!='far':
                failed.add((k,want))
                pending[k]=(want,n+2)
                retries+=1
                continue
            if valid(k,want):
                current[k]=want
                del pending[k]
                changes+=1
                swaps+=1
        log.append(dict(frame=n,action=action,eye=eye,active=current.copy(),missing=[k for k,t in current.items() if not valid(k,t)],admitted=changes))
    return dict(frames=log,missing=sum(len(x['missing']) for x in log),cancelled=cancels,retries=retries,swaps=swaps,simulation=True)

def gust(wind,seconds,pivot,point,kind='tip',degrees=5,phase=0):
    w=np.array(wind,float);p=np.array(pivot,float);v=np.array(point,float)-p
    a=np.array([w[2],0,-w[0]])
    length=np.linalg.norm(a)
    if length<=.01:return list(point)
    a/=length
    ratio=dict(root=0,trunk=.12,branch=.45,tip=1,cloth=.75,tie=0)[kind]
    t=math.radians(degrees)*ratio*(.56+.44*math.sin(seconds*1.48+phase))*min(1,length)
    return (p+v*math.cos(t)+np.cross(a,v)*math.sin(t)+a*(a@v)*(1-math.cos(t))).tolist()

def placement(tris,cells,direction,keep=(),limit=5,step=2):
    """Flood-fill low cells with clear protected footprints. Require five clear aperture rays."""
    from field_review import hit
    from climate_field import unit
    direction=unit(np.array(direction,float))
    if direction[1]<=0 or not np.isfinite(direction).all() or not math.isfinite(step) or step<=0 or not isinstance(limit,int) or limit<0:raise ValueError('Direction to sun and grid pitch required')
    approved=[];rejected=[];low={}
    def safe(p):
        return all(math.dist(p[::2],v[:2])>v[2]+step*.71 for v in keep)
    def clear(p):
        for x,z in [(0,0),(.4,0),(-.4,0),(0,.4),(0,-.4)]:
            a=np.array(p,float)+[x,0,z]
            b=a+direction*80
            if not safe(a) or not safe(a+direction*6) or hit(a,b,tris)<1:return False
        return True
    for row in cells:
        p=row['at']
        if not safe(p) or not clear(p):
            rejected.append(row['id'])
            continue
        if row.get('low'):
            def height(x,z):
                above=np.array([x,p[1]+.75,z],float)
                target=above-[0,4,0]
                f=hit(above,target,tris)
                return above[1]-4*f if f<1 else None
            x,_,z=p
            base=height(x,z)
            rim=[height(x+dx,z+dz) for dx,dz in ((step,0),(-step,0),(0,step),(0,-step))]
            if base is not None and 0<=p[1]-base<step*.5 and sum(y is not None and y>base+.15 for y in rim)>=2:
                low[x,z]=p
            else:rejected.append(row['id'])
        if row.get('aperture') and len(approved)<limit:
            approved.append(dict(kind='shaft',at=p,end=(np.array(p)+direction*6).tolist(),radius=.4))
    while low:
        key=next(iter(low));todo=[key];cluster=[]
        while todo:
            x,z=todo.pop()
            if (x,z) not in low:continue
            p=low.pop((x,z));cluster.append(p)
            for q in ((x-step,z),(x+step,z),(x,z-step),(x,z+step)):
                if q in low and abs(low[q][1]-p[1])<step*.25:todo.append(q)
        if len(cluster)>=2:
            for p in cluster:
                if len(approved)<limit:approved.append(dict(kind='mist',at=p,radius=step*.42))
    return dict(effects=approved,rejected=rejected,limit=limit)

