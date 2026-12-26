"""Directed water reaches and shoreline clipping on the same triangles used for walking."""
import math
import random

import numpy as np
import shapely as sh

from botanical import rgb
from kit_geometry import tint

CORNERS = ((0,0),(0,1),(1,1),(1,0))
FACES = ((0,1,2),(0,2,3))


def directed(spec):
    from landscape import spline
    line = spline(spec['points'])
    if not line.is_simple or not line.length or not line.is_valid:
        raise ValueError("Choose a simple river path with nonzero length")
    if 'flow' in spec:
        dx, dz = spec['flow']
        a,b = line.coords[0],line.coords[-1]
        if dx*(b[0]-a[0])+dz*(b[1]-a[1]) < 0:
            line = line.reverse()
    return line


def smooth(t):
    q = np.clip(t,0,1)
    return q*q*(3-2*q)


def split(poly, iso):
    """Return the two halves of a convex cell, sharing identical edge crossings.

    A vertex stores X, Z, local water elevation, signed depth, transverse
    coordinate, downstream chainage, deposition and width of the splash band.
    """
    dry, wet = [], []
    for a,b in zip(poly[-1:]+poly[:-1],poly):
        da,db = iso(a),iso(b)
        if (da<0<db) or (da>0>db):
            p,q = (a,b) if da < 0 else (b,a)
            u = -iso(p)/(iso(q)-iso(p))
            cross = tuple(c+(d-c)*u for c,d in zip(p,q))
            wet.append(cross)
            dry.append(cross)
        if db >= 0:
            wet.append(b)
        if db <= 0:
            dry.append(b)
    return wet,dry


def triangles(poly):
    for j in range(1,len(poly)-1):
        a,b,c = poly[0],poly[j],poly[j+1]
        if abs((b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])) > 1e-8:
            yield a,b,c


def tangent(line, s, radius=1):
    a,b = (line.interpolate(float(np.clip(s+i,0,line.length))) for i in (-radius, radius))
    length = a.distance(b)
    return (b.x-a.x)/length, (b.y-a.y)/length


