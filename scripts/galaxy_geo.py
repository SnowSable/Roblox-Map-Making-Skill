"""Editable cosmic props and closed geological shelves in Y-up studs."""

import math, random
from math import cos, sin, tau
import numpy as np
from kit_geometry import Kit, tint
from galaxy_sky import noise

PLANETS = (
    "ocean",
    "gas",
    "ringed",
    "ice",
    "lava",
    "crystal",
    "earth",
    "moon",
    "shattered",
    "machine",
    "eclipse",
    "sun",
)
BUILDINGS = ("citadel", "temple", "station", "observatory", "gateway", "ruin")
PLANTS = ("jelly", "mushroom", "willow", "lotus", "fern", "palm", "coral", "bloom")
TILES = {
    "astral_stone": (180, 173, 226, 174, 12),
    "void_obsidian": (120, 110, 166, 44, 138),
    "celestial_marble": (245, 234, 255, 90, 24),
    "galaxy_crystal": (152, 229, 255, 36, 88),
    "lunar_rock": (191, 189, 204, 223, 6),
    "meteorite": (148, 142, 176, 144, 132),
    "cosmic_sand": (219, 193, 237, 191, 2),
    "star_metal": (182, 186, 227, 84, 204),
    "nebula_glass": (161, 195, 240, 29, 67),
    "alien_moss": (144, 226, 179, 208, 5),
    "fractured_rock": (174, 140, 178, 172, 35),
    "astral_water": (78, 173, 252, 24, 91),
}
ROLES = {
    "Crust": "astral_stone",
    "Ore": "meteorite",
    "Bastion": "celestial_marble",
    "CosmicMetal": "star_metal",
    "Shard": "galaxy_crystal",
    "Basalt": "void_obsidian",
}


def tile(name, size, encode):
    # Sample a periodic torus, including the derivative used for tangent normals.
    y, x = np.mgrid[:size, :size] * tau / size
    f = noise(np.random.default_rng(83 + list(TILES).index(name)))
    a, b, c, r, m = TILES[name]
    scale = 1.7 if name in ("astral_water", "celestial_marble", "nebula_glass") else 4
    u, v, w = (3 + np.cos(y)) * np.cos(x), (3 + np.cos(y)) * np.sin(x), np.sin(y)
    h = sum(
        (f(u * s, v * s, w * s) - 0.5) * amp
        for s, amp in [(scale, 0.55), (9, 0.28), (37, 0.17), (98, 0.1)]
    )
    seam = np.exp(-abs(h + 0.14 * np.sin(2 * x + y)) * 85)
    if name in ("fractured_rock", "galaxy_crystal", "astral_stone", "celestial_marble"):
        h -= seam * 0.24
    col = np.array([a, b, c]) * (1 + h[:, :, None] * 0.75)
    if name in ("fractured_rock", "galaxy_crystal", "astral_stone"):
        col += seam[:, :, None] * [21, 75, 127]
    dx, dy = [np.roll(h, 1, i) - np.roll(h, -1, i) for i in (1, 0)]
    n = np.stack((dx, dy, np.full_like(dx, r / 360 + 0.21)), axis=2)
    return [
        encode(col),
        encode(127.5 * (1 + n / np.linalg.norm(n, axis=2, keepdims=True))),
        encode(
            np.stack((np.full_like(h, 255), r + h * 46, np.full_like(h, m)), axis=2)
        ),
    ]


def lathe(k, g, c, p, profile, n=12, rough=0, seed=7, lean=0):
    x, y, z = p
    rng = random.Random(seed)
    ridges = [1 + rng.uniform(-rough, rough) for _ in range(n)]
    prev = None
    for h, r in profile:
        row = []
        for j in range(n):
            a = tau * j / n
            s = r * ridges[j] * (1 + rng.uniform(-rough * 0.32, rough * 0.32))
            row.append((x + s * cos(a) + lean * h, y + h, z + s * sin(a)))
        if prev:
            for j in range(n):
                k.face(
                    g,
                    tint(c, 0.92 + 0.08 * sin(j * 5.4)),
                    prev[j - 1],
                    row[j - 1],
                    row[j],
                    prev[j],
                )
        else:
            k.face(g, c, *row)
        prev = row
    k.face(g, c, *reversed(row))


