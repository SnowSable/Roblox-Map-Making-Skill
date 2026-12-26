"""World-space ridge guides. Bearings are degrees from +Z towards +X."""
import math
import numpy as np
from kit_geometry import tint, unit, cross, add, mul

FAMILIES=('alpine','volcanic','plateau','rolling')
SIZES={'high':(208,12,3),'hero':(208,12,3),'medium':(136,8,3),'low':(88,6,2),'far':(88,6,2),'slop':(60,4,2)}
def family(o):
    name=o.get('landform','alpine')
    if name not in FAMILIES:raise ValueError('Unknown landform '+str(name))
    return name

def field(o,theta,t=1,layer=1):
    # Shared buttress paths bend from narrow channel heads toward broader toes.
    a=theta-math.radians(o.get('bearing',0))
    p=(o.get('seed',7)%997)*.173+layer*1.84
    b=a+.047*(1-t)*np.sin(7*a+p)
    def hill(at,w):
        return np.exp((np.cos(b-at)-1)/(w*w))
    peaks=o.get('crests',[[ -23,1,13],[31,.78,11],[68,.46,18],[117,.86,24],
                          [162,.45,13],[201,.71,19],[267,.49,24]])
    if not peaks or any(w<=0 or h<0 for _,h,w in peaks):raise ValueError('Crests need nonnegative height and positive half-width')
    shift=(layer-1)*.17
    envelope=np.maximum.reduce([h*hill(math.radians(at)+shift,math.radians(w)) for at,h,w in peaks])
    wave=(.073*np.cos(13*b+p)+.042*np.sin(27*b-2*p)+.029*np.cos(41*b+p))
    split=np.abs(np.sin(18*b+.62*np.sin(9*b+p)+p))
    gully=(1-split)**(1+2*t)
    f=family(o)
    if f=='volcanic':
        main=math.radians(peaks[0][0])+shift
        cone=np.maximum(0,1-np.sqrt(np.maximum(0,2-2*np.cos(b-main)))*1.46)**1.52
        profile=.12+.97*np.minimum(.93,cone)+.25*envelope+wave*.19
    elif f=='plateau':
        bench=np.clip((envelope-.22+wave*.44)*5,0,1)
        profile=.13+.68*bench+.13*envelope+wave*.16
    elif f=='rolling':
        profile=.14+.44*envelope+.055*np.cos(6*b+p)+.03*np.cos(10*b-p)
    else:
        profile=.125+envelope*(.85+wave*1.55)+wave*.52
    saddle=1-.58*hill(0,.13)
    return np.maximum(.045,profile*saddle*(1-(.06 if f=='rolling' else .19)*gully)),gully

def apron(brief,y,x,z):
    o=brief.get('boundary') or {}
    if o.get('scene','mountain')!='mountain' or not o.get('foothills'):return []
    # Absolute world coordinates allow adjacent zone crops to use identical samples.
    ox,oz=o.get('origin',[0,0])
    X,Z=x-ox,z-oz
    d=np.hypot(X,Z)
    radius=o.get('radius',116)
    start,end=o.get('apron',[.40,.69])
    if not 0<=start<end:raise ValueError('Check apron start/end')
    t=np.clip((d/radius-start)/(end-start),0,1)
    relief,g=field(o,np.arctan2(X,Z),t,0)
    # Leave a continuous exit from the occupied valley instead of damming the floor.
    a=math.radians(o.get('outletBearing',o.get('bearing',0)))
    across=np.abs(X*math.cos(a)-Z*math.sin(a))
    width=o.get('outletWidth',.055*radius)
    if width<=0:raise ValueError('Drainage outlet width must be positive')
    u=np.clip((across-width*.5)/(width*1.65),0,1)
    bank=np.where(X*math.sin(a)+Z*math.cos(a)>0,u*u*(3-2*u),1.)
    y+=o['foothills']*t*t*(3-2*t)*(.23+relief)*(1-.32*g)*bank
    return [(t**2*.86,[154,104,76] if family(o)=='plateau' else [109,114,109]),
            (g*t*.68,[93,97,96])]

