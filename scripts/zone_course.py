"""Deterministic +Z courses. Local mesh chunks and a continuous clear lane."""

import math, random, re
from kit_geometry import Kit, tint
import visual_quality as quality

# floor, cliff, leafy crown, highlight, signature plant
import galaxy
THEMES = {
    **galaxy.BIOMES,
    "meadow": ("65cb55", "b67740", "3eaa45", "ff593d", "oak"),
    "desert": ("f7ce73", "dd8345", "edac32", "fff4b2", "cactus"),
    "jungle": ("429e56", "916845", "188654", "fde047", "palm"),
    "cherry": ("9ac862", "925365", "ff93c9", "fff5ed", "oak"),
    "taiga": ("dcf4ff", "6f91ad", "397e81", "92dcff", "fir"),
    "crystal": ("43436f", "333456", "856adc", "62ffff", "spire"),
    "volcanic": ("69364a", "432537", "d74625", "ff9827", "spire"),
    "lagoon": ("53c7bd", "38758b", "149487", "ffdb68", "palm"),
    "autumn": ("bc994c", "844533", "e5662b", "ffd54c", "oak"),
    "tundra": ("c3e8ef", "5272a2", "72bcea", "f4fcff", "spire"),
}
ALIASES = {
    "plains": "meadow",
    "cherrygrove": "cherry",
    "snowytaiga": "taiga",
    "snow": "taiga",
    "cave": "crystal",
    "crystalcave": "crystal",
    "lava": "volcanic",
    "forest": "meadow",
    "beach": "lagoon",
}


def prepare(brief):
    if "zone" not in brief:
        return brief
    cfg = brief["zone"]
    if not isinstance(cfg, dict):
        raise ValueError("zone expects an options object")
    if (
        brief.get("roads")
        or brief.get("water")
        or brief.get("terrain", {}).get("heightmap")
    ):
        raise ValueError(
            "Use the zone floor and edge scenery instead of independent roads, water or heightmaps"
        )
    width = cfg.get("width", 120)
    interval = cfg.get("interval", 50)
    words = re.findall(r"[a-z]+", brief.get("concept", "").casefold())
    inferred = []
    for word in words:
        key = ALIASES.get(word, word)
        if key in THEMES and (not inferred or inferred[-1] != key):
            inferred.append(key)
    seq = cfg.get(
        "biomes", inferred or ["meadow", "desert", "jungle", "cherry", "taiga"]
    )
    if not isinstance(seq, list) or not 1 <= len(seq) <= 64:
        raise ValueError("use 1 to 64 biomes")
    if not 48 <= width <= 240 or not 10 <= interval <= 500:
        raise ValueError("zone width 48..240, interval 10..500")
    entries = []
    for i, item in enumerate(seq):
        spec = {"theme": item} if isinstance(item, str) else item
        key = "".join(spec["theme"].lower().replace("-", " ").split())
        key = ALIASES.get(key, key)
        if key not in THEMES:
            raise ValueError("Choose a zone theme from " + ", ".join(THEMES))
        length = spec.get("length", cfg.get("length", 220) + i * cfg.get("growth", 60))
        if not 48 <= length <= 4000:
            raise ValueError("zone length 48..4000")
        colors = [list(bytes.fromhex(c)) for c in spec.get("colors", THEMES[key][:4])]
        if len(colors) != 4 or any(len(c) != 3 for c in colors):
            raise ValueError("Provide four RRGGBB colors")
        entries.append(
            dict(
                id="Zone%02d" % (i + 1),
                name=spec.get("name", key.title()),
                theme=key,
                length=length,
                colors=colors,
            )
        )
    total = sum(e["length"] for e in entries)
    if total > 16000:
        raise ValueError("Split courses over 16000 studs into separate builds")
    start = -total / 2
    z = start
    for e in entries:
        e.update(z0=z, z1=z + e["length"], distance=z - start)
        z = e["z1"]
    data = dict(
        width=width,
        clearWidth=width * 0.7,
        start=start,
        finish=z,
        interval=interval,
        biomes=entries,
    )
    b = dict(brief, course=data, quality=brief.get("quality", "studmedium"))
    b["terrain"] = dict(
        size=[width + 250, total], relief=0, segments=12, erosion=0, roadLevel=0
    )
    b["routes"] = [r for r in b.get("routes", []) if r["id"] != "ZoneLane"] + [
        dict(
            id="ZoneLane",
            kind="clear",
            width=data["clearWidth"],
            height=120,
            points=[[0, 0, start], [0, 0, z]],
        )
    ]
    b.setdefault(
        "views",
        [
            dict(
                id="Course",
                eye=[-width * 0.14, width * 0.22, start + 3],
                target=[0, 9, start + width],
                fov=78,
                aspect=1.78,
            )
        ],
    )
    b.setdefault("concept", "Terraced biome distance course")
    if b.get("galaxy") and b["galaxy"].get("scope")!="sky":
        b.setdefault("lighting",{})
    b.setdefault(
        "lighting",
        dict(
            azimuth=135,
            altitude=49,
            sun=4.2,
            ambient=1.22,
            sky=[0.31, 0.75, 1],
            exposure=0.38,
        ),
    )
    if b["quality"] in quality.STUD_MODES:
        b.setdefault("studSpacing", 1.45)
    return b


