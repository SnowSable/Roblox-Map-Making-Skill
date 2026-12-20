"""Seeded multi-stem shrubs and clipped, terrain-following hedges."""

import random
from math import pi, tau, cos, sin, sqrt, ceil
from functools import lru_cache
from kit_geometry import Kit, add, mul, cross, unit, tint, radial, UP
import botanical, hedges, map_vault

KINDS = {"bush", "shrub", "hedge", "topiary"}
# Width/height, atlas, leaf tint, growth habit
TYPES = {
    "woodland": (1.42, "woodland", (173, 189, 149), "round"),
    "broadleaf": (1.55, "garden", (227, 219, 146), "round"),
    "boxwood": (1, "garden", (187, 203, 120), "clip"),
    "conifer": (0.76, "pine", (154, 187, 149), "spire"),
    "juniper": (1.96, "pine", (161, 214, 196), "spread"),
    "wild": (1.34, "woodland", (188, 225, 143), "loose"),
    "tropical": (1.32, "garden", (134, 236, 169), "spread"),
    "autumn": (1.45, "golden", (255, 180, 112), "round"),
    "snow": (1.06, "pine", (219, 242, 255), "spire"),
    "dead": (1.45, None, (115, 85, 64), "loose"),
    "desert": (1.75, "woodland", (252, 191, 125), "loose"),
    "thorn": (1.34, "woodland", (160, 148, 113), "loose"),
    "corrupted": (1.47, "pine", (178, 95, 212), "spire"),
    "fantasy": (1.6, "garden", (148, 218, 255), "round"),
    "berry": (1.2, "woodland", (184, 217, 159), "round"),
    "overgrown": (1.45, "garden", (185, 199, 130), "loose"),
}
BLOOMS = {
    "rose": (232, 48, 74),
    "hydrangea": (151, 155, 255),
    "azalea": (255, 100, 172),
    "flowering": (255, 236, 205),
    "berry": (191, 27, 58),
}
for key in BLOOMS:
    TYPES.setdefault(key, (1.42, "garden", (149, 196, 131), "round"))


def choose(o, mood=""):
    default = "boxwood" if o["kind"] in ("topiary", "hedge") else "woodland"
    if "species" in o:
        return o["species"]
    text = " ".join(str(o.get(k, "")) for k in ("biome", "season", "theme", "zone")).lower()
    if o["kind"] in ("hedge", "topiary") and "overgrown" not in text:
        return default
    if mood == "evil" and not o.get("protected"):
        return "corrupted"
    for term, name in [
        ("winter", "snow"),
        ("fall", "autumn"),
        ("mountain", "juniper"),
        ("japan", "azalea"),
        ("shrine", "azalea"),
        ("abandoned", "overgrown"),
        ("garden", "boxwood"),
        ("tropic", "tropical"),
        *[(key, key) for key in TYPES],
    ]:
        if term in text:
            return name
    return default


@lru_cache(None)
def generated(name):
    return botanical.atlas(TYPES[name][1], {"snow": "snowpine", "autumn": "autumn"}.get(name))


