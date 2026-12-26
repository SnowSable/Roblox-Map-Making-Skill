"""Canyon floors. Separate channel, walkable bench, erosion sources and deposits."""

import math
import random
import re

import numpy as np
import shapely as sh

from kit_geometry import tint
import hydrology
from rock_forms import KINDS, is_stack, source
from visual_quality import base, STUD_MODES


def configure(settings, specs, mode):
    terrain = settings["terrain"]
    explicit = terrain.get("canyonFloor")
    if "zone" in settings or explicit is False:
        return
    rocks = [o for o in specs if o["kind"] in KINDS or is_stack(o)]
    if explicit is None and not (
        any(o["kind"] == "canyonWall" for o in rocks)
        or re.search(
            r"\b(canyons?|badlands|dry wash|sandstone gorge)\b",
            settings.get("concept", ""),
            re.I,
        )
    ):
        return
    options = {} if explicit is True or explicit is None else explicit
    if not isinstance(options, dict):
        raise ValueError("canyonFloor must be true, false or an object")
    if set(options) - {
        "path",
        "width",
        "relief",
        "density",
        "sand",
        "soil",
        "gravel",
        "scrub",
        "fall",
    }:
        raise ValueError("Unknown canyonFloor option")
    tier = base(mode)
    level = 3 if tier in ("high", "auto") else 2 if tier == "medium" else 1
    if settings.get("profile") == "low_mobile":
        level = min(2, level)
    terrain.setdefault("relief", 0)
    settings["_canyon"] = Floor(settings, rocks, options, level, mode in STUD_MODES)


def fade(a, b, t):
    u = np.clip((t - a) / (b - a), 0.0, 1.0)
    return u * u * (3 - 2 * u)


