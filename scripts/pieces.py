"""Reusable environment components. Local +Y is up, front is -Z, origin at threshold."""

from __future__ import annotations

import math
import random
from math import cos, pi, sin, tau

import botanical
from kit_geometry import Kit, add, mul, radial, tint
from map_kit import facade

WOOD = (112, 69, 45)
METAL = (66, 71, 75)
STONE = (184, 165, 139)
GOLD = (238, 179, 79)
PLANT = (70, 143, 75)


def tube(k, g, c, start, end, r, r2=None, n=10):
    rng = random.Random(27)
    tmp = Kit()
    tmp.branch([start, end], [r, r if r2 is None else r2], n, c, rng)
    k.groups[g].extend(tmp.groups["Wood"])


def dome(k, g, c, p, r, h, n=24, rows=6):
    last = None
    for j in range(rows):
        a = pi * 0.5 * j / rows
        ring = [add(p, radial(i * tau / n, cos(a) * r, h * sin(a))) for i in range(n)]
        if last:
            for i in range(n):
                k.face(g, c, last[i - 1], ring[i - 1], ring[i], last[i])
        last = ring
    for i in range(n):
        k.face(g, c, last[i - 1], add(p, (0, h, 0)), last[i])


def gable_frame(k, eave, ridge):
    """Cut timbers to the same slope used for the barge on either gable face."""
    half, base, z = abs(eave[0]), eave[1], eave[2]
    cap, rise = abs(ridge[0]), ridge[1] - base
    run = half - cap
    if rise <= 0 or run <= 0:
        raise ValueError("A gable needs a positive rise and run")

    def timber(role, depth, outline):
        # Counterclockwise XY profile. Embed the cut ends to the barge centreline.
        front = [(x, y, z - depth / 2) for x, y in outline]
        back = [(x, y, z + depth / 2) for x, y in outline]
        k.face(role, WOOD, *reversed(front))
        k.face(role, WOOD, *back)
        for i in range(4):
            k.face(role, WOOD, front[i - 1], front[i], back[i], back[i - 1])

    def head(x):
        return base + rise * min(1, (half - abs(x)) / run)

    for n in range(-4, 5):
        x = n * 0.18 * half
        left, right = x - 0.085, x + 0.085
        timber("Pillar", 0.21, [(left, base), (right, base), (right, head(right)), (left, head(left))])

    for t in (0.11, 0.42):
        offset = min(0.095 / rise, 0.09)
        low, high = t - offset, t + offset
        bottom, top = base + low * rise, base + high * rise
        wide, narrow = half - low * run, half - high * run
        timber("Beam", 0.29, [(-wide, bottom), (wide, bottom), (narrow, top), (-narrow, top)])


