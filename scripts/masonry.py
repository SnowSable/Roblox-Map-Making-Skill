"""Course-aligned veneer. Local Y up and local -Z front. The backing alone collides."""

import math, random, re
import shapely as sh
from construction import divisions, polygons, prism, report
from kit_geometry import Kit, tint

# length, course height, joint, face relief, default colour
UNITS = {
    "brick": (1.28, 0.51, 0.047, 0.084, (164, 81, 60)),
    "block": (2.2, 1.08, 0.061, 0.107, (164, 169, 176)),
    "limestone": (2.35, 1.12, 0.05, 0.136, (211, 187, 147)),
    "tile": (1.24, 1.24, 0.035, 0.047, (151, 172, 146)),
}


def infer(brief, art):
    text = brief.get("concept", "").lower()
    if art["features"]["architecture"] == "low":
        return None
    for pat, style in [
        (r"\b(bricks?|brickwork)\b", "brick"),
        (r"\b(limestone|ashlar|stone walls?|stone alley)\b", "limestone"),
        (r"\b(breeze blocks?|cinder ?blocks?|concrete blocks?)\b", "block"),
        (r"\b(tiled walls?|wall tiles?)\b", "tile"),
    ]:
        if re.search(pat, text):
            return style
    return None


def prepare(spec, far):
    kind = spec.get("masonry")
    if not kind:
        return
    if kind not in UNITS:
        raise ValueError("unknown masonry")
    spec.setdefault("wall", UNITS[kind][4])
    spec["_flat"] = far or spec.get("relief", True) is False
    if not spec["_flat"]:
        spec["_color"] = spec["wall"]
        spec["wall"] = spec.get("mortar", (110, 104, 96) if kind != "tile" else (62, 68, 59))


def wall(spec, far, need=(4.5, 8)):
    spec = dict(spec, masonry=spec.get("masonry","brick"))
    spec.setdefault("wall",UNITS[spec["masonry"]][4] if spec["masonry"] else (189,177,158))
    prepare(spec, far)
    k = Kit()
    w, h, d = [float(spec.get(a, b)) for a, b in [("width", 14), ("height", 9), ("depth", 0.85)]]
    if not all(math.isfinite(n) and n > 0.05 for n in (w, h, d)):
        raise ValueError("wall dimensions")
    door = spec.get("door")
    top = min(float(spec.get("wainscot", h)), h)
    if top <= 0:
        raise ValueError("positive wainscot height required")
    if door not in (None, "open", "sealed"):
        raise ValueError("door must be open or sealed")
    a, b = spec.get("opening", [5, 8.3])
    if door == "open":
        scale = spec.get("scale", 1)
        a = max(a, need[0] / scale + 0.3)
        b = max(b, need[1] / scale + 0.3)
    if door and not (0 < a < w - 1.2 and 0 < b < h - 0.48):
        raise ValueError("wall too small for required opening")

    def core(x, y, width, height):
        k.box("Wall", spec["wall"], (x, y, d / 2), (width, height, d))
        if y + height / 2 > top:
            base = max(top, y - height / 2)
            k.box(
                "Spall",
                spec.get("plaster", [211, 193, 154]),
                (x, (base + y + height / 2) / 2, -0.022),
                (width, y + height / 2 - base, 0.044),
            )

    if door:
        for sign in (-1, 1):
            core(sign * (w + a) / 4, h / 2, (w - a) / 2, h)
        core(0, (h + b) / 2, a, h - b)
        spec["_doorCut"] = (a,b)
        spec.setdefault("returns", False)
    else:
        core(0, h / 2, w, h)
    if spec.get("entry") and door:
        from entrances import fit
        fit(k,spec,(a,b),(0,0,d*.5),spec.get("_tier","high"),closed=door=="sealed")
        door="open"
    if spec.get("flatFacade"):
        if door=="sealed":k.box("Door",spec.get("paint",(115,79,48)),(0,b/2,d/2),(a,b,d))
        return k
    veneer(k, spec, w, top, d)
    if door:
        from architecture import bevel
        from pieces import tube

        timber = (115, 79, 48)
        for sign in (-1, 1):
            bevel(k, "Jamb", timber, sign * (a / 2 + 0.19), b / 2, -0.04, 0.38, b, 0.6, 0.05)
        bevel(k, "Jamb", timber, 0, b + 0.2, -0.04, a + 0.8, 0.4, 0.6, 0.05)
        if door == "sealed":
            c = spec.get("paint", [155, 173, 136])
            rust = (113, 77, 46)
            k.box("Door", timber, (0, b / 2, 0.36), (a, b, 0.21))
            for j in range(8):
                bevel(
                    k,
                    "Chipped",
                    tint(c, 0.93 + 0.02 * (j % 4)),
                    a * ((j + 0.5) / 8 - 0.5),
                    b / 2,
                    0.19,
                    a / 8 - 0.021,
                    b - 0.06,
                    0.16,
                    0.019,
                )
            for sign in (-1, 1):
                bevel(k, "Chipped", c, sign * (a / 2 - 0.25), b / 2, 0.046, 0.5, b, 0.18)
            for y in (0.32, b * 0.39, b - 0.32):
                bevel(k, "Chipped", c, 0, y, 0.041, a - 1, 0.55, 0.17)
            x = a / 2 - 0.28
            bevel(k, "Rust", rust, x, b * 0.475, -0.108, 0.32, 1.06, 0.16)
            tube(k, "Rust", rust, (x, b * 0.5, -0.17), (x, b * 0.5, -0.48), 0.096, 0.18, n=16)
            tube(k, "Rust", rust, (x, b * 0.5, -0.48), (x, b * 0.5, -0.56), 0.18, 0.035, n=16)
    if spec.get("pipes"):
        from pieces import tube

        rust = (168, 101, 55)
        for x in (-w / 2 + 0.46, -w / 2 + 0.86):
            tube(k, "Rust", rust, (x, 0, -0.29), (x, h, -0.29), 0.13, n=14)
            for y in (0.42, h * 0.39, h * 0.39 + 0.22, h - 0.42):
                tube(k, "Rust", rust, (x, y, -0.29), (x, y + 0.12, -0.29), 0.185, n=14)
    return k


