"""Shared bend station data. Contact-only foam and shoals never create gameplay volumes."""
from random import Random
from math import hypot,cos,sin,pi
from kit_geometry import tint

def watercourse(s,ground,stream,wet,anchor,usage):
    from outcrop import rock
    if usage not in ('cosmetic','wade','swim','blocked'):raise ValueError('Water usage must be cosmetic, wade, swim or blocked')
    rec=dict(owner=s.name,active=wet,usage=usage if wet else 'dry',collision='bed proxies only',stations=[],bars=[],impacts=[])
    s.hydro.append(rec)
    n=len(ground)-1
    for j,(z,ring,_) in enumerate(ground):
        a=ground[max(0,j-1)];b=ground[min(j+1,n)]
        dx=b[1][10][0]-a[1][10][0];dz=b[0]-a[0];size=hypot(dx,dz)
        bend=0 if j in (0,n) else a[1][10][0]+b[1][10][0]-2*ring[10][0]
        x,y=ring[10]
        level=stream[j][1][1][1]
        depth=max(0.,level-y) if wet else 0
        zone='dry' if not wet else 'blocked' if usage=='blocked' else 'cosmetic' if usage=='cosmetic' else 'deep' if depth>1 and usage=='swim' else 'blocked' if depth>1 else 'wading'
        rec['stations'].append(dict(point=s.point((x,level,z)),tangent=[(dx*s.c+dz*s.s)/size,0,(dz*s.c-dx*s.s)/size],
            depth=round(depth,4),marginDepth=max(0,round(stream[j][1][0][1]-ring[8][1],4)) if wet else 0,
            marginRule='wading' if usage in ('swim','wade') and wet else zone,centerRule=zone,inside='right' if bend>0 else 'left',
            curvature=round(bend,5),bed=s.point((x,y,z))))
    if s.stud or s.level!=3 or s.stage<4 or s.state.get('locked'):return
    # Extrema of signed curvature determine which side of the bank receives alluvium.
    for j in range(2,n-2):
        turn=rec['stations'][j]['curvature']
        if abs(turn)<.026 or abs(turn)<max(abs(v['curvature']) for v in rec['stations'][j-2:j+3]):continue
        r=Random(f'{s.seed}/{s.name}/bar/{j}')
        side=1 if turn>0 else -1
        patch=dict(station=j,side=side,stones=0,inside=rec['stations'][j]['inside'])
        rec['bars'].append(patch)
        for k in range(22):
            fine=k/22
            index=j+r.choice([-2,-1,0,0,0,1])
            fraction=r.uniform(.04,.87)*(.55+.45*fine)
            x,y,z=anchor(index,12 if side>0 else 7,r.random(),fraction if side>0 else 1-fraction)
            radius=(.65-.56*fine)*r.uniform(.54,1.17)
            rock(s,1.38*radius,1.1*radius,.6*radius,tint((187,138,102),r.uniform(.78,1.12)),'coastal' if wet else 'mesa',(x,y-.09*radius,z),True)
            patch['stones']+=1
        if not wet:continue
        # Socket a sloping rock on the opposite, eroding bank. Obtain its real
        # intersection with the plane. Never place a uniform strip down the channel.
        i=8 if side>0 else 11
        x,y,z=anchor(j,i,.44,.33 if side>0 else .67)
        start={k:len(v) for k,v in s.k.groups.items()}
        rock(s,1.68,1.92,1.88,(139,113,94),'coastal',(x,y-.21,z),True)
        plane=s.origin[1]-.405
        flow=rec['stations'][j]['tangent']
        points=[]
        for key,faces in s.k.groups.items():
            if not key.startswith('CragCoastal'):continue
            for tri,_,_ in faces[start.get(key,0):]:
                for a,b in zip(tri,tri[1:]+tri[:1]):
                    if a[1]>plane or b[1]<=plane:continue
                    t=(plane-a[1])/(b[1]-a[1])
                    points.append((a[0]+t*(b[0]-a[0]),a[2]+t*(b[2]-a[2])))
        if len(points)<3:continue
        cx=sum(p[0] for p in points)/len(points);cz=sum(p[1] for p in points)/len(points)
        count=0
        for px,pz in points:
            vx,vz=px-cx,pz-cz
            q=hypot(vx,vz)
            if q<.01 or (vx*flow[0]+vz*flow[2])/q>.12:continue
            X,Z=vx/q,vz/q
            for t in range(1 if r.random()<.47 else 2):
                reach=.046 if t==0 else r.uniform(.11,.24)
                p=(px+X*reach,plane+r.uniform(.006,.018),pz+Z*reach)
                u=(p[0]-s.origin[0])*s.c-(p[2]-s.origin[2])*s.s
                v=(p[0]-s.origin[0])*s.s+(p[2]-s.origin[2])*s.c
                spot=(u,p[1]-s.origin[1],v)
                axisX=X*s.c-Z*s.s;axisZ=X*s.s+Z*s.c
                s.box('Foam',(181,221,225) if t else (228,241,235),spot,
                      (.095 if not t else .052,r.uniform(.023,.043),r.uniform(.065,.22)),
                      ((axisX,0,axisZ),(0,1,0),(-axisZ,0,axisX)))
                count+=1
        if count:rec['impacts'].append(dict(station=j,source='intersecting rock',surfaceY=plane,points=len(points),foam=count,centre=[cx,plane,cz]))

