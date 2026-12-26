"""Shared curved carriageways with crossfall, wheel paths and junction-aware paint."""

import math, random
import shapely as sh
from shapely.ops import substring
from kit_geometry import tint
from construction import prism, report


def drain_beds(land):
    return getattr(land, "drain_mask", sh.Polygon())


def walk_level(land, x, z):
    base = land.height(x,z)
    if not land.graded:
        return base + .28
    p = sh.Point(x,z)
    distance = land.street.distance(p)
    # The outer edge stands slightly proud so rain drains toward the carriageway.
    section = .28 + min(3.0,distance)*.016
    for cx,cz,tx,tz,halfwidth,run,radius in land.crossfalls:
        u = abs((x-cx)*tx+(z-cz)*tz)
        if u > halfwidth+1.55 or abs((z-cz)*tx-(x-cx)*tz)>radius+run or distance > run:
            continue
        shoulder = min(1,max(0,(u-halfwidth)/1.55))
        section = min(section,.104+(section-.104)*max(shoulder,distance/run))
    return base + section


def configure(roads, brief, art):
    text = brief.get("concept", "").lower()
    realistic = art["style"] == "realistic"
    for r in roads:
        if str(brief.get("quality","")).lower().lstrip("/") in ("high","studhigh"):
            r["_graded"] = True
            if r.get("finish") in ("cobble","stone","flagstone"):
                r.setdefault("crown",.044)
        if "drainStations" in r:
            r.setdefault("drains",True)
        modern = r.get("type") in ("highway", "freeway", "motorway", "asphalt") or any(
            s in text for s in ("asphalt", "freeway", "highway", "motorway")
        )
        if r.get("finish") == "asphalt" or (
            not r.get("finish")
            and (modern or realistic and r.get("type") == "street")
            and art["features"]["roads"] != "low"
        ):
            r["finish"] = "asphalt"
            r.setdefault("lanes", 3 if r.get("type") in ("highway", "freeway", "motorway") else 2)
            r.setdefault("paint", True)
            r.setdefault("crown", 0.075)
            r.setdefault("wear", 0.54)
            r.setdefault("drains", bool(r.get("pavement", 3)))
            if (
                not isinstance(r["lanes"], int)
                or not 1 <= r["lanes"] <= 8
                or r["width"] / r["lanes"] < 2
                or not 0 <= r["crown"] <= 0.14
                or not 0 <= r["wear"] <= 1
            ):
                raise ValueError("check lanes, road width, wear and crown")
            r["dashes"] = False


def regions(land):
    land.runs = []
    land.graded = any(r.get("_graded") for r in land.t_roads)
    land.crossfalls, land.sections, land.inlets = [], [], []
    cuts = []
    cover = sh.Polygon()
    for index,(r,path) in enumerate(zip(land.t_roads, land.lines)):
        if not path.length or r["width"] <= 0 or not 0 <= r.get("crown",0) <= .14:
            raise ValueError("invalid road length, width or crown")
        region = path.buffer(r["width"] / 2, cap_style="flat").intersection(land.region)
        if r.get("minTurnRadius"):
            pts = list(path.coords)
            for a,b,c in zip(pts,pts[1:],pts[2:]):
                twice_area = abs((b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]))
                if twice_area > 1e-7:
                    radius = math.dist(a,b)*math.dist(b,c)*math.dist(c,a)/(2*twice_area)
                    if radius < r["minTurnRadius"]:
                        raise ValueError(f"road {index} turning radius {radius:.2f} below minimum")
        if r.get("crown"):
            land.sections.append((r,path,region))
        if r.get("finish") == "asphalt":
            land.runs.append((r, path, region, region.difference(cover)))
            cover = cover.union(region)
        for station in r.get("crossings",[]):
            if not 0 <= station <= path.length:
                raise ValueError("crossing outside road")
            a,b,c = (path.interpolate(s) for s in (max(0,station-.1),station,min(path.length,station+.1)))
            span = a.distance(c)
            if span < .00001:
                raise ValueError("crossing tangent is undefined")
            # Use the local tangent at the crossing, not the nearest branch of a hairpin.
            land.crossfalls.append((b.x,b.y,(c.x-a.x)/span,(c.y-a.y)/span,
                                     r.get("crossingWidth",5.5)/2,
                                     max(1.2,min(3,r.get("pavement",3))),r["width"]/2))
        if not r.get("drains"):
            continue
        allowed = region
        for i,(other,spec) in enumerate(zip(land.lines,land.t_roads)):
            if i!=index:
                allowed = allowed.difference(other.buffer(spec["width"]/2+.32,cap_style="flat"))
        for s in r.get("drainStations", range(9,int(path.length)-2,26)):
            if not 0 <= s <= path.length:
                raise ValueError("drain station outside road")
            if any(abs(s-u)<4 for u in r.get("crossings",[])):
                continue
            a,b,c = (path.interpolate(t) for t in (max(s-.3,0),s,min(s+.3,path.length)))
            span = a.distance(c)
            if span < 1e-6:
                continue
            tx,tz = (c.x-a.x)/span,(c.y-a.y)/span
            for side in (-1,1):
                offset = side*(r["width"]/2-.56)
                x,z = b.x-tz*offset,b.y+tx*offset
                rect = sh.Polygon([(x+tx*u-tz*v,z+tz*u+tx*v) for u,v in
                                   [(-.9,-.423),(.9,-.423),(.9,.423),(-.9,.423)]])
                if not allowed.covers(rect) or any(rect.intersects(other) for other in cuts):
                    continue
                cuts.append(rect)
                land.inlets.append((x,z,tx,tz,side,index,s))
    land.drain_mask = sh.union_all(cuts) if cuts else sh.Polygon()
    land.standard = land.street.difference(cover).difference(land.drain_mask)
    land.runs = [(r,p,a,lane.difference(land.drain_mask)) for r,p,a,lane in land.runs]


