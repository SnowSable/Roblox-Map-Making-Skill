"""One terrain field shared by mesh, paving, vegetation, approach and shore checks."""

from __future__ import annotations

import math
from math import cos, sin

import numpy as np
import shapely as sh
import pavement
import hydrology
from botanical import rgb
from kit_geometry import Kit


def spline(points, spacing=3):
    pts = np.asarray(points, dtype=float)
    if len(pts) < 2 or pts.shape[1] != 2 or spacing <= 0:
        raise ValueError("need at least two XZ pairs and positive spacing")
    out = []
    for i in range(len(pts) - 1):
        a, b, c, d = pts[max(0, i - 1)], pts[i], pts[i + 1], pts[min(len(pts) - 1, i + 2)]
        count = max(1, math.ceil(math.dist(b, c) / spacing))
        for t in np.arange(count) / count:
            out.append(
                0.5
                * (
                    2 * b
                    + (-a + c) * t
                    + (2 * a - 5 * b + 4 * c - d) * t * t
                    + (-a + 3 * b - 3 * c + d) * t**3
                )
            )
    return sh.LineString([*out, pts[-1]])


def footprint(x, z, yaw, width, depth, offset=0):
    a = math.radians(yaw)
    return sh.Polygon(
        [
            (x + u * cos(a) + v * sin(a), z - u * sin(a) + v * cos(a))
            for u, v in [
                (-width / 2, offset - depth / 2),
                (width / 2, offset - depth / 2),
                (width / 2, offset + depth / 2),
                (-width / 2, offset + depth / 2),
            ]
        ]
    )


def surface(k, poly, group, col, level, spacing=6):
    if poly.is_empty:
        return
    # Clip into cells to keep long triangles on sloping terrain local to the road.
    x, z, X, Z = poly.bounds
    tiles = sh.box(
        *np.array(
            [
                (i, j, i + spacing, j + spacing)
                for i in np.arange(x, X, spacing)
                for j in np.arange(z, Z, spacing)
            ]
        ).T
    )
    chunks = sh.intersection(tiles, poly, grid_size=1e-5)
    triangles = sh.get_parts(sh.constrained_delaunay_triangles(chunks))
    for tri in triangles:
        if tri.area < 1e-7:
            continue
        points = [(a, level(a, b), b) for a, b in list(tri.exterior.coords)[:3]]
        if tri.exterior.is_ccw:
            points.reverse()
        k.face(group, tuple(col(a, b) for a, _, b in points) if callable(col) else col, *points)


def edges(k, shape, group, col, lo, hi):
    for obj in sh.get_parts(shape):
        if obj.geom_type != "Polygon":
            continue
        for boundary in (obj.exterior, *obj.interiors):
            coords = list(boundary.segmentize(2).coords)
            for (x, z), (u, v) in zip(coords, coords[1:]):
                if math.hypot(x - u, z - v) < 0.0001:
                    continue
                k.face(group, col, (x, lo(x, z), z), (x, hi(x, z), z), (u, hi(u, v), v), (u, lo(u, v), v))


