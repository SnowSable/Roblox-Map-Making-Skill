"""Galaxy brief, set dressing, walkable shelves and paired sky export."""

from math import tau, cos, sin
import pathlib
import math, re, json, random
import numpy as np
import shapely as sh
import galaxy_geo as geo, galaxy_sky as sky
from kit_geometry import Kit
from PIL import Image

LIGHTS = {
    "moon": ([0.56, 0.73, 1], [0.26, 0.3, 0.52], 2.7),
    "violet": ([0.92, 0.55, 1], [0.31, 0.24, 0.56], 2.65),
    "dawn": ([1, 0.72, 0.45], [0.29, 0.33, 0.55], 3.1),
    "crimson": ([1, 0.19, 0.1], [0.34, 0.12, 0.21], 2.4),
    "frozen": ([0.44, 0.92, 1], [0.19, 0.38, 0.56], 3),
    "dream": ([1, 0.71, 0.91], [0.41, 0.35, 0.64], 2.9),
    "void": ([0.55, 0.44, 1], [0.15, 0.14, 0.33], 1.9),
}
FX = {
    # palette, rate, life, size, velocity, gravity, spread
    "dust": ("96cdff", 7, 5, 0.16, 0.55, 0.1, 150),
    "shootingStar": ("d7edff", 0.34, 0.9, 0.43, 65, -4, 12),
    "meteor": ("ff834d", 1.5, 2, 0.74, 34, -10, 30),
    "fragment": ("a679dd", 1, 6, 0.64, 0.9, 0.1, 90),
    "fissure": ("ff5241", 6, 1, 0.31, 1, 2, 21),
    "waterfall": ("60dbff", 12, 2, 0.32, 6, -10, 9),
    "crystal": ("69ffff", 4, 2, 0.17, 1.8, 0.12, 35),
    "mist": ("7768cc", 2, 5, 9, 0.7, 0.15, 40),
    "aurora": ("45ffca", 3, 6, 6, 1, 0.4, 19),
    "vortex": ("bb71ff", 10, 3, 0.21, 1, 0.15, 20),
    "flare": ("ffb862", 5, 2, 1.2, 5, -2, 55),
    "lightning": ("bfadff", 0.26, 0.22, 6, 0.1, 0, 0),
    "firefly": ("86ffbb", 3, 4, 0.26, 0.82, 0.03, 120),
    "portal": ("ed9aff", 9, 2, 0.26, 2, 0.18, 40),
}
BIOMES = {
    "moon": ("9899ba", "474669", "bfc9ff", "ffffdd", "spire"),
    "asteroidbelt": ("61506b", "3b364e", "dd936b", "fff3c3", "spire"),
    "crystalgalaxy": ("4f4591", "34326e", "52faff", "ed9afa", "spire"),
    "alienplanet": ("448776", "354d68", "67ffc1", "ff72e9", "palm"),
    "nebula": ("8c56be", "39155a", "f44bcf", "72eeff", "spire"),
    "lavaplanet": ("672642", "361d41", "eb420d", "ffbb45", "spire"),
    "frozenplanet": ("9edcff", "465d9b", "59fcff", "d9ffff", "fir"),
    "blackhole": ("21183a", "100919", "fb813e", "ffd674", "spire"),
    "celestialparadise": ("329981", "384166", "7fe369", "fff3ab", "oak"),
    "cosmicvoid": ("21144a", "10082c", "6231db", "a388ff", "spire"),
}


def probe(path):
    # A sky crop gives colour and direction hints only. Never import reference pixels.
    with Image.open(path) as src:
        rgb = np.array(src.convert("RGB").resize((192, 108)), float)
    lum = rgb @ [0.21, 0.72, 0.07]
    y, x = np.where(lum >= np.percentile(lum, 82))
    slope = float(np.polyfit(x, y, 1)[0]) if np.ptp(x) > 5 else 0
    order = rgb.reshape(-1, 3)[np.argsort(lum.ravel())]
    return dict(
        tilt=round(-math.degrees(math.atan(slope)), 2),
        colors=[
            bytes(order[int((len(order) - 1) * v)].astype("uint8")).hex()
            for v in (0.02, 0.55, 0.94, 0.998)
        ],
    )


