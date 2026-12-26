"""Horizontal tangent fillets and a grade-limited vertical profile, in studs."""
from math import hypot, atan2, cos, sin, tan, pi, ceil, isfinite, sqrt
from bisect import bisect_right
from dataclasses import dataclass
from shapely.geometry import Polygon

@dataclass(frozen=True)
class Row:
    s:float
    x:float
    y:float
    z:float
    heading:float
    curvature:float
    def point(self,offset=0,lift=0):
        return self.x-sin(self.heading)*offset,self.y+lift,self.z+cos(self.heading)*offset

class Alignment:
    def __init__(self,points,width,radius=None,landings=(),maxGrade=.36,ease=True):
        self.width=width
        self.pieces=[]
        self.stops=[]
        self.length=0.
        if len(points)<2 or any(len(p)!=3 or not all(map(isfinite,p)) for p in points):
            raise ValueError('Provide two or more finite x,y,z guides')
        if not (width>=2 and isfinite(width) and maxGrade>0 and isfinite(maxGrade)):
            raise ValueError('Invalid route width or grade')
        if radius is not None and (not isfinite(radius) or radius<=width*.5):
            raise ValueError('The radius must clear the inside edge')
        dirs=[];lengths=[]
        for (x,y,z),(X,Y,Z) in zip(points,points[1:]):
            dirs.append(atan2(Z-z,X-x))
            lengths.append(hypot(X-x,Z-z))
        if min(lengths)<.1:raise ValueError('Vertical or coincident guides need a stair or an explicit break')
        angles=[0.]+[(b-a+pi)%(2*pi)-pi for a,b in zip(dirs,dirs[1:])]+[0.]
        if any(abs(a)>pi-.001 for a in angles):raise ValueError('Give a U-turn two separated tangent guides')
        # Setbacks for adjacent fillets must fit their shared straight. Keep the
        # tightest turns intact before spending remaining length on broad bends.
        factors=[tan(abs(a)/2) if abs(a)>1e-5 else 0. for a in angles]
        minimum=radius if radius else width*.54
        cuts=[minimum*t for t in factors]
        for i,l in enumerate(lengths):
            if cuts[i]+cuts[i+1]>l-.02:raise ValueError(f'Bend {i+1} has no room for both borders. Spread guides or increase run length.')
        if radius is None:
            for i in range(1,len(points)-1):
                if not factors[i]:continue
                avail=min((lengths[j]-.04)/(factors[j]+factors[j+1]) for j in (i-1,i))
                target=max(width*1.9,.64*min(lengths[i-1],lengths[i])/factors[i])
                cuts[i]=max(cuts[i],min(target,avail*.975)*factors[i])
        keys=[(0.,points[0][1])]
        for j,l in enumerate(lengths):
            x,y,z=points[j];h=dirs[j]
            self.append(x+cos(h)*cuts[j],z+sin(h)*cuts[j],h,0.,l-cuts[j]-cuts[j+1])
            t=cuts[j+1];X,Y,Z=points[j+1]
            if t:
                a=angles[j+1];r=t/factors[j+1]
                keys.append((self.length+abs(a)*r*.5,Y))
                self.append(X-cos(h)*t,Z-sin(h)*t,h,(1 if a>0 else -1)/r,abs(a)*r)
            else:keys.append((self.length,Y))
        # A level interval follows the actual alignment. Never insert a square.
        self.landings=[]
        for index,length in sorted(landings):
            if not isinstance(index,int) or index<=0 or index>=len(keys)-1 or not isfinite(length) or length<=0:raise ValueError('Landing requires an interior station and positive length')
            t,y=keys[index];a=t-length*.5;b=t+length*.5
            if a<=keys[index-1][0] or b>=keys[index+1][0]:raise ValueError('Landing exceeds available run')
            self.landings.append((a,b,y))
        for a,b,y in self.landings:
            keys=[(s,h) for s,h in keys if not a<s<b]+[(a,y),(b,y)]
        keys.sort()
        if any(x[1]>=y[0] for x,y in zip(self.landings,self.landings[1:])):raise ValueError('Overlapping landings')
        # Integrate available rise along the shorter edge so a climbing hairpin
        # flattens at its apex without exceeding the design grade on the inside.
        self.profile=[]
        for (a,y),(b,h) in zip(keys,keys[1:]):
            local=[a]+[s for s in self.stops if a<s<b]+[b]
            # Interpolate speed limits continuously before and after each turn.
            bounds=[1-abs(self.plan((u+v)*.5)[3])*width*.5 for u,v in zip(local,local[1:])]
            weights=[]
            for i,(u,v) in enumerate(zip(local,local[1:])):
                speed=bounds[i]
                t=min(2.,(v-u)*.45)
                left=min(speed,bounds[max(i-1,0)])
                right=min(speed,bounds[min(i+1,len(bounds)-1)])
                weights.extend([(u,u+t,left,speed),(u+t,v-t,speed,speed),(v-t,v,speed,right)])
            total=sum((v-u)*(lo+hi)*.5 for u,v,lo,hi in weights)
            slope=abs(h-y)/total
            if slope>maxGrade+1e-6:raise ValueError(f'Grade {slope:.3f} exceeds {maxGrade} near distance {a:.1f}. Lengthen this run.')
            fade=min(.19,4/total,max(0.,1-slope/maxGrade-.005)) if ease else 0.
            start=0
            for u,v,lo,hi in weights:
                self.profile.append((u,v,start/total,(v-u)/total,y,h-y,fade,lo,hi))
                start+=(v-u)*(lo+hi)*.5
        self.ends=[e[1] for e in self.profile]
        # One master grid, independent of quality. Sample circular pieces by sagitta.
        stations={0.,self.length,*self.ends}
        for start,x,z,h,c,size in self.pieces:
            step=min(1.25,sqrt(.012*8/(abs(c)*(1+width*.5*abs(c))))) if c else 1.25
            n=max(1,ceil(size/step))
            stations.update(start+size*i/n for i in range(n))
        self.rows=[]
        for s in sorted(stations):
            if not self.rows or s-self.rows[-1].s>1e-6:self.rows.append(self.at(s))
        left=[r.point(-width/2)[::2] for r in self.rows]
        right=[r.point(width/2)[::2] for r in self.rows]
        if not Polygon(left+right[::-1]).is_valid:raise ValueError('Overlapping route borders. Check turn spacing and width.')
    def append(self,x,z,h,c,l):
        self.pieces.append((self.length,x,z,h,c,l))
        self.length+=l
        self.stops.append(self.length)
    def plan(self,s):
        start,x,z,h,c,_=self.pieces[min(len(self.pieces)-1,bisect_right(self.stops,s))]
        d=s-start;t=h+c*d
        if c:return x+(sin(t)-sin(h))/c,z+(cos(h)-cos(t))/c,t,c
        return x+d*cos(h),z+d*sin(h),h,c
    def at(self,s):
        s=min(max(s,0.),self.length)
        x,z,h,c=self.plan(s)
        a,b,u,v,y,dy,f,lo,hi=self.profile[min(len(self.profile)-1,bisect_right(self.ends,s))]
        q=(s-a)/(b-a)
        t=u+v*q*(lo+(hi-lo)*q*.5)
        if f:
            t=(t*t/(2*f) if t<f else 1-f-(1-t)**2/(2*f) if t>1-f else t-f*.5)/(1-f)
        return Row(s,x,y+dy*t,z,h,c)

