"""Construction detail for buildings seen at player height. Front is local -Z."""

from math import ceil, cos, sin, tau

from kit_geometry import add, tint


def bevel(k, role, c, x, y, z, w, h, d, r=0.07):
    """Chamfer vertical edges and slope the top and bottom rim into the light."""
    r = min(r, w * 0.18, h * 0.27, d * 0.18)

    def layer(dy, t):
        a = w / 2 - t
        b = d / 2 - t
        u = max(0.32 * r, r - t)
        return [
            (x + ox, y + dy, z + oz)
            for ox, oz in [
                (-a + u, -b),
                (a - u, -b),
                (a, -b + u),
                (a, b - u),
                (a - u, b),
                (-a + u, b),
                (-a, b - u),
                (-a, -b + u),
            ]
        ]

    rings = [layer(-h / 2, r * 0.61), layer(-h / 2 + r, 0), layer(h / 2 - r, 0), layer(h / 2, r * 0.61)]
    k.face(role, c, *rings[0])
    k.face(role, c, *reversed(rings[-1]))
    for j, (a, b) in enumerate(zip(rings, rings[1:])):
        for i in range(8):
            k.face(role, tint(c, (0.83, 1, 1.09)[j]), a[i - 1], b[i - 1], b[i], a[i])


def streets(k, spec, w, h, end, sx, sy, wall, roof):
    from pieces import tube

    stone = spec.get("stone", [211, 192, 160])
    wood = spec.get("wood", [94, 52, 30])
    accent = spec.get("accent", roof)
    east = spec.get("style") == "shoji"
    floors = spec.get("floors", 2)
    bays = spec.get("bays", 3)

    def box(g, c, x, y, z, a, b, d):
        k.box(g, c, (x, y, z), (a, b, d))

    for i in range(floors):
        y = i * 11 * sy
        for col in range(bays):
            x = (col - bays // 2) * 8 * sx
            door = col == bays // 2 and i == 0
            display = spec.get("style") == "shop" and not i
            a = (5 if door else 6 if display else 4.5) * sx
            if door:
                for s in (-1, 1):
                    cx = s * (a / 2 + 0.52)
                    bevel(k, "Pillar", wood, cx, 4.14 * sy, -0.37, 0.46, 8.28 * sy, 0.68)
                    for dy in (0.53, 7.76 * sy):
                        bevel(k, "Quoin", stone, cx, dy, -0.39, 0.71, 0.63, 0.94)
                    if spec.get("sconces",True)==False:continue
                    if spec.get("_tier","high") not in ("low","slop","far"):
                        import entrances, lighting_fixtures
                        name=spec.get("sconces","chochin" if east else "wallLantern")
                        if name is True:name="wallLantern"
                        fixture=lighting_fixtures.make(dict(kind=name),spec.get("_tier","high"))
                        entrances.mount(k,fixture,(cx,5.32,-1.58 if name=="wallLantern" else -1.26),scale=.72)
                        continue
                    # Sconces over the jambs.
                    box("Frame", wood, cx, 6.13, -0.9, 0.42, 1.35, 0.51)
                    box("Glow", (255, 185, 89), cx, 6.16, -1.25, 0.45, 0.85, 0.43)
                    for dy in (5.65, 6.67):
                        box("Cap", accent, cx, dy, -1.26, 0.62, 0.13, 0.64)
                bevel(k, "Coping", stone, x, 8.49 * sy, -0.64, a + 2.04, 0.37, 1.45)
                if spec.get("style", "shop") == "town":
                    for s in (-1, 1):
                        tube(
                            k,
                            "Coping",
                            stone,
                            (s * (a * 0.5 + 1.23), 8.72 * sy, -1.11),
                            (0, 10.12 * sy, -1.11),
                            0.17,
                            n=8,
                        )
                    tube(
                        k, "Gilt", (234, 171, 71), (0, 9.3 * sy, -0.06), (0, 9.3 * sy, -0.44), 0.38, n=12
                    )
                continue
            low = y + (1.1 if display else 3) * sy
            high = y + 8 * sy
            if (
                not display
                and not east
                and not spec.get("simpleWindows")
                and spec.get("window", {}).get("shape") != "arch"
            ):
                if spec.get("style") == "town":
                    for s in (-1, 1):
                        for j in range(12):
                            k.box(
                                "Shutter",
                                tint(accent, 0.91 + j % 2 * 0.12),
                                (
                                    x + s * (a * 0.5 + 0.82 * sx),
                                    low + (j + 0.5) * (high - low) / 12,
                                    -0.207,
                                ),
                                (0.78 * sx, (high - low) / 15, 0.147),
                                -0.23,
                            )
                for j in range(1, 3):
                    box("Frame", wood, x, low + j * (high - low) * 0.226, 0.267, a - 0.22, 0.083, 0.105)
                bevel(k, "Coping", stone, x, high + 0.53, -0.29, a + 1.45, 0.29, 0.79)
                if i and spec.get("planters", True):
                    bevel(k, "Panel", wood, x, low - 0.43, -0.88, a * 0.87, 0.68, 0.84)
                    box("Trim", tint(wood, 1.5), x, low - 0.17, -0.886, a * 0.91, 0.14, 0.89)
                    for n in range(15):
                        cx = x + (n - 7) * a * 0.053
                        base = (cx, low - 0.16, -0.95)
                        for j in range(4):
                            ang = j * 1.57 + n * 2
                            k.face(
                                "Foliage",
                                tint((79, 132, 54), 0.91 + 0.21 * sin(ang)),
                                base,
                                (cx + 0.28 * cos(ang), low + 0.28, -1 + 0.28 * sin(ang)),
                                (
                                    cx + 0.39 * cos(ang + 0.46),
                                    low + 0.52 + 0.19 * sin(n * 3),
                                    -1 + 0.42 * sin(ang + 0.46),
                                ),
                                (cx + 0.21 * cos(ang + 1), low + 0.14, -1 + 0.32 * sin(ang + 1)),
                            )
                        if n % 2:
                            tube(
                                k,
                                "Petal",
                                (239, 110, 95) if n % 3 else (255, 218, 150),
                                (cx, low + 0.23, -1.24),
                                (cx, low + 0.42, -1.4),
                                0.153,
                                0.106,
                                6,
                            )
        for s in (-1, 1):
            for n in range(8):
                wide = (0.81 if n % 2 else 1.33) * sx
                if east:
                    continue
                box(
                    "Quoin",
                    tint(stone, 0.94 + n % 3 * 0.04),
                    s * (w / 2 - wide / 2 + 0.09),
                    y + (n + 0.5) * 1.375 * sy,
                    -0.126,
                    wide,
                    1.33 * sy,
                    0.56,
                )
                for z in (0.66, end - 0.58):
                    box(
                        "Quoin",
                        stone,
                        s * (w / 2 + 0.058),
                        y + (n + 0.5) * 1.375 * sy,
                        z,
                        0.252,
                        1.33 * sy,
                        wide,
                    )
        for j in range(ceil(w / 1.21)):
            x = (j + 0.5) * w / ceil(w / 1.21) - w / 2
            box("Bracket", wood if east else stone, x, y + 11 * sy - 0.44, -0.42, 0.36, 0.59, 0.86)
        for dy, d, t in [(0, 0.97, 0.23), (-0.22, 0.66, 0.14), (-0.79, 0.48, 0.11)]:
            box("Coping", wood if east else stone, 0, y + 11 * sy + dy, -d * 0.45, w + 0.65, t, d)
    # Give the flanks and rear their own bay rhythm. These are solid inset panels, not openings.
    if getattr(k,"construction",{}).get("elevations"):
        # True side/rear openings now own all of the reveals and their bearing members.
        return
    for side in (-1, 1):
        count = max(1, int(end / 6))
        for j in range(count + 1):
            z = 1 + (end - 2) * j / count
            box("Pillar", wood if east else stone, side * (w / 2 + 0.15), h / 2, z, 0.38, h, 0.51)
        for j in range(count):
            span = (end - 2) / count
            z = 1 + (j + 0.5) * span
            for f in range(floors):
                y = (5.48 + 11 * f) * sy
                box("Panel", accent, side * (w / 2 + 0.038), y, z, 0.09, 5.13 * sy, span * 0.64)
                for u in range(9):
                    box(
                        "Shutter",
                        tint(accent, 0.87 + 0.16 * (u % 2)),
                        side * (w / 2 + 0.114),
                        y + (u - 4) * 0.52 * sy,
                        z,
                        0.123,
                        0.46 * sy,
                        span * 0.59,
                    )
                for t in (-1, 1):
                    box(
                        "Coping",
                        stone,
                        side * (w / 2 + 0.192),
                        y + t * 2.64 * sy,
                        z,
                        0.5,
                        0.3,
                        span * 0.73,
                    )
        for y in (0.51, h - 0.29):
            box("Coping", stone, side * (w / 2 + 0.27), y, end / 2, 0.61, 0.36, end + 0.73)
    for j in range(bays + 1):
        box("Pillar", wood, (j - bays / 2) * (w - 0.52) / bays, h / 2, end, 0.45, h, 0.47)
    for y in (0.42, h - 0.29):
        box("Coping", stone, 0, y, end + 0.18, w + 0.87, 0.48, 0.49)
    for j in range(1, ceil(end / 4)):
        box("Beam", wood, 0, h - 0.61, 4 * j, w - 0.9, 0.61, 0.36)
    for j in range(bays):
        x = (j - bays // 2) * 8 * sx
        box("Panel", tint(wall, 0.76), x, 5.17, end - 1.08, 5.85, 7.16, 0.18)
        for s in (-1, 1):
            box("Pillar", wood, x + s * 3, 4.71, end - 1.22, 0.26, 9.42, 0.42)
        box("Molding", stone, x, 8.55, end - 1.21, 6, 0.56, 0.25)


def temple(
    k, box, beam, lantern, w, h, width, depth, timber, red, gilt, stone, eave, lamp, evil, open_air
):
    """Bearing blocks, interlocking arms, continuous rails, recessed screens and a gabled portico."""
    half = width / 2
    front = -depth / 2

    def bracket(x, z, side):
        for j in range(3):
            v = h - 0.95 + j * 0.55
            col = [timber, red, timber][j]
            reach = 0.91 + j * 0.58
            box("Bracket", col, x, v, z, reach * 2, 0.33, 0.86)
            box("Bracket", col, x, v + 0.17, z, 0.69, 0.28, reach * 2)
            for s in (-1, 1):
                box(
                    "Bracket",
                    gilt if j == 1 else red,
                    x + s * (reach - 0.26),
                    v + 0.29,
                    z,
                    0.48,
                    0.26,
                    0.67,
                )
                box("Tip", gilt, x, v + 0.17, z + s * reach, 0.49, 0.194, 0.058)

    for s in (-1, 1):
        for t in (-1, 1):
            z = t * (-front - 0.45)
            for x in [s * (half - 0.45), s * (w * 0.5 + 0.52)]:
                bracket(x, z, t)
                if abs(x) < half - 1:
                    beam("Post", red, (x, 0, z), (x, h, z), 0.465, 12)
                    for y, col, r, th in [
                        (0.42, stone, 0.74, 0.79),
                        (0.89, eave, 0.57, 0.32),
                        (1.11, gilt, 0.61, 0.125),
                        (h - 1.26, gilt, 0.62, 0.16),
                    ]:
                        beam("Collar", col, (x, y - th * 0.5, z), (x, y + th * 0.5, z), r, 12)
        if not open_air:
            span = (width - w) * 0.5 - 1.65
            cx = s * (w * 0.5 + 0.78 + span * 0.5)
            for dy in (1.55, 0.27, h * 0.895):
                box("Beam", timber, cx, dy, front + 0.53, span, 0.274, 0.39)
            box("Molding", gilt, cx, 1.05, front + 0.525, span, 0.52, 0.38)
            for j in range(1, 5):
                x = cx + (j - 2.5) * span * 0.228
                box("Panel", timber, x, h * 0.56, front + 0.462, 0.174, h * 0.72, 0.28)
            for j in range(4):
                z = (j - 1.5) * (depth - 2) / 4
                box("Panel", timber, s * (half - 0.66), h / 2, z, 0.36, h, (depth - 2) / 4 - 0.17)
                box(
                    "Glow",
                    lamp,
                    s * (half - 0.438),
                    h * 0.584,
                    z,
                    0.08,
                    h * 0.487,
                    (depth - 2) / 4 - 0.84,
                )
                for n in range(5):
                    box(
                        "Lattice",
                        timber,
                        s * (half - 0.364),
                        h * 0.584,
                        z + (n - 2) * (depth - 5) / 20,
                        0.15,
                        h * 0.51,
                        0.104,
                    )
                for n in range(7):
                    box(
                        "Lattice",
                        timber,
                        s * (half - 0.32),
                        h * (0.34 + 0.081 * n),
                        z,
                        0.14,
                        0.115,
                        (depth - 2) / 4 - 0.47,
                    )
        for t in (-1, 1):
            z = t * (-front + 1.134)
            length = half - w * 0.5 - 1.25
            cx = s * (half - length / 2 + 0.19)
            for dy in (0.51, 2.06, 2.63):
                box("Rail", red, cx, dy, z, length, 0.188, 0.224)
            for i in range(8):
                x = cx + (i / 7 - 0.5) * length
                box("Pillar", timber, x, 1.33, z, 0.19, 2.62, 0.197)
                if i in (0, 7):
                    box("Post", red, x, 1.48, z, 0.38, 2.97, 0.38)
                    box("Cap", gilt, x, 3.061, z, 0.45, 0.2, 0.45)
        box("Molding", gilt, 0, h + 0.87, s * (-front + 0.55), width + 0.38, 0.44, 0.15)
        box("Beam", red, s * (half + 0.29), h + 0.04, 0, 0.53, 0.62, depth + 2)
        box("Beam", red, 0, h + 0.12, s * (-front + 0.46), width + 0.76, 0.57, 0.53)
    if open_air:
        return
    for i in range(13):
        x = (i - 6) * width * 0.053
        box("Pillar", red, x, h / 2, -front - 1.56, 0.24, h, 0.28)
        if i % 2:
            lantern(x, h * 0.57, -front - 2.46, 0.64)
            beam("Wire", timber, (x, h * 0.57, -front - 2.46), (x, h, -front - 2.46), 0.046)
    for y in (1.24, 2.85):
        box("Molding", gilt, 0, y, -front - 5.16, width * 0.51, 0.43, 0.163)
    bevel(k, "Coping", timber, 0, 2.929, -front - 4, width * 0.53, 0.38, 2.62)
    # Raised center gable and offset fascia extending out over the entrance.
    reach = w / 2 + 2.28
    for s in (-1, 1):
        for j in range(10):

            def p(t, z):
                return (s * reach * t, h + 0.82 + 4.39 * (1 - t) ** 1.56 + 0.53 * t**6, front + z)

            a, b = j / 10, (j + 1) / 10
            k.face("Roof", eave, p(a, -4.95), p(b, -4.95), p(b, 2.3), p(a, 2.3))
            beam("Tile", tint(eave, 1.52), p(a, -5.04), p(a, 2.31), 0.134)
            beam("Eave", timber, p(a, -5), p(b, -5), 0.32)
            for dy in (-0.34, 0.24):
                beam("Gilt", gilt, add(p(a, -5.21), (0, dy, 0)), add(p(b, -5.21), (0, dy, 0)), 0.071)
            q = p(a, -4.69)
            box("Bracket", red, q[0], (q[1] + h) * 0.5, q[2], reach * 0.098, q[1] - h, 0.25)
        for j in range(3):
            beam(
                "Bracket",
                timber,
                (s * (w / 2 + 0.52), h - 0.86 + j * 0.41, front + 0.44),
                (s * (w / 2 + 0.52), h - 0.86 + j * 0.41, front - 2.4 - j * 1.29),
                0.27,
            )
    box("Molding", gilt, 0, h + 0.18, front - 4.88, reach * 2, 0.54, 0.33)
    for j in range(9):
        a = tau * j / 9
        beam(
            "Gilt",
            gilt,
            (0, h + 2.19, front - 5.05),
            (0.89 * cos(a), h + 2.19 + 0.89 * sin(a), front - 5.11),
            0.15,
        )
    beam("Cap", eave, (0, h + 2.19, front - 5.186), (0, h + 2.19, front - 5.36), 0.316, 12)