def chunks(brief, plan):
    cfg = brief["course"]
    mode = brief["quality"]
    stud = mode in quality.STUD_MODES
    tier = quality.base(mode)
    level = {"high": 3, "medium": 2, "auto": 2, "low": 1, "slop": 1}[tier]
    side = cfg["width"] / 2
    for i, e in enumerate(cfg["biomes"]):
        count = math.ceil(e["length"] / 152)
        length = e["length"] / count
        for j in range(count):
            z0 = e["z0"] + length * j
            name = e["id"] + "_" + str(j)
            for sign, suffix in ((-1, "L"), (1, "R")):
                for t, (offset, w, h) in enumerate(((0, 23, 24), (23, 72, 36))):
                    plan["objects"].append(
                        dict(
                            id=name + suffix + str(t),
                            base=[sign * (side + offset + w / 2), 0, z0 + length / 2],
                            size=[w, h, length],
                            solid=True,
                            triangles=0,
                        )
                    )
            rng = random.Random(brief.get("seed", 7) + i * 10007 + j * 197)
            yield name, z0, geometry(cfg, e, z0, length, level, stud, rng)


def geometry(cfg, e, z0, L, level, stud, rng):
    k = Kit()
    floor, earth, leaf, accent = map(tuple, e["colors"])
    if level == 1:
        floor = tint(floor, 0.84)
    plant = THEMES[e["theme"]][4]
    side = cfg["width"] / 2

    def plane(role, c, x0, x1, z, u, y):
        k.face(role, c, (x0, y, z), (x0, y, u), (x1, y, u), (x1, y, z))

    def box(role, c, x, y, z, w, h, d):
        k.box(role, c, (x, y + h / 2, z), (w, h, d))

    # Profiles form rounded crowns on regular maps and crisp layers on stud maps.
    def shape(role, c, x, y, z, r, h, peak=False):
        if stud:
            n = level + 9 if peak else level + 2
            for j in range(n):
                span = (
                    2
                    * r
                    * (
                        (1 - 0.88 * j / n)
                        if peak
                        else (1 if j == 0 else 1 - 0.63 * (j / n) ** 2)
                    )
                )
                color = (
                    (222, 236, 249)
                    if peak
                    and (j / n >= 0.67 or e["theme"] in ("meadow", "taiga", "cherry"))
                    else tint(c, 0.86 + 0.28 * j / n)
                )
                box(role, color, x, y + h * j / n, z, span, h / n, span * 0.87)
                if peak:
                    box(
                        role,
                        tint(color, 0.93),
                        x + span * 0.11,
                        y + h * j / n,
                        z,
                        span * 0.46,
                        h / n,
                        span * 1.08,
                    )
            return
        sides = 4 + level * 2
        profile = (
            [(0, 1), (0.63, 0.41), (1, 0.025)]
            if peak
            else [(0, 0.45), (0.32, 1), (0.72, 0.89), (1, 0.32)]
        )
        last = None
        for n, (t, rad) in enumerate(profile):
            ring = [
                (
                    x + r * rad * math.cos(a * math.tau / sides),
                    y + t * h,
                    z + r * rad * math.sin(a * math.tau / sides),
                )
                for a in range(sides)
            ]
            if last:
                for j in range(sides):
                    k.face(
                        role,
                        (247, 250, 255)
                        if peak and t == 1
                        else tint(c, 0.77 + t * 0.32),
                        last[j - 1],
                        ring[j - 1],
                        ring[j],
                        last[j],
                    )
            else:
                k.face(role, c, *ring)
            last = ring
        k.face(role, c, *reversed(last))

    def tree(x, y, z, h, signature):
        s = h / 16
        bark = (115, 64, 36)
        foliage = tint(leaf, rng.uniform(0.9, 1.13))
        if signature == "cactus":
            color = (54, 176, 73)
            box("Plants", color, x, y, z, 2 * s, h, 2 * s)
            for sign in [-1, 1]:
                q = y + h * (0.34 if sign < 0 else 0.51)
                box("Plants", color, x + sign * 2.2 * s, q, z, 3 * s, 1.6 * s, 1.55 * s)
                box(
                    "Plants",
                    tint(color, 1.12),
                    x + sign * 3 * s,
                    q + 1.6 * s,
                    z,
                    1.45 * s,
                    h * 0.23,
                    1.55 * s,
                )
            if level > 1:
                box("Petals", (250, 73, 57), x, y + h, z, 1.5 * s, 0.8 * s, 1.5 * s)
            return
        if signature == "spire":
            for a in (0, -1, 1):
                shape(
                    "Geode",
                    foliage if a else accent,
                    x + a * s * 2.3,
                    y,
                    z + a * s,
                    1.9 * s,
                    h * (1 - abs(a) * 0.41),
                )
            return
        birch = e["theme"] == "meadow" and rng.random() < 0.26
        box(
            "Trunk", (245, 241, 218) if birch else bark, x, y, z, 2 * s, h * 0.65, 2 * s
        )
        if birch or level == 3:
            for t in (2, 5, 8):
                box(
                    "Trunk",
                    tint(bark, 0.63),
                    x,
                    y + s * t,
                    z,
                    2.04 * s,
                    0.65 * s,
                    2.04 * s,
                )
        if signature == "fir":
            for j in range(3):
                shape(
                    "Leaves",
                    foliage,
                    x,
                    y + h * (0.23 + 0.21 * j),
                    z,
                    (5 - j) * s,
                    5.5 * s,
                )
                shape(
                    "Frost",
                    (222, 245, 255),
                    x,
                    y + h * (0.49 + 0.21 * j),
                    z,
                    (3.6 - j) * s,
                    1.7 * s,
                )
        else:
            shape(
                "Leaves",
                foliage,
                x,
                y + h * 0.56,
                z,
                5.4 * s,
                h * (0.29 if signature == "palm" else 0.44),
            )
            if level > 1:
                for sign in [-1, 1]:
                    shape(
                        "Leaves",
                        tint(foliage, 1.1),
                        x + sign * s * 4,
                        y + h * 0.54,
                        z + sign * s * 1.75,
                        3 * s,
                        h * 0.21,
                    )
            if signature == "palm":
                for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    for j in range(2):
                        box(
                            "Leaves",
                            tint(foliage, 1.15 - 0.28 * j),
                            x + dx * (5 + 3 * j) * s,
                            y + h * (0.62 - j * 0.13),
                            z + dz * (5 + 3 * j) * s,
                            3.4 * s,
                            2.2 * s,
                            3.4 * s,
                        )

    cells = round(2 * side / (9 - level))
    rows = round(L / (9 - level))
    for a in range(cells):
        for b in range(rows):
            factor = (
                0.92
                + 0.109 * ((a + b) % 2)
                + 0.055 * math.sin(a * 0.54 + b * 0.38)
                + rng.uniform(-0.026, 0.026)
            )
            plane(
                "Ground",
                tint(floor, factor),
                -side + a * 2 * side / cells,
                -side + (a + 1) * 2 * side / cells,
                b * L / rows,
                (b + 1) * L / rows,
                0,
            )
    for sign in (-1, 1):
        for t, (offset, width, h) in enumerate(((0, 23, 24), (23, 72, 36))):
            x = sign * (side + offset + width / 2)
            box("Cliff", earth, x, 0, L / 2, width, h - 2, L)
            box("Rim", floor, x, h - 2, L / 2, width, 2, L)
            n = round(L / 5)
            for j in range(n):
                u = (j + 0.5) * L / n
                depth = rng.uniform(0.55, 4.8)
                box(
                    "Rim",
                    tint(floor, rng.uniform(0.88, 1.13)),
                    sign * (side + offset),
                    h - 2 - depth,
                    u,
                    0.32,
                    depth,
                    L / n,
                )
                for a in range(max(2, level)):
                    box(
                        "Strata",
                        tint(earth, rng.uniform(0.68, 1.34)),
                        sign * (side + offset - 0.09 - a * 0.017),
                        h - rng.uniform(7, 21)
                        if level == 1
                        else h - rng.uniform(7, 11) - a * 5,
                        u,
                        0.3,
                        rng.uniform(0.8, 2.6),
                        rng.uniform(1.1, 4.7),
                    )
            count = max(2, round(L / (28 - 3 * level)))
            for j in range(count):
                u = (j + 0.5 + rng.uniform(-0.14, 0.14)) * L / count
                tree(
                    sign * (side + offset + 11 + rng.uniform(-2, 2)),
                    h,
                    u,
                    rng.uniform(12, 22),
                    plant if plant != "cactus" or j % 2 else "oak",
                )
        n = math.ceil(L / 53)
        for j in range(n):
            u = (j + 0.5) * L / n
            rise = 3 * rng.randint(1, 4)
            box("Shelf", tint(floor, 0.86), sign * (side + 57), 36, u, 30, rise, L / n)
            shape(
                "Summit",
                earth if plant == "cactus" else tint(earth, 0.74),
                sign * (side + 74),
                36,
                u,
                min(22, L / n * 0.44),
                rng.uniform(33, 62),
                True,
            )
        count = max(2, round(L / (31 - level * 3)))
        for a in range(count):
            u = (a + 0.42 + 0.16 * (sign == 1)) * L / count
            tree(
                sign * (side - min(side * 0.126, 8)),
                0,
                u,
                min(side * 0.26, rng.uniform(12, 21)),
                plant,
            )
        for a in range(round(L * (level + 1) / 7)):
            x = sign * rng.uniform(side * 0.8, side - 2.1)
            z = rng.uniform(1.6, L - 1.6)
            s = rng.uniform(0.65, 1.17)
            if a % 5 == 1:
                stem = (61, 157, 45)
                box("Stem", stem, x, 0, z, 0.32, 2.9 * s, 0.32)
                for turn in (-1, 1):
                    box(
                        "Petals",
                        accent,
                        x + turn * 0.65 * s,
                        2.47 * s,
                        z,
                        0.65 * s,
                        0.79 * s,
                        0.61 * s,
                    )
                    box(
                        "Petals",
                        accent,
                        x,
                        (2.47 + turn * 0.63) * s,
                        z,
                        0.85 * s,
                        0.61 * s,
                        0.61 * s,
                    )
                    box("Leaves", stem, x + turn * 0.45, 1.11 * s, z, 0.88, 0.35, 0.32)
                box(
                    "Petals",
                    (255, 212, 57),
                    x,
                    2.47 * s,
                    z,
                    0.81 * s,
                    0.83 * s,
                    0.82 * s,
                )
            elif a % 4 == 0:
                plane(
                    "Fleck",
                    tint(earth, 1.21),
                    x - 1.25,
                    x + 1.25,
                    z - 1.3,
                    z + 1.3,
                    0.024 + a * 0.00003,
                )
                shape("Bush", leaf, x, 0, z, 1.73 * s, 1.8 * s)
            else:
                box("Stem", (249, 235, 197), x, 0, z, 0.47 * s, 1.26 * s, 0.47 * s)
                shape(
                    "Petals",
                    accent if a % 3 else (255, 188, 66),
                    x,
                    1.19 * s,
                    z,
                    1.04 * s,
                    0.86 * s,
                )
        # Broken soil patches, petal clusters and short tufts outside the launch line.
        for j in range(round(L * 0.58)):
            x = sign * rng.uniform(side * 0.37, side * 0.78)
            z = rng.uniform(1.4, L - 1.4)
            lift = 0.008 + (j % 31) * 0.00051
            c = (
                tint(earth, 1.15)
                if j % 4 == 0
                else tint(floor, rng.choice([0.72, 1.21]))
            )
            plane("Fleck", c, x - 1.45, x + 1.45, z - 0.9, z + 0.9, lift)
            plane("Fleck", c, x - 0.36, x + 1.86, z + 0.9, z + 1.23, lift)
            if abs(x) > side * 0.71 + 0.6:
                for d in (-0.34, 0.04, 0.42):
                    box(
                        "Tuft",
                        tint(leaf, 1.22),
                        x + d,
                        0,
                        z,
                        0.24,
                        rng.uniform(0.5, 1.4),
                        0.38,
                    )
        for j in range(round(L / 6)):
            x = sign * (side + rng.uniform(2, 19))
            z = rng.uniform(2, L - 2)
            box("Stem", (255, 239, 203), x, 24, z, 0.7, 2.2, 0.7)
            shape("Petals", accent, x, 26, z, 1.54, 1.21)
    if e["theme"] in galaxy.BIOMES:
        for sign in (-1,1):
            for j in range(level+1):
                x=sign*(side+13+4*j)
                shape("Satellite",tint(accent,.9),x,38+5*j,(j+.5)*L/(level+1),3+j,6+j)
            box("OrbitRail",accent,sign*(side-.5),.05,L/2,.78,.22,L)
    # Markings remain flush and non-solid. Intervals are measured from course start.
    step = cfg["interval"]
    pos = math.ceil((z0 - cfg["start"]) / step) * step + cfg["start"]
    while pos < z0 + L - 1e-6:
        plane(
            "Marker",
            (253, 253, 241),
            -side,
            side,
            pos - z0,
            min(L, pos - z0 + 0.51),
            0.036,
        )
        pos += step
    if abs(z0 - e["z0"]) < 0.001:
        plane("Boundary", accent, -side, side, 0, 1.24, 0.028)
    if abs(z0 + L - cfg["finish"]) < 0.001:
        plane("Boundary", accent, -side, side, L - 1.24, L, 0.028)
        plane("Marker", (255, 255, 255), -side, side, L - 0.52, L, 0.036)
    # Keep ground separate for Studio collision. Batch decorations in small
    # colour-preserving groups for streaming and importer triangle budgets.
    batch = 0
    for role in list(k.groups):
        if role == "Ground":
            continue
        faces = k.groups.pop(role)
        if (
            k.groups.get("Scenery" + str(batch))
            and len(k.groups["Scenery" + str(batch)]) + len(faces) > 8500
        ):
            batch += 1
        while faces:
            k.groups["Scenery" + str(batch)].extend(faces[:8500])
            faces = faces[8500:]
            if faces:
                batch += 1
    return k