class Floor:
    def __init__(self, brief, rocks, opts, level, stud):
        from landscape import spline

        self.level, self.stud = level, stud
        self.seed = brief.get("seed", 1)
        t = brief["terrain"]
        self.width, self.depth = t.get("size", [150, 150])
        river = next((r for r in brief.get("water",[]) if "points" in r),None)
        self.wash = opts.get("width",river["width"] if river else min(14,self.width*.15))
        self.base = t.get("base",0)
        self.fall = opts.get("fall", min(1.7,self.depth*.005))
        if not math.isfinite(self.fall) or self.fall < 0:
            raise ValueError("Use a finite nonnegative dry wash fall")
        self.relief = opts.get("relief", [0, 0.22, 0.72, 1.0][level])
        self.density = opts.get("density", 1)
        self.scrub = opts.get("scrub", True)
        if type(self.scrub) is not bool:
            raise ValueError("scrub expects a boolean")
        self.sand = opts.get(
            "sand", brief.get("palette", {}).get("sand", [229, 172, 110])
        )
        self.soil = opts.get("soil", [177, 101, 66])
        self.gravel = opts.get("gravel", [127, 73, 55])
        for c in (self.sand, self.soil, self.gravel):
            if len(c) != 3 or any(type(v) != int or not 0 <= v <= 255 for v in c):
                raise ValueError("canyon colours must be RGB bytes")
        if not (
            0 < self.wash <= self.width
            and 0 <= self.relief <= 2
            and 0 <= self.density <= 3
        ):
            raise ValueError("Check canyon width, relief (0..2) and density (0..3)")
        self.river = river is not None and "path" not in opts
        if self.river:
            self.path = hydrology.directed(river)
        elif "path" in opts:
            self.path = spline(opts["path"])
        else:
            self.path = spline([[min(self.width*.063,self.wash*.19)*math.sin(j*1.6+self.seed),
                                 self.depth*(j/8-.5)] for j in range(9)])
        if not self.path.is_valid or not self.path.is_simple or self.path.length <= 0:
            raise ValueError("Invalid wash path")
        self.report = dict(source="water" if self.river else "declared" if "path" in opts else "inferred",
                           inlet=list(self.path.coords[0]),outlet=list(self.path.coords[-1]),width=self.wash,
                           rockSources=[o.get("id",o["kind"]) for o in rocks],
                           fall=river["level"]-river.get("endLevel",river["level"]) if self.river else self.fall)
        self.walk = sh.union_all([sh.LineString(r["points"]).buffer(r.get("width",5)*.5)
                                 for r in brief.get("routes",()) if r["kind"]=="walk"
                                 and all(len(p)==2 for p in r["points"])])
        self.rocks = []
        masks = []
        self.rills = []
        self.source_colors = []
        for o in rocks:
            w,d,power = source(o)
            w *= o.get("scale",1)
            d *= o.get("scale",1)
            if min(w, d) <= 0:
                raise ValueError("Rock footprint must be positive")
            yaw = math.radians(o.get("yaw",0))
            c,s = math.cos(yaw),math.sin(yaw)
            self.rocks.append(
                (o["x"],o["z"],w,d,c,s,power)
            )
            from rock_forms import PALETTES
            self.source_colors.append(o.get("color",o.get('colors',{}).get('shell',
                                      PALETTES.get(o.get("geology"),self.soil))))
            def power_coord(f):
                return math.copysign(abs(f)**(2/power),f)
            def local(t):
                u = w*power_coord(math.cos(t))
                v = d*power_coord(math.sin(t))
                return o["x"]+c*u+s*v,o["z"]-s*u+c*v
            toe = sh.Polygon([local(i*math.tau/40) for i in range(40)])
            masks.append(toe)
            origin = sh.Point(o["x"],o["z"])
            outlet = self.path.interpolate(self.path.project(origin))
            if toe.distance(outlet)>self.wash*.6:
                a = toe.exterior.interpolate(toe.exterior.project(outlet))
                b = self.path.interpolate(min(self.path.length,self.path.project(outlet)+a.distance(outlet)*.23))
                self.rills.append(sh.LineString((a,b)))
        self.rock_mask = sh.union_all(masks)
        self.report["tributaries"] = len(self.rills)
        self.exclusions = [
            sh.LineString([(a[0], a[-1]) for a in r["points"]]).buffer(
                r.get("width", 5) * 0.5 + 2.6
            )
            for r in brief.get("routes", [])
            if r["kind"] != "sight"
        ]
        self.exclusions.extend(
            sh.Point(o["x"], o["z"]).buffer(2 * o.get("scale", 1))
            for o in brief.get("instances", [])
            if o["kind"] not in KINDS and "x" in o and "z" in o
        )
        self.exclusions.extend(
            sh.Point(o["x"], o["z"]).buffer(3)
            for o in brief.get("animals", [])
            if "x" in o and "z" in o
        )
        self.exclusions = sh.union_all([*self.exclusions,self.rock_mask])
        sh.prepare(self.exclusions)

    def distance(self, x, z):
        dist = np.full_like(x, 1e5, dtype=float)
        for a, b, w, d, c, s, p in self.rocks:
            u = (x - a) * c - (z - b) * s
            v = (x - a) * s + (z - b) * c
            q = ((u / w) ** p + (v / d) ** p) ** (1 / p)
            dist = np.minimum(dist, (q - 1) * min(w, d))
        return dist

    def field(self, x, z):
        # The old per-quad tint made visible squares. Interpolate the same colour
        # at every shared corner, with broad washes cut through smaller fans.
        phase = self.seed * 0.171
        bank = self.distance(x, z)
        wash = sh.distance(sh.points(x, z), self.path)
        detail = np.sin(0.62 * x + 0.21 * z) + np.cos(0.81 * z - 0.31 * x + phase)
        swirl = np.sin(0.16 * z + 0.07 * x + phase) + 0.6 * np.cos(0.23 * x - 0.087 * z)
        q = wash / (self.wash * 0.5) + 0.18 * swirl + 0.085 * detail
        sand = 1 - fade(0.44, 1.26, q)
        shoulder = np.exp(-(((q - 1.41) / 0.3) ** 2))
        toe = 1 - fade(-0.7, 8.8, bank + 1.65 * swirl + 0.45 * detail)
        shelf = np.exp(-(((bank - 2.1) / 4.5) ** 2))
        uneven = 0.13 * detail + 0.28 * swirl + 0.27 * np.sin(x * 0.14 + z * 0.26)
        dy = (
            0.74 * shelf + 0.22 * shoulder - 0.46 * sand + uneven * (1 - 0.86 * sand)
        ) * fade(-0.15, 3, bank)
        dy += 0.28 * np.exp(-(((bank - 0.4) / 2.8) ** 2))
        if self.rills and self.level>1:
            feeder = sh.distance(sh.points(x,z),sh.union_all(self.rills))
            t = fade(.42,1.7,q)
            runnel = np.exp(-(feeder/(1.43+.22*swirl))**2)*t
            lobe = np.exp(-((feeder-2.85)/2.35)**2)*t*toe
            dy += .25*lobe - .36*runnel
            sand = np.maximum(sand,.61*runnel)
            toe = np.maximum(toe,.91*lobe)
        tone = (
            1 + 0.065 * swirl + 0.036 * detail + 0.035 * np.cos(z * 0.42 + x * 0.38)
        )[..., None]
        color = (
            np.array(self.soil) + (np.array(self.sand) - self.soil) * sand[..., None]
        )
        color += (np.array(self.gravel) - color) * np.clip(
            toe * 0.96 + 0.25 * shoulder, 0, 1
        )[..., None]
        self.colors = np.clip(color * tone, 0, 255).astype("uint8")
        return self.relief * dy

    def grade(self,x,z,y):
        """Bench the footpath independently. A dry wash keeps its own downstream fall."""
        if self.level<2 or not self.relief:
            return
        points = sh.points(x,z)
        distance = sh.distance(points,self.path)
        if not self.walk.is_empty:
            walk = 1-fade(0,4,sh.distance(points,self.walk))
            bench = self.base+.034*np.sin(x*.25+z*.12)
            y += (bench-y)*walk*fade(.36,.67,distance/self.wash)
        if not self.river:
            fraction = sh.line_locate_point(self.path,points,normalized=True)
            thalweg = self.base - self.relief*.5 + (.5-fraction)*self.fall
            y += (thalweg-y)*(1-fade(.25,.69,distance/self.wash))

    def dress(self, ground, k):
        if self.level == 1 or self.density == 0:
            return
        rng = random.Random(self.seed + 131)
        # Keep walk routes clear. Scatter in finite, irregular clumps, weighting
        # talus towards outcrops and the outer edges of the wash.
        W, D = self.width, self.depth
        count = round(
            self.density
            * min(
                186 if self.level == 3 else 80,
                W * D / (204 if self.level == 3 else 620),
            )
        )
        if not count:
            return

        def free(u, v, radius):
            if abs(u) > W / 2 - radius or abs(v) > D / 2 - radius:
                return False
            point = sh.Point(u, v)
            if self.exclusions.contains(point):
                return False
            if not ground.blocked.is_empty and ground.blocked.distance(point) < radius:
                return False
            return self.path.distance(point) > self.wash * 0.28 + radius

        points = [
            (rng.uniform(-W * 0.49, W * 0.49), rng.uniform(-D * 0.49, D * 0.49))
            for _ in range(count * 14)
        ]
        x, z = np.asarray(points).T
        foot = self.distance(x, z)
        dry = sh.distance(sh.points(x, z), self.path)
        weight = (
            np.exp(-(((foot - 2.7) / 4.8) ** 2))
            + 0.74 * np.exp(-(((dry - self.wash * 0.64) / 5.5) ** 2))
            + 0.018
        )
        # Anchor density to the playable corridor, independent of preview cameras.
        weight *= 1 + 8 * np.exp(-((dry / 24) ** 2))
        weight *= 0.38 + 0.62 * np.exp(-((z / D) ** 2 + (x / W) ** 2) / 0.065)
        selected = 0
        deposits = [0 for _ in self.rocks]
        self.report["toeDeposits"] = deposits
        # Reserve a first pass for each source before spending the rest on bars.
        # Otherwise the most distant toes can lose all their talus to nearby bends.
        ordered = sorted(range(len(points)), key=lambda i: rng.random() / weight[i])
        priority = []
        if self.rocks:
            for a,b,w,d,c,s,p in self.rocks:
                u,v = (x-a)*c-(z-b)*s,(x-a)*s+(z-b)*c
                offset = (((u/w)**p+(v/d)**p)**(1/p)-1)*min(w,d)
                candidates = [i for i in ordered if 1.3<=foot[i]<=7 and abs(foot[i]-offset[i])<.01]
                priority.extend(sorted(candidates,key=lambda i: abs(offset[i]-3))[:5])
        for i in dict.fromkeys([*priority,*ordered]):
            if selected >= count:
                break
            if foot[i] < -0.4 or dry[i] < self.wash * 0.31:
                continue
            cx, cz = points[i]
            size = rng.uniform(.73,1.75) * (.32+.78*math.exp(-max(0,foot[i])/8))
            supplier = None
            if self.rocks and foot[i] < 9:
                def distance_to_rock(j):
                    a,b,w,d,c,s,p = self.rocks[j]
                    u,v = (cx-a)*c-(cz-b)*s,(cx-a)*s+(cz-b)*c
                    return (((u/w)**p+(v/d)**p)**(1/p)-1)*min(w,d)
                supplier = min(range(len(self.rocks)),key=distance_to_rock)
            placed = False
            for j in range(6 if self.level == 3 else 4):
                a = rng.random() * math.tau
                spread = 0 if j == 0 else rng.uniform(0.5, 4)
                u, v = cx + math.cos(a) * spread, cz + math.sin(a) * spread
                if not free(u, v, max(1.0, size * 1.35)):
                    continue
                r = size if j == 0 else size * rng.uniform(0.1, 0.48)
                h = ground.height(u, v)
                placed = True
                if self.scrub and j == 1 and rng.random() < (.72 if dry[i]<self.wash else .39):
                    scrub(k, rng, u, h, v, size * 1.33, self.stud)
                    if not self.stud:
                        for offset in (-1, 1):
                            a, b = u + size * 0.58 * offset, v + size * 0.35
                            if free(a, b, size):
                                scrub(
                                    k,
                                    rng,
                                    a,
                                    ground.height(a, b),
                                    b,
                                    size * 0.68,
                                    False,
                                )
                else:
                    stone = self.soil
                    if supplier is not None:
                        deposits[supplier] += 1
                        stone = self.source_colors[supplier]
                    rock(k, rng, u, h, v, r, self.stud, self.gravel, stone, ground)
            selected += int(placed)
        self.report["clumps"] = dict(requested=count, placed=selected)
        if self.level == 3 and not self.stud:
            # Thin lines of chips left along intermittent flood edges.
            for i in range(min(245, int(self.path.length * 0.76 * self.density))):
                at = rng.uniform(0, self.path.length)
                p = self.path.interpolate(at)
                q = self.path.interpolate(min(at + 0.3, self.path.length))
                theta = math.atan2(q.y - p.y, q.x - p.x)
                dist = (
                    rng.choice((-1, 1))
                    * self.wash
                    * (0.61 + 0.12 * math.sin(at * 0.4) + rng.uniform(-0.14, 0.25))
                )
                u = p.x - math.sin(theta) * dist
                v = p.y + math.cos(theta) * dist
                if free(u, v, 0.5):
                    rock(
                        k,
                        rng,
                        u,
                        ground.height(u, v),
                        v,
                        rng.uniform(0.07, 0.36),
                        False,
                        self.gravel,
                        self.soil,
                        ground,
                    )