def make(k,o,tier,stud=False):
    n,steps,layers=SIZES.get(tier,SIZES['medium'])
    f=family(o)
    radius=o.get('radius',116)
    rise=o.get('riseScale',1)
    if radius<=0 or rise<0:raise ValueError('Invalid range size')
    snow=o.get('snow',f=='alpine')
    level=o.get('snowLine',.54)
    if stud:n=n//2
    ox,oz=o.get('origin',[0,0])
    phase=.173*o.get('seed',7)
    if tier in ('high','hero') and not stud and f!='rolling':n,steps=288,17
    normals={}
    def tri(role,col,a,b,c,smooth=True):
        k.face(role,col,a,b,c)
        if smooth and not stud:
            normal=k.groups[role][-1][1]
            for p in (a,b,c):normals[p]=add(normals.get(p,(0,0,0)),normal)
    angles=np.arange(n)*math.tau/n
    for layer in range(layers):
        depth=(1.02,1.52,2.38)[layer]*radius
        amp=(.19,.53,.63)[layer]*radius*rise
        if layers==2 and layer==0:amp*=1.2
        base=(145,80,56) if f=='plateau' else (83,118,83) if f=='rolling' else (84,96,112)
        haze=(.07,.31,.62)[layer]
        def air(rgb):
            return tuple(round(v*(1-haze)+sky*haze) for v,sky in zip(rgb,(164,188,216)))
        rows=[]
        ph=phase+layer
        wobble=.067*np.cos(5*angles+ph)+.053*np.sin(9*angles-ph)
        for j in range(steps+1):
            t=j/steps
            h,cut=field(o,angles,t,layer)
            dist=depth*(.56+.44*t+t*wobble)
            # The foot overlaps the terrain skirt below grade, never the travelled centre.
            dist=np.maximum(dist,(.58+.025*layer)*radius+.01*j)
            if f=='plateau':
                dist=depth*(.57+.37*min(1,t*1.8)+.06*t+min(1,t*1.8)*wobble)
                ramp=.33*t+.67*max(0,(t-.51)/.49)
            else:ramp=t**(1.87 if f=='volcanic' else 1.28)
            if layer==0:
                # Keep the toe buried and join the apron before the terrain edge.
                dist-=radius*.12*(1-t)
            if stud:dist=np.maximum(dist,depth*(.43 if not layer else .55)+j*.05)
            ripple=np.sin(angles*57+j*.93+ph)+.57*np.sin(angles*83-j*.7)
            y=-(1.3 if layer==0 else 5)*(1-t)+amp*h*ramp
            if f=='plateau' and not stud:
                # Push resistant layers outward at the same altitude on adjoining ribs.
                dist+=np.minimum(depth*.0026,.73)*np.sin(y*.63)*t
            if f in ('alpine','volcanic'):y+=amp*t*(.013*ripple+.018*np.sin(angles*24-j*.46))
            if snow and layer and not stud:
                drift=np.clip((y/max(.1,amp)+.27*cut-level+.08)*6,0,1)
                y+=drift*(.38+.79*cut)
            if stud:y=np.round(y/2)*2
            ring=[(float(ox+u),float(v),float(oz+w)) for u,v,w in zip(dist*np.sin(angles),y,dist*np.cos(angles))]
            if stud and rows:
                rows.append(([(u*.87+X*.13,Y,w*.87+Z*.13) for (X,Y,Z),(u,v,w) in zip(rows[-1][0],ring)],cut))
            rows.append((ring,cut))
        # Closed backs descend to a buried ring. Bearings wrap exactly at the last index.
        rows.append(([(float(ox+u),-8.,float(oz+w)) for u,w in zip(1.19*depth*np.sin(angles),1.19*depth*np.cos(angles))],None))
        for j in range(1,len(rows)):
            lo=rows[j-1][0]
            hi,cuts=rows[j]
            for i in range(n):
                a,b,c,d=lo[i-1],hi[i-1],hi[i],lo[i]
                if cuts is None:
                    tri('Skyline',air(base),a,b,c,False);tri('Skyline',air(base),a,c,d,False)
                    continue
                for A,B,C in ((a,b,c),(a,c,d)):
                    norm=unit(cross(add(B,mul(A,-1)),add(C,mul(A,-1))))
                    up=max(0,norm[1])
                    height=(A[1]+B[1]+C[1])/3
                    altitude=height/max(.1,amp)
                    chute=(cuts[i]+cuts[i-1])/2
                    cover=altitude+.30*chute+.22*(up-.8)-.08*norm[0]+.07*math.sin(i*5.7+j)+.033*math.sin(j*3+i)
                    white=snow and layer>0 and up>.37 and cover>level and height>0
                    color=base
                    if white:color=(227,235,244)
                    elif f=='plateau':color=tint(base,.94+.13*math.sin(height*.83))
                    elif layer==0 and up>.68:color=tint((89,107,83) if f!='volcanic' else (85,82,76),.81+.2*up-.14*chute)
                    elif chute>.36:color=tint(base,.76)
                    elif up>.78 and altitude<.3:color=(130,125,115)
                    shade=.94+.055*math.sin(angles[i]*11+j*.5+ph)+.038*math.sin(i*1.8+j*.29)
                    if f=='plateau' and not stud:
                        # Common bedding heights even where ridges diverge.
                        colors=tuple(tint(air(base),.93+.18*math.sin(pt[1]*.42)+.075*math.cos(pt[1]*1.05)) for pt in (A,B,C))
                    else:colors=tint(air(color),shade)
                    tri('Snow' if white else 'Skyline',colors,A,B,C)
        toe,back=rows[0][0],rows[-1][0]
        for i in range(n):
            tri('Skyline',base,toe[i-1],toe[i],back[i],False)
            tri('Skyline',base,toe[i-1],back[i],back[i-1],False)
    if normals:
        k.range_normals={p:unit(v) for p,v in normals.items()}
        # Across shared vertices blend snow into stone and soften isolated face noise.
        totals={}
        for group in ('Skyline','Snow'):
            for pts,_,rgb in k.groups.get(group,[]):
                for i,p in enumerate(pts):
                    c=rgb[i] if isinstance(rgb[0],tuple) else rgb
                    acc=totals.setdefault(p,[0,0,0,0])
                    for j in range(3):acc[j]+=c[j]
                    acc[3]+=1
        paint={p:tuple(round(v/n) for v in (r,g,b)) for p,(r,g,b,n) in totals.items()}
        for group in ('Skyline','Snow'):
            for index,(pts,normal,rgb) in enumerate(k.groups.get(group,[])):
                k.groups[group][index]=(pts,normal,tuple(paint[p] for p in pts))
    return k