def building(spec, minimum, far=False):
    style = spec.get("style", "shop")
    floors = spec.get("floors", 2)
    bays = spec.get("bays", 3)
    if bays not in (1, 3, 5, 7, 9) or not 1 <= floors <= 8:
        raise ValueError("bad bay or floor count")
    scale = spec.get("scale", 1)
    sx = max(1, (minimum[0] + 0.35) / (5 * scale))
    sy = max(1, (minimum[1] + 0.4) / (8.25 * scale))
    import window_dressing, window_glass

    tier = spec.get("_tier", "far" if far else "high")
    arched = (
        spec.get("window", {}).get("shape") == "arch"
        and tier not in ("low", "slop")
        and spec.get("glass", "clear") == "clear"
    )
    src = facade(style, bays, floors, far or spec.get("simpleWindows", False) or arched)
    k = Kit()
    wall = spec.get("wall", src.blocks[0][1])
    roof = spec.get(
        "roofColor", {"shoji": (44, 75, 86), "shop": (64, 105, 111), "town": (137, 67, 49)}[style]
    )
    end = spec.get("depth", 20)
    w = 8 * bays * sx
    h = 11 * floors * sy
    unified = (tier in ("high","hero") and not far and not spec.get("_studTier")
               and not spec.get("flatFacade") and spec.get("_depth","built")!="bake")
    if unified:
        import envelope
        schedule = envelope.regular(spec,w,end,sx,sy)
        envelope.build(k,spec,w,end,11*sy,schedule,wall,spec.get("wood",WOOD),spec.get("stone",STONE))
        window_glass.apply(k,spec.get("window",{}).get("finish","frosted" if style=="shoji" else "clear"))
    else:
        for role, col, (x, y, z), (dx, dy, dz), pitch in src.blocks:
            if y >= 11 * floors:
                continue
            if spec.get("flatFacade"):
                if role not in ("Wall", "Pane"):
                    continue
                if role == "Pane":
                    z, dz = 0.5, 1
            if role == "Pane" and spec.get("glass") == "open":
                continue
            if role == "Pane" and (arched or tier not in ("low", "slop", "far")):
                continue
            if role == "Wall":
                col = wall
            if role == "Pane" and spec.get("lit"):
                col = (255, 195, 109)
            k.box(role, col, (x * sx, y * sy, z), (dx * sx, dy * sy, dz), pitch)
        sealed=spec.get("facadeOnly") or (spec.get("interior") or {}).get("access")=="facade"
        if sealed or spec.get("entry"):
            from entrances import fit
            fit(k,spec,(5*sx,8.25*sy),(0,0,.36),tier,{"shop":"shop","shoji":"shoji"}.get(style,"fourPanel"),closed=bool(sealed))
        if (arched or tier not in ("low", "slop", "far")) and spec.get("glass") != "open":
            idx = 0
            for floor in range(floors):
                for col in range(bays):
                    if not floor and col == bays // 2:
                        continue
                    display = not floor and style == "shop"
                    x = (col - bays // 2) * 8 * sx
                    y = (floor * 11 + (1.1 if display else 3)) * sy
                    width = (6 if display else 4.5) * sx
                    height = (6.9 if display else 5) * sy
                    glass = spec.get("glass", "clear")
                    role = {"sky": "Pane", "night": "Glow"}.get(glass, "Glass")
                    if arched:
                        from fanlight import insert

                        insert(
                            k,
                            spec,
                            idx,
                            x,
                            y,
                            0.49,
                            width,
                            height,
                            tier,
                            "shop" if display else "house",
                            not (
                                spec.get("facadeOnly")
                                or (spec.get("interior") or {}).get("access") == "facade"
                            ),
                        )
                        k.blocks.append(
                            ("GlazingBarrier", STONE, (x, y + height / 2, 0.49), (width, height, 0.08), 0)
                        )
                        idx += 1
                        continue
                    k.face(
                        role,
                        (255, 192, 100) if role == "Glow" else (148, 187, 210),
                        (x - width / 2, y, 0.49),
                        (x - width / 2, y + height, 0.49),
                        (x + width / 2, y + height, 0.49),
                        (x + width / 2, y, 0.49),
                    )
                    k.blocks.append(
                        ("GlazingBarrier", STONE, (x, y + height / 2, 0.49), (width, height, 0.08), 0)
                    )
                    use = "shop" if display else "shoji" if style == "shoji" else "house"
                    # Keep the ground-level entrance and playable lofts completely clear.
                    facade_only = (spec.get("interior") or {}).get("access") == "facade" or spec.get(
                        "facadeOnly", False
                    )
                    window_dressing.dress(
                        k, spec, idx, x, y, 0.49, width, height, tier, use, real=not facade_only
                    )
                    idx += 1
            window_glass.apply(
                k, spec.get("window", {}).get("finish", "frosted" if style == "shoji" else "clear")
            )
        for side in (-1, 1):
            k.box("Wall", wall, (side * (w / 2 - 0.45), h / 2, end / 2), (0.9, h, end - 2))
            if spec.get("flatFacade"):
                continue
            for z in (1, end - 0.94):
                k.box("Trim", WOOD, (side * (w / 2 - 0.37), h / 2, z), (0.89, h, 0.36))
            k.box("Foundation", STONE, (side * (w / 2 - 0.5), 0.18, end / 2), (1.22, 0.64, end))
        k.box("Wall", wall, (0, h / 2, end - 0.5), (w, h, 1))
    k.box("Floor", spec.get("floorColor", (155, 111, 78)), (0, -0.21, end / 2), (w, 0.42, end))
    # Open lofts retain a clear floor to ceiling volume. Optional stair flights run along the side.
    if spec.get("stairs") and floors > 1:
        rise = 11 * sy
        run = max(14, rise * 1.4)
        flight = minimum[0] / scale + 0.6
        if end < run + 2 * flight + 2 or w < 2 * flight + 4:
            raise ValueError("increase depth/bays to fit stair landings")
        for level in range(1, floors):
            base = rise * (level - 1)
            x = w / 2 - 1 - flight / 2
            steps = math.ceil(rise / 0.63)
            for j in range(steps):
                z = 1 + flight + (j + 0.5) * run / steps
                if level % 2 == 0:
                    z = end - z
                k.box(
                    "Tread",
                    WOOD,
                    (x, base + rise * (j + 1) / steps - 0.13, z),
                    (flight, 0.26, run / steps),
                )
            k.box(
                "Floor",
                WOOD,
                (-flight / 2, base + rise - 0.18, end / 2),
                (w - flight - 2, 0.36, end - 2),
            )
            for start, finish in (
                [(1, 1 + flight), (1 + flight + run, end - 1)]
                if level % 2
                else [(1, end - 1 - flight - run), (end - 1 - flight, end - 1)]
            ):
                k.box(
                    "Floor",
                    WOOD,
                    (x, base + rise - 0.18, (start + finish) / 2),
                    (flight, 0.36, finish - start),
                )
    elif floors > 1:
        k.box("Ceiling", WOOD, (0, h - 0.18, end / 2), (w - 2, 0.36, end - 2))
    if (not far or spec.get("flatFacade") and spec.get("balcony")) and bays >= 3:
        k.box("Counter", WOOD, (-w * 0.28, 1.4, end * 0.66), (w * 0.25, 2.8, 2.1))
        k.box("Trim", STONE, (-w * 0.28, 2.92, end * 0.66), (w * 0.25 + 0.35, 0.24, 2.5))
        for j in range(3):
            k.box("Shelf", WOOD, (w * 0.29, 1.7 + j * 1.6, end - 1.6), (w * 0.26, 0.19, 1.1))
        if spec.get("balcony") and floors > 1:
            y = 11 * sy + 0.02
            k.box("Balcony", WOOD, (0, y, -1.79), (w * 0.68, 0.45, 3.6))
            for i in range(13):
                k.box("Railing", WOOD, ((i - 6) * w * 0.68 / 12, y + 1.7, -3.4), (0.17, 3.15, 0.17))
            k.box("Railing", WOOD, (0, y + 3.28, -3.4), (w * 0.69, 0.23, 0.24))
    kind = spec.get("roof", "hip")
    if kind not in ("flat", "hip", "pagoda", "gable", "dome", "spire"):
        raise ValueError("unknown roof " + kind)
    height = spec.get("rise", min(w, end) * 0.34)
    pitched = (kind in ("gable","hip") and tier in ("hero","high") and not far
               and not spec.get("_studTier") and spec.get("_depth","built") != "bake")
    k.box("Fascia", WOOD, (0, h + 0.19, end / 2), (w + 2.7, 0.38, end + 2.7))
    if spec.get("_studTier") and kind!="flat":
        import stud_world
        stud_world.roof(k,kind,roof,w,end,h,height,spec["_studTier"])
    elif pitched:
        from roof_build import pitched as build_pitched
        build_pitched(k, spec, w, end, h+.37, roof)
    elif kind == "dome":
        dome(k, "Roof", roof, (0, h + 0.36, end / 2), min(w, end) * 0.5, height, 32, 9)
        tube(k, "Finial", GOLD, (0, h + height, end / 2), (0, h + height + 2, end / 2), 0.35, 0.04)
    elif kind == "flat":
        k.box("Roof", roof, (0, h + 0.49, end / 2), (w + 2.95, 0.23, end + 2.95))
    else:
        layers = 3 if kind == "pagoda" else 1
        for level in range(layers):
            base = h + 0.37 + level * height * 0.83
            rw = (w / 2 + 1.6) * (0.76**level)
            rd = (end / 2 + 1.6) * (0.76**level)
            top = height if kind != "spire" else height * 2
            if level:
                k.box(
                    "Wall",
                    wall,
                    (0, base - height * 0.22, end / 2),
                    (rw * 1.15, height * 0.49, rd * 1.15),
                )

            def roofline(side, u, t):
                a = rw * (1 - t) + (0.13 if kind in ("spire", "pagoda", "gable") else 0.49 * rw) * t
                z = rd * (1 - t) + (0.09 if kind != "gable" else rd) * t
                y = base + top * (t**1.6 if kind == "pagoda" else t)
                if kind == "pagoda":
                    y += u**4 * 1.55 * (1 - t)
                return [
                    (a * u, y, end / 2 - z),
                    (a, y, end / 2 + z * u),
                    (-a * u, y, end / 2 + z),
                    (-a, y, end / 2 - z * u),
                ][side]

            tile_rng=random.Random(spec.get("seed",7)+level)
            for side in range(4):
                strips = 6 if kind == "pagoda" else 1
                steps = 4 if far else 12
                for i in range(steps):
                    u = 2 * i / steps - 1
                    for j in range(strips):
                        p, q, r, s = (
                            roofline(side, u + du * 2 / steps, (j + dv) / strips)
                            for du, dv in [(0, 0), (0, 1), (1, 1), (1, 0)]
                        )
                        if kind == "gable" and not side % 2:
                            k.face("Gable", wall, p, q, r, s)
                            if not far and i == 0:
                                for sign in (-1, 1):
                                    a, b = roofline(side, sign, 0), roofline(side, sign, 1)
                                    tube(k, "Barge", WOOD, a, b, 0.24, n=8)
                                    tube(
                                        k,
                                        "Barge",
                                        STONE,
                                        add(a, (0, -0.35, 0)),
                                        add(b, (0, -0.35, 0)),
                                        0.098,
                                        n=6,
                                    )
                                gable_frame(k, roofline(side, 1, 0), roofline(side, 1, 1))
                            continue
                        k.face("Roof", tint(roof, 0.96 + 0.06 * (i % 2)), p, q, r, s)
                        if spec.get("covering") and tier in ("high","hero") and not far and spec.get("_depth","built")=="built":
                            import environment
                            environment.tiles(k,roof,p,q,r,s,spec["covering"],tile_rng)
                        if not far and i % 2 == 0:
                            tube(k, "Ridge", tint(roof, 1.33), p, q, 0.072, n=5)
                    tube(
                        k,
                        "Eave",
                        WOOD,
                        roofline(side, u, 0),
                        roofline(side, u + 2 / steps, 0),
                        0.17,
                        n=6,
                    )
            k.face("Roof", roof, *[roofline(i, -1, 1) for i in (3, 2, 1, 0)])
            if kind == "gable":
                tube(
                    k,
                    "Ridge",
                    tint(roof, 1.24),
                    (0, base + top, -1.8),
                    (0, base + top, end + 1.8),
                    0.26,
                    n=10,
                )
            elif kind == "hip" and not far:
                tube(
                    k,
                    "Ridge",
                    tint(roof, 1.19),
                    (-0.51 * rw, base + top, end / 2),
                    (0.51 * rw, base + top, end / 2),
                    0.20,
                    n=10,
                )
                for side in range(4):
                    tube(
                        k,
                        "Ridge",
                        tint(roof, 1.19),
                        roofline(side, -1, 0),
                        roofline(side, -1, 1),
                        0.165,
                        n=8,
                    )
            if kind == "pagoda" and level == layers - 1:
                tube(
                    k,
                    "Finial",
                    GOLD,
                    (0, base + top, end / 2),
                    (0, base + top + 3, end / 2),
                    0.48,
                    0.025,
                    12,
                )
        if kind == "gable" and "chimney" not in spec.get("roofDetails", []):
            k.box("Chimney", STONE, (0.23 * w, h + height * 0.68, end * 0.72), (2, 1.52 * height, 2))
            k.box("Trim", WOOD, (0.23 * w, h + height * 1.45, end * 0.72), (2.38, 0.38, 2.38))
    if not far:
        import architecture

        architecture.streets(k, spec, w, h, end, sx, sy, wall, roof)
        import direction

        if not spec.get("reducedTrim"):
            details = spec.get("roofDetails", [])
            finish = dict(spec, drainage=False) if pitched or "gutter" in details else spec
            direction.finish(k, finish, w, h, end, sx, sy, roof)
    import masonry

    masonry.veneer(k, spec, w, h, end)
    import environment
    if not pitched:
        environment.extras(k,spec,w,h,end)
    return k


def arch(width, height, depth=2, material=STONE, far=False):
    k = Kit()
    r = width / 2
    for side in (-1, 1):
        x = side * (r + 0.8)
        k.box("Wall", material, (x, height / 2, 0), (1.6, height, depth))
        for y in (0.4, height - 0.35):
            k.box("Trim", tint(material, 0.83), (x, y, 0), (1.9, 0.65, depth + 0.4))
    n = 14 if far else 36

    def pt(i, outer, z):
        t = pi * i / n
        return ((r + 1.6 * outer) * cos(t), height + (r + 1.6 * outer) * sin(t), z * depth / 2)

    for i in range(n):
        for o, v, d, e in [(0, 0, -1, 1), (1, 1, 1, -1), (0, 1, 1, 1), (1, 0, -1, -1)]:
            k.face(
                "Arch",
                tint(material, 1.05 if i % 3 else 0.92),
                pt(i, o, d),
                pt(i, v, e),
                pt(i + 1, v, e),
                pt(i + 1, o, d),
            )
    return k


def prop(kind, seed=2, far=False, spec=None):
    import shrubs
    import lighting_fixtures as lamps
    import doors

    if kind in lamps.KINDS:
        return lamps.make(dict(kind=kind, seed=seed), "far" if far else "high")
    if kind in doors.KINDS:
        return doors.make(dict(kind=kind, seed=seed), "far" if far else "high")

    if kind in shrubs.KINDS:
        return shrubs.make(dict(kind=kind, seed=seed), "far" if far else "high")
    k = Kit()
    rng = random.Random(seed)

    def box(g, c, x, y, z, a, b, d):
        k.box(g, c, (x, y, z), (a, b, d))

    if kind in ("bench", "cart", "stall", "crate"):
        w = 5 if kind != "crate" else 2.25
        tall = 1.6 if kind == "bench" else 2.3
        for x in (-1, 1):
            for z in (-1, 1):
                box("Frame", WOOD, x * (w / 2 - 0.16), tall / 2, z * 0.78, 0.26, tall, 0.26)
        for i in range(5):
            box("Board", tint(WOOD, rng.uniform(0.94, 1.25)), 0, tall, (i - 2) * 0.43, w, 0.21, 0.415)
        if kind == "bench":
            for x in (-1, 1):
                box("Frame", WOOD, x * (w / 2 - 0.16), 2.6, 0.78, 0.21, 1.9, 0.22)
            for j in range(2):
                box("Board", WOOD, 0, 2.35 + j * 0.62, 0.68, w, 0.46, 0.19)
        if kind in ("crate", "cart"):
            for s in (-1, 1):
                for j in range(4):
                    box("Board", tint(WOOD, 1 + j * 0.064), 0, 0.32 + j * 0.54, s * 0.89, w, 0.51, 0.16)
                    box("Board", WOOD, s * (w / 2 - 0.08), 0.32 + j * 0.54, 0, 0.16, 0.51, 1.62)
                if kind == "cart":
                    tube(k, "Wheel", METAL, (0, 1, s * 0.9), (0, 1, s * 1.33), 1, n=16)
        if kind == "stall" and not far and (spec or {}).get("_tier","high") in ("hero","high"):
            from fabric_build import stall
            stall(k, spec or {}, rng, tall+.105)
        elif kind == "stall":
            for s in (-1, 1):
                box("Frame", WOOD, 2.28 * s, 3.9, 0.78, 0.24, 7.8, 0.24)
            for i in range(9):
                k.box(
                    "Fabric",
                    (195, 68, 48) if i % 2 else (255, 228, 169),
                    ((i - 4) * 0.7, 7.55, 0),
                    (0.7, 0.19, 3.55),
                    -0.22,
                )
            for j in range(11):
                dome(
                    k,
                    "Produce",
                    rng.choice([(226, 81, 49), (253, 187, 41), (120, 166, 55)]),
                    (rng.uniform(-2, 2), 2.4, rng.uniform(-0.65, 0.65)),
                    0.32,
                    0.48,
                    7,
                    3,
                )
    elif kind == "sign":
        tube(k, "Post", WOOD, (0, 0, 0), (0, 7.7, 0), 0.25, 0.18)
        tube(k, "Base", STONE, (0, 0, 0), (0, 0.62, 0), 0.5, 0.38)
        box("Board", WOOD, 0, 6, -0.29, 4, 2, 0.33)
    elif kind in ("rock", "cliff"):
        last = None
        for v, r in [(-0.36, 1.81), (0.42, 2.32), (1.67, 1.83), (2.38, 1.1)]:
            ring = [
                radial(j * tau / 9, r * rng.uniform(0.78, 1.24), v + rng.uniform(-0.17, 0.17))
                for j in range(9)
            ]
            if last:
                for j in range(9):
                    k.face(
                        "Stone",
                        tint((140, 137, 126), rng.uniform(0.78, 1.08)),
                        last[j - 1],
                        ring[j - 1],
                        ring[j],
                        last[j],
                    )
            last = ring
        k.face("Moss", (102, 126, 73), *reversed(last))
    elif kind == "bridge":
        for i in range(20):
            box("Floor", tint(WOOD, rng.uniform(0.9, 1.2)), 0, -0.14, i - 9.5, 9, 0.28, 0.985)
        for s in (-1, 1):
            for j in range(6):
                box("Railing", WOOD, s * 4.26, 1.44, j * 4 - 10, 0.19, 3.1, 0.19)
            box("Railing", WOOD, s * 4.26, 3, 0, 0.21, 0.21, 20.4)
    elif kind in (
        "fern",
        "reed",
        "wildflower",
        "mushroom",
        "ivy",
        "petals",
        "bamboo",
        "vine",
    ):
        for j in range(5 if far else 11):
            a = rng.random() * tau
            p = radial(a, rng.random() * 0.36)
            h = rng.uniform(0.65, 1.45) * {
                "bamboo": 6,
                "reed": 2,
                "mushroom": 0.45,
            }.get(kind, 1)
            end = add(p, radial(a, 0.28, h))
            if kind == "petals":
                p = radial(a, rng.uniform(0.1, 1.7), 0.023 + j * 0.002)
                k.face(
                    "Foliage",
                    (255, 178, 197),
                    p,
                    add(p, (0.12, 0.035, 0.09)),
                    add(p, (0.26, 0, 0)),
                    add(p, (0.11, 0.03, -0.09)),
                )
                continue
            if kind in ("ivy", "vine"):
                end = add(p, (0.2, -h * 3, 0))
            tube(
                k,
                "Stem",
                STONE if kind == "mushroom" else PLANT,
                p,
                end,
                0.06 if kind != "bamboo" else 0.12,
                0.04,
                n=5,
            )
            if kind == "mushroom":
                dome(k, "Cap", (167, 56, 42), end, 0.28, 0.19, 8, 3)
                continue
            if kind == "wildflower":
                for u in range(6):
                    dome(
                        k,
                        "Petal",
                        (253, 185, 183),
                        add(end, radial(tau * u / 6, 0.122)),
                        0.095,
                        0.09,
                        5,
                        2,
                    )
                dome(k, "Heart", GOLD, end, 0.09, 0.13, 6, 2)
            for i in range(2 if far else 6):
                root = botanical.mix(p, end, (i + 1) / 6)
                angle = a + i * 2.41
                tip = add(root, radial(angle, 0.61, 0.12 if kind != "reed" else 0.8))
                mid = botanical.mix(root, tip, 0.51)
                side = radial(angle + pi / 2, 0.175 if kind != "reed" else 0.05, 0.065)
                k.face(
                    "Foliage",
                    tint(PLANT, 0.65 + 0.09 * i),
                    root,
                    add(mid, side),
                    tip,
                    add(mid, mul(side, -1)),
                )
    else:
        raise ValueError("unknown prop " + kind)
    return k
