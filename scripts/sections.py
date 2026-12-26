"""Measured Y-up workshop. All operations are local to an anchor and a yaw in degrees."""
from math import sin,cos,pi,hypot,atan2,radians,ceil,dist
from random import Random
from kit_geometry import Kit,unit,cross,add,mul,tint
import visual_quality as vq
import mineral,exposure
S=(196,168,129); W=(115,65,41); B=(64,68,76); L=(241,212,160); R=(169,72,44); G=(76,128,74)
class Section:
    def __init__(self,q,seed,surfaces=None):
        self.surfaces=surfaces or {}
        self.stage=int(self.surfaces.get('stage',4))
        if self.stage not in range(1,5):raise ValueError("surface stage")
        self.owners=[];self.states=[];self.state={}
        self.breaks=[];self.landforms=[];self.keep=[];self.fall_zones=[]
        self.hydro=[];self.drift=[];self.crops=[];self.climates={}
        self.k=Kit()
        self.stud=q.startswith('stud')
        self.level={'slop':0,'low':1,'medium':2,'high':3,'auto':2}[vq.base(vq.mode(q))]
        self.seed=seed;self.r=Random(seed)
        self.collision=[]
        self.parts=[]
        self.grass=[]
        self.links=[]
        self.alignments=[]
        self.origin=(0,0,0)
        self.c=1
        self.s=0
        self.name='Section'
    def point(self,p):
        x,y,z=p
        return add(self.origin,(x*self.c+z*self.s,y,z*self.c-x*self.s))
    def box(self,role,color,p,sz,axis=((1,0,0),(0,1,0),(0,0,1)),solid=False):
        if min(sz)<=0:raise ValueError((self.name,role,sz))
        pts=[]
        for i in range(8):
            u=p
            for j,e in enumerate(axis):u=add(u,mul(e,sz[j]*(.5 if i&(1<<j) else -.5)))
            pts.append(self.point(u))
        for face in ((0,2,3,1),(4,5,7,6),(0,4,6,2),(1,3,7,5),(0,1,5,4),(2,6,7,3)):
            self.k.face(role,color,*(pts[i] for i in face))
        if self.level==3 and not self.stud and role in ('Beam','Post','Brace','Plank','TideMark','OakEnd','Cord','Sleeper','Girder','Pole'):
            from materials import repeat_span
            span=repeat_span({'OakEnd':'oak_end','Cord':'rope','TideMark':'salt_oak'}.get(role,'oak'))
            for index,face in enumerate(((0,2,3,1),(4,5,7,6),(0,4,6,2),(1,3,7,5),(0,1,5,4),(2,6,7,3))):
                u,v=sorted([i for i in range(3) if i!=(2,0,1)[index//2]],key=lambda i:-sz[i])
                self.k.uv[role].extend(((.5 if face[j]&(1<<u) else -.5)*sz[u]/span,(.5 if face[j]&(1<<v) else -.5)*sz[v]/span) for j in (0,1,2,0,2,3))
        center=self.point(p)
        data=dict(owner=self.name,role=role,center=center,size=sz,axes=[add(self.point(a),mul(self.origin,-1)) for a in axis])
        if solid:self.collision.append(data)
        self.parts.append(data)
    def beam(self,role,col,a,b,w,h=None,solid=False,overlap=0):
        x=unit(add(b,mul(a,-1)))
        z=unit(cross(x,(0,1,0) if abs(x[1])<.999 else (0,0,1)))
        self.box(role,col,mul(add(a,b),.5),(dist(a,b)+overlap,h or w,w),(x,cross(z,x),z),solid)
    def post(self,x,z,y,top,w=.5,c=W,role='Post',solid=False):
        if role=='Post' and getattr(self,'tide',None) is not None and y+self.origin[1]<self.tide+1.5 and top+self.origin[1]>self.tide and not self.state.get('locked'):
            from surface_physics import pile
            return pile(self,x,z,y,top,w,c,solid)
        self.box(role,c,(x,(top+y)*.5,z),(w,top-y,w),solid=solid)
    from placecraft import valley,quay
    from roof_return import wing
    from swept_route import build as route
    def span(self,system='arch',length=32,width=9,height=10,banks=(0,0),bend=0,bays=3,rail=False):
        if system not in ('arch','truss','suspension','beam'):raise ValueError(system)
        def deck(t):return ((t-.5)*length,height,4*bend*t*(1-t))
        def floor(t):return banks[0]*(1-t)+banks[1]*t
        count=bays if system=='arch' else 1
        samples=12 if bend else 1
        self.route([deck(i/samples) for i in range(samples+1)],width,True,False,rail)
        for i in range(count+1):
            t=i/count
            x,h,z=deck(t)
            lo=floor(t)
            self.box('Pier',S,(x,(h+lo)/2-.37,z),(1.48,h-lo-.1,width-.4),solid=True)
            self.box('Bearing',L,(x,h-.56,z),(1.87,.32,width+.18))
            self.box('Footing',B,(x,lo+.35,z),(2.25,1.1,width+.4))
            if i==count:continue
            if system=='arch':
                end=deck((i+1)/count)
                rise=min(height-max(banks)-1.4,length/count*.48)
                if rise<=.1:raise ValueError('Raise arch')
                n=[6,8,12,20][self.level]
                def arc(j):
                    f=(1-cos(pi*j/n))/2
                    return (x+(end[0]-x)*f,h-.85-rise*(1-sin(pi*j/n)),z+(end[2]-z)*f)
                for j in range(n):
                    a,b=arc(j),arc(j+1)
                    self.beam('Voussoir',tint(S,.91+.12*(j%2)),a,b,width-.38,.81,overlap=.13)
                    if self.level>=2:
                        for sign in (-1,1):
                            shift=(0,0,sign*(width/2-.1))
                            self.beam('Coping',L,add(a,shift),add(b,shift),.32,1,overlap=.05)
                    if h-.45-a[1]>.9:
                        self.box('Spandrel',S,((a[0]+b[0])/2,(min(a[1],b[1])+h-.4)/2,(a[2]+b[2])/2),
                                 (b[0]-a[0]+.015,h-.4-min(a[1],b[1]),width-.9))
        for s in (-1,1):
            z=s*(width/2-.2)
            if system=='truss':
                for y in (height,height+5):self.beam('Steel',B,(-length/2,y,z),(length/2,y,z),.38)
                for j in range(8):
                    a=(-length/2+j*length/8,height+5*(j%2),z)
                    b=(a[0]+length/8,height+5*(1-j%2),z)
                    self.beam('Steel',R,a,b,.29)
                    if self.level>1:self.post(a[0],z,height,height+5,.17,B,'Steel')
            elif system=='suspension':
                for side in (-1,1):
                    x=side*length/2
                    self.post(x,z,height-.4,height+10,.88,S,'Tower')
                    self.beam('Cable',B,(x,height+9.8,z),(x+side*6,height+.35,z),.22)
                    self.box('Anchor',B,(x+side*6,height-.13,z),(1.5,1.2,1.4))
                n=6+4*self.level
                def cable(j):
                    t=j/n
                    return ((t-.5)*length,height+2+7.8*(2*t-1)**2,z)
                for j in range(n):
                    self.beam('Cable',B,cable(j),cable(j+1),.24,overlap=.04)
                    if j:self.post(cable(j)[0],z,height-.1,cable(j)[1],.105,B,'Hanger')
    def grove(self,species='oak',age='adult',wind=0,h=13,damage=0):
        if species=='scrub':h=min(h,3.2)
        if not 0<=damage<=1:raise ValueError('damage fraction')
        agefactor={'young':.69,'adult':1,'old':1.21}[age]
        h*=agefactor
        if abs(wind)>1:raise ValueError('wind')
        if not self.stud and self.level==3:
            import botanical
            name={'oak':'woodland','fir':'pine','palm':'palm'}.get(species,species)
            tree=botanical.natural(name,self.r.randrange(100000),h,.76,True,damage,-1 if wind>=0 else 1)
            botanical.habit(tree,h,age,wind)
            for role,faces in tree.groups.items():
                dest='Canopy'+name if role=='Foliage' else 'Wood'+name
                from surface_mapping import condition
                condition(faces,tree.uv[role],None if role=='Foliage' else 0)
                self.k.textures[dest]=tree.textures[role]
                self.k.uv[dest].extend(tree.uv[role])
                for tri,normal,col in faces:self.k.face(dest,col,*(self.point(pt) for pt in tri))
            return
        trunk=lambda t:(wind*h*.23*t*t,h*t,0)
        for i in range(3):self.beam('Bark',W,trunk(i/3),trunk((i+1)/3),h*(.094-i*.02),overlap=.13)
        if self.level>=2:
            for i in range(5):
                a=i*1.257
                self.beam('Root',W,trunk(.123),(cos(a)*h*.155,-.1,sin(a)*h*.155),h*.037)
        n=4+2*self.level
        for i in range(n):
            a=i*2.4+self.r.random()*.28
            t=.4+.57*i/n
            reach=(.17 if species=='fir' else .23)*h*(1.55-t if species=='fir' else 1)
            if species=='palm':t=.96
            if species=='scrub':t*=.45;reach=.83*h
            if damage and i%3==0:reach*=1-.69*damage
            base=trunk(t)
            tip=add(base,(cos(a)*reach+wind*.08*h,h*(.1 if species!='fir' else -.06),sin(a)*reach))
            self.beam('Bark',W,base,tip,h*.036)
            if species=='palm':
                self.beam('Leaf',G,tip,add(tip,(cos(a)*reach,-reach*.6,sin(a)*reach)),h*.14,.32)
            else:
                color=tint((48,99,76) if species=='fir' else G,.85+.32*t+self.r.uniform(-.13,.1))
                size=h*(.23 if species=='fir' else .32)
                self.box('Leaf',color,tip,(size,h*.21,size*.91))
                if not self.stud and self.level>1:
                    self.beam('Leaf',tint(color,1.12),add(tip,(-.32*size,0,.1)),add(tip,(.34*size,.39*size,-.18)),size*.81,size*.8)
    def meadow(self,w=12,d=12):
        self.box('Soil',(102,143,67),(0,-.31,0),(w,.62,d),solid=True)
        cells=[]
        if self.level>=2:
            nx,nz=ceil(w/1.65),ceil(d/1.65)
            for i in range(nx):
                for j in range(nz):
                    if self.level==2 and self.r.random()<.61:continue
                    x=(i+.5)*w/nx-w/2;z=(j+.5)*d/nz-d/2
                    cells.append(self.point((x,0,z)))
                    for blade in range(3 if self.level==3 else 1):
                        a=(x+self.r.uniform(-.36,.36),-.028,z+self.r.uniform(-.32,.32))
                        b=add(a,(0 if self.stud else self.r.uniform(-.25,.25),self.r.uniform(.26,.65),0))
                        self.beam('GrassBlade',tint((111,158,64),self.r.uniform(.75,1.32)),a,b,.145 if self.stud else .081)
        self.grass.append(dict(owner=self.name,coverage=cells,width=w,depth=d))

    def room(self,w=17,d=14,h=10,use='books',style='gable',color=L):
        x=w/2;z=d/2
        if min(w,d)<10 or h<8.9:raise ValueError("allow 5 x 8 clear doorway plus bearings")
        self.box('Floor',S,(0,-.22,0),(w,.44,d),solid=True)
        self.box('Wall',color,(0,h/2,-z+.24),(w,h,.48),solid=True)
        for s in (-1,1):
            self.box('Wall',color,(s*(x-.25),h/2,0),(.5,h,d-.9),solid=True)
            mid=s*(x+2.5)/2;bay=x-2.5
            for y,t in ((1.35,2.7),((h+7.5)/2,h-7.5)):
                self.box('Wall',color,(mid,y,z-.24),(bay,t,.48),solid=True)
            self.box('Glass',(155,204,215),(mid,5.1,z-.25),(bay,4.8,.076),solid=True)
            for a in (-1,0,1):self.post(mid+a*(bay/2-.14),z,2.67,7.56,.24,W,'Sash')
            self.box('Sill',S,(mid,2.68,z),(bay,.29,.98))
            self.box('Beam',W,(mid,5.3,z),(bay,.17,.24))
            for a in (-1,1):self.post(s*(x-.31),a*(z-.25),0,h+.14,.64,W,'Post')
            self.post(s*2.68,z,0,8.2,.36,W,'DoorFrame',True)
            if self.level>0:
                self.beam('Brace',W,(s*(x-.32),h-1.8,z+.04),(s*(x-1.9),h,z+.04),.24)
                self.box('Gutter',B,(s*(x+1.04),h-.07,0),(.32,.29,d+2.1))
                self.post(s*(x+1.04),-z+.2,.1,h,.24,B,'Downpipe')
            if self.level==3 and style!='court':
                for i in range(5):
                    for j in range(3):
                        self.box('Ashlar',tint(S,self.r.uniform(.86,1.06)),(mid+bay*(j-1)/3,.27+.52*i,z+.02),(bay/3-.06,.48,.14))
        self.box('Lintel',W,(0,8.25,z),(6.56,.49,.84))
        self.box('Wall',color,(0,(h+8.49)/2,z-.24),(5,h-8.49,.48))
        self.box('Beam',W,(0,h,z),(w,.36,.7))
        rise=4.1 if style!='court' else 2.9
        ext=x+1.15
        for side in (-1,1):
            roof='Glass' if style=='glass' else 'Roof'
            def edge(f,v):return (side*ext*f,h+rise*(1-f),v)
            self.beam(roof,(125,179,194) if roof=='Glass' else (99,91,94) if style=='court' else R,
                      edge(0,0),edge(1,0),d+2,.43,overlap=.26)
            for v in (z+.52,-z-.52):
                self.beam('Verge',W,edge(0,v),edge(1,v),.41,.55,overlap=.3)
                if style=='court':
                    self.beam('Bracket',R,edge(.83,v),add(edge(1,v),(side*1.7,.65,0)),.55)
                    self.box('Bracket',W,(side*(x-.5),h-.33,v),(3,.39,.98))
            if self.level>=2:
                for j in range(1,10):
                    u=add(edge(j/10,0),(0,.243,0))
                    self.box('Tile' if style!='glass' else 'Steel',R if style=='gable' else B,u,(.18,.13,d+2))
            if self.level==3:
                for k in range(-int(z),int(z)+1,2):
                    self.beam('Rib',tint(R,.83) if style=='gable' else B,add(edge(0,k),(0,.23,0)),add(edge(1,k),(0,.23,0)),.094)
        self.box('Ridge',B,(0,h+rise+.17,0),(.56,.44,d+2.4))
        for side in (-1,1):
            for j in range(13):
                xx=(j-6)*w/13
                height=rise*(1-abs(xx)/ext)
                self.box('Gable',color,(xx,h+height/2,side*(z-.18)),(w/13,height,.36))
                if j%3==0:self.post(xx,side*z,h,h+height,.21,W,'GableBeam')
        if use=='empty':return
        for s in (-1,1):
            xx=s*(x-1.4)
            for j in range(3 if use=='books' else 2):
                y=1.25+j*1.62
                self.box('Shelf',W,(xx,y,-1),(1.64,.22,d-5),solid=True)
                if self.level:
                    for a in range(int(d-6)):
                        yy=self.r.uniform(.68,1.36) if use=='books' else .45
                        self.box('Stock',self.r.choice([R,B,G,W,S] if use=='books' else [S,L,(217,135,65)]),(xx,y+.11+yy/2,a-z+2.4),(.94,yy,.74))
            for f in (-1,1):self.post(xx,-1+f*(z-2.6),0,5.9,.22,W,'ShelfEnd')
        self.box('Counter',W,(0,1.52,-z+2.13),(w-5,3.04,1.9),solid=True)
        if self.level>=2:
            for t in range(5):
                self.box('Stock',self.r.choice([L,W,R,G]),((t-2)*1.18,3.54,-z+2.1),(.92,.58,1.15))
        self.box('Worktop',S,(0,3.14,-z+2.13),(w-4.7,.22,2.12))
    def wheel(self,r=3,dial=False):
        n=[12,16,24,36][self.level]
        if dial:
            for i in range(n):
                a=2*pi*i/n;b=2*pi*(i+1)/n
                points=[self.point((r*cos(angle),r*sin(angle),z)) for z in (-.26,-.09) for angle in (a,b)]
                self.k.face('Dial',L,self.point((0,0,-.09)),points[2],points[3])
                self.k.face('Dial',L,self.point((0,0,-.26)),points[1],points[0])
                self.k.face('Dial',L,points[0],points[1],points[3],points[2])
        for i in range(n):
            def ray(a,t=1):return (r*cos(2*pi*a/n)*t,r*sin(2*pi*a/n)*t,0)
            self.beam('Rim',L,ray(i),ray(i+1),.52,.29,overlap=.12)
            if not dial:
                self.beam('Glass',(68,126,175) if i%2 else (134,76,136),(0,0,-.22),add(ray(i),(0,0,-.22)),.09,2*r*sin(pi/n))
                self.beam('Lead',S,ray(i,.32),ray(i),.12)
                self.beam('Lead',L,ray(i,.32),ray(i+1,.32),.17)
            if dial and i<12:self.beam('Index',B,ray(i*n/12,.7),ray(i*n/12,.93),.14)
        if dial:
            for a,l in ((1,.56),(4.2,.77)):self.beam('Hand',B,(0,0,.185),add(ray(a*n/12,l),(0,0,.185)),.21)
    def beacon(self,h=23,dial=True):
        self.box('Tower',S,(0,h*.5,0),(8,h,8),solid=True)
        for i in [1,h-8,h-.4]:self.box('Cornice',L,(0,i,0),(9,.55,9))
        for side in (-1,1):
            for end in (-1,1):
                self.post(side*3.72,end*3.72,0,h+5,.76,W if dial else L,'Pillar')
            if side==1 and not dial:continue
            for i in range(2,8):self.box('Louvre',B,(0,i*1.2,side*4),(.94,.67,.21))
        if not dial:
            self.box('DoorFrame',W,(0,3.9,4.23),(4.2,7.8,.52))
            for i in range(8):
                self.box('Shutter',tint(W,.6+.13*(i%2)),((i-3.5)*.44,3.6,4.56),(.426,7.2,.18))
            for y in (1,5.9):self.box('Steel',B,(0,y,4.67),(3.63,.19,.12))
            self.box('Latch',L,(1.12,3.2,4.78),(.22,.52,.21))
            self.box('Lintel',L,(0,7.9,4.44),(4.93,.57,1.05))
            self.box('Step',S,(0,.1,5.73),(5.55,.3,2.7))
            for i in range(16):
                a=2*pi*i/16
                self.post(5*cos(a),5*sin(a),h,h+1.9,.106,B,'Steel')
                self.beam('Steel',B,(5*cos(a),h+1.9,5*sin(a)),(5*cos(a+pi/8),h+1.9,5*sin(a+pi/8)),.14,overlap=.045)
            self.box('Gallery',L,(0,h,0),(10.6,.36,10.6))
        self.box('Bell' if dial else 'Glow',(224,165,60),(0,h+2,0),(3.6,3.32,3.6))
        for i in range(6):
            self.box('Roof',B if dial else R,(0,h+5+i*.7,0),(10-1.5*i,.75,10-1.5*i))
        if dial:
            o=self.origin
            self.origin=self.point((0,h-4.3,4.24))
            self.wheel(3,True)
            self.origin=o
    from outcrop import scree
    def bank(self,w=14,d=28,h=9,kind='rock',snow=False):
        n=9
        base={'ice':(154,188,208),'lava':(69,63,75),'mesa':(173,88,51),'rock':(125,119,113),'soil':(143,113,77)}.get(kind,mineral.FAMILIES[mineral.identify(kind)][0])
        for j in range(n):
            x=self.r.uniform(-.61,.61)
            self.box('Stratum',tint(base,self.r.uniform(.83,1.13)),(x,h*(j+.5)/n,0),(w*(1.08-.19*j/n),h/n+.055,d+self.r.uniform(-.7,.7)),solid=True)
        if not self.stud and self.level>=2:
            from outcrop import rock
            del self.k.groups['Stratum'][-12*n:]
            if not self.k.groups['Stratum']:del self.k.groups['Stratum']
            rock(self,w,d,h,base,kind)
        if snow or (self.state.get('season')=='snow' and not self.state.get('locked')):
            if self.level==3 and not self.stud and self.stage>=3:
                from climate_field import snow_cap
                snow_cap(self)
            elif snow:self.box('Snow',(226,234,245),(0,h,0),(.92*w,.48,d-.25))
        if self.level>=2:
            for j in range(9):
                x=self.r.choice([-1,1])*(.51*w+self.r.random()*1.4)
                if self.level==3 and not self.stud:
                    scale=self.r.uniform(.47,1.52)
                    tone=tint(base,self.r.uniform(.79,1.13))
                    z=self.r.uniform(-d*.42,d*.42)
                    from ground_field import clear
                    px,_,pz=self.point((x,0,z))
                    if clear(self.keep,px,pz,scale*1.1):
                        rock(self,scale*1.28,scale,.76*scale,tone,kind,(x,-.17*scale,z),True)
                    continue
                self.box('Talus',tint(base,self.r.uniform(.74,1.28)),(x,.29,self.r.uniform(-d*.45,d*.45)),(1.45,.7,1.72))
    def water(self,points,width=6,continuous=False):
        if continuous:
            if any(b[1]>a[1] for a,b in zip(points,points[1:])):raise ValueError('River rises without a pump')
            return self.route(points,width=width,channel=True)
        for a,b in zip(points,points[1:]):
            if b[1]>a[1]:raise ValueError('Water rises without a pump')
            self.beam('Water',(58,139,166),a,b,width,.23,overlap=.075)
            if hypot(a[0]-b[0],a[2]-b[2])>.01:
                n=unit((b[2]-a[2],0,a[0]-b[0]))
                for s in (-1,1):
                    off=add(mul(n,(width*.5+.62)*s),(0,-.11,0))
                    self.beam('WetBank',S,add(a,off),add(b,off),1.49,.73,overlap=.18)
    def tunnel(self,length=32,width=16,rise=6,stone=True):
        n=6+4*self.level
        for s in (-1,1):
            self.box('Wall',S if stone else W,(s*width/2,4,0),(.85,8,length),solid=True)
        def arch(i,z):return (width/2*cos(i*pi/n),8+rise*sin(i*pi/n),z)
        for i in range(n):
            self.beam('Vault',S if stone else R,arch(i,0),arch(i+1,0),length,.78,overlap=.28)
            for z in (-length/2,0,length/2):self.beam('Rib',W,arch(i,z),arch(i+1,z),.61,1.1,overlap=.22)
    def awning(self,w=9,d=4):
        for s in (-1,1):
            self.post(s*w/2,d,0,6.66,.2,W,'Pole',True)
            self.post(s*w/2,0,0,8.1,.2,W,'Pole',True)
        n=3+self.level*3
        for i in range(n):
            x=w*((i+.5)/n-.5)
            if self.level==3 and not self.stud and not self.state.get('locked'):
                def bend(t):return (x,8-1.46*t-.78*t*(1-t),d*t)
                for j in range(5):self.beam('Canvas',L if i%2 else R,bend(j/5),bend((j+1)/5),w/n,.095,overlap=.018)
                if i in (0,n-1):self.beam('Cord',L,(x,6.6,d),(w/2*(1 if i else -1),6.11,d),.065)
            else:self.beam('Canvas',L if i%2 else R,(x,8,0),(x,6.54,d),w/n,.15)
            self.box('Hem',W,(x,6.41,d),(w/n,.31,.13))
        self.box('Counter',W,(0,1.42,d/2),(w-.38,2.84,1.71),solid=True)
    def crane(self,h=18):
        self.post(0,0,0,h,2,B,'Mast',True)
        self.box('Girder',R,(3,h,0),(22,1,1.4))
        self.post(0,0,h,h+4,.43,B,'Mast')
        for t in (-7,12):self.beam('Cable',B,(0,h+4,0),(t,h,0),.16)
        self.post(11,0,h-8,h,.15,B,'Cable')
        self.box('Hook',R,(11,h-8,0),(.77,.78,.47))
        for j in range(int(h)):self.box('Rung',L,(0,.44+j,1.12),(1.28,.11,.3))
        for s in (-1,1):self.post(.63*s,1.12,0,h,.13,B,'Steel')
    def build(self,ops):
        import ground_field
        ops=list(ops)
        self.tide=None
        if self.level==3 and not self.stud and self.surfaces.get('tide') is not None:
            from surface_physics import water
            self.tide=float(self.surfaces['tide'])
            ops=water(ops,self.tide)
            self.surfaces=dict(self.surfaces,waterline=self.tide)
        self.keep=ground_field.reservations(ops)
        seen=set()
        for i,op in enumerate(ops):
            kind=op['type']
            if kind not in ('wing','valley','quay','room','wheel','beacon','bank','water','tunnel','route','span','grove','meadow','awning','crane','box','post','beam','scree'):raise ValueError(kind)
            self.name=op.get('id',kind+str(i))
            if self.name in seen:raise ValueError('duplicate '+self.name)
            seen.add(self.name)
            self.r=Random(str(self.seed)+'/'+self.name)
            self.origin=tuple(op.get('at',[0,0,0]))
            self.c=cos(radians(op.get('yaw',0)));self.s=sin(radians(op.get('yaw',0)))
            before={k:len(v) for k,v in self.k.groups.items()}
            self.state=exposure.resolve(self.surfaces,op,self.name) if self.level==3 else {}
            getattr(self,kind)(**op.get('params',{}))
            if op.get('mirrorX'):
                if kind!='quay':raise ValueError('Use mirrorX on a quay')
                def mirror(p):
                    u,v,b=add(p,mul(self.origin,-1))
                    return add(self.origin,(-u*(self.c**2-self.s**2)+2*self.c*self.s*b,v,2*self.c*self.s*u+b*(self.c**2-self.s**2)))
                for key,faces in self.k.groups.items():
                    for j in range(before.get(key,0),len(faces),2):
                        faces[j],faces[j+1]=faces[j+1],faces[j]
                        uv=self.k.uv.get(key)
                        if uv:uv[3*j:3*j+6]=uv[3*j+3:3*j+6]+uv[3*j:3*j+3]
                    for j in range(before.get(key,0),len(faces)):
                        tri,normal,col=faces[j]
                        q=tuple(mirror(x) for x in (tri[0],tri[2],tri[1]))
                        faces[j]=(q,add(mirror(add(self.origin,normal)),mul(self.origin,-1)),col)
                        if self.k.uv.get(key):self.k.uv[key][3*j:3*j+3]=[self.k.uv[key][3*j+i] for i in (0,2,1)]
                for part in self.parts:
                    if part['owner']==self.name:
                        part['center']=mirror(part['center'])
                        part['axes']=[add(mirror(add(self.origin,q)),mul(self.origin,-1)) for q in part['axes']]
                        part['axes'][0]=mul(part['axes'][0],-1)
            self.climates[self.name]=(self.state,op,self.origin)
            for k,v in self.k.groups.items():
                start=before.get(k,0)
                if len(v)>start:self.owners.append(dict(owner=self.name,role=k,first=start,count=len(v)-start))
        if self.level==3:
            from climate_field import process
            process(self)
        if self.level==3 and not self.stud and self.stage>=3:
            from surface_mapping import condition
            for role,faces in self.k.groups.items():
                if role.startswith('Crag') and self.k.uv.get(role):
                    condition(faces,self.k.uv[role],8)
                elif role=='SnowBed':condition(faces,self.k.uv[role],6)
        return self