class Reach:
    def __init__(self, spec, ground, high):
        self.spec, self.high = spec, high
        self.line = directed(spec) if 'points' in spec else None
        self.radius = spec['width']/2 if self.line else spec['radius']
        self.level, self.end = spec['level'], spec.get('endLevel',spec['level'])
        self.depth = spec.get('depth',3)
        if not all(math.isfinite(v) for v in (self.level,self.end,self.radius,self.depth)) or min(self.radius,self.depth)<=0:
            raise ValueError("Choose finite water levels and positive water depth and width")
        if self.end > self.level or (not self.line and self.end != self.level):
            raise ValueError("endLevel may only fall along a directed reach")
        u,v = spec.get('flow',(0,1))
        if not math.isfinite(math.hypot(u,v)) or not math.hypot(u,v):
            raise ValueError("flow needs a direction")
        self.direction = u/math.hypot(u,v),v/math.hypot(u,v)
        self.obstacles = spec.get('obstacles', [])
        self.falls = spec.get('falls', [])
        if any(r<=0 for _,_,r in self.obstacles) or any(min(w,h)<=0 for _,_,w,h in self.falls):
            raise ValueError("Choose positive obstacle radii, waterfall widths and drops")
        self.patches = []
        self.report = dict(type='river' if self.line else 'pool',level=self.level,endLevel=self.end,
                           foamSources=[],deposits=0,shoreVertices=0)
        self.step = max(ground.width,ground.depth)/ground.n
        self.palette = ground.palette

    def carve(self, x,z,bed):
        """Inside bends grow point bars. Steeper outside cuts and obstacles scour deeper."""
        radius = self.radius
        if self.line:
            coords = np.asarray(self.line.coords)
            path = np.r_[0,np.cumsum(np.linalg.norm(np.diff(coords,axis=0),axis=1))]
            s = sh.line_locate_point(self.line, sh.points(x,z))
            def pos(t):
                return np.interp(t,path,coords[:,0]),np.interp(t,path,coords[:,1])
            a,b = pos(s)
            p,q = pos(s-radius)
            u,v = pos(s+radius)
            d = np.hypot(x-a,z-b)
            side = np.where((u-p)*(z-b)-(v-q)*(x-a)<0,-1.,1.)
            cross = side*d
            bend = ((a-p)*(v-b)-(b-q)*(u-a))/(radius**2)
            bar = np.clip(.5+2.1*bend*side,0,1)
            self.surface = self.level+(self.end-self.level)*(s/self.line.length)
            gradient = (self.level-self.end)/self.line.length
        else:
            a,b = self.spec['center']
            d = np.hypot(x-a,z-b)
            u,v = self.direction
            s,cross = u*(x-a)+v*(z-b), u*(z-b)-v*(x-a)
            bar = .5+.25*np.cos(.19*x+.13*z)
            self.surface = np.full_like(x,self.level)
            gradient = 0
        grain = .61*np.sin(s*.183+cross*.111) + .24*np.sin(z*.49-x*.28) + .15*np.cos(s*.51)
        hard = {'stone':.87,'sand':.14,'gravel':.43,'concrete':1.0}.get(self.spec.get('substrate','gravel'))
        if hard is None:
            raise ValueError("Choose sand, gravel, stone or concrete for the water substrate")
        engineered = self.spec.get('substrate') == 'concrete'
        width = radius*(1 if engineered else (1+.10*grain+.08*(.5-bar)))
        scour = np.zeros_like(x)
        for px,pz,r in self.obstacles:
            scour += np.exp(-((x-px)**2+(z-pz)**2)/max(2*r,self.step)**2)
        for px,pz,w,h in self.falls:
            dx,dz = self.flow(px,pz)
            reach = self.throw(h)
            scour += np.exp(-((x-px-dx*reach)**2+(z-pz-dz*reach)**2)/(.58*w)**2)
        scour = np.minimum(1,scour)
        cut = np.clip(.11+.33*hard+.54*(1-bar)+.21*scour+gradient*1.9,0,1)
        distance = d-width
        deep = np.clip(-distance/width,0,1)
        # Quiet bar shallows are convex in section. On the cut side depth increases rapidly.
        profile = 1-(1-deep)**(1+cut*2.3)
        profile *= 1 - .48*bar*(1-deep)
        target = self.surface - self.depth*profile*(1+.28*scour+.055*grain)
        bank = self.surface + distance*(.14+.53*cut+.045*grain)
        target = np.where(distance>0, bank, target)
        blend = 1-smooth(np.maximum(distance,0)/max(4.6,1.8*self.step))
        bed += (target-bed)*blend
        # A closed retaining ring keeps an elevated pond local even when the wider field is lower.
        rim = (distance>=0)&(distance<1.55*self.step)
        bed[rim] = np.maximum(bed[rim], bank[rim] - .17*distance[rim])
        self.near = distance <= .9*self.step
        self.s,self.cross = s,cross
        self.deposit = bar*np.exp(-((distance+.32)/max(1,.27*radius))**2)*(1-.8*scour)
        self.band = .13+.24*cut+.10*grain+.17*scour
        self.report.update(widthRange=[float(np.min(width+np.zeros_like(x))*2),float(np.max(width+np.zeros_like(x))*2)],
                           substrate=self.spec.get('substrate','gravel'))

    def fit(self, land, x, z):
        """Extract the zero contour after grading and pads. The same clips drive mesh and wet mask."""
        depth = self.surface-land.field
        wet = (depth>1e-8)&self.near
        cells = wet[:-1,:-1]|wet[:-1,1:]|wet[1:,:-1]|wet[1:,1:]
        def vertex(i,j):
            return tuple(float(A[j,i]) for A in (x,z,self.surface,depth,self.cross,self.s,self.deposit,self.band))
        shore = set()
        footprint = []
        for j,i in zip(*np.where(cells)):
            corners = [vertex(i+u,j+v) for u,v in CORNERS]
            for face, ids in enumerate(FACES):
                original = [corners[l] for l in ids]
                under,exposed = split(original, lambda p:p[3])
                if len(under)<3 or max(p[3] for p in under)<=1e-8:
                    continue
                shore.update((p[0],p[1]) for p in under if abs(p[3])<1e-7)
                poly = sh.Polygon([p[:2] for p in under])
                if poly.area < 1e-8:
                    continue
                footprint.append(poly)
                self.patches.extend(triangles(under))
                if self.high:
                    damp,dry = split(exposed,lambda p:p[3]+p[7])
                    key = (int(i),int(j),face)
                    if key in land.shore:
                        raise ValueError("Water reaches overlap. Join the channel or give drops a shared receiving pool")
                    land.shore[key] = (('RiverBed',under),('WetBank',damp),('Ground',dry))
        if not footprint:
            raise ValueError("No visible water inside the terrain. Inspect pads or increase terrain.segments for a narrow reach")
        self.area = sh.union_all(footprint)
        self.report.update(shoreVertices=len(shore),wetArea=round(self.area.area,4),
                           waterTriangles=len(self.patches),channels=len(sh.get_parts(self.area)))
        if self.line:
            stations = [self.line.interpolate(d) for d in np.linspace(0,self.line.length,101)]
            self.report['dryCenterSamples'] = sum(1 for p in stations if land.region.contains(p) and not self.area.covers(p))
        return self.area,self.spec

    def flow(self,x,z):
        if self.line:
            return tangent(self.line,self.line.project(sh.Point(x,z)))
        return self.direction

    def throw(self,h):
        return min(2.8,.7+.52*math.sqrt(h))

    def height(self, land,x,z):
        return land.sample(self.surface,x,z)

    def draw(self, land,k,seed,stud):
        spec = self.spec
        deep = spec.get('deep',self.palette.get('water',(45,126,154)))
        shallow = spec.get('shallow',rgb(deep,(183,223,174),.49))
        for tri in self.patches:
            colors = tuple(rgb(shallow,deep,min(1,max(0,p[3]/self.depth))**.65) for p in tri)
            k.face('Water',colors,*[(p[0],p[2],p[1]) for p in tri])
            if not stud:
                from field_materials import SPAN
                span = SPAN['flow']
                uv = [(p[4]/span,p[5]/span) for p in tri]
                (a,b),(c,d),(e,f) = uv
                if abs((a-e)*(d-f)-(b-f)*(c-e))<1e-9:
                    # The rounded inlet and outlet caps can all project to the same station.
                    dx,dz = self.flow(*tri[0][:2])
                    uv = [((dx*p[1]-dz*p[0])/span,(dx*p[0]+dz*p[1])/span) for p in tri]
                k.uv['Water'].extend(uv)
        rng = random.Random(seed)
        self.report.update(foamSources=[],deposits=0)
        for x,z,r in self.obstacles:
            h = self.height(land,x,z)
            if not self.area.covers(sh.Point(x,z)):
                raise ValueError('Place each water obstacle in the wetted bed')
            # The toe follows the real bed. A dry cap breaks the flow just above the surface.
            deposit(k,rng,land,x,z,r,self.flow(x,z),stud,'WetRock',h+r*.57)
            self.foam(land,k,x,z,r,'obstacle',rng)
        for x,z,w,h in self.falls:
            self.fall(land,k,x,z,w,h,rng)
        if self.high and self.line and spec.get('substrate')!='concrete':
            for tri in self.patches:
                p = max(tri,key=lambda p:p[6])
                if p[6] < .48 or rng.random()>.36*p[6]:
                    continue
                direction = self.flow(p[0],p[1])
                for n in range(3):
                    x,z = p[0]+rng.uniform(-.7,.7),p[1]+rng.uniform(-.7,.7)
                    if not land.region.covers(sh.Point(x,z)) or land.paved.distance(sh.Point(x,z))<.5:
                        continue
                    if land.canyon and land.canyon.exclusions.intersects(sh.Point(x,z)):
                        continue
                    y = land.height(x,z)
                    if not -.8 < y-self.height(land,x,z) < .5:
                        continue
                    r = rng.uniform(.072,.27)*(1-.16*n)
                    deposit(k,rng,land,x,z,r,direction,stud)
                    self.report['deposits'] += 1

    def foam(self, land,k,x,z,r,kind,rng):
        dx,dz = self.flow(x,z)
        before = len(k.groups.get('Foam',()))
        for sign in (-1,1):
            for j in range(11 if self.high else 4):
                f = rng.uniform(.06,2.25)
                a,b = f*r, sign*r*(1.02+.23*math.sin(f*2)+rng.uniform(-.25,.14))
                length = r*rng.uniform(.18,.68)
                w = r*rng.uniform(.025,.104)
                points = [(x+dx*u-dz*v,z+dz*u+dx*v) for u,v in
                          [(a,b),(a+.46*length,b+w),(a+length,b),(a+.44*length,b-w)]]
                if self.area.covers(sh.Polygon(points)):
                    k.face('Foam',tint((201,233,225),rng.uniform(.86,1.07)),
                           *((u,self.height(land,u,v)+.014+.002*(j%4),v) for u,v in points))
        self.report['foamSources'].append(dict(at=[x,z],kind=kind,
                                               triangles=len(k.groups.get('Foam',()))-before))

    def fall(self,land,k,x,z,w,h,rng):
        dx,dz = self.flow(x,z)
        run = self.throw(h)
        px,pz = x+run*dx,z+run*dz
        if not self.area.covers(sh.Point(px,pz)):
            raise ValueError("Place the foot of the falls inside the receiving pool")
        y = self.height(land,px,pz)
        n = 14 if self.high else 7
        last = []
        for t in (0,.22,.48,.74,1):
            rim = []
            for j in range(n+1):
                v = w*(j/n-.5)*(1+.07*t*t)
                u = run*t + t*t*.093*math.cos(j*4)
                rim.append((x+dx*u-dz*v, y+h*(1-t*t)-.11*t, z+dz*u+dx*v))
            if last:
                for j in range(n):
                    if t>.65 and j%6==2:
                        continue
                    k.face('Falls',tint((133,203,220),.94+.13*math.cos(j*5)),last[j],last[j+1],rim[j+1],rim[j])
            last = rim
        self.foam(land,k,px,pz,w*.35,'plunge',rng)


def deposit(k,rng,land,x,z,r,direction,stud,role='BarGravel',top=None):
    """Flow-aligned rounded gravel and exposed boulders with buried underside."""
    dx,dz = direction
    y = land.height(x,z)
    wet = top is not None
    tone = tint((85,84,76) if wet else (155,131,102),rng.uniform(.74,1.24))
    if top is None:
        top = y+r*.58
    if stud:
        k.box(role,tone,(x,(y+top-r*.43)/2,z),(1.7*r,top-y+r*.43,1.4*r))
        return
    n = 9 if wet else 6
    last = None
    for width,high in ((.88,0),(1,.51),(.61,1)):
        rim = []
        for i in range(n):
            a = math.tau*i/n
            u = r*math.cos(a)*width
            v = .77*r*math.sin(a)*width
            X,Z = x+dx*u-dz*v,z+dz*u+dx*v
            base = min(y,land.height(X,Z))-.38*r
            rim.append((X,base+(top-base)*high+.066*r*math.sin(i*4),Z))
        if last:
            for i in range(n):
                k.face(role,tone,last[i-1],rim[i-1],rim[i],last[i])
        else:
            k.face(role,tone,*rim)
        last = rim
    k.face(role,tint(tone,1.07),*reversed(last))
