"""Closed strata with a related fracture pattern from toe to weathered rim."""
from math import cos,sin,pi,copysign
from random import Random
from kit_geometry import tint
import mineral,geology
def rock(self,w,d,h,base,kind='rock',centre=(0,0,0),pebble=False):
    high=self.level==3 and not self.stud
    if high and self.stage>=3:return geology.formation(self,w,d,h,base,kind,centre,pebble)
    rng=Random(f'{self.seed}/{self.name}/{centre}')
    n=9 if pebble else 32
    x,y,z=centre
    layers=[(0,1),(.43,1.02),(.83,.77),(1,.46)] if pebble else [(0,1.14),(.16,1.08),(.23,.99),(.26,1.03),(.42,.98),(.46,1.02),(.51,.97),(.68,.95),(.7,.99),(.82,.96),(.94,.94),(1,.88)]
    def rounded(v):return copysign(abs(v)**(.78 if pebble else .49),v)
    profile=[(rounded(cos(2*pi*i/n)),rounded(sin(2*pi*i/n)),rng.uniform(.93,1.08),rng.uniform(-.048,.04)) for i in range(n)]
    role="CragPebble" if pebble else "Crag"
    if high:role="Crag"+mineral.identify(kind).capitalize()+("Chip" if pebble else "")
    if high:
        import math
        limit=72 if pebble else 768
        tag=role
        b=0
        while len(self.k.groups[role])+limit>18000:
            b+=1;role=tag+'B'+str(b)
        chain=[0.]
        for i in range(n):
            p,q=profile[i],profile[(i+1)%n]
            chain.append(chain[-1]+math.hypot(w*(p[0]-q[0]),d*(p[1]-q[1]))/16)
    def face(color,points,uv):
        self.k.face(role,color,*points)
        self.k.uv[role].extend(uv[j] for j in ([0,1,2] if len(points)==3 else [0,1,2,0,2,3]))
    for j,(s,r) in enumerate(layers):
        ring=[]
        for a,b,scale,dy in profile:
            k=scale*r*rng.uniform(.982,1.018)*.5
            ring.append(self.point((x+w*a*k,y+h*(s+dy*min(1,s*3,(1-s)*4)),z+d*b*k)))
        if j:
            c=tint(base,rng.uniform(.84,1.12))
            for i in range(n):
                t=(i+1)%n
                u=(i%8)/8;v=u+.125
                if high and self.stage==2:
                    u,v=chain[i:i+2]
                    pts=[old[i],ring[i],ring[t],old[t]]
                    # Keep whole legacy wall panels within a single island in the comparison.
                    span=min(v-u,1.)
                    origin=u%1 if u%1+span<=1 else 0.
                    rise=min(1.,h*(s-last)/8)
                    bottom=h*last/8%1
                    if bottom+rise>1:bottom=0.
                    face(c,pts,[(origin,bottom+rise),(origin,bottom),(origin+span,bottom),(origin+span,bottom+rise)])
                    continue
                face(c,[old[i],ring[i],ring[t],old[t]],[(u,1-last),(u,1-s),(v,1-s),(v,1-last)])
        if j in (0,len(layers)-1):
            for i in range(n):
                a,b=i,(i+1)%n
                if j:a,b=b,a
                face(base,[self.point((x,y+h*s,z)),ring[a],ring[b]],[(.5,.5)]+[(.5+.48*profile[k][0],.5+.48*profile[k][1]) for k in (a,b)])
        old,last=ring,s

def scree(self,length=20,spread=2,count=16,scale=1,kind='lava'):
    base={'lava':(65,61,69),'rock':(122,119,109),'mesa':(178,98,64)}.get(kind,mineral.FAMILIES[mineral.identify(kind)][0])
    for j in range(count):
        z=length*((j+self.r.uniform(.12,.88))/count-.5)
        x=self.r.uniform(-spread,spread)
        if self.level==3 and not self.stud and self.stage>=3:
            x*=.76+.29*cos(z*.73)
            z+=.5*sin(x*.92+z*.61)
            a=scale*(.20+1.11*self.r.random()**2)*(1.45 if j%5==0 else 1)
        else:a=scale*self.r.uniform(.29,1.1)*(1.55 if j%5==0 else 1)
        c=tint(base,self.r.uniform(.79,1.18))
        if self.stud or self.level<2:
            if j%2==0:self.box('Talus',c,(x,.38*a,z),(1.8*a,a,1.44*a))
        else:rock(self,2*a,1.7*a,a*self.r.uniform(.76,1.68),c,kind,(x,-a*.18,z),True)