def rock(k, rng, x, y, z, r, stud, dark, light, ground=None):
    tone = tint(rng.choice((dark, light, (173, 120, 91))), rng.uniform(0.83, 1.28))
    h = r * rng.uniform(0.41, 1.08)
    if stud:
        k.box("Shale", tone, (x, y + h * 0.26, z), (r * 1.75, h, r * 1.38))
        return
    n = rng.choice((5, 6)) if r > 0.42 else 4
    phase = rng.random() * math.tau
    edge = [
        (math.cos(a) * rng.uniform(0.8, 1.18), math.sin(a) * rng.uniform(0.6, 1))
        for a in (phase + i * math.tau / n for i in range(n))
    ]
    prev = None
    for rad, dy in (
        ((0.86, -0.45), (1, 0.23), (0.66, 0.78))
        if r > 0.42
        else ((1, -0.19), (0.62, 0.79))
    ):
        pts = [
            (x + r * u * rad, y + h * dy + r * (0.09 * u + 0.1 * v), z + r * v * rad)
            for u, v in edge
        ]
        if prev is None:
            if ground is not None:
                pts = [(a,min(b,ground.height(a,c)-.13*r),c) for a,b,c in pts]
            k.face("Shale",tone,*pts)
        if prev:
            for i in range(n):
                k.face(
                    "Shale",
                    tint(tone, rng.uniform(0.9, 1.13)),
                    prev[i - 1],
                    pts[i - 1],
                    pts[i],
                    prev[i],
                )
        prev = pts
    k.face("Shale", tint(tone, 1.18), *prev[::-1])


