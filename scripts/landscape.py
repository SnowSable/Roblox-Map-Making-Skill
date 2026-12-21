"""One terrain field shared by mesh, paving, vegetation, approach and shore checks."""

from __future__ import annotations

import math
from math import cos, sin

import numpy as np
import shapely as sh
import pavement
from botanical import rgb
from kit_geometry import Kit, tint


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
        self.water = []
        for r in brief.get("water", []):
            poly = (
                spline(r["points"]).buffer(r["width"] / 2)
                if "points" in r
                else sh.Point(r["center"]).buffer(r["radius"], quad_segs=36)
            )
            self.water.append((poly.intersection(self.region), r))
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
        for poly, r in self.water:
            if poly.is_empty:
                raise ValueError("water outside terrain")
            level = r["level"]
            bed = level - r.get("depth", 3)
            d = sh.distance(grid, poly)
            rim = sh.distance(grid, poly.boundary)
            near = np.where(
                d > 0,
                level + 0.48 + np.minimum(d * 0.33, 2),
                level - 0.38 - np.minimum(rim * 0.8, level - bed),
            )
            y += (near - y) * fade(d, 5)
        for poly, level in pads:
            y += (level - y) * fade(sh.distance(grid, poly.buffer(1.5)), 4)
        self.field = y
        self.wet = sh.union_all([s for s, _ in self.water])
        if self.canyon:
            colors=self.canyon.colors
            if not self.wet.is_empty:
                colors[sh.distance(grid,self.wet)<2.4]=self.palette.get("sand",(187,166,116))
            if "snowLine" in t:
                blend=np.clip((y-t["snowLine"])/3,0,1)[...,None]
                colors[:]=colors*(1-blend)+np.asarray(self.palette.get("snow",(228,236,248)))*blend
        self.blocked = sh.union_all([self.paved, self.wet, *[p for p, _ in pads]])
        sh.prepare(self.blocked)

    def height(self, x, z):
        u = max(0, min(self.n, (x / self.width + 0.5) * self.n))
        v = max(0, min(self.n, (z / self.depth + 0.5) * self.n))
        i = min(self.n - 1, int(u))
        j = min(self.n - 1, int(v))
        a, b = self.field[j : j + 2, i : i + 2]
        u -= i
        v -= j
        if u > v:
            return float(a[0] * (1 - u) + a[1] * (u - v) + b[1] * v)
        return float(a[0] * (1 - v) + b[0] * (v - u) + b[1] * u)

    def floor(self, x, z):
        p = sh.Point(x, z)
        if self.street.covers(p):
            return pavement.level(self, x, z)
        return self.height(x, z) + (0.28 if self.paved.covers(p) else 0)

    def generate(self):
        k = Kit()
        pal = self.palette
        smooth = self.canyon and self.canyon.level>1 and not self.canyon.stud
        if smooth:
            dz,dx = np.gradient(self.field,self.depth/self.n,self.width/self.n)
            normals=np.stack((-dx,np.ones_like(dx),-dz),axis=-1)
            normals/=np.linalg.norm(normals,axis=-1,keepdims=True)
            k.ground_normals={}
        for i in range(self.n):
            for j in range(self.n):
                pts = [
                    (
                        (u / self.n - 0.5) * self.width,
                        float(self.field[v, u]),
                        (v / self.n - 0.5) * self.depth,
                    )
                    for u, v in ((i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j))
                ]
                if self.canyon:
                    corners=((i,j),(i,j+1),(i+1,j+1),(i+1,j))
                    if smooth:
                        for p,(u,v) in zip(pts,corners):
                            k.ground_normals[p]=normals[v,u]
                    colors=[tuple(int(c) for c in self.canyon.colors[v,u]) for u,v in corners]
                    for a,b,c in ((0,1,2),(0,2,3)):
                        k.face("Ground",(colors[a],colors[b],colors[c]),pts[a],pts[b],pts[c])
                    continue
                rise = max(y for _, y, _ in pts) - min(y for _, y, _ in pts)
                x, y, z = pts[0]
                base = pal.get("grass", (114, 153, 73))
                col = rgb(base, pal.get("stone", (139, 125, 109)), min(1, rise * self.n / self.width))
                if self.t.get("wear") and not self.paved.is_empty:
                    amount = max(0, 1 - self.paved.distance(sh.Point(x, z)) / self.t["wear"])
                    col = rgb(col, pal.get("dirt", (139, 114, 76)), amount * 0.79)
                if "snowLine" in self.t:
                    col = rgb(
                        col,
                        pal.get("snow", (228, 236, 248)),
                        max(0, min(1, (y - self.t["snowLine"]) / 3)) * max(0, 1 - rise * 0.17),
                    )
                if self.water and self.wet.distance(sh.Point(x, z)) < 2.4:
                    col = pal.get("sand", (187, 166, 116))
                k.face(
                    "Ground",
                    tint(col, 1 + 0.065 * sin(x * 0.18 + z * 0.07) + 0.04 * cos(z * 0.37)),
                    *pts,
                )
        if self.canyon:
            self.canyon.dress(self,k)
        h = self.height
        surface(
            k, self.standard, "Road", pal.get("road", (115, 107, 99)), lambda x, z: h(x, z) + 0.095, 2.5
        )
        surface(
            k, self.walk, "Paving", pal.get("paving", (202, 175, 139)), lambda x, z: h(x, z) + 0.28, 3
        )
        surface(k, self.curb, "Curb", (216, 197, 159), lambda x, z: h(x, z) + 0.28, 2)
        edges(
            k,
            self.street,
            "CurbSide",
            (156, 136, 112),
            lambda x, z: h(x, z) + 0.09,
            lambda x, z: h(x, z) + 0.28,
        )
        edges(
            k,
            self.paved,
            "CurbSide",
            (145, 137, 126),
            lambda x, z: h(x, z) - 0.17,
            lambda x, z: h(x, z) + 0.28,
        )
        pavement.detail(self, k, surface)
        for road, line in zip(self.t_roads, self.lines):
            if road.get("dashes"):
                for s in np.arange(1, line.length - 2, 7):
                    p = sh.LineString([line.interpolate(s), line.interpolate(s + 2.75)]).buffer(
                        0.10, cap_style="flat"
                    )
                    surface(k, p, "Marking", (252, 210, 99), lambda x, z: h(x, z) + 0.113)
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
        for shape, r in self.water:
            level = r["level"]

            def water_color(x, z):
                depth = max(0, level - h(x, z))
                return tuple(
                    rgb(
                        r.get("shallow", pal.get("water", (48, 147, 162))),
                        r.get("deep", pal.get("water", (48, 147, 162))),
                        min(1, depth / max(0.1, r.get("depth", 3))),
                    )
                )

            surface(k, shape, "Water", water_color, lambda x, z: level, 3)
            if "flow" in r:
                ux, uz = r["flow"]
                size = math.hypot(ux, uz)
                if size == 0:
                    raise ValueError("flow needs a direction")
                ux /= size
                uz /= size
                left, top, right, bottom = shape.bounds
                for x in np.arange(left, right, 4.2):
                    for z in np.arange(top, bottom, 4.8):
                        if not shape.contains(sh.Point(x, z).buffer(1.5)):
                            continue
                        a = x + 0.51 * cos(z)
                        b = z + 0.52 * sin(x)
                        k.face(
                            "Foam",
                            (147, 199, 201),
                            (a, level + 0.014, b),
                            (a + ux - uz * 0.045, level + 0.016, b + uz + ux * 0.045),
                            (a + ux * 1.65, level + 0.014, b + uz * 1.65),
                            (a + ux + uz * 0.045, level + 0.016, b + uz - ux * 0.045),
                        )
            surface(
                k,
                shape.difference(shape.buffer(-0.27)),
                "Foam",
                (192, 228, 212),
                lambda x, z: level + 0.022,
            )
            for x, z, w, drop in r.get("falls", []):
                for j in range(9):
                    u = x + w * (j / 9 - 0.5)
                    v = u + w / 9
                    k.face(
                        "Falls",
                        tint((113, 202, 218), 1 + 0.13 * cos(j * 3)),
                        (u, level + drop, z),
                        (v, level + drop, z),
                        (v, level, z + 1 + sin(j) * 0.16),
                        (u, level, z + 1 + sin(j) * 0.16),
                    )
                surface(
                    k,
                    sh.Point(x, z + 1).buffer(w * 0.48),
                    "Foam",
                    (208, 241, 232),
                    lambda x, z: level + 0.06,
                )
        return k