def prepare(b):
    if b.get("galaxy") is False:
        return b
    text = b.get("concept", "").lower()
    if (
        "galaxy" not in b
        and isinstance(b.get("zone"), dict)
        and any(
            "".join((k if isinstance(k, str) else k.get("theme", "")).lower().split())
            in BIOMES
            for k in b["zone"].get("biomes", [])
        )
    ):
        b = dict(b, galaxy={})
    if "galaxy" not in b:
        if not re.search(
            r"\b(galaxy|nebula|deep space|outer space|cosmic void|starfield)\b", text
        ) or re.search(r"\b(no|without|avoid) (a )?(galaxy|nebula|starfield)", text):
            return b
    c = b.get("galaxy", {})
    if c is True:
        c = {}
    if isinstance(c, str):
        c = {"style": c}
    if not isinstance(c, dict):
        raise ValueError("galaxy expects options or a style")
    c = dict(c)
    if "scope" not in c:
        c["scope"] = (
            "sky"
            if re.search(
                "sky only|skybox only|only (the )?sky|replace (the )?sky", text
            )
            else "environment"
            if "environment only" in text
            else "world"
        )
    if c["scope"] not in ("sky", "environment", "world"):
        raise ValueError("galaxy.scope")
    c.setdefault(
        "style",
        next(
            (
                style
                for key, style in [
                    ("black hole", "horizon"),
                    ("red galaxy", "crimson"),
                    ("castle", "fantasy"),
                    ("kingdom", "fantasy"),
                    ("blue", "astral"),
                    ("island", "paradise"),
                    ("deep space", "deep"),
                    ("pastel", "dream"),
                    *[(k, k) for k in sky.STYLES],
                ]
                if key in text
            ),
            "celestial",
        ),
    )
    if c["style"] not in sky.STYLES:
        raise ValueError("galaxy.style " + str(list(sky.STYLES)))
    c.setdefault("seed", b.get("seed", 7))
    c.setdefault(
        "light",
        {
            "crimson": "crimson",
            "fantasy": "moon",
            "paradise": "dawn",
            "deep": "void",
            "dream": "dream",
            "astral": "frozen",
            "horizon": "void",
            "alien": "frozen",
        }.get(c["style"], "violet"),
    )
    if c["light"] not in LIGHTS:
        raise ValueError("galaxy.light")
    lvl = {"high": 3, "auto": 2, "medium": 2, "low": 1, "slop": 1}[
        b.get("quality", "auto").removeprefix("stud")
    ]
    n = c.get("faceSize", [128, 512, 1024][lvl - 1])
    if n not in (64, 128, 256, 512, 1024):
        raise ValueError("galaxy.faceSize")
    c["faceSize"] = min(
        n, {"low_mobile": 256, "mobile": 512}.get(b.get("profile"), 1024)
    )
    if not 0 <= c.get("stars", 1) <= 4 or not 0 <= c.get("intensity", 1.23) <= 4:
        raise ValueError("galaxy stars/intensity 0..4")
    default_void = "zone" not in b and not any(
        b.get(k)
        for k in ("terrain", "instances", "roads", "water", "zone", "scatter", "routes")
    )
    c.setdefault("void", c["scope"] == "world" and (default_void or "islands" in c))
    if c["void"] and (
        c["scope"] != "world"
        or "zone" in b
        or b.get("roads")
        or b.get("water")
        or b.get("terrain", {}).get("heightmap")
    ):
        raise ValueError("void needs world scope and independent island surfaces")
    b = dict(b, galaxy=c)
    b.setdefault("concept", "Celestial landscape")
    if b.get("quality", "").endswith("slop"):
        c.setdefault("intensity", 1.7)
        c.setdefault("stars", 0.72)
    if "zone" in b:
        if not b["zone"].get("biomes") and c["scope"] == "world":
            seq = re.findall(
                r"asteroid belt|crystal galaxy|alien planet|lava planet|frozen planet|black hole|celestial paradise|cosmic void|moon|nebula",
                text,
            )
            if seq and "10" not in text:
                b["zone"] = dict(b["zone"], biomes=[k.replace(" ", "") for k in seq])
                return b
            b["zone"] = dict(
                b["zone"],
                biomes=list(BIOMES)
                if "10" in text
                else ["moon", "crystalgalaxy", "alienplanet", "nebula", "cosmicvoid"],
            )
        return b
    b.setdefault(
        "views",
        [dict(id="Vista", eye=[12, 19, 72], target=[0, 9, -18], fov=74, aspect=1.78)],
    )
    if c["void"]:
        c.setdefault("islands", [[0, 0, 46, 16], [0, 0, 0, 24], [0, 0, -53, 17]])
        c.setdefault("links", [[i, i + 1] for i in range(len(c["islands"]) - 1)])
        c.setdefault("bridgeWidth", 9)
        b.setdefault("terrain", dict(size=[210, 210], relief=0, erosion=0, segments=12))
        if any(
            not isinstance(pair, list)
            or len(pair) != 2
            or any(type(j) != int or not 0 <= j < len(c["islands"]) for j in pair)
            for pair in c["links"]
        ):
            raise ValueError("invalid galaxy island links")
        if "routes" not in b:
            b["routes"] = [
                dict(
                    id="Cross" + str(i),
                    kind="walk",
                    points=[c["islands"][j][:3] for j in pair],
                )
                for i, pair in enumerate(c["links"])
            ]
    return b


