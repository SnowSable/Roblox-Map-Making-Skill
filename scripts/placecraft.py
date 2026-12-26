"""Cross-section terrain and working structures for the measured workshop."""
from math import sin, cos, pi, dist
from random import Random
from kit_geometry import add,mul,tint

def shell(site,name,lines,colors):
    """Emit a single watertight solid. Share each bank station with both neighbours."""
    def face(col,ps,u=0,v=0,step=.25):
        site.k.face(name,col,*ps)
        if site.level==3 and not site.stud and site.stage>=2:
            # Dominant local plane in physical units. Flow follows the stream tangent.
            normal=site.k.groups[name][-2][1]
            nx,ny,nz=normal
            drop=max(range(3),key=lambda i:abs((nx*site.c-nz*site.s,ny,nx*site.s+nz*site.c)[i]))
            uv=[]
            for a,b,c in ps:
                a-=site.origin[0];c-=site.origin[2]
                x,z=a*site.c-c*site.s,c*site.c+a*site.s
                if name=='EarthFlow' and drop==1:uv.append((z/10,(x-drift(z))/10))
                else:uv.append(((x if drop else z)/8+.1827,(-b if drop!=1 else z)/8+.0913))
            site.k.uv[name].extend(uv[j] for j in (0,1,2,0,2,3))
            return
        site.k.uv[name].extend([(u,v),(u,v+.25),(u+step,v+.25),(u,v),(u+step,v+.25),(u+step,v)])
    def drift(z):
        return centres.get(round(z,4),0)
    centres={round(z,4):top[len(top)//2][0] for z,top,base in lines}
    for i,(z,top,base) in enumerate(lines):
        n=len(top)
        if any(l[0]>=r[0] for l,r in zip(top,top[1:])) or min(y for x,y in top)<=base:
            raise ValueError("Folded river section")
        ring=[site.point((x,y,z)) for x,y in top+[(x,base) for x,y in reversed(top)]]
        if i:
            for j in range(2*n):
                k=(j+1)%(2*n)
                face(colors[min(j,n-2)], [prev[j],ring[j],ring[k],prev[k]],(j%4)*.25,((i-1)%4)*.25)
        if i in (0,len(lines)-1):
            for j in range(n-1):
                end=[ring[j],ring[j+1],ring[-2-j],ring[-1-j]]
                face(colors[j],end[::-1] if i else end)
        prev=ring

def valley(self,wet=True,length=96,meander=2.2,habitat=True,usage="cosmetic"):
    """An inset bed with asymmetrical scour, a level trail terrace and a depositional shelf."""
    from outcrop import rock
    if length<24 or length>150 or not 0<=meander<=3:raise ValueError('Invalid wash dimensions')
    ground=[];stream=[]
    def section(z):
        x=8.8+meander*(.73*sin(.106*z)+.27*sin(.23*z))
        width=3+.42*cos(.13*z)+.28*sin(.34*z)
        a,b=x-width,x+width
        # Adjacent cross-sections share an outer scour face and a broad inner shelf.
        bias=-.53*(.74*sin(.106*z)+.92*sin(.23*z))*meander/3
        return [( -29,1.8),(-19,.57),(-16,0),(-12,0),(-7,0),(-1,0),
                (a-1.8,.11+.11*sin(.19*z)),(a-.63,-.12),(a,-.42),
                (a+1.03-bias,-1.22-.25*bias),(x,-1.55),(b-1.03-bias,-1.22+.25*bias),
                (b,-.42),(b+.85,-.09),(b+1.8,.25+.2*cos(.33*z)),
                (18,.65+.28*sin(.18*z)),(23,1.3),(29,2.35)]
    count=round(length/2)
    for i in range(count+1):
        z=length*(i/count-.5)
        p=section(z)
        ground.append((z,p,-2.6))
        a,b=p[8][0],p[12][0]
        stream.append((z,[(a-.16,-.42),((a+b)/2,-.41),(b+.16,-.42)],-1.02))
    dry=(201,146,96);silt=(132,106,80) if wet else (183,117,79)
    shell(self,'EarthCut',ground,[(161,85,52),(182,111,72)]+[dry]*4+[(194,129,82)]+[silt]*6+[(190,118,72),dry,(189,110,68),(157,84,56)])
    if wet:shell(self,'EarthFlow',stream,[(51,148,155),(57,155,161)])
    # Walk terrace is continuous. Off-route collision follows the lower stepped bed.
    def floor(x,X,y,z,d):
        self.collision.append(dict(owner=self.name,role='EarthProxy',center=self.point(((x+X)/2,(y-2.6)/2,z)),
            size=(X-x,y+2.6,d),axes=[(self.c,0,-self.s),(0,1,0),(self.s,0,self.c)]))
    floor(-29,-1,0,0,length)
    for i in range(count):
        z=length*((i+.5)/count-.5)
        p=section(z)
        for l,r in [(5,7),(7,9),(9,11),(11,13),(13,15),(15,17)]:
            floor(p[l][0],p[r][0],(p[l][1]+p[r][1])*.5,z,length/count)
    # Sample the actual triangles, including the diagonal, before placing roots.
    def anchor(i,j,t,u):
        a,p,_=ground[i];b,q,_=ground[i+1]
        corners=[(*p[j],a),(*q[j],b),(*q[j+1],b),(*p[j+1],a)]
        weights=[1-max(t,u),max(0,t-u),min(t,u),max(0,u-t)]
        return tuple(sum(c[k]*w for c,w in zip(corners,weights)) for k in range(3))
    import channel_edge
    channel_edge.watercourse(self,ground,stream,wet,anchor,usage)
    if self.level==3 and not self.stud and self.stage==4 and not self.state.get('locked'):
        # Same barycentric sampler as the ground mesh. Reserve the full travel envelope.
        fan=Random(f'{self.seed}/{self.name}/fans')
        for i in range(1,count-1):
            for j in [1,6,7,12,14]:
                z=ground[i][0]
                strength=sin(.31*z+2.2*j)+.57*cos(.71*z-j)
                if strength<.18:continue
                for m in range(1+int(strength*4)):
                    x,y,z=anchor(i,j,fan.random(),fan.random())
                    a=(.095+fan.random()**2*.52)*(.74+strength*.26)
                    if -15.5-a<x<-.7+a:continue
                    if m==0 and habitat and j in (1,6,14) and strength>.61:
                        for l in range(8):
                            angle=2.4*l
                            end=(x+.46*cos(angle),y+fan.uniform(.22,.69),z+.45*sin(angle))
                            self.beam('Brush',tint((136,112,67),fan.uniform(.81,1.2)),(x,y-.12,z),end,.07)
                    else:
                        rock(self,1.27*a,a,.67*a,tint((187,114,73),fan.uniform(.78,1.25)),'mesa',(x,y-.28*a,z),True)
    if self.level==3 and not self.stud and self.stage<4:return
    for i in range(count):
        rng=Random(f'{self.seed}/{self.name}/bank/{i}')
        j=rng.choice([1,6,7,12,13,14])
        if i%4==1:
            # A talus fan, graded from a fallen slab to the dust line.
            for k in range((2,4,7,11)[self.level]):
                frac=k/11
                X,Y,Z=anchor(i,1,.5,.14+.75*frac)
                scale=2.8*(1-frac)**1.4+.14
                loc=(X,Y-scale*.19,Z+rng.uniform(-1.6,1.6))
                if self.stud or self.level<2:self.box('Talus',(161,87,55),loc,(scale,scale*.73,scale))
                else:rock(self,scale*1.25,scale,scale*.91,(166,95,62),kind="mesa",centre=loc,pebble=True)
        moist=wet and j in (7,12,13)
        if rng.random()<.27:continue
        for k in range((1,2,4,6)[self.level]):
            x,y,z=anchor(i,j,rng.uniform(.05,.97),rng.uniform(.08,.92))
            if habitat and k==0 and (moist or rng.random()<.29):
                green=(104,145,70) if moist else (150,118,58)
                for leaf in range((3,4,6,9)[self.level]):
                    angle=leaf*2.4
                    h=rng.uniform(.48,1.29)*(1 if moist else .66)
                    self.beam('Rush' if moist else 'Brush',tint(green,rng.uniform(.88,1.26)),
                        (x,y-.07,z),(x+.36*cos(angle),y+h,z+.33*sin(angle)),.07 if moist else .1)
            else:
                s=rng.uniform(.15,.43) if k else rng.uniform(.6,1.45)
                col=tint((132,81,50),rng.uniform(.8,1.4))
                if self.stud or self.level<2:self.box('Talus',col,(x,y+.1*s,z),(s,.45*s,s*.85))
                else:rock(self,s,s*.8,.52*s,col,kind="coastal" if moist else "mesa",centre=(x,y-.18*s,z),pebble=True)

def quay(self,bays=3,activity='nets',pitch=.42):
    """Covered loading shed. One truss line per pile bent, open centre for circulation."""
    if not 2<=bays<=7 or int(bays)!=bays or not .25<=pitch<=.8 or activity not in ('nets','freight','empty'):
        raise ValueError('Invalid quay brief')
    wood=(128,78,46);iron=(60,65,64);tile=(95,125,126);rope=(211,169,106)
    half=bays*4;rise=9*pitch
    def member(a,b,w=.32,role='Beam',col=wood):
        self.beam(role,col,a,b,w,overlap=.045)
    self.box('Wharf',(116,80,55),(0,-.4,0),(18,.8,half*2+2),solid=True)
    for i in range(bays+1):
        z=i*8-half
        if self.level==3 and not self.stud and not self.state.get('locked'):
            for sign in (-1,1):
                for y,depth in ((-.98,.55),(9,.46)):
                    self.box('OakEnd',(158,101,64),(sign*8.035,y,z),(.035,depth*.96,depth*.96))
                self.box('Gutter',iron,(sign*9.06,9.46,z),(.38,.17,.34))
                for side in (-1,1):
                    self.box('Pin',iron,(sign*7.45,9,z+.329*side),(.16,.16,.085))
        member((-8,-.98,z),(8,-.98,z),.55)
        member((-8,9,z),(8,9,z),.46)
        member((0,9,z),(0,9+rise,z))
        for side in (-1,1):
            x=7.45*side
            self.post(x,z,-5,9.38,.64,wood,'Post',True)
            member((x,6.96,z),(5.36*side,9,z),.37,'Brace')
            member((0,9+rise,z),(9*side,9,z),.45)
            if self.level>=1:
                member((0,9,z),(4.5*side,9+rise*.5,z),.23,'Brace')
                if getattr(self,'tide',None) is None:self.box('TideMark',(75,62,43),(x,-2.84,z),(.71,1.5,.71))
            if self.level>=2:
                for y in (7.02,8.57,-1.55):
                    self.box('Steel',iron,(x,y,z),(.7,.18,.7))
                    self.box('StudHead',rope,(x,y,z+.36),(.1,.1,.06))
    for side in (-1,1):
        for x in (0,4.5,8.85):
            if x or side==1:member((side*x,9.35+rise-x*pitch,-half-.85),(side*x,9.35+rise-x*pitch,half+.85),.35)
        eave=9.62
        member((side*9,eave,-half-.87),(side*9,eave,half+.87),.24,'Steel',iron)
        self.beam('Roof',tile,(0,eave+rise,0),(side*9,eave,0),2*half+2,.24,overlap=.08)
        if self.level>=2:
            self.post(side*9,-half,-2,eave,.22,iron,'Steel')
            for row in range(9):
                for k in range(2*bays+1):
                    # Half-width starters offset alternate courses at the verge.
                    start=max(-half-1,-half-1+4*k-2*(row%2))
                    end=min(half+1,-half-1+4*(k+1)-2*(row%2))
                    z=(start+end)*.5
                    h=eave+rise+.155-row*pitch
                    self.beam('Course',tint(tile,self.r.uniform(.8,1.1)),(side*row,h,z),
                        (side*(row+1),h-pitch+.025,z),end-start-.025,.115,overlap=.04)
    member((0,9.87+rise,-half-1.07),(0,9.87+rise,half+1.07),.37,'Ridge',iron)
    if self.level==3:
        for i in range(2*half+2):
            self.box('Plank',tint(wood,self.r.uniform(.82,1.17)),(0,.024,i-half-.5),(17.98,.061,.98))
    if activity=='empty':return
    for i in range(bays):
        side=(-1)**i; x=6.15*side;z=8*i-half+4
        if activity=='nets' and i%2==0:
            member((x,5,z-3.96),(x,5,z+3.96),.16,'Beam')
            for end in (-4,4):member((x,5,z+end),(side*7.45,5,z+end),.17)
            for j in range(-4-self.level*2,5+self.level*2):
                t=3*j/(4+2*self.level)
                member((x,5,z+t),(x+.24*side,1.86+.073*t*t,z+t),.045,'Cord',rope)
            for j in range(3+self.level*2):
                t=(j+1)/(3+self.level*2)
                for a in range(-3,3):
                    def at(k):return (x+.24*t*side,5+t*(-3.14+.073*k*k),z+k)
                    member(at(a),at(a+1),.045,'Cord',rope)
        else:
            for k in range(3):
                X=x+.22*(k==2);Y=.96+1.82*(k==2);Z=z+(k-1)*2.1 if k!=2 else z-1.1
                self.box('Crate',wood,(X,Y,Z),(2,1.8,2),solid=True)
                if self.level:
                    for dz in (-.78,.78):self.box('Band',iron,(X,Y,Z+dz),(2.08,1.88,.1))
                    member((X-side,Y-.78,Z-.92),(X-side,Y+.78,Z+.92),.13,'Brace',rope)