def scrub(k, rng, x, y, z, s, stud):
    hue = rng.choice([(142, 162, 69), (161, 151, 59), (99, 152, 89), (224, 174, 68)])
    for i in range(5 if stud else (14 if s > 1 else 9)):
        angle = i * 2.4
        dx, dz = math.cos(angle), math.sin(angle)
        length = s * rng.uniform(0.45, 1.18)
        w = s * rng.uniform(0.065, 0.155)
        if stud:
            k.box(
                "Sage",
                tint(hue, rng.uniform(0.81, 1.24)),
                (x + dx * s * 0.32, y + 0.32 * length, z + dz * s * 0.32),
                (0.26 * s, length, 0.26 * s),
            )
            continue
        root = (x + dx * s * 0.07, y - 0.13 * s, z + dz * s * 0.07)
        tip = (
            x + dx * length * 0.81,
            y + length * rng.uniform(0.45, 1.23),
            z + dz * length * 0.81,
        )
        mid = [
            (
                x + dx * 0.36 * length + dz * w * sign,
                y + 0.44 * length,
                z + dz * 0.36 * length - dx * w * sign,
            )
            for sign in (-1, 1)
        ]
        for tri, c in [
            ([root, *mid], 0.78),
            ([mid[1], mid[0], tip], rng.uniform(1.08, 1.41)),
        ]:
            k.face("Sage", tint(hue, c), *tri)