def level(land, x, z):
    y = land.height(x, z) + 0.095
    if not land.sections:
        return y
    p = sh.Point(x, z)
    return y + max(
        [0]
        + [
            r["crown"] * max(0, 1 - 2 * line.distance(p) / r["width"])
            for r, line, area in land.sections
            if area.distance(p) < 0.0001
        ]
    )


def grate(k,x,z,tx,tz,side,grade,index=None,station=None):
    """Seat crossbars on two iron ledges above a real void and an open side culvert."""
    def point(u,v,h):
        a,b = x+tx*u-tz*v,z+tz*u+tx*v
        return a,grade(a,b)+h,b
    def part(u,v,U,V,y,h,role="IronDrain",color=(95,90,85)):
        prism(k,role,color,sh.box(u,v,U,V),point,y,h)
    for s in (-1,1):
        part(.805*s,-.437,.916*s,.437,-.16,.023)
        part(-.805,.341*s,.805,.437*s,-.071,.023)
        part(-.805,.283*s,.805,.415*s,-.126,-.071)
        part(.805*s,-.418,.894*s,.418,-.495,-.16,"MortarBed",(66,60,51))
    for j in range(-5,6):
        part(j*.143-.036,-.337,j*.143+.036,.337,-.071,.021,"CastIron",(100,102,94))
    part(-.805,-.418,.805,.418,-.544,-.495,"MortarBed",(34,33,29))
    part(-.805,-.418*side,.805,-.341*side,-.495,-.126,"MortarBed",(57,49,46))
    for s in (-1,1):
        part(.18*s,.341*side,.805*s,.418*side,-.495,-.126,"MortarBed",(61,52,47))
    part(-.18,.341*side,.18,.418*side,-.23,-.126,"MortarBed",(59,54,51))
    for s in (-1,1):
        part(.18*s,.42*side,.237*s,1.36*side,-.565,-.202,"CastIron",(44,42,39))
    part(-.18,.341*side,.18,1.36*side,-.565,-.495,"CastIron",(40,38,35))
    part(-.18,.415*side,.18,1.36*side,-.23,-.176,"CastIron",(57,50,46))
    report(k).setdefault("drains",[]).append(dict(road=index,station=station,side=side,
        center=list(point(0,0,0)),bars=11,depth=.495,outlet=list(point(0,1.36*side,-.495))))