class Ground:
    def __init__(self, brief, pads):
        t = brief.get("terrain", {})
        self.t = t
        self.canyon = brief.get("_canyon")
        self.t_roads = brief.get("roads", [])
        self.palette = brief.get("palette", {})
        self.width, self.depth = t.get("size", [150, 150])
        self.n = int(t.get("segments", 64))
        if not (8 <= self.n <= 192 and min(self.width, self.depth) > 0):
            raise ValueError("invalid terrain dimensions")
        self.region = sh.box(-self.width / 2, -self.depth / 2, self.width / 2, self.depth / 2)
        self.lines = []
        asphalt = []
        paving = []
        for r in brief.get("roads", []):
            line = spline(r["points"], r.get("spacing", 2))
            if r.get("loop"):
                line = sh.LineString([*line.coords, line.coords[0]])
            self.lines.append(line)
            lane = line.buffer(r["width"] / 2, cap_style="flat")
            asphalt.append(lane)
            paving.append(lane.buffer(r.get("pavement", 3)))
        for j in brief.get("plazas", []):
            paving.append(sh.Point(j["center"]).buffer(j["radius"], quad_segs=32))
        self.street = sh.union_all(asphalt).intersection(self.region)
        self.paved = sh.union_all(paving).intersection(self.region)
        self.walk = self.paved.difference(self.street.buffer(0.36))
        self.curb = self.street.buffer(0.36).intersection(self.paved).difference(self.street)
        pavement.regions(self)
        self.seed = brief.get("seed",1)
        self.stud = brief.get("quality","").startswith("stud") or bool(self.canyon and self.canyon.stud)
        self.high = brief.get("quality") in ("high","studhigh") or bool(self.canyon and self.canyon.level==3)
        self.reaches = [hydrology.Reach(r,self,self.high) for r in brief.get("water",())]
        xx, zz = np.meshgrid(
            np.linspace(-self.width / 2, self.width / 2, self.n + 1),
            np.linspace(-self.depth / 2, self.depth / 2, self.n + 1),
        )
        grid = sh.points(xx, zz)
        phase = brief.get("seed", 1) * 0.171
        y = (
            np.sin(xx * 0.112 + phase) * np.cos(zz * 0.09)
            + 0.37 * np.cos(xx * 0.21 + zz * 0.16)
            + 0.12 * np.sin(xx * 0.5 - zz * 0.34)
        ) * t.get("relief", 0.7) + t.get("base", 0)
        if self.canyon:
            y += self.canyon.field(xx,zz)
        import environment
        environment.field(t,y,xx,zz)
        import landforms
        self.bands=landforms.apply(t,y,xx,zz)
        import ranges
        self.bands.extend(ranges.apron(brief,y,xx,zz))
        for x, z, r, h in t.get("hills", []):
            if r <= 0:
                raise ValueError("positive hill radius required")
            y += h * np.exp(-((xx - x) ** 2 + (zz - z) ** 2) / (r * r))
        # Multiscale rock ledges. Regrade roads and pads last so terrain and probes agree.
        for x, z, r, amplitude, layers in t.get("ledges", []):
            q = np.hypot(xx - x, zz - z) / r + 0.045 * np.cos(xx * 0.61 + zz * 0.23)
            blend = np.clip(1 - q, 0, 1)
            y += amplitude * (0.76 * np.floor(blend * layers) / layers + 0.24 * blend)
        for _ in range(min(8, t.get("erosion", 1))):
            a = y.copy()
            y[1:-1, 1:-1] = 0.6 * a[1:-1, 1:-1] + 0.1 * (
                a[:-2, 1:-1] + a[2:, 1:-1] + a[1:-1, :-2] + a[1:-1, 2:]
            )

        def fade(distance, w):
            q = np.clip(1 - distance / w, 0, 1)
            return q * q * (3 - 2 * q)

        if not self.paved.is_empty:
            # Roads can follow the field or be graded to a level.
            if "roadLevel" in t:
                y += (t["roadLevel"] - y) * fade(sh.distance(grid, self.paved.buffer(2)), 5)
        if self.canyon:
            self.canyon.grade(xx,zz,y)
        for reach in self.reaches:
            reach.carve(xx,zz,y)
        landforms.approaches(t,y,xx,zz)
        for poly, level in pads:
            y += (level - y) * fade(sh.distance(grid, poly.buffer(1.5)), 4)
        self.field = y
        self.shore = {}
        self.water = [r.fit(self,xx,zz) for r in self.reaches]
        self.hydrology = dict(water=[r.report for r in self.reaches])
        self.wet = sh.union_all([s for s, _ in self.water])
        if self.canyon:
            colors=self.canyon.colors
            if not self.wet.is_empty:
                colors[sh.distance(grid,self.wet)<2.4]=self.palette.get("sand",(187,166,116))
            if "snowLine" in t:
                blend=np.clip((y-t["snowLine"])/3,0,1)[...,None]
                colors[:]=colors*(1-blend)+np.asarray(self.palette.get("snow",(228,236,248)))*blend
        rock_mask = self.canyon.rock_mask if self.canyon else sh.Polygon()
        if self.canyon:
            self.hydrology["wash"] = self.canyon.report
        self.blocked = sh.union_all([self.paved,self.wet,rock_mask,*[p for p, _ in pads]])
        self.talus=[]
        self.scree=sh.Polygon()
        boundary=brief.get('boundary') or {}
        if boundary.get('foothills') and boundary.get('landform','alpine')!='rolling':
            import ranges
            self.talus,self.scree=ranges.debris(self,boundary,brief.get('quality','medium'))
            self.blocked=sh.union(self.blocked,self.scree)
        sh.prepare(self.blocked)

    def height(self, x, z):
        return self.sample(self.field,x,z)

    def sample(self, field, x,z):
        u = max(0, min(self.n, (x / self.width + 0.5) * self.n))
        v = max(0, min(self.n, (z / self.depth + 0.5) * self.n))
        i = min(self.n - 1, int(u))
        j = min(self.n - 1, int(v))
        a, b = field[j : j + 2, i : i + 2]
        u -= i
        v -= j
        if u > v:
            return float(a[0] * (1 - u) + a[1] * (u - v) + b[1] * v)
        return float(a[0] * (1 - v) + b[0] * (v - u) + b[1] * u)

    def floor(self, x, z):
        p = sh.Point(x, z)
        if self.street.covers(p):
            return pavement.level(self, x, z)
        return pavement.walk_level(self,x,z) if self.paved.covers(p) else self.height(x,z)

    def generate(self):
        k = Kit()
        pal = self.palette
        dz,dx = np.gradient(self.field,self.depth/self.n,self.width/self.n)
        slope = np.hypot(dx,dz)
        smooth = not self.stud and (self.high or (self.canyon and self.canyon.level>1))
        if smooth:
            normals=np.stack((-dx,np.ones_like(dx),-dz),axis=-1)
            normals/=np.linalg.norm(normals,axis=-1,keepdims=True)
            k.ground_normals={}
        xx,zz = np.meshgrid(np.linspace(-self.width/2,self.width/2,self.n+1),
                            np.linspace(-self.depth/2,self.depth/2,self.n+1))
        if self.canyon:
            color = self.canyon.colors.astype(float)
        else:
            color = np.broadcast_to(pal.get('grass',(114,153,73)),(*xx.shape,3)).astype(float)
            color += (np.array(pal.get('stone',(139,125,109)))-color)*np.clip(slope,0,1)[...,None]
            if self.t.get("wear") and not self.paved.is_empty:
                wear = 1-sh.distance(sh.points(xx,zz), self.paved)/self.t["wear"]
                color += (np.array(pal.get("dirt",(139,114,76)))-color)*np.clip(wear,0,1)[...,None]*.79
            if "snowLine" in self.t:
                snow = np.clip((self.field-self.t["snowLine"])/3,0,1)*np.clip(1-slope*.5,0,1)
                color += (np.array(pal.get("snow",(228,236,248)))-color)*snow[...,None]
            if self.water:
                wet = sh.distance(sh.points(xx,zz),self.wet)
                color += (np.array(pal.get("sand",(187,166,116)))-color)*hydrology.smooth(1-wet/3.7)[...,None]
            color *= (1+.065*np.sin(xx*.18+zz*.07)+.04*np.cos(zz*.37))[...,None]
        for weights,tone in self.bands:
            color += (np.array(tone)-color)*weights[...,None]
        color = np.clip(color,0,255).astype('uint8')
        drains = pavement.drain_beds(self)
        holes = set()
        if not drains.is_empty:
            boxes = sh.box(xx[:-1,:-1],zz[:-1,:-1],xx[1:,1:],zz[1:,1:])
            holes.update(zip(*np.where(sh.intersects(drains,boxes))))
        def emit(role,pts,colors):
            if smooth and role=='Ground':
                for p in pts:
                    if p not in k.ground_normals:
                        normal = np.array([-self.sample(dx,p[0],p[2]),1,-self.sample(dz,p[0],p[2])])
                        k.ground_normals[p]=normal/np.linalg.norm(normal)
            k.face(role,colors,*pts)
        for i in range(self.n):
            for j in range(self.n):
                indexes=[(j+v,i+u) for u,v in hydrology.CORNERS]
                pts=[(float(xx[v,u]),float(self.field[v,u]),float(zz[v,u])) for v,u in indexes]
                colors=[tuple(map(int,color[v,u])) for v,u in indexes]
                if smooth:
                    for p,(v,u) in zip(pts,indexes):
                        k.ground_normals[p]=normals[v,u]
                for index,face in enumerate(hydrology.FACES):
                    cut = self.shore.get((i,j,index))
                    if cut is not None:
                        for role,part in cut:
                            for tri in hydrology.triangles(part):
                                positions = [(x,s-depth,z) for x,z,s,depth,*_ in tri]
                                if role=='RiverBed':
                                    shades = tuple(rgb((107,90,69),(165,147,109),p[6]) for p in tri)
                                elif role=='WetBank':
                                    shades = tuple(rgb((129,99,69),(180,147,103),p[6]) for p in tri)
                                else:
                                    shades = tuple(tuple(round(self.sample(c,p[0],p[1])) for c in color.transpose(2,0,1)) for p in tri)
                                emit(role,positions,shades)
                    elif (j,i) in holes:
                        poly=sh.Polygon([pts[v][::2] for v in face])
                        for shape in sh.get_parts(sh.constrained_delaunay_triangles(poly.difference(drains))):
                            if shape.area < 1e-8:
                                continue
                            coords = list(shape.exterior.coords)[:3]
                            if shape.exterior.is_ccw:
                                coords.reverse()
                            emit("Ground",[(x,self.height(x,z),z) for x,z in coords],colors[0])
                    else:
                        k.face('Ground',tuple(colors[v] for v in face),*(pts[v] for v in face))
        if self.canyon:
            self.canyon.dress(self,k)
        h = self.height
        surface(
            k, self.standard, "Road", pal.get("road", (115, 107, 99)), lambda x, z: pavement.level(self,x,z), 2.5
        )
        surface(
            k, self.walk, "Paving", pal.get("paving", (202, 175, 139)), lambda x, z: pavement.walk_level(self,x,z), 3
        )
        surface(k, self.curb, "Curb", (216, 197, 159), lambda x, z: pavement.walk_level(self,x,z), 2)
        edges(
            k,
            self.street,
            "CurbSide",
            (156, 136, 112),
            lambda x, z: pavement.level(self,x,z)-.005,
            lambda x, z: pavement.walk_level(self,x,z),
        )
        edges(
            k,
            self.paved,
            "CurbSide",
            (145, 137, 126),
            lambda x, z: h(x, z) - 0.17,
            lambda x, z: pavement.walk_level(self,x,z),
        )
        pavement.detail(self, k, surface)
        for road, line in zip(self.t_roads, self.lines):
            if road.get("dashes"):
                for s in np.arange(1, line.length - 2, 7):
                    p = sh.LineString([line.interpolate(s), line.interpolate(s + 2.75)]).buffer(
                        0.10, cap_style="flat"
                    )
                    surface(k, p, "Marking", (252, 210, 99), lambda x, z: pavement.level(self,x,z) + 0.018)
            for dist in road.get("crossings", []):
                a, b = line.interpolate(dist), line.interpolate(dist + 0.5)
                yaw = math.degrees(math.atan2(b.x - a.x, b.y - a.y))
                for idx in range(6):
                    stripe = footprint(a.x, a.y, yaw, road["width"] * 0.9, 0.49, idx * 0.93 - 2.3)
                    surface(
                        k,
                        stripe,
                        "Marking",
                        (244, 234, 199),
                        lambda x, z: pavement.level(self, x, z) + 0.025,
                    )
        for i,reach in enumerate(self.reaches):
            reach.draw(self,k,self.seed+327+i,self.stud)
        if self.talus:
            import ranges
            ranges.scatter(k,self.talus,self.stud)
        from ground_section import support
        for role,thickness in self.t.get("sectionDepth",{}).items():
            if role not in ("Road","Paving","Curb","Ground"):raise ValueError("Unknown road or terrain surface")
            support(k,role,thickness)
        return k