def sand_tile(encode, size):
    """Periodic sand, raked wind ripples, gravel lenses and small mineral chips."""
    rng = np.random.default_rng(1079)
    z, x = np.indices((size, size), dtype=np.float32) * (math.tau / size)

    def noise(scales):
        return sum(
            np.sin(i * x + j * z + rng.uniform(0, math.tau)) for i, j in scales
        ) / math.sqrt(len(scales))

    broad = noise([(2, 1), (-3, 4), (4, 3), (8, -2), (1, 6)])
    grit = noise([(11, 12), (9, -11), (16, 1), (-22, 5), (28, 17), (26, -13)])
    ripple = np.sin(31 * z + 7 * x + 2 * broad + 0.44 * grit)
    grain = rng.normal(0, 1, x.shape)
    patches = fade(-0.2, 1.2, broad * 0.67 + grit * 0.54)
    mineral = np.clip((grain - 1.22) * 0.82, 0, 1) * patches
    scour = np.maximum(0, np.sin(9 * z + 2 * x + 2 * broad + 0.62 * grit)) ** 4
    shade = (
        227
        + 8 * broad
        + 7 * grit
        + 8 * ripple * (1 - patches)
        + grain * 8
        - 64 * mineral
        - 17 * scour * patches
    )
    h = 0.056 * broad + 0.025 * grit + 0.02 * ripple + 0.023 * grain + 0.13 * mineral
    # Intermittent dry silt cracks. Wrap the Voronoi cell seeds across tile edges.
    pitch = 13
    lattice = rng.uniform(0.13, 0.87, (pitch, pitch, 2))
    u = x * (pitch / math.tau) + 0.09 * broad + 0.034 * grit
    v = z * (pitch / math.tau) + 0.1 * grit + 0.04 * broad
    a, b = np.floor(u).astype(int), np.floor(v).astype(int)
    first = np.full_like(u, 9)
    second = first.copy()
    for i in (-1, 0, 1):
        for j in (-1, 0, 1):
            shift = lattice[(a + i) % pitch, (b + j) % pitch]
            r = np.hypot(u - a - i - shift[..., 0], v - b - j - shift[..., 1])
            second = np.minimum(np.maximum(first, r), second)
            first = np.minimum(first, r)
    cracks = (1 - fade(0.001, 0.043, second - first)) * fade(
        0.24, 1.24, -broad - 0.51 * grit
    )
    shade -= cracks * 52
    h -= cracks * 0.125
    # Small irregular chips and one-sided contact shade, wrapped at tile edges.
    for _ in range(1600):
        u, v = rng.integers(0, size, 2)
        rad = rng.uniform(0.027, 0.186) * size / 27
        if patches[v, u] < 0.22 and rng.random() < 0.79:
            continue
        delta = np.arange(-math.ceil(rad * 1.5), math.ceil(rad * 1.5) + 1)
        region = np.ix_((v + delta) % size, (u + delta) % size)
        angle = rng.uniform(0, math.tau)
        du, dv = delta[None, :] / rad, delta[:, None] / rad
        co, si = math.cos(angle), math.sin(angle)
        dx = du * co + dv * si
        dy = (dv * co - du * si) * rng.uniform(0.91, 2.1)
        d = (abs(dx) ** 3 + abs(dy + 0.23 * dx * dx) ** 3) ** (1 / 3)
        d *= 1 + rng.uniform(-0.23, 0.23) * np.clip(dx, -1, 1)
        chip = 1 - fade(0.58, 1.13, d)
        shade[region] += chip * rng.uniform(-61, 28) - 22 * np.exp(
            -(((d - 0.96) / 0.29) ** 2)
        ) * np.clip(0.5 + dv, 0, 1)
        h[region] += chip * 0.16
    rgb = np.stack([shade + 3, shade, shade - 5], axis=2)
    dx = np.roll(h, 1, 1) - np.roll(h, -1, 1)
    dz = np.roll(h, -1, 0) - np.roll(h, 1, 0)
    normal = np.stack([dx * 1.85, dz * 1.85, np.ones_like(dx)], axis=2)
    normal /= np.linalg.norm(normal, axis=2, keepdims=True)
    orm = np.stack(
        [np.full_like(h, 255), 212 + grit * 7 - 28 * mineral, np.zeros_like(h)], axis=2
    )
    return [encode(rgb), encode((normal + 1) * 127.5), encode(orm)]