def make(o, tier="high", ground=lambda x, z: 0):
    rng = random.Random(o.get("seed", 7))
    k = Kit()
    name = choose(o)
    if name not in TYPES:
        raise ValueError("unknown shrub species " + str(name))
    aspect, atlas, color, habit = TYPES[name]
    hedge = o["kind"] == "hedge"
    h = o.get("height", 2.5 if hedge else 2.05)
    w = o.get("width", 1.65 if hedge else h * aspect)
    density = o.get("density", 1)
    if not (0.1 <= w <= 100 and 0.1 <= h <= 100 and 0.05 <= density <= 4):
        raise ValueError("check shrub width, height and density")
    flat = tier in ("low", "slop")
    high = tier in ("high", "hero")
    far = tier == "far"
    if atlas and not flat:
        p = map_vault.optional("Bushes/Textures/" + name + "_color.png")
        k.textures["Foliage"] = p.read_bytes() if p else generated(name)
        if high:
            k.atlas_name = name
    base = (93, 249, 43) if tier == "slop" else tint(color, 0.49) if not atlas else (54, 119, 52)

    def spray(a, b, size, gain, clip=lambda p: p):
        axis = unit(add(b, mul(a, -1)))
        side = unit(cross(axis, UP if abs(axis[1]) < 0.94 else (1, 0, 0)))
        rot = rng.random() * pi
        side = add(mul(side, cos(rot)), mul(cross(axis, side), sin(rot)))
        ridge = mul(cross(axis, side), size * 0.14)
        tile = rng.randrange(4)
        u = 0.25 + (tile % 2) * 0.5
        v = 0.498 + (tile // 2) * 0.5
        shade = tint(color, gain)
        for sign in [-1, 1]:
            e = add(mul(side, sign * size * 0.5), ridge)
            ps = [clip(p) for p in (a, add(a, e), add(b, e), b)]
            # Skip degenerate triangles on clipped edges.
            coords = [(u, v), (u + 0.245 * sign, v), (u + 0.245 * sign, v - 0.494), (u, v - 0.494)]
            for ids in [(0, 1, 2), (0, 2, 3)]:
                try:
                    k.face("Foliage", shade, *(ps[i] for i in ids))
                except ZeroDivisionError:
                    continue
                k.uv["Foliage"].extend(coords[i] for i in ids)

    if hedge:
        if not atlas and not flat:
            raise ValueError("use dead bushes for exposed branch rows")
        k.hedge = []
        for x, z, dx, dz, L, y0, y1 in hedges.runs(o, ground):
            k.hedge.append((x, z, dx, dz, L, y0, y1, w, h))

            def at(p):
                a, b, c = p
                return (x + a * dx - c * dz, b + y0 + (y1 - y0) * a / L, z + a * dz + c * dx)

            def clip(p):
                a, b, c = p
                margin = 0.16 if name == "overgrown" else 0.016
                return at(
                    (
                        min(L + 0.062, max(-0.062, a)),
                        max(0, min(h + margin, b)),
                        max(-w / 2 - margin, min(w / 2 + margin, c)),
                    )
                )

            if flat or not atlas:
                pts = [at((L * (i & 1), h * ((i >> 1) & 1), w * ((i >> 2) - 0.5))) for i in range(8)]
                for ids in (
                    (0, 2, 3, 1),
                    (4, 5, 7, 6),
                    (0, 4, 6, 2),
                    (1, 3, 7, 5),
                    (0, 1, 5, 4),
                    (2, 6, 7, 3),
                ):
                    k.face("Hedge", base, *(pts[i] for i in ids))
                continue
            # Fill the crown and then grow outward to all four sides and the clipped top.
            n = ceil(L * (2 * h + w) * density * (25 if high else 4 if far else 11))
            size = min(h, w) * (0.42 if high else 0.83 if far else 0.58)
            for i in range(n):
                a = rng.random() * L
                b = rng.uniform(0.07, 0.99) * h
                c = rng.uniform(-0.49, 0.49) * w
                sign = rng.choice([-1, 1])
                t = i % 10
                if t < 5:
                    c = sign * w * 0.47
                elif t < 7:
                    b = h * 0.98
                elif t == 7:
                    a = 0.02 * L if sign < 0 else 0.98 * L
                root = (a + rng.uniform(-0.18, 0.18) * size, max(0.01, b - size * 0.7), c * 0.48)
                spray(root, (a, b, c), size, 0.56 + 0.5 * b / h, clip)
            if high:
                for j in range(ceil(11 * L)):
                    a = rng.uniform(0.02, 0.98) * L
                    spray(
                        (a, h * 0.78, 0), (a, h * 1.005, rng.uniform(-0.5, 0.5) * w), 0.38 * w, 1.1, clip
                    )
            if high:
                k.branch(
                    [at((L / 2, 0, 0)), at((L / 2, h * 0.52, 0)), at((L * 0.8, h * 0.81, 0))],
                    [0.05, 0.027, 0.009],
                    4,
                    (84, 63, 42),
                    rng,
                )
        if not k.hedge:
            raise ValueError("hedge entirely removed by gaps")
        return k
    if flat:
        from pieces import dome

        dome(k, "Crown", base, (0, 0, 0), w / 2, h, 9, 5)
        return k
    # Interlace short, dark sprays throughout the interior, independent of the outer branches.
    if atlas:
        fill = random.Random(str(o.get("seed", 7)) + "heart")
        dense = habit != "loose"
        inner = round((245 if high else 87 if not far else 23) * density * (1 if dense else 0.62))
        for j in range(inner):
            t = fill.uniform(-0.84, 0.79)
            a = j * 2.39996
            r = w * 0.415 * sqrt(1 - t * t) * sqrt(fill.random())
            if habit == "spire":
                r *= 1 - 0.48 * t
            b = radial(a, r, h * (0.49 + 0.42 * t))
            u = fill.uniform(-1.2, 1.2) + a
            a0 = radial(u, r * 0.46, h * (0.31 + 0.29 * t))
            spray(a0, b, min(w, h) * (0.35 if high else 0.47) * fill.uniform(0.85, 1.24), 0.62 + 0.21 * t)
    count = round({"hero": 970, "high": 490, "medium": 170, "far": 46}.get(tier, 330) * density)
    if habit == "loose":
        count = round(count * 0.57)
    stems = 10 if high else 6 if not far else 4
    for i in range(stems):
        a = i * 2.39996
        r = w * 0.5
        root = radial(a, r * 0.12, -0.02)
        joint = radial(a, r * 0.29, h * 0.28)
        tip = radial(a, r * 0.55, h * rng.uniform(0.53, 0.8))
        if not far or not atlas:
            k.branch([root, joint, tip], [h * 0.023, h * 0.012, h * 0.004], 5, (96, 69, 47), rng)
        for j in range(max(2, ceil(count / stems)) if atlas else 5):
            angle = a + rng.uniform(-0.53, 0.53)
            t = rng.uniform(-0.94, 1)
            reach = sqrt(1 - t * t)
            if habit == "spire":
                reach *= 1 - 0.44 * t
            if habit == "spread":
                t = t * 0.8 - 0.13
            variation = 0.99 if habit == "clip" else rng.uniform(0.74, 1.27 if habit == "loose" else 1.06)
            if j % 5 == 1:
                variation *= 0.68
            end = radial(angle, r * reach * variation, h * (0.51 + t * 0.48))
            origin = botanical.mix(joint if t < 0 else tip, end, 0.46 if far else 0.63)
            if habit == "spire":
                origin = add(origin, (0, -0.12 * h, 0))
            if j < 4 and not far or not atlas:
                start = joint if t < 0 else tip
                k.branch([start, origin, end], [h * 0.009, h * 0.005, h * 0.001], 4, (107, 80, 57), rng)
                if name in ("thorn", "dead"):
                    k.branch(
                        [origin, add(origin, radial(angle + 0.82, w * 0.11, h * 0.092))],
                        [0.014 * h, 0.001 * h],
                        3,
                        (85, 62, 41),
                        rng,
                    )
            if not atlas:
                continue
            size = min(h, w) * (0.36 if far else 0.25 if not high else 0.202) * rng.uniform(0.8, 1.25)
            if name in ("broadleaf", "tropical", "conifer", "juniper", "snow"):
                size *= 1.36
            spray(
                origin, end, size, (0.83 + 0.22 * t) * rng.uniform(0.79, 1.19) * min(1, variation * 1.25)
            )
            if habit in ("loose", "spread", "spire") and high and j % 5 == 0 and t > -0.36:
                shoot = add(
                    end,
                    radial(
                        angle,
                        w * 0.13 if habit == "spread" else w * 0.051,
                        h * (0.21 if habit != "spread" else 0.082),
                    ),
                )
                spray(origin, shoot, size * 0.67, 1.05)
            if name in BLOOMS and t > -0.3 and j % 8 == 0:
                for q in range(1 if name == "berry" else 5):
                    b = add(end, radial(q * tau / 5, h * 0.022))
                    k.face(
                        "Bloom",
                        BLOOMS[name],
                        add(b, (0, h * 0.024, 0)),
                        add(b, radial(angle + 0.8, h * 0.02)),
                        add(b, (0, -h * 0.021, 0)),
                        add(b, radial(angle - 0.8, h * 0.02)),
                    )
    return k