def veneer(k, spec, w, h, end):
    kind = spec.get("masonry")
    if getattr(k,"construction",{}).get("elevations"):
        return bonded(k,spec,w,end)
    if not kind:
        return
    if spec.get("_flat"):
        k.groups["Distant" + kind.title()] = k.groups.pop("Wall")
        return
    k.groups["Mortar"] = k.groups.pop("Wall")
    L, H, g, relief, _ = UNITS[kind]
    length, course = spec.get("unit", [L, H])
    gap = spec.get("joint", g)
    depth = spec.get("projection", relief)
    age = spec.get("wear", 0.45)
    if not (0 < gap < min(length, course) * 0.25 and 0 < depth <= 0.18 and 0 <= age <= 1):
        raise ValueError("invalid unit, joint, projection or wear")
    rng = random.Random(spec.get("seed", 7))
    color = spec["_color"]
    # Draw the actual wall intervals at each course, subtracting window and door voids.
    front = [
        (x - dx / 2, x + dx / 2, y - dy / 2, y + dy / 2)
        for role, _, (x, y, z), (dx, dy, dz), _ in k.blocks
        if role == "Wall" and abs(z - dz / 2) < 1e-5
    ]

    def draw(width, rects, point):
        if (width / length + 2) * (h / course + 1) > 15000:
            raise ValueError("split large masonry or use distant treatment")
        for j in range(math.ceil(h / course)):
            lo = j * course + gap / 2
            hi = min((j + 1) * course, h) - gap / 2
            if hi - lo < 0.055:
                continue
            cuts = sorted({lo, hi, *[round(a, 6) for r in rects for a in r[2:] if lo < a < hi]})
            spans = []
            for a, b in zip(cuts, cuts[1:]):
                parts = []
                for start, stop in sorted((l, r) for l, r, y, Y in rects if y <= (a + b) / 2 <= Y):
                    if parts and start <= parts[-1][1] + 1e-6:
                        parts[-1][1] = stop
                    else:
                        parts.append([start, stop])
                if spans and spans[-1][2] == parts:
                    spans[-1][1] = b
                else:
                    spans.append([a, b, parts])
            for a, b, parts in spans:
                if b - a < 0.05:
                    continue
                for start, stop in parts:
                    shift = 0 if kind == "tile" else (j % 2) * 0.5
                    for i in range(math.floor(start / length - shift), math.ceil(stop / length - shift)):
                        l = max(start, (i + shift) * length) + gap / 2
                        r = min(stop, (i + 1 + shift) * length) - gap / 2
                        if r - l < 0.075:
                            continue
                        hue = rng.uniform(-1, 1)
                        brightness = (
                            1
                            + (0.032 if kind == "tile" else 0.105) * hue
                            - 0.21 * age * math.exp(-a / 1.5)
                        )
                        base = tint(color, brightness)
                        paint = (base[0], base[1], min(255, max(0, int(base[2] + 7 * hue))))
                        bevel = min(depth * 0.46, (r - l) * 0.19, (b - a) * 0.19)
                        thick = depth * (1 + rng.uniform(-0.27, 0.29) * age)
                        # Clockwise face looking along +Z, slopes catch glancing light.
                        corners = [(l, a, 1, 1), (l, b, 1, -1), (r, b, -1, -1), (r, a, -1, 1)]
                        foot = []
                        rim = []
                        face = []
                        for x, y, s, t in corners:
                            chip = rng.uniform(0.58, 1.45) if kind != "tile" else 1
                            foot.append(point(x, y, 0))
                            rim.append(point(x, y, thick - bevel))
                            face.append(point(x + s * bevel * chip, y + t * bevel * chip, thick))
                        role = kind.title() + "Face"
                        k.face(role, paint, *face)
                        for n in range(4):
                            k.face(role, tint(paint, 0.75), foot[n - 1], foot[n], rim[n], rim[n - 1])
                            k.face(role, tint(paint, 1.035), rim[n - 1], rim[n], face[n], face[n - 1])

    draw(w, front, lambda x, y, d: (x, y, -d))
    if spec.get("returns", True):
        hidden=spec.get("_bakedSides",[])
        def baked(vertices):
            k.face("Distant"+kind.title(),color,*vertices)
        if "back" in hidden:
            baked([(x,y,end+.012) for x,y in [(-w/2,0),(w/2,0),(w/2,h),(-w/2,h)]])
        else:
            draw(w, front if spec.get("_doorCut") else [(-w / 2, w / 2, 0, h)],
                 lambda x, y, d: (-x, y, end + d))
        for sign in (-1, 1):
            if ("left" if sign<0 else "right") in hidden:
                pts=[(sign*(w/2+.012),y,z) for y,z in [(0,0),(h,0),(h,end),(0,end)]]
                baked(pts if sign>0 else pts[::-1])
                continue
            draw(
                end,
                [(-end / 2, end / 2, 0, h)],
                lambda x, y, d: (sign * (w / 2 + d), y, end / 2 + sign * x),
            )


