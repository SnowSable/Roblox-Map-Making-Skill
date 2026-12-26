"""Coherent exposed bedding, rock silhouettes and local-scale UVs for high sections."""
import math
from random import Random
from kit_geometry import tint
from mineral import FAMILIES,identify

def formation(s,w,d,h,base,kind,centre,pebble):
    name=identify(kind)
    _,power,pitch,depth,family=FAMILIES[name]
    weather=getattr(s,"state",{}).get('weathering')
    if weather not in (None,'desert','coastal','glacial','alpine','moss'):
        raise ValueError('Unknown weathering environment')
    x,y,z=centre
    seed=f'{s.seed}/{s.name}/{centre}/{name}'
    if pebble:
        from rock_chips import generate
        return generate(s,w,d,h,base,name,centre,seed)
    rng=Random(seed+'/form')
    fracture_rng=Random(seed+'/joint')
    detail_rng=Random(seed+'/micro')
    joint_count=fracture_rng.choice([5,6,7]) if family!='basalt' else 12
    # Sample equal distances along the rest perimeter. Eight-stud repeats end at a vertex.
    length=math.pi*(3*(w+d)-math.sqrt((3*w+d)*(w+3*d)))/2*(1.12 if power<.7 else 1.03)
    repeat=max(1,round(length/8))
    per=max(4,min(10,round(52/repeat)))
    n=repeat*per
    if n>150:raise ValueError("Split the cliff into neighbouring supported masses")
    def rounded(u):return math.copysign(abs(u)**power,u)
    curve=[]; total=0
    for k in range(n*6+1):
        t=k*math.tau/(6*n)
        pt=(w*.5*rounded(math.cos(t)),d*.5*rounded(math.sin(t)))
        if k:total+=math.dist(pt,curve[-1][1])
        curve.append((total,pt))
    j=1;profile=[]
    angle=rng.uniform(0,math.tau)
    for i in range(n):
        target=total*i/n
        while curve[j][0]<target:j+=1
        a,A=curve[j-1];b,B=curve[j]
        u,v=[p+(q-p)*(target-a)/(b-a) for p,q in zip(A,B)]
        r=math.tau*i/n
        wave=math.sin(3*r+angle)+.54*math.cos(5*r+2*angle)
        phase=joint_count*(r+angle)+.95*math.sin(2*r+angle)
        joint=(.5+.5*math.cos(phase))**9
        notch=.08+joint*fracture_rng.uniform(.78,1.35)
        profile.append((u,v,wave,notch,detail_rng.uniform(-1,1)))
    # Keep the wrap on a rear return, away from the camera on the main approach.
    phase=round(.75*n)
    profile=profile[phase:]+profile[:phase]
    chain=[0.]
    for i,p in enumerate(profile):
        chain.append(chain[-1]+math.dist(p[:2],profile[(i+1)%n][:2]))
    origin=s.point(centre)
    bands=[(0,1.11)]
    line=s.origin[1]+y
    # A district shares its dip, even across independently rotated outcrops.
    dip_x,dip_z=(.089,-.033) if family=='slate' else (.019,.012)
    line-=origin[0]*dip_x+origin[2]*dip_z
    beds=Random(f'{s.seed}/{family}/district')
    edge=math.floor(line/(pitch*64))*pitch*64-pitch
    while edge<line+h:
        edge+=pitch*beds.uniform(.73,1.36)
        f=edge-line
        if .54<f<h-.5:
            level=1.07-.17*f/h
            under=depth*fracture_rng.uniform(.35,1.2)
            if family in ('granite','marble','basalt'):under*=.33
            bands.extend([(f-.33,level-under),(f,level+.018)])
    bands.append((h,.82+rng.uniform(-.07,.12)))
    # Subdivide long vertical faces at exact texture boundaries.
    for i in range(1,math.ceil(h/8)):
        a=i*8
        if min(abs(u-a) for u,v in bands)<.08:
            k=min(range(len(bands)),key=lambda k:abs(bands[k][0]-a))
            if k not in (0,len(bands)-1):bands[k]=(a,bands[k][1])
        else:bands.append((a,1.03-.17*a/h))
    bands.sort()
    count=2*n*len(bands)
    if count>18000:raise ValueError('Split overlarge outcrop')
    key='Crag'+name.capitalize()
    role=key
    batch=0
    while len(s.k.groups[role])+count>18000:
        batch+=1;role=key+'B'+str(batch)
    def face(col,points,uv):
        s.k.face(role,col,*points)
        s.k.uv[role].extend(uv[i] for i in ((0,1,2) if len(points)==3 else (0,1,2,0,2,3)))
    def cap(point):
        a,b,c=point
        # Project actual rim positions into the bedding plane. Use world phases on
        # connected deposits and a single local island for loose fragments.
        return .1837+a/8,.5271+c/8
    shed=False
    import fracture,ground_field
    floor=ground_field.Ground(s.k)
    s.landforms.append(dict(owner=s.name,parent=family,look=name,origin=origin,dimensions=[w,h,d],
        beds=[e for e,_ in bands],dip=[dip_x,dip_z],jointCount=joint_count,streams=[seed+'/'+label for label in ('form','joint','micro')]))
    if weather:s.landforms[-1]['weathering']=weather
    fracture_height=fracture_rng.uniform(.19,.45)*h
    valid_bands=[i for i in range(1,len(bands)) if .73<=bands[i][0]-bands[i-1][0]<=5.8]
    pick=min(valid_bands,key=lambda i:abs(bands[i][0]-fracture_height),default=-1)
    for k,(e,size) in enumerate(bands):
        t=e/h
        ring=[]
        for i,(u,v,wave,fault,no) in enumerate(profile):
            rim=min(1,t*4)
            a=depth*(.5*wave+no*.29-fault*(.8+.38*math.cos(t*4+i)))
            theta=math.tau*i/n
            joint=max(0,fault-.1)
            a-=min(.17,depth*joint*(.7+.35*math.sin(1.6*theta+t)))
            if family=='basalt':a+=.053*(1 if i%4 else -1.4)
            elif family=='limestone':
                a-=.093*(.5+.5*math.sin(9*theta+angle+t*.81))**6
                a-=.12*max(0,math.cos(5*theta+angle))**6*math.exp(-((t-.35)/.19)**2)
            elif family=='volcanic':a+=.038*math.sin(4*theta-7*t+no)+.038*math.sin(13*theta+angle+5*t)
            elif family=='granite':a+=.056*math.cos(4*theta+angle)*math.cos(t*1.2)
            elif family=='marble':a*=.64
            if name=='coastal':a-=.146*math.exp(-((t-.18)/.133)**2)
            if name=='glacial':a=.69*a-.061*math.sin(theta+angle)*t
            if name=='alpine':a-=.14*t*t
            if name=='desert':a-=.075*max(0,math.sin(theta*6+angle))**6
            # Weaker beds die out along strike. Avoid a stack of uniform skirts.
            erosion=.5+.5*math.cos(4*math.tau*i/n+angle+1.7*e/pitch)
            a+=depth*(.59*math.sin(2*math.tau*i/n+2*t+angle)+.35*math.cos(7*math.tau*i/n+e*.51))
            local=size if k in (0,len(bands)-1) else size+((1.055-.183*t)-size)*erosion*.94
            if weather=='desert':
                local*=1-.195*math.exp(-((t-.32)/.25)**2)+.07*t
                a-=.075*max(0,math.sin(6*theta+angle))**4
            elif weather=='coastal':
                local*=1-.19*math.exp(-((t-.26)/.18)**2)
            elif weather=='glacial':a*=.58
            elif weather=='alpine':local*=1-.25*t*t
            radius=local*(1+a+.019*math.sin(t*9+wave))
            a1=(u*s.c+v*s.s)*radius
            b1=(v*s.c-u*s.s)*radius
            dy=(a1*dip_x+b1*dip_z)+(wave*.085+no*.045)*min(1,h*.08)
            if k==len(bands)-1:
                dy+=min(.92,h*.044)*wave*.7
                if family=='basalt':dy+=min(1.65,.17*h)*(.5+.5*math.cos(theta*5+angle))
                if name=='alpine' or weather=='alpine':dy+=min(2.15,.22*h)*(.5+.5*math.sin(theta*7+angle))**2
            # Preserve ascending station order even on short terminal courses.
            Y=y+e+max(-e*.21,min(dy*rim,(h-e)*.25)) if k<len(bands)-1 else y+h+max(-.12,dy)
            if k and Y<=prev[i][1]-s.origin[1]+.035:Y=prev[i][1]-s.origin[1]+.035
            ring.append(s.point((x+u*radius,Y,z+v*radius)))
        if k:
            v0=last/8-math.floor((last+e)/16)
            v1=e/8-math.floor((last+e)/16)
            tone=1+.058*math.sin(.98*(s.origin[1]+y+e))-.085*(1-t)
            for i in range(n):
                nxt=(i+1)%n
                anchor=(i//per)*per
                den=8 if repeat==1 and total<8 else chain[anchor+per]-chain[anchor]
                u0=(chain[i]-chain[anchor])/den
                u1=(chain[i+1]-chain[anchor])/den
                c=tint(base,tone*(1-.085*profile[i][3]+.032*profile[i][2]))
                quad=[prev[i],ring[i],ring[nxt],prev[nxt]]
                if (not shed and k==pick and not s.state.get('locked') and s.state.get('fracture',True)
                        and s.origin[1]>-4 and min(w,d)>4 and h>3.4):
                    shed=fracture.shed(s,role,quad,origin,c,depth,fracture_rng,floor)
                    if shed:continue
                face(c,quad,[(u0,1-v0),(u0,1-v1),(u1,1-v1),(u1,1-v0)])
        if k==0 or k==len(bands)-1:
            for i in range(n):
                a,b=i,(i+1)%n
                if k:a,b=b,a
                pts=[s.point((x,y+e,z)),ring[a],ring[b]]
                face(base,pts,[cap(p) for p in pts])
        prev,last=ring,e
    s.landforms[-1]['crest']=ring
    s.landforms[-1]['cast']=shed
    if shed:fracture.chips(s,name,base,s.breaks[-1],seed)


    if name=='basalt' and h>=6 and not s.state.get('locked'):
        from rock_chips import columns
        columns(s,w,d,h,base,centre,seed)