def detail(land, k, surface):
    for x,z,tx,tz,side,index,s in land.inlets:
        grate(k,x,z,tx,tz,side,lambda a,b:level(land,a,b),index,s)
    for r, line, region, lane in land.runs:
        width = r["width"]
        n = r["lanes"]
        step = width / n
        color = r.get("color", land.palette.get("road", (95, 93, 90)))

        def asphalt(x, z):
            p = sh.Point(x, z)
            s = line.project(p)
            a = (line.distance(p) + width / 2) % step / step
            rut = math.exp(-(((abs(a - 0.5) - 0.26) * 7) ** 2))
            fade = math.sin(0.34 * s + 0.24 * x) * 0.044 + 0.038 * math.cos(0.71 * z - 0.4 * x)
            return tint(
                color,
                1 + r["wear"] * (fade - 0.38 * rut + 0.16 * math.exp(-abs(line.distance(p) - width / 2))),
            )

        def top(x, z):
            return level(land, x, z)

        surface(k, lane, "RoadAsphalt", asphalt, top, min(1.35, step / 5))
        # Keep dashes away from junctions, crosswalks and stop bars.
        allowed = lane
        for other, spec in zip(land.lines, land.t_roads):
            if other is not line:
                allowed = allowed.difference(other.buffer(spec["width"] / 2 + 0.32, cap_style="flat"))
        for station in r.get("crossings", []):
            allowed = allowed.difference(
                substring(line, max(0, station - 3), station + 3).buffer(width * 0.55, cap_style="flat")
            )

        def line_at(offset):
            return line.offset_curve(offset, quad_segs=5) if offset else line

        def stripe(shape, group, col, lift=0.016):
            p = shape.intersection(allowed)
            if not p.is_empty and p.area > 1e-5:
                surface(k, p, group, col, lambda x, z: top(x, z) + lift, 1.4)

        if r.get("repairs"):
            rng = random.Random(r.get("seed", 71))
            for s in range(6, int(line.length) - 6, 13):
                i = rng.randrange(n)
                shift = (i + 0.5) * step - width / 2
                p, q = line.interpolate(s), line.interpolate(s + 0.16)
                yaw = math.atan2(q.y - p.y, q.x - p.x)
                dx, dz = math.cos(yaw), math.sin(yaw)

                def local(u, v):
                    return p.x + dx * u - dz * (v + shift), p.y + dz * u + dx * (v + shift)

                if s % 3 == 0:
                    w = min(1.65, step * 0.2)
                    patch = sh.Polygon(
                        [
                            local(u, v)
                            for u, v in [(-2, -w), (-1.82, w), (0.72, w * 0.84), (1.9, w), (2, -w)]
                        ]
                    )
                    stripe(patch, "Repair", (75, 75, 76), 0.008)
                    stripe(patch.boundary.buffer(0.037), "Seal", (54, 50, 48), 0.012)
                else:
                    trace = sh.LineString(
                        [
                            local(0.24 * j - 2.4, 0.7 * math.sin(0.19 * j) + rng.uniform(-0.235, 0.235))
                            for j in range(20)
                        ]
                    )
                    stripe(trace.buffer(0.029, quad_segs=2), "Seal", (51, 48, 45), 0.011)
        if r["paint"]:
            for j in range(n + 1):
                border = j in (0, n)
                shift = j * step - width / 2
                offset = shift if not border else math.copysign(width / 2 - 0.46, shift)
                col = (
                    (245, 189, 70)
                    if (j == 0 and r.get("oneWay", False)) or (j * 2 == n and not r.get("oneWay", False))
                    else (234, 230, 212)
                )
                for curve in sh.get_parts(line_at(offset)):
                    if border:
                        stripe(curve.buffer(0.094, cap_style="flat"), "LanePaint", col)
                    else:
                        for start in range(1, int(curve.length - 2), 10):
                            stripe(
                                substring(curve, start, start + 3.6).buffer(0.089, cap_style="flat"),
                                "LanePaint",
                                col,
                            )
                            if r.get("studs") and start + 6 < curve.length:
                                p = curve.interpolate(start + 6)
                                if allowed.contains(p) and allowed.boundary.distance(p) > 0.16:
                                    k.box(
                                        "CatEye",
                                        col,
                                        (p.x, top(p.x, p.y) + 0.025, p.y),
                                        (0.163, 0.054, 0.22),
                                    )
            for side in (-1, 1):
                stripe(
                    line_at(side * (width / 2 - 0.12)).buffer(0.115, cap_style="flat"),
                    "Gutter",
                    (153, 148, 137),
                    0.012,
                )