def bonded(k,spec,w,d):
    """Carry a common course datum around the perimeter, cutting all openings and bearings."""
    info = report(k)
    kind = spec.get("masonry")
    flat = spec.get("_flat")
    if kind:
        k.groups["Distant"+kind.title() if flat else "Mortar"] = k.groups.pop("Wall")
    pitch,height,default_gap,projection,default = UNITS[kind or "limestone"]
    length,course=spec.get("unit",[pitch,height])
    gap = spec.get("joint",default_gap)
    depth = spec.get("projection",projection)
    wear = spec.get("wear",.45)
    color = spec.get("_color",default)
    if not (0<gap<min(length,course)*.25 and 0<depth<=.18 and 0<=wear<=1):
        raise ValueError("invalid masonry unit, joint, projection or wear")
    rng = random.Random(spec.get("seed",7))
    record = dict(unit=[length,course],joint=gap,datum=0,faces={},radialUnits=0,repairs=0)
    perimeter = {"front":0,"right":w,"back":w+d,"left":2*w+d}
    for face in info["elevations"]:
        side=face["side"]
        axis=face["axis"]
        origin=face["origin"]
        forward=side in ("front","right")
        width=w if axis=="x" else d
        def point(u,y,t):
            if not forward:
                u=width-u
            return (u-w/2,y,origin-face["sign"]*t) if axis=="x" else (origin-face["sign"]*t,y,u)

        x0,x1=face["min"],face["max"]
        low,high=face["base"],face["top"]
        # Alternate which side owns the end of the corner stretcher.
        domain=sh.box(x0-depth,low,x1+depth,high)
        for index in face["openings"]:
            opening=info["openings"][index]
            l,r,bot,top=opening["cut"]
            if not forward:
                l,r=width-r,width-l
            if opening["arch"]:
                radius=(r-l)*.5
                center=(l+r)*.5
                spring=top-radius
                inner,outer=radius,radius+.33
                circle=sh.Point(center,spring).buffer(outer,quad_segs=24)
                hole=sh.box(l-.29,bot-.19,r+.29,spring).union(
                    circle.intersection(sh.box(l-1,spring,r+1,top+1)))
                count=max(9,int(math.pi*(radius+.16)/.48)|1)
                for j in range(count):
                    start = math.pi*j/count + .012/inner
                    end = math.pi*(j+1)/count - .012/inner
                    def at(a,radius):
                        return center+math.cos(a)*radius,spring+math.sin(a)*radius
                    key = j==count//2
                    unit=sh.Polygon([at(start,inner),at(end,inner),at(end,outer),at(start,outer)])
                    col=tint(spec.get("_color",spec.get("archColor",(203,180,144))),
                             1.16 if key else rng.uniform(.87,1.05))
                    prism(k,(kind or "limestone").title()+"Face",col,unit,point,-.026,
                          depth+.124 if key else depth+.046)
                    record["radialUnits"]+=1
            else:
                hole=sh.box(l-.28,bot-(.194 if bot else .01),r+.28,top+.345)
                hole=hole.union(sh.box(l-.48,top,r+.48,top+.345))
            domain=domain.difference(hole)
        if not kind or flat or (side!="front" and not spec.get("returns",True)):
            continue
        if side in spec.get("_bakedSides",[]):
            prism(k,"Distant"+kind.title(),color,domain.intersection(sh.box(x0,low,x1,high)),point,0,.012)
            continue
        sh.prepare(domain)
        count=0
        for a,b in divisions(low,high,course,minimum=max(.1,course*.23)):
            row=math.floor((a+b)*.5/course)
            lo,hi = a+gap/2,b-gap/2
            horizontal=axis=="x"
            extend=depth if bool(row%2)==horizontal else 0.
            phase=0 if kind=="tile" else (row%2)*.5
            spans=divisions(x0-extend,x1+extend,length,phase,length*.21,-perimeter[side])
            for start,stop in spans:
                l,r=start+gap/2,stop-gap/2
                block=sh.box(l,lo,r,hi)
                if not domain.intersects(block):
                    continue
                parts=[block] if domain.covers(block) else polygons(domain.intersection(block))
                for part in parts:
                    if part.area < .008:
                        continue
                    repair = any(p["side"]==side and p["bounds"][0]<=((l+r)/2 if forward else width-(l+r)/2)
                                  <=p["bounds"][2] and p["bounds"][1]<=(a+b)*.5<=p["bounds"][3]
                                  for p in spec.get("bondRepairs",[]))
                    if repair:
                        record["repairs"]+=1
                    hue = rng.uniform(-1,1)
                    gain = 1+(.035 if kind=="tile" else .097)*hue-.19*wear*math.exp(-a/1.4)
                    shade = tint(color,gain*(1.145 if repair else 1.))
                    thick = depth*(1+rng.uniform(-.2,.19)*wear)
                    # Keep the full-depth back and mitre the outer lip at the same joint.
                    bevel = min(thick*.39,(r-l)*.09,(hi-lo)*.115)
                    def shaped(u,y,t):
                        if t>0:
                            if abs(u-l)<1e-6: u+=bevel
                            if abs(u-r)<1e-6: u-=bevel
                            if abs(y-lo)<1e-6: y+=bevel
                            if abs(y-hi)<1e-6: y-=bevel
                        return point(u,y,t)
                    # Only complete rectangular units accept a regular chamfer.
                    prism(k,kind.title()+"Face",shade,part,shaped if part is block else point,-.007,thick)
                    count+=1
        record["faces"][face["id"]]=count
    if kind or record["radialUnits"]:
        info["masonry"]=record