def world_texture(kind, seed, width):
    from materials import encode

    rng = np.random.default_rng(seed)
    n = noise(rng)
    b, a = np.mgrid[: width // 2, :width]
    b = (0.5 - (b + 0.5) * 2 / width) * math.pi
    a = a * tau / width
    x, y, z = np.cos(a) * np.cos(b), np.sin(b), np.sin(a) * np.cos(b)
    f = sum(
        (n(x * s + 10, y * s + 17, z * s + 5) - 0.5) * amp
        for s, amp in [(3, 1), (8, 0.5), (19, 0.32), (40, 0.16), (95, 0.12)]
    )
    pair = {
        "earth": ("133373", "7fb674"),
        "ocean": ("072980", "4ddbe0"),
        "ice": ("20609f", "daffff"),
        "gas": ("914334", "ffc77c"),
        "ringed": ("251760", "eca7eb"),
        "moon": ("423d60", "dee6ff"),
        "crystal": ("181346", "5eeaea"),
        "shattered": ("220e24", "ff9444"),
        "lava": ("250c23", "ff5416"),
        "machine": ("0d1431", "86dcff"),
        "sun": ("ff5919", "fff990"),
        "eclipse": ("050317", "180e28"),
    }
    lo, hi = [np.array(list(bytes.fromhex(c))) for c in pair[kind]]
    t = np.clip(f + 0.5, 0, 1)
    if kind in ("gas", "ringed"):
        t = (
            0.5
            + 0.22 * np.sin(25 * y + 3 * f)
            + 0.11 * np.sin(97 * y + f * 5)
            + 0.32 * f
        )
    if kind in ("lava", "shattered"):
        t = np.exp(-abs(f) * 20) + 0.12 * t
    if kind == "earth":
        t = np.clip(8 * f + 0.35, 0, 1)
    if kind == "machine":
        t = 0.15 * t + 0.77 * ((np.cos(24 * a) > 0.978) | (np.cos(26 * b) > 0.981))
    if kind == "crystal":
        t = np.round(t * 5) / 5
    if kind == "moon":
        for i in range(44):
            u, v = rng.uniform(0, tau), rng.uniform(-1.1, 1.1)
            d = np.sqrt(
                (x - cos(u) * cos(v)) ** 2
                + (z - sin(u) * cos(v)) ** 2
                + (y - sin(v)) ** 2
            ) / rng.uniform(0.03, 0.19)
            t += 0.19 * np.exp(-(((d - 1) * 8) ** 2)) - 0.19 * np.exp(-d * d * 2)
    rgb = lo + (hi - lo) * t[:, :, None]
    if kind in ("earth", "ice", "ocean"):
        rgb += (
            np.clip((n(x * 7, y * 12, z * 7) + f * 0.48 - 0.57) * 2, 0, 1)[:, :, None]
            * 151
        )
    if kind != "sun":
        # Local incidence bakes a cool limb and a shaded hemisphere for low-light imports.
        key = np.clip(-0.68 * x + 0.56 * y + 0.35 * z + 0.16, 0, 1)
        limb = np.exp(-np.abs(z) * 6) * np.clip(1.2 - 0.42 * x + 0.23 * y, 0, 1.6)
        rgb = rgb * (0.36 + 0.72 * key[:, :, None]) + limb[:, :, None] * [104, 154, 235]
    return encode(rgb)


def planet(k, kind, r, level, seed, stud):
    n = (12, 28, 48)[level - 1]
    if stud:
        steps = 4 + level * 2
        for j in range(steps):
            v = (j + 0.5) / steps * 2 - 1
            s = r * math.sqrt(1 - v * v)
            c = (255, 107, 49) if kind in ("sun", "lava", "gas") else (112, 158, 253)
            k.box(
                "Planet",
                tint(c, 1 - 0.27 * abs(v) + 0.13 * cos(19 * v)),
                (0, v * r, 0),
                (s * 1.85, r * 2 / steps, 1.85 * s),
            )
    else:
        role = "Orb" + kind.title()
        m = n // 2
        k.textures[role] = world_texture(kind, seed, (128, 256, 512)[level - 1])

        def point(i, j):
            a = i * tau / n
            b = math.pi * (j / m - 0.5)
            return (r * cos(a) * cos(b), r * sin(b), r * sin(a) * cos(b))

        for i in range(n):
            for j in range(m):
                A, B, C, D = (i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j)
                for tri in (
                    [(A, B, C)]
                    if j == 0
                    else [(A, C, D)]
                    if j == m - 1
                    else [(A, B, C), (A, C, D)]
                ):
                    k.face(role, (255, 255, 255), *(point(*p) for p in tri))
                    k.uv[role].extend((u / n, 1 - v / m) for u, v in tri)
    if kind in ("ringed", "machine", "eclipse", "shattered"):
        for j in range(level + 1):
            for i in range(n):
                if kind == "shattered" and (i * 3 + j) % 7 < 2:
                    continue

                def pt(a, t):
                    return (
                        r * t * cos(a),
                        r * t * (0.28 * cos(a) + 0.19 * sin(a)),
                        r * t * sin(a),
                    )

                a, b = tau * i / n, tau * (i + 1) / n
                u = 1.23 + j * 0.16
                v = u + (0.105 if j % 2 == 0 else 0.045)
                k.face(
                    "Orbit",
                    tint((207, 159, 247), 1 - 0.1 * j),
                    pt(a, u),
                    pt(b, u),
                    pt(b, v),
                    pt(a, v),
                )


def shelf(k, x, y, z, r, seed, stud, level, play=False, green=True):
    import shapely as sh

    rng = random.Random(seed)
    c = (96, 201, 138) if green else (150, 143, 203)
    role = "Ground" if play else "CrustTop"
    if stud:
        k.box(role, c, (x, y - 0.5, z), (2 * r, 1, 2 * r))
        for i in range(2 + level):
            s = r * (1.86 - 1.5 * i / (1 + level))
            h = r * 0.84 / (2 + level)
            k.box(
                "Crust",
                (85 + 7 * i, 67 + 7 * i, 124),
                (x + 0.06 * r * sin(i), y - 1 - h * (i + 0.5), z),
                (s, h, s),
            )
        return sh.box(x - r, z - r, x + r, z + r)
    n = 8 + level * 6
    edge = [r * rng.uniform(0.87, 1.05) for _ in range(n)]
    last = None
    for t, w in [
        (0, 1),
        (-0.06, 1.02),
        (-0.17, 0.97),
        (-0.29, 0.88),
        (-0.33, 0.92),
        (-0.59, 0.59),
        (-0.9, 0.19),
        (-1.08, 0.03),
    ]:
        if level == 1 and t in (-0.06, -0.29, -0.33, -0.59):
            continue
        ring = [
            (
                x + cos(tau * j / n) * s * w + t * r * 0.15,
                y + r * t * (1 + rng.uniform(-0.12, 0.12)),
                z + sin(tau * j / n) * s * w,
            )
            for j, s in enumerate(edge)
        ]
        if last is None:
            area = sh.Polygon([(a, b) for a, _, b in ring])
            for j in range(n):
                k.face(role, c, (x, y, z), ring[j], ring[j - 1])
        else:
            for j in range(n):
                k.face(
                    "Crust",
                    tint((111, 94, 151), rng.uniform(0.71, 1.18) * (1 + t * 0.41)),
                    last[j - 1],
                    last[j],
                    ring[j],
                    ring[j - 1],
                )
        last = ring
    k.face("Crust", (49, 44, 80), *last)
    for j in range(level * 3):
        a = tau * j / (level * 3)
        lathe(
            k,
            "Basalt",
            (96, 88, 140),
            (x + cos(a) * r * 0.52, y - r * 0.44, z + sin(a) * r * 0.52),
            [
                (-r * rng.uniform(0.35, 0.82), r * 0.006),
                (0, r * 0.22),
                (r * 0.24, r * 0.15),
            ],
            6,
            0.24,
            seed + j,
        )
    return area


def mesh(o, level=2, stud=False):
    k = Kit()
    kind = o["design"]
    seed = o.get("seed", 7)
    r = float(o.get("radius", 4))
    if not 0.1 <= r <= 800:
        raise ValueError("cosmic radius .1..800")
    rng = random.Random(seed)
    accent = tuple(bytes.fromhex(o.get("finish", "56eaff")))

    def form(g, c, x, y, z, profile, rough=0, lean=0, n=None):
        if stud:
            for (a, w), (b, l) in zip(profile, profile[1:]):
                if b <= a:
                    continue
                k.box(
                    g,
                    c,
                    (x + (a + b) * lean / 2, y + (a + b) / 2, z),
                    (w + l, b - a, w + l),
                )
        else:
            lathe(k, g, c, (x, y, z), profile, n or (5 + level * 3), rough, seed, lean)

    if kind in PLANETS:
        planet(k, kind, r, level, seed, stud)
    elif kind == "island":
        shelf(k, 0, 0, 0, r, seed, stud, level, green=seed % 3 != 0)
    elif kind in ("asteroid", "spire", "shards"):
        for i in range(1 if kind == "asteroid" else level * 2 + 1):
            s = r * (1 if i == 0 else rng.uniform(0.22, 0.64))
            x, z = (0, 0) if not i else (cos(i * 2.4) * r, sin(i * 2.4) * r)
            if kind == "asteroid":
                form(
                    "Ore",
                    (152, 136, 168),
                    0,
                    -s * 0.69,
                    0,
                    [(0, s * 0.54), (0.42 * s, s), (s, s * 0.88), (1.46 * s, s * 0.4)],
                    0.31,
                    0.17,
                    5 + level * 2,
                )
            else:
                h = s * (3.7 if kind == "spire" else 2.4)
                form(
                    "Basalt" if kind == "spire" else "Shard",
                    accent if kind == "shards" else (78, 71, 111),
                    x,
                    0,
                    z,
                    [
                        (0, s * 0.67),
                        (0.34 * h, s * 0.53),
                        (0.78 * h, s * 0.32),
                        (h, s * 0.018),
                    ],
                    0.22,
                    rng.uniform(-0.24, 0.24),
                    6,
                )
                if kind == "shards":
                    form(
                        "Pulse",
                        accent,
                        x,
                        0.03,
                        z,
                        [(0, s * 0.71), (0.13 * s, s * 0.63)],
                    )
    elif kind in PLANTS:
        i = PLANTS.index(kind)
        h = r * (0.5 + (0.85 if i in (0, 1, 2, 5) else 0.12))
        form(
            "Stem",
            (50, 84, 109),
            0,
            0,
            0,
            [(0, 0.14 * r), (0.64 * h, 0.074 * r), (h, 0.095 * r)],
        )
        for j in range(4 + level * 2):
            a = j * 2.4
            s = r * rng.uniform(0.55, 1)
            x, z = 0.47 * s * cos(a), 0.47 * s * sin(a)
            if i in (0, 1):
                if j == 0:
                    form(
                        "Pulse" if i == 0 else "Canopy",
                        accent,
                        0,
                        h,
                        0,
                        [(0, r * 0.85), (0.24 * r, 0.72 * r), (0.48 * r, 0.21 * r)],
                    )
                if i == 1:
                    break
                form(
                    "Pulse",
                    accent,
                    x,
                    h - s * 0.6,
                    z,
                    [(0, r * 0.013), (s * 0.6, r * 0.01)],
                )
            elif i in (2, 5):
                form(
                    "Canopy",
                    tint(accent, 0.67),
                    x,
                    h * 0.92,
                    z,
                    [(0, s * 0.37), (0.23 * s, s * 0.49), (0.49 * s, 0.14 * s)],
                )
                if i == 2:
                    form(
                        "Pulse",
                        accent,
                        x * 1.39,
                        h - s * 0.8,
                        z,
                        [(0, r * 0.018), (s * 0.84, r * 0.029)],
                    )
            else:
                height = (0.75, 1, 1, 1.14, 0.6, 1, 1.48, 0.83)[i]
                form(
                    "Canopy",
                    tint(accent, 0.56),
                    x * 0.6,
                    0,
                    z * 0.6,
                    [(0, r * 0.105), (s * 0.4, 0.16 * r), (s * height, 0.018 * r)],
                    0.11,
                    x / r,
                )
                if i in (3, 7):
                    form(
                        "Pulse",
                        accent,
                        x * 0.5,
                        s * 0.55,
                        z * 0.5,
                        [(0, r * 0.11), (s * 0.25, r * 0.018)],
                        0,
                        x * 0.65 / r,
                    )
            form(
                "Pulse",
                accent,
                x,
                s * 0.8 if i not in (2, 5, 0) else h * 1.11,
                z,
                [(0, 0.056 * r), (0.09 * r, 0.025 * r)],
            )
    elif kind in BUILDINGS:
        stone, metal = (205, 197, 227), (232, 167, 90)
        if kind == "gateway":
            for side in (-1, 1):
                form(
                    "Bastion", stone, side * r, 0, 0, [(0, 0.22 * r), (2 * r, 0.15 * r)]
                )
            k.box("CosmicMetal", metal, (0, 2 * r, 0), (2.6 * r, 0.27 * r, 0.37 * r))
            k.box("Pulse", accent, (0, 1.85 * r, 0), (2.47 * r, 0.055 * r, 0.38 * r))
        else:
            towers = {
                "citadel": 6,
                "station": 3,
                "observatory": 1,
                "temple": 4,
                "ruin": 5,
            }[kind]
            for i in range(towers):
                a = i * tau / max(1, towers - 1)
                x, z = (0, 0) if i == 0 else (r * cos(a), r * sin(a))
                s = r * (0.76 if i == 0 else 0.28)
                h = r * (2.75 if i == 0 else rng.uniform(0.75, 1.9))
                if kind in ("station", "observatory"):
                    h *= 0.37
                if kind == "ruin":
                    h *= rng.uniform(0.31, 0.79)
                form(
                    "Bastion",
                    stone,
                    x,
                    0,
                    z,
                    [(0, s * 1.21), (0.14 * h, s), (0.92 * h, s * 0.89), (h, s)],
                )
                for j in range(1 + level):
                    t = h * (0.23 + 0.68 * j / level)
                    form(
                        "CosmicMetal",
                        metal,
                        x,
                        t,
                        z,
                        [(0, 1.045 * s), (0.055 * s, s * 1.05)],
                    )
                    form(
                        "Pulse",
                        accent,
                        x,
                        t + 0.058 * s,
                        z,
                        [(0, s * 1.02), (0.109 * s, s * 1.02)],
                    )
                if kind != "ruin":
                    dome = kind in ("station", "observatory")
                    profile = (
                        [
                            (0, 1.16 * s),
                            (0.32 * s, s),
                            (0.66 * s, 0.74 * s),
                            (0.89 * s, 0.31 * s),
                        ]
                        if dome
                        else [(0, 1.26 * s), (s * 0.22, s * 0.91), (1.6 * s, 0.065 * s)]
                    )
                    form("Basalt", (74, 104, 178), x, h, z, profile)
                    form(
                        "Pulse",
                        accent,
                        x,
                        h + profile[-1][0],
                        z,
                        [(0, s * 0.13), (s * 0.33, 0.025 * s)],
                    )
                if level > 1:
                    for j in range(8):
                        a = j * tau / 8
                        k.box(
                            "Pulse",
                            accent,
                            (x + cos(a) * s * 0.95, 0.65 * h, z + sin(a) * s * 0.95),
                            (0.113 * s, 0.26 * h, 0.113 * s),
                        )
    else:
        raise ValueError("Unknown cosmic design " + kind)
    if kind in BUILDINGS and level > 1:
        k.lights = [
            dict(
                at=[0, r, r * 1.22],
                color=[v / 255 for v in accent],
                brightness=1.4,
                power=175,
                range=12,
                priority=1,
            )
        ]
    return k