def debris(land,o,quality):
    """Cluster angular clasts at draining channel mouths, clear of graded travel."""
    import shapely as sh
    rng=np.random.default_rng(o.get('seed',land.seed))
    size={'high':11,'medium':6,'low':3,'slop':1}.get(quality.removeprefix('stud'),5)
    ox,oz=o.get('origin',[0,0])
    R=o.get('radius',116)
    a=np.arange(160)*math.tau/160
    _,g=field(o,a,.65,0)
    blocked=land.blocked.buffer(2)
    fans=[]
    stones=[]
    for i in np.argsort(-g):
        if g[i]<.32 or len(fans)>=16:break
        u,v=math.sin(a[i]),math.cos(a[i])
        x,z=ox+u*.576*R,oz+v*.576*R
        root=sh.Point(x,z)
        if any(root.distance(p)<12 for p in fans):continue
        for j in range(size):
            t=j/max(size-1,1)
            radius=(1.65-1.32*t)*rng.uniform(.74,1.18)
            s=rng.uniform(-1,1)*(1+4*t)
            X,Z=x-u*13*t+s*v,z-v*13*t-s*u
            patch=sh.Point(X,Z).buffer(radius*1.35,quad_segs=4)
            if not land.region.contains(patch) or blocked.intersects(patch):continue
            fans.append(patch)
            stones.append((X,land.height(X,Z),Z,radius,rng.uniform(0,6.28),family(o)))
    return stones,sh.union_all(fans)

def scatter(k,stones,stud):
    for x,y,z,r,p,f in stones:
        col=tint((151,97,69) if f=='plateau' else (96,100,106),.88+.14*math.cos(p))
        if stud:
            k.box('Talus',col,(x,y,z),(1.7*r,1.3*r,r))
            continue
        top=(x+.23*r,y+.85*r,z)
        bottom=(x,y-r,z)
        rim=[(x+r*math.cos(p+i*math.tau/5),y+r*.21*math.sin(i*3.7),z+.74*r*math.sin(p+i*math.tau/5)) for i in range(5)]
        for i in range(5):
            k.face('Talus',col,rim[i],rim[i-1],top)
            k.face('Talus',col,rim[i-1],rim[i],bottom)