def level(b):
    return min(
        {"high": 3, "medium": 2, "auto": 2, "low": 1, "slop": 1}[
            b.get("quality", "auto").removeprefix("stud")
        ],
        {"low_mobile": 1, "mobile": 2}.get(b.get("profile"), 3),
    )


def dress(b):
    c = b.get("galaxy")
    if not c or c["scope"] != "world" or not c.get("dress", True):
        return []
    output = []
    rng = random.Random(c["seed"])
    style = c["style"]
    count = level(b)

    def put(kind, x, y, z, r, **kwargs):
        output.append(
            dict(
                id="Celestial%03d" % len(output),
                kind="cosmic",
                design=kind,
                x=x,
                y=y,
                z=z,
                radius=r,
                mounted=True,
                seed=rng.randrange(100000),
                **kwargs,
            )
        )

    if "course" in b:
        for i, e in enumerate(b["course"]["biomes"]):
            body = dict(
                moon="moon",
                asteroidbelt="asteroid",
                crystalgalaxy="crystal",
                alienplanet="earth",
                nebula="gas",
                lavaplanet="lava",
                frozenplanet="ice",
                blackhole="eclipse",
                celestialparadise="ringed",
                cosmicvoid="machine",
            ).get(e["theme"])
            if body:
                put(
                    body, (-1) ** i * (b["course"]["width"] * 0.6 + 29), 65, e["z1"], 15
                )
        return output
    body = c.get(
        "planet",
        {
            "fantasy": "moon",
            "shattered": "shattered",
            "horizon": "eclipse",
            "crimson": "lava",
            "astral": "ice",
        }.get(style, "ringed"),
    )
    if body:
        put(body, *c.get("planetAt", [-85, 41, -165, 34]), far=False)
    if count > 1 and body:
        put("moon", 51, 48, -204, 11)
    for j in range(count * 7):
        a = tau * (j + 0.35) / (count * 7)
        d = rng.uniform(95, 122)
        put(
            "asteroid",
            d * cos(a),
            rng.uniform(29, 48),
            d * sin(a),
            rng.uniform(0.95, 3.4),
            far=True,
        )
    if c["void"]:
        for j in range(count * 3):
            x = (-1) ** j * rng.uniform(53, 77)
            z = 17 - (j // 2) * 34 + rng.uniform(-2, 2)
            y = rng.uniform(-22, 16)
            r = rng.uniform(6, 12)
            put("island", x, y, z, r, far=True)
            put(
                ("spire", "shards", "ruin", "bloom", "spire", "observatory")[j % 6],
                x,
                y,
                z,
                r * 0.39,
                far=True,
            )
        for j, (x, y, z, r) in enumerate(c["islands"]):
            for i in range(count * 3):
                a = -0.91 + 1.82 * (i // 2) / max(1, (count * 3 - 1) // 2)
                if (
                    j == c.get("landmarkIsland", len(c["islands"]) - 1)
                    and i % 2 == 0
                    and a < 0.55
                    and c.get("landmark", True)
                ):
                    continue
                u = x + (-1) ** i * r * 0.72 * cos(a)
                v = z + r * 0.72 * sin(a)
                kind = rng.choice(
                    ("shards", "spire", "shards")
                    if style in ("shattered", "crimson", "horizon")
                    else ("shards", "bloom", "jelly", "willow", "mushroom")
                )
                put(
                    kind,
                    u,
                    y,
                    v,
                    r * rng.uniform(0.054, 0.089),
                    finish=rng.choice(["6affdf", "9581ff", "f57ce1"])
                    if style != "crimson"
                    else "ff4d26",
                )
            if (
                j == c.get("landmarkIsland", len(c["islands"]) - 1)
                and c.get("landmark", True)
                and r >= 14
            ):
                name = c.get("landmark", "citadel" if style == "fantasy" else "station")
                put(name, x + r * 0.49, y, z - r * 0.23, r * 0.26, solid=True)
    return sorted(output, key=lambda o: not o.get("solid", False))


def shelves(b, land, plan, need):
    c = b["galaxy"]
    a = c["islands"]
    if not 1 <= len(a) <= 64 or any(
        len(v) != 4 or not 4 <= v[3] <= 400 or not all(map(math.isfinite, v)) for v in a
    ):
        raise ValueError("1..64 finite [x,y,z,radius] islands with radius 4..400")
    ramps = []

    def height_at(x, z):
        pt = sh.Point(x, z)
        for ix, shape in enumerate(shapes[: len(a)]):
            if shape.covers(pt):
                return a[ix][1]
        for footprint, height in ramps:
            if footprint.covers(pt):
                return height(x, z)
        return h

    land.height = height_at
    h = a[0][1]
    land.field[:] = h
    k = Kit()
    stud = b.get("quality", "").startswith("stud")
    shapes = []
    for j, (x, y, z, r) in enumerate(a):
        area = geo.shelf(
            k,
            x,
            y,
            z,
            r,
            c["seed"] + j,
            stud,
            level(b),
            True,
            c.get("grass", c["style"] in ("paradise", "alien", "dream")),
        )
        k.groups["GroundIsland" + str(j)] = k.groups.pop("Ground")
        if any(area.intersects(s) for s in shapes):
            raise ValueError("Overlapping islands")
        shapes.append(area)
        if c.get("falls", c["style"] == "paradise") and level(b) > 1:
            # Narrow tapered streams curving out from an edge, with detached droplets below.
            q = sh.intersection(area.boundary, sh.LineString([(x, z), (x - 2 * r, z)]))
            for i in range(3):
                path = [
                    (q.x + 0.8, y + 0.09, z + i * 0.39),
                    (q.x - 0.6, y + 0.08, z + i * 0.39),
                    (q.x - 1.1, y - 0.52, z + i * 0.39),
                    (q.x - 1.42, y - r * 0.64, z + i * 0.39),
                    (q.x - 1.5, y - r * (1.6 + i * 0.14), z + i * 0.39),
                ]
                t = Kit()
                t.branch(
                    path,
                    [0.25, 0.25, 0.2, 0.12, 0.009],
                    5,
                    (83, 203, 255),
                    random.Random(i),
                )
                k.groups["StarFalls"].extend(t.groups["Wood"])
    width = c["bridgeWidth"]
    if width < need[0]:
        raise ValueError("bridgeWidth too narrow for roster")
    for i, (s, t) in enumerate(c["links"]):
        if s == t or not 0 <= s < len(a) or not 0 <= t < len(a):
            raise ValueError("invalid island link")
        x, y, z, r = a[s]
        u, end_y, v, R = a[t]
        d = math.hypot(u - x, v - z)
        dx, dz = (u - x) / d, (v - z) / d
        line = sh.LineString(
            [
                (x + dx * r * 0.52, z + dz * r * 0.52),
                (u - dx * R * 0.52, v - dz * R * 0.52),
            ]
        )
        bridge = line.buffer(width / 2, cap_style="flat")
        rise = end_y - y
        start = 1.07 * r
        stop = d - 1.07 * R
        if rise and (stop <= start or abs(rise) > (stop - start) * 0.4):
            raise ValueError(
                "Grade too steep. Move islands apart or reduce height difference."
            )

        def at(xx, zz, x=x, z=z, dx=dx, dz=dz, start=start, stop=stop, y=y, rise=rise):
            return y + rise * max(
                0,
                min(
                    1,
                    ((xx - x) * dx + (zz - z) * dz - start) / max(0.001, stop - start),
                ),
            )

        if any(
            bridge.intersects(poly)
            for ix, poly in enumerate(shapes[: len(a)])
            if ix not in (s, t)
        ):
            raise ValueError("Bridge crosses an unrelated island")
        for other, other_height in ramps:
            overlap = bridge.intersection(other)
            if not overlap.is_empty:
                pt = overlap.representative_point()
                if abs(other_height(pt.x, pt.y) - at(pt.x, pt.y)) > 0.01:
                    raise ValueError("Crossing bridge grades")
        ramps.append((bridge, at))
        shapes.append(bridge)
        stops = (
            [r * 0.52, start, stop, d - R * 0.52] if rise else [r * 0.52, d - R * 0.52]
        )
        for left, right in zip(stops, stops[1:]):

            def point(dist, offset, dy=0):
                xx = x + dx * dist + dz * offset
                zz = z + dz * dist - dx * offset
                return (xx, at(xx, zz) + dy, zz)

            w = width / 2
            poly = [point(left, -w), point(left, w), point(right, w), point(right, -w)]
            part = sh.Polygon([(px, pz) for px, _, pz in poly])
            for sign in (-1, 1):
                side = sign * w
                k.face(
                    "CosmicMetal",
                    (87, 99, 152),
                    point(left, side),
                    point(right, side),
                    point(right, side, -0.6),
                    point(left, side, -0.6),
                )
                k.face(
                    "Pulse",
                    (106, 225, 255),
                    point(left, side, 0.025),
                    point(right, side, 0.025),
                    point(right, side - sign * 0.16, 0.025),
                    point(left, side - sign * 0.16, 0.025),
                )
            k.face(
                "CosmicMetal",
                (87, 99, 152),
                *((xx, yy - 0.6, zz) for xx, yy, zz in poly),
            )
            for tri in sh.constrained_delaunay_triangles(
                part.difference(sh.union_all(shapes[:-1]))
            ).geoms:
                points = list(tri.exterior.coords)[:-1]
                if tri.exterior.is_ccw:
                    points.reverse()
                k.face(
                    "GroundBridge" + str(i),
                    (168, 174, 208),
                    *((xx, at(xx, zz), zz) for xx, zz in points),
                )
        if rise:
            for route in b.get("routes", []):
                if route["points"] == [a[s][:3], a[t][:3]]:
                    route["points"] = [
                        a[s][:3],
                        [x + dx * start, y, z + dz * start],
                        [x + dx * stop, end_y, z + dz * stop],
                        a[t][:3],
                    ]
    land.region = sh.union_all(shapes)
    if land.region.geom_type != "Polygon":
        raise ValueError("disconnected playable islands")
    spawn = c.get("spawn", a[0][:3])
    if abs(spawn[1] - height_at(spawn[0], spawn[2])) > 0.1 or not land.region.covers(
        sh.Point(spawn[0], spawn[2]).buffer(need[0] / 2)
    ):
        raise ValueError("spawn over void")
    plan["void"] = dict(
        spawn=spawn,
        fallY=c.get("fallY", min(v[1] for v in a) - 45),
        shelves=a,
        links=c["links"],
        bridgeWidth=width,
    )
    if plan["void"]["fallY"] >= min(v[1] for v in a):
        raise ValueError("fallY must be below islands")
    if level(b) > 1 and c.get("dress", True):
        details(k, b, land, shapes)
    return k


def details(k, b, land, shapes):
    """Scatter at shelf edges, leaving route corridors open. Batch by material."""
    c = b["galaxy"]
    rng = random.Random(c["seed"] + 81)
    stud = b.get("quality", "").startswith("stud")
    tier = level(b)
    warm = c["style"] in ("crimson", "shattered", "horizon")
    color = (252, 132, 74) if warm else (113, 243, 255)
    ground = (106, 89, 129) if warm else (69, 100, 151)

    def gem(x, y, z, r, h, role, tint):
        if stud:
            k.box(role, tint, (x, y + h / 2, z), (r * 1.6, h, r * 1.6))
        else:
            geo.lathe(
                k,
                role,
                tint,
                (x, y, z),
                [(0, r), (0.55 * h, 0.83 * r), (h, 0.05 * r)],
                5,
                0.18,
                rng.randrange(9999),
                rng.uniform(-0.29, 0.29),
            )

    for j, (x, y, z, r) in enumerate(c["islands"]):
        area = shapes[j]
        corridors = sh.union_all(
            [
                sh.LineString([(p[0], p[-1]) for p in route["points"]]).buffer(
                    max(4, c["bridgeWidth"] * 0.55)
                )
                for route in b.get("routes", [])
            ]
        )
        for _ in range(9 * tier):
            a = rng.uniform(0, tau)
            dist = r * rng.uniform(0.47, 0.92)
            u, v = x + dist * cos(a), z + dist * sin(a)
            if (
                not area.contains(sh.Point(u, v).buffer(1.35))
                or corridors.distance(sh.Point(u, v)) < 1.4
            ):
                continue
            s = min(r * 0.044, 1.1) * rng.uniform(0.39, 1.23)
            gem(u, y - 0.08, v, s, s * rng.uniform(0.57, 1.74), "Ore", ground)
            for i in range(tier * 2):
                t = i * 2.4
                xx = u + s * cos(t)
                zz = v + s * sin(t)
                gem(
                    xx,
                    y,
                    zz,
                    s * 0.19,
                    s * rng.uniform(0.36, 0.93),
                    "Reef",
                    rng.choice([(47, 167, 158), (84, 151, 203), (153, 98, 223)])
                    if not warm
                    else (129, 63, 86),
                )
                if i % 2 == 0:
                    gem(xx, y + s * 0.7, zz, 0.058, 0.125, "Pulse", color)
        if tier == 3:
            for _ in range(41):
                a = rng.uniform(0, tau)
                d = r * rng.uniform(0.45, 1.15)
                gem(
                    x + cos(a) * d,
                    y + rng.uniform(0.4, 6),
                    z + sin(a) * d,
                    0.034,
                    0.079,
                    "Pulse",
                    color,
                )
    for s, t in c["links"]:
        x, h, z, r = c["islands"][s]
        u, _, v, R = c["islands"][t]
        length = math.hypot(u - x, v - z)
        dx, dz = (u - x) / length, (v - z) / length
        W = c["bridgeWidth"] / 2
        for j in range(1, int(length / 3)):
            cx = x + dx * j * 3
            cz = z + dz * j * 3
            if min(j * 3, length - 3 * j) < 5:
                continue
            h = land.height(cx, cz)
            for sign in (-1, 1):

                def p(d, w):
                    xx, zz = cx + dx * d + dz * w * sign, cz + dz * d - dx * w * sign
                    return (xx, land.height(xx, zz) + 0.042, zz)

                k.face(
                    "Inlay",
                    (174, 150, 96),
                    p(0, 0.06),
                    p(0.085, 0.06),
                    p(0.46, W - 0.32),
                    p(0.37, W - 0.32),
                )
                if j % 2 or W < 4:
                    continue
                xx, _, zz = p(0, W - 0.16)
                k.box(
                    "CosmicMetal",
                    (163, 139, 107),
                    (xx, h + 0.48, zz),
                    (0.44, 0.96, 0.44),
                )
                gem(xx, h + 0.96, zz, 0.25, 0.59, "Pulse", color)


def export(b, look, out):
    c = b["galaxy"]
    folder = out / "Galaxy"
    metrics = sky.export(c, folder)
    sun, ambient, strength = LIGHTS[c["light"]]
    look.pop("clouds", None)
    if c["scope"] != "sky":
        look.pop("solar", None)
        look.update(
            sunColor=sun,
            sky=ambient,
            ambient=0.78,
            sun=strength,
            azimuth=235,
            altitude=32,
            softness=11,
            haze=0,
            exposure=0.16,
        )
        look.update(b.get("lighting", {}))
    effects = []
    tier = level(b)
    specs = c.get(
        "effects",
        [
            {"name": "dust", "at": [0, 4, 0]},
            {"name": "shootingStar", "at": [0, 62, -80]},
            {"name": "firefly", "at": [-10, 3, 3]},
        ],
    )
    if not isinstance(specs, list):
        raise ValueError("galaxy.effects needs a list")
    if c["scope"] != "sky":
        for spec in specs[: (1, 4, 12)[tier - 1]]:
            if isinstance(spec, str):
                spec = dict(name=spec)
            name = spec["name"]
            if name not in FX:
                raise ValueError("unknown galaxy effect " + name)
            color, rate, life, size, speed, gravity, spread = FX[name]
            if (
                len(spec.get("at", [0, 4, 0])) != 3
                or not all(math.isfinite(v) for v in spec.get("at", [0, 4, 0]))
                or not re.fullmatch("[0-9a-fA-F]{6}", spec.get("color", color))
            ):
                raise ValueError("Effect needs [x,y,z] and RRGGBB")
            effects.append(
                dict(
                    name=name,
                    at=spec.get("at", [0, 4, 0]),
                    color=list(bytes.fromhex(spec.get("color", color))),
                    rate=rate * tier / 3,
                    life=life,
                    size=size,
                    speed=speed,
                    gravity=gravity,
                    spread=spread,
                )
            )
    ids = c.get("ids", {})
    sprites = c.get("sprites", {})
    if not isinstance(sprites, dict) or any(
        k not in FX or not re.fullmatch("[1-9][0-9]*", str(v))
        for k, v in sprites.items()
    ):
        raise ValueError("galaxy.sprites must map effect names to image IDs")
    if ids and (
        set(ids) != set(sky.FACES)
        or any(not re.fullmatch("[1-9][0-9]*", str(v)) for v in ids.values())
    ):
        raise ValueError("Supply six positive sky image IDs")
    look["galaxy"] = dict(
        scope=c["scope"],
        style=c["style"],
        effects=effects,
        sprites={k: str(v) for k, v in sprites.items()},
        ids={k: str(v) for k, v in ids.items()},
        ambient=ambient,
        bloom=0.19 if tier > 1 else 0.08,
        light=c["light"],
        tint=sun,
    )
    metrics.update(
        skyMipMiB=round(6 * c["faceSize"] ** 2 * 4 * 4 / 3 / 1048576, 2),
        estimatedLiveParticles=round(sum(f["rate"] * f["life"] for f in effects)),
        skyIdsReady=bool(ids),
        faces={f: "Galaxy/" + f + ".png" for f in sky.FACES},
        settings=c,
    )
    (folder / "Sky.json").write_text(json.dumps(metrics, indent=2), "utf8")
    return metrics


def inputs(src, path):
    import map_vault

    cfg = src.get("galaxy")
    if isinstance(cfg, dict) and cfg.get("preset"):
        ref = cfg.pop("preset")
        if not ref.startswith("vault:Galaxy/Skyboxes/") or not ref.endswith(
            "/Sky.json"
        ):
            raise ValueError("use a Galaxy/Skyboxes preset")
        preset = json.loads(pathlib.Path(map_vault.resolve(ref)).read_bytes())
        cfg = src["galaxy"] = {**{k: preset[k] for k in ("style", "seed")}, **cfg}
    if isinstance(cfg, dict) and cfg.get("reference"):
        src["galaxy"] = {
            **probe(path.parent / map_vault.resolve(cfg.pop("reference"))),
            **cfg,
        }
    return src


if __name__ == "__main__":
    import argparse, visual_quality, world, map_vault

    parser = argparse.ArgumentParser(
        description="Generate a standalone galaxy environment without building a map"
    )
    parser.add_argument("brief")
    parser.add_argument("out", type=pathlib.Path)
    args = parser.parse_args()
    source = pathlib.Path(map_vault.resolve(args.brief))
    b = visual_quality.resolve_brief(json.loads(source.read_text("utf-8-sig")))
    b = prepare(inputs(b, source))
    if not b.get("galaxy") or b["galaxy"]["scope"] == "world":
        parser.error("Choose galaxy.scope sky or environment")
    args.out.mkdir(parents=True, exist_ok=False)
    look = {}
    export(b, look, args.out)
    world.module(args.out / "MapData.luau", dict(lighting=look))
