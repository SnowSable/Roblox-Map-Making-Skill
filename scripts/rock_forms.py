"""Stratified terrain landmarks, with separate broad collision shelves."""

import math
import random
from kit_geometry import Kit, tint

KINDS = {"canyonWall", "rockWall", "mesa", "butte", "ridge", "cliff"}
PALETTES = {
    "sandstone": (186, 94, 59),
    "ochre": (206, 142, 76),
    "basalt": (75, 73, 87),
    "granite": (133, 132, 129),
    "limestone": (186, 169, 139),
}


import mineral
for _k,_v in mineral.FAMILIES.items():PALETTES.setdefault(_k,_v[0])

def mesh(spec, tier, stud, far):
    kind = spec["kind"]
    wall = kind in ("canyonWall", "rockWall", "ridge", "cliff")
    w = spec.get("width", 72 if wall else 26)
    d = spec.get("depth", 24 if wall else 22)
    h = spec.get("height", 48 if kind == "butte" else 28)
    if any(not math.isfinite(f) or f <= 0 for f in (w, h, d)):
        raise ValueError("Choose positive rock dimensions")
    stone = spec.get(
        "geology", "granite" if kind in ("rockWall", "cliff") else "sandstone"
    )
    if stone not in PALETTES:
        raise ValueError("Unknown rock geology")
    rgb = spec.get("color", PALETTES[stone])
    if len(rgb) != 3 or any(type(c) != int or not 0 <= c <= 255 for c in rgb):
        raise ValueError("Use RGB bytes")
    k = Kit()
    rng = random.Random(spec.get("seed", 7))
    level = 1 if far or tier in ("low", "slop") else 2 if tier == "medium" else 3
    peak = {
        "butte": 0.49,
        "mesa": 0.73,
        "ridge": 0.14,
        "canyonWall": 0.68,
        "rockWall": 0.78,
        "cliff": 0.78,
    }[kind]
    # Chosen strata share heights across an outcrop. Narrow lips interrupt softer beds.
    profile = [
        (0, 1),
        (0.21, 0.85),
        (0.38, 0.7),
        (0.61, 0.52),
        (0.79, 0.29),
        (0.96, 0.05),
        (1, 0),
    ]
    if kind == "butte":
        profile = [
            (0, 1),
            (0.18, 0.59),
            (0.27, 0.38),
            (0.36, 0.16),
            (0.83, 0.09),
            (0.95, 0.05),
            (1, 0),
        ]
    if kind == "ridge":
        profile = [(0, 1), (0.22, 0.64), (0.49, 0.42), (0.78, 0.18), (1, 0)]
    if level == 1:
        profile = profile[::2]
    k.shelves = []
    stops = [(t, peak + (1 - peak) * a) for t, a in profile]
    for j, ((lo, a), (hi, b)) in enumerate(zip(stops, stops[1:])):
        k.shelves.append(
            (
                0,
                lo * h,
                0,
                w * (0.89 + 0.055 * b if wall else 0.89 * b),
                (hi - lo) * h,
                d * 0.89 * b,
            )
        )
    if stud:
        n = (4 + level * 2) if wall else level + 2
        heights = [
            1 - rng.random() * (0.36 if kind == "ridge" else 0.09) for _ in range(n)
        ]
        heights[n // 2] = 1
        for j, ((lo, a), (hi, b)) in enumerate(zip(stops, stops[1:])):
            for i in range(n):
                x = (i + 0.5 - n / 2) * w / n
                if not wall and abs(x) > w * b * 0.5:
                    continue
                top = heights[i] * h
                depth = d * (a * 0.63 + b * 0.37) * rng.uniform(0.89, 1)
                c = tint(rgb, rng.uniform(0.86, 1.1) * (0.77 + 0.4 * lo))
                k.box(
                    "Outcrop",
                    c,
                    (x, top * (lo + hi) / 2, 0),
                    (w / n, top * (hi - lo), depth),
                )
                if level > 1:
                    k.box(
                        "Outcrop",
                        tint(c, 1.16),
                        (x, top * (hi - 0.007), 0),
                        (w / n, 0.014 * top, depth * 1.05),
                    )
        return k

    if level == 3:
        from surface_mapping import condition
        _strata(k, spec, rgb, w, d, h, stops, wall, rng)
        condition(k.groups['Outcrop'],k.uv['Outcrop'],8,spec.get('scale',1))
        return k
    sides = (16, 36, 72)[level - 1]
    phase = rng.random() * math.tau

    def power(v):
        return math.copysign(abs(v) ** (0.43 if wall else 0.57), v)

    shape = []
    for i in range(sides):
        a = math.tau * i / sides
        u, v = power(math.cos(a)), power(math.sin(a))
        scallop = (
            0.94
            + 0.065 * math.sin(5 * a + phase)
            + 0.05 * math.cos(11 * a - phase)
            + rng.uniform(-0.043, 0.043)
        )
        topography = (
            0.059 * math.sin(u * 6 + phase)
            + 0.032 * math.sin(v * 8 + u * 4)
            + 0.024 * math.sin(a * 9)
            + rng.uniform(-0.019, 0.019)
        )
        if kind == "ridge":
            topography *= 3
        if not wall:
            topography *= 0.38
        shape.append((u, v, scallop, topography))
    last = None

    def ring(t, r, shade):
        nonlocal last
        pts = []
        for i, (u, v, scale, wave) in enumerate(shape):
            x = u * w * 0.5 * (0.89 + 0.11 * r if wall else r) * (0.38 + 0.62 * scale)
            shift = math.sin(phase + i * 0.54 + t * 4)
            erosion = math.sin(i * 1.28 + phase) * math.cos(t * 9 + i * 0.44)
            z = (
                v
                * d
                * 0.5
                * r
                * (scale + 0.036 * math.cos(t * 19 + i * 0.89) + 0.058 * erosion)
            )
            x += 0.034 * w * r * shift if not wall else 0
            y = h * t * (1 + wave * (0.16 + 0.84 * t**6)) + h * 0.019 * math.sin(
                t * math.pi
            ) * math.sin(u * 7 + phase)
            pts.append((x, y, z))
        if last is None:
            center = (0, 0, 0)
            for i in range(sides):
                k.face("Outcrop", rgb, center, pts[i - 1], pts[i])
        else:
            for i in range(sides):
                hue = shade * (
                    0.98
                    + 0.055 * math.cos(i * 2.9 + phase)
                    + rng.uniform(-0.024, 0.024)
                )
                k.face(
                    "Outcrop", tint(rgb, hue), last[i - 1], pts[i - 1], pts[i], last[i]
                )
        last = pts

    ring(0, 1, 0.8)
    for j, ((lo, a), (hi, b)) in enumerate(zip(stops, stops[1:])):
        tone = rng.uniform(0.78, 0.96) + 0.16 * hi
        if level > 1:
            ring(lo + (hi - lo) * 0.64, b + 0.18 * (a - b), tone)
            ring(lo + (hi - lo) * 0.77, b * 0.976, tone * 0.81)
        if level == 3:
            ring(lo + (hi - lo) * 0.82, b * rng.uniform(0.988, 1.029), tone * 0.78)
            ring(lo + (hi - lo) * 0.93, b * rng.uniform(1.001, 1.042), tone * 1.08)
        ring(hi, b, tone * 1.11)
    for i in range(sides):
        k.face("Outcrop", tint(rgb, 1.22), (0, h, 0), last[i], last[i - 1])
    if level > 1:
        # Broken rock at the foot. Stay within the footprint and off the centre lane.
        for i in range(5 * level):
            x = rng.uniform(-0.7, 0.7)
            z = rng.choice([-1, 1]) * (0.93 if wall else 0.96 * math.sqrt(1 - x * x))
            radius = min(w, d, h) * rng.uniform(0.019, 0.116)
            foot = [
                (
                    x * w * 0.5 + math.cos(a) * radius * rng.uniform(0.77, 1.2),
                    0,
                    z * d * 0.5 + math.sin(a) * radius * rng.uniform(0.77, 1.2),
                )
                for a in range(6)
            ]
            lift = radius * rng.uniform(0.48, 1.16)
            cap = [
                (u + 0.28 * (x * w * 0.5 - u), lift, v + 0.28 * (z * d * 0.5 - v))
                for u, _, v in foot
            ]
            c = tint(rgb, rng.uniform(0.7, 1.18))
            for m in range(6):
                k.face("Outcrop", c, foot[m - 1], cap[m - 1], cap[m], foot[m])
            k.face("Outcrop", tint(c, 1.17), *reversed(cap))
            k.face("Outcrop", c, *foot)
    return k

def skyline(k, x, z, r, h, col, j, rng, spec):
    """Three eroded silhouettes share the valley skyline and a local snow line."""
    family = j % 3
    n = (11, 15, 13)[family]
    phase = rng.uniform(0, math.tau)
    crest = (.07, .35, .56)[family]
    radius = r * rng.uniform(.19, .29)
    angle = math.atan2(z, x)
    direction = math.cos(angle), math.sin(angle)
    edge = []
    for index in range(n):
        a = index * math.tau / n
        scale = rng.uniform(.79, 1.14)
        u = radius * math.cos(a) * scale
        v = radius * math.sin(a) * scale * (.48, .65, .86)[family]
        edge.append((u, v, .13*math.sin(5*a + phase) + .08*math.cos(3*a)))
    last = None
    for t, width in ((0, 1), (.43, .7), (.72, .28 + crest*.61), (1, crest)):
        rim = []
        for u, v, wave in edge:
            a = width*u + .17*radius*t*math.cos(phase)
            b = width*v + .13*radius*t*math.sin(phase)
            y = -9 + (h+9)*t*(1 + wave*(.29 + .56*t))
            rim.append((x-a*direction[1]+b*direction[0], y, z+a*direction[0]+b*direction[1]))
        if last:
            snow = spec.get('snow', True) and t == 1 and h > .29*r
            group = 'Snow' if snow else 'Skyline'
            for i in range(n):
                k.face(group, tint((224,233,244) if snow else col, rng.uniform(.88,1.07)),
                       last[i-1], last[i], rim[i], rim[i-1])
        else:
            for i in range(n):
                k.face('Skyline', col, (x,-9,z), rim[i], rim[i-1])
        last = rim
    center = tuple(sum(c)/n for c in zip(*last))
    for i in range(n):
        k.face(group, (224,233,244) if snow else col, center, last[i-1], last[i])


def is_stack(o):
    """Recognise declared geology and legacy rock lofts on a scree scatter."""
    if o.get("kind") != "form":
        return False
    ops = {p["op"] for p in o.get("parts", ())}
    return "loft" in ops and ("geology" in o or (ops == {"loft","scatter"} and o.get("mounted",False)))


def source(o):
    """Toe radii in local space. Loft ring dimensions are radii, not diameters."""
    if is_stack(o):
        row = min((p['rings'][0] for p in o['parts'] if p['op'] == 'loft'), key=lambda r: r[0])
        return row[1], row[2], 2
    wall = o["kind"] in ("canyonWall", "cliff", "ridge", "rockWall")
    return o.get("width", 72 if wall else 26)/2, o.get("depth", 24 if wall else 22)/2, 4 if wall else 2


def fit(k, spec, land):
    """Seat local vertices on actual support triangles after yaw, scale and placement."""
    from botanical import EXTRA_TREES
    tree = spec['kind'] in {'tree','garden','golden','pine','woodland','orchard','sakura', *EXTRA_TREES}
    stack = is_stack(spec)
    if not (tree or stack or spec['kind'] in KINDS):
        return
    if tree and (not spec.get('roots',True) or spec.get('mounted')):
        return
    yaw, scale = math.radians(spec.get("yaw", 0)), spec.get("scale", 1)
    c, s = math.cos(yaw), math.sin(yaw)
    def world(x, z):
        return (spec['x'] + (x*c+z*s)*scale, spec['z'] + (z*c-x*s)*scale)
    def soil(x, z):
        return (land.height(*world(x,z))-spec['y'])/scale
    if tree:
        height = spec.get('height',24)
        labels = ['Wood','Bark','RootFlare']
        span = height*.085
    else:
        labels = ['Form_shell','Form_frame','Form_trim'] if stack else ['Outcrop']
        span = max(1, spec.get('height',28)*.14)
    for name in labels:
        if name not in k.groups:
            continue
        verts = {}
        def vertex(p):
            if p in verts:
                return verts[p]
            x, y, z = p
            if y > span:
                return p
            dy = soil(x,z)
            if tree:
                # Warp the collar, root fans and buried tips together. The crown stays rigid.
                y += dy * (1-min(1, max(0, y/span))**2)
                if name == 'RootFlare':
                    y -= max(0, .12*math.hypot(x,z) - .06*span)
            elif stack and name=='Form_frame':
                y += dy-.12
            elif y <= 1e-6:
                y = min(y, dy-.14)
            verts[p] = (x,y,z)
            return verts[p]
        previous, k.groups[name] = k.groups[name], []
        for tri, normal, color in previous:
            k.face(name,color,*map(vertex,tri))


def _strata(k, spec, rgb, w, d, h, stops, wall, rng):
    """Build beds in a tilted world datum. The same horizon crosses separate bluffs."""
    kind = spec["kind"]
    x0,y0,z0 = (spec.get(axis,0) for axis in 'xyz')
    scale, yaw = spec.get('scale',1), math.radians(spec.get('yaw',0))
    c, s = math.cos(yaw), math.sin(yaw)
    pitch = spec.get('bedPitch', 6.25)
    if not math.isfinite(pitch) or pitch <= 0:
        raise ValueError("bedPitch must be positive")
    if h*scale/pitch > 42:
        raise ValueError("Use a larger bedPitch for this outcrop")
    def datum(x, z):
        return .014*x + .023*z + .33*math.sin(.052*x+.035*z)
    bed = datum(x0,z0)
    first = math.floor((y0-bed)/pitch)
    phases = [rng.uniform(0,math.tau) for _ in range(3)]
    n = 52 if wall else 40
    shape = []
    for i in range(n):
        a = math.tau*i/n
        def power(v):
            return math.copysign(abs(v)**(.48 if wall else .76), v)
        u, v = power(math.cos(a)), power(math.sin(a))
        joint = .5+.5*math.cos(9*a+phases[1]+.4*math.sin(5*a))
        crust = 1+.075*math.sin(3*a+phases[0])+.056*math.cos(6*a+phases[1])-.088*joint**6
        crown = .03*math.sin(4*a+phases[2]) + .034*math.cos(5*u+phases[0]) - .07*joint**3
        if kind == "ridge":
            crown -= .24*abs(u)**2 + .08*math.sin(5*u+phases[2])
        elif kind == "cliff":
            crown -= .14*(1+u)*.5
        elif kind in ("mesa", "butte"):
            crown *= .33
        shape.append((u,v,crust,crown,joint))
    span = (sum(math.hypot((u-shape[i-1][0])*w/2,(v-shape[i-1][1])*d/2)
                for i,(u,v,*_) in enumerate(shape)))
    chain = [0]
    for i,(u,v,*_) in enumerate(shape[1:]):
        chain.append(chain[-1]+math.hypot((u-shape[i][0])*w/2,(v-shape[i][1])*d/2))
    def radius(t):
        for (a,r),(b,q) in zip(stops,stops[1:]):
            if t <= b:
                return r+(q-r)*(t-a)/(b-a)
        return stops[-1][1]
    horizons = [(0,1,.82)]
    for idx in range(first+1, first+2+math.ceil(h*scale/pitch)):
        t = (idx*pitch + bed - y0)/(h*scale)
        if not .035<t<.9:
            continue
        if t < .7*pitch/(h*scale):
            continue
        hard = .5 + .5*math.sin(idx*2.405)
        retreat = .034+.08*hard
        gap = pitch/(h*scale)
        horizons.extend([(t-gap*.48, 1-retreat, .83+.12*hard),
                         (t-gap*.15, 1-retreat*1.09, .73+.14*hard),
                         (t-gap*.09, 1+retreat*.15, .89+.10*hard),
                         (t, 1+retreat*.25, 1.12-.08*hard)])
    horizons.extend([(.94,.98,.89),(.977,1.018,.92),(1,.967,1.15)])
    last = None
    def face(color,tri,uv):
        k.face("Outcrop", color,*tri)
        k.uv['Outcrop'].extend(uv)
    def cap(p):
        return p[0]*scale/8,p[2]*scale/8
    for t, strength, tone in horizons:
        points = []
        r = radius(t)*strength
        for i,(u,v,crust,crown,joint) in enumerate(shape):
            variation = crust*(1+.019*math.sin(i*1.9+t*12+phases[1]))
            x = .5*w*u*((.91+.09*r) if wall else r)*variation
            z = .5*d*v*r*variation
            X,Z = x0 + (x*c+z*s)*scale, z0 + (z*c-x*s)*scale
            bend = (datum(X,Z)-bed)/scale
            # Limit bedding tilt on very broad, low outcrops and preserve ordered rings.
            blend = max(0, (t-.60)/.4)
            y = h*t + max(-.045*h,min(.045*h,bend))*min(1,t*5) + h*crown*blend
            points.append((x,y,z))
        for i in range(n):
            a,b = points[i-1],points[i]
            if last is None:
                tri = ((0,0,0),a,b)
                face(rgb,tri, list(map(cap,tri)))
            else:
                u,v = chain[i-1]*scale/8,(chain[i] if i else span)*scale/8
                def uv(p, along):
                    return along,-(y0+p[1]*scale)/8
                h0,l0 = uv(a,u),uv(last[i-1],u)
                h1,l1 = uv(b,v),uv(last[i],v)
                hue = tint(rgb, tone*(.99-.13*shape[i][4]**4+rng.uniform(-.025,.035)))
                face(hue,(last[i-1],a,b), (l0,h0,h1))
                face(hue,(last[i-1],b,last[i]),(l0,h1,l1))
        last = points
    for i in range(n):
        tri = ((0,h,0),last[i],last[i-1])
        face(tint(rgb,1.17),tri,list(map(cap,tri)))
    return k
