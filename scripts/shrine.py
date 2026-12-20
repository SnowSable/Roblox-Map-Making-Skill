"""Japanese buildings, carved gates, bridges, lanterns and gardens. Local -Z front."""

from __future__ import annotations

import math
from math import cos, pi, sin, tau

from kit_geometry import Kit, add, tint
from pieces import dome, prop, tube

KINDS = {
    "torii",
    "temple",
    "pagoda",
    "pavilion",
    "stoneLantern",
    "paperLantern",
    "zen",
    "woodBridge",
    "oniGate",
}


def make(spec, need, evil=False, simple=False):
    k = Kit()
    kind = spec["kind"]
    evil = kind == "oniGate" or evil
    red = (93, 28, 29) if evil else (184, 47, 26)
    timber = (56, 31, 33) if evil else (105, 54, 32)
    eave = (27, 27, 37) if evil else (54, 59, 68)
    tile = (34, 46, 60) if evil else (63, 83, 96)
    stone = (76, 75, 81) if evil else (168, 162, 146)
    gilt = (164, 98, 52) if evil else (241, 179, 82)
    lamp = (248, 57, 24) if evil else (255, 201, 115)

    def box(role, col, x, y, z, w, h, d):
        k.box(role, col, (x, y, z), (w, h, d))

    def beam(g, c, a, b, r=0.115, n=7):
        tube(k, g, c, a, b, r, n=n)

    def roof(y, w, d, rise, ornate=False):
        # Four matching swept surfaces, slightly concave with raised corners and curved tile ridges.
        def point(i, u, t):
            a = w * (1 - 0.56 * t)
            b = d * (1 - 0.985 * t)
            up = y + rise * (0.10 * t + 0.9 * t**2) + abs(u) ** 3 * (1 - t) ** 2 * min(w * 0.168, 2.7)
            return [(u * a, up, -b), (a, up, b * u), (-u * a, up, b), (-a, up, -b * u)][i]

        for side in range(4):
            count = (12 if side % 2 == 0 else 8) if simple else (36 if side % 2 == 0 else 24)
            steps = 3 if simple else 6
            for i in range(count):
                u = 2 * i / count - 1
                v = u + 2 / count
                for j in range(steps):
                    a, b, c, d1 = [
                        point(side, t, h / steps) for t, h in ((u, j), (u, j + 1), (v, j + 1), (v, j))
                    ]
                    k.face("Roof", tint(tile, 0.89 + 0.11 * (i % 2)), a, b, c, d1)
                    if not simple and (j < 3 or i % 2 == 0):
                        beam("Tile", tint(tile, 1.28), a, b, 0.092 if i else 0.21, 5)
                aa, bb = point(side, u, 0), point(side, v, 0)
                beam("Ridge", eave, aa, bb, 0.31)
                beam("Eave", red, add(aa, (0, -0.35, 0)), add(bb, (0, -0.35, 0)), 0.18)
                if not simple:
                    end = add(aa, ((0, 0.0, -0.34), (0.34, 0, 0), (0, 0, 0.34), (-0.34, 0, 0))[side])
                    beam("Tile", tint(tile, 1.31), aa, end, 0.198, 8)
                    beam(
                        "Tip",
                        gilt,
                        end,
                        add(end, ((0, 0, -0.043), (0.043, 0, 0), (0, 0, 0.043), (-0.043, 0, 0))[side]),
                        0.092,
                        6,
                    )
                if not simple and i % 2 == 0:
                    a, b = point(side, u, 0.035), point(side, u, 0.37)
                    beam("Bracket", timber, add(a, (0, -0.71, 0)), add(b, (0, -1.3, 0)), 0.154, 5)
                    beam("Tip", gilt, add(a, (0, -0.71, 0)), add(a, (0, -0.62, 0)), 0.172, 6)
        beam("Ridge", eave, (-0.46 * w, y + rise, 0), (0.46 * w, y + rise, 0), 0.34, 10)
        for s in (-1, 1):
            a = (s * w * 0.43, y + rise, 0)
            b = (s * w * 0.52, y + rise + 0.78, 0)
            tube(k, "Gilt", gilt, a, b, 0.32, 0.094, 9)
        if ornate:
            for side in (-1, 1):
                for outer in (1, 0.68):

                    def horn(t):
                        return (
                            side * w * (0.58 * outer + 0.32 * outer * sin(t * 2.9)),
                            y + rise * 0.3 + w * outer * 0.82 * t,
                            -d * (0.95 - 0.34 * t) - 0.4 * outer,
                        )

                    for i in range(16):
                        t = i / 16
                        tube(
                            k,
                            "Horn",
                            tint((88, 69, 60), 0.76 + 0.26 * t),
                            horn(t),
                            horn((i + 1) / 16),
                            w * 0.102 * outer * (1 - t) ** 0.74,
                            max(0.018, w * 0.102 * outer * (1 - t - 0.0625) ** 0.74),
                            9,
                        )

    def lantern(x, y, z, s=1):
        if not simple and spec.get("lanternStyle","chochin")!="legacy":
            import lighting_fixtures,entrances
            style = spec.get("lanternStyle", "chochin")
            opts = dict(kind=style, lettering=spec.get("lettering", ""))
            if "lanternArt" in spec or style == "chochin":
                opts["art"] = spec.get("lanternArt", "red" if evil else "amber")
            child = lighting_fixtures.make(opts, spec.get("_tier", "high"))
            entrances.mount(k,child,(x,y-1.28*s,z),scale=s)
            return
        shape = [
            (-1.12, 0.43),
            (-0.92, 0.72),
            (-0.52, 0.88),
            (0, 0.94),
            (0.52, 0.88),
            (0.92, 0.72),
            (1.12, 0.43),
        ]
        for (h, r), (u, v) in zip(shape, shape[1:]):
            tube(k, "Glow", lamp, (x, y + h * s, z), (x, y + u * s, z), r * s, v * s, 12)
            if not simple:
                beam("Wire", timber, (x, y + h * s, z), (x, y + (h + 0.035) * s, z), r * s + 0.014, 12)
        for side in (-1, 1):
            beam("Cap", eave, (x, y + side * 1.08 * s, z), (x, y + side * 1.28 * s, z), 0.53 * s, 12)

    scale = spec.get("scale", 1)
    w = max(need[0] / scale + 2.3, spec.get("opening", 11))
    h = max(need[1] / scale + 1, spec.get("clearHeight", 11))
    if kind in ("torii", "oniGate"):
        for s in (-1, 1):
            x = s * (w / 2 + 0.91)
            tube(k, "Post", red, (x, 0, 0), (x, h + 4.8, 0), 0.93, 0.7, 16)
            for y, rise, r, col in [
                (0, 0.47, 1.36, stone),
                (0.47, 1.5, 1.08, eave),
                (1.97, 0.28, 1.09, gilt),
                (h + 3.48, 0.53, 1.07, timber),
            ]:
                beam("Collar", col, (x, y, 0), (x, y + rise, 0), r, 16)
        box("Beam", red, 0, h + 0.72, 0, w + 6.6, 0.93, 1.05)
        box("Plaque", gilt, 0, h + 2.36, -0.35, 2.04, 2.87, 0.42)
        box("Plaque", timber, 0, h + 2.36, -0.62, 1.72, 2.55, 0.17)
        if not simple:
            for j in range(8):
                a = tau * j / 8
                beam(
                    "Gilt",
                    gilt,
                    (0, h + 2.35, -0.78),
                    (0.64 * cos(a), h + 2.35 + 0.79 * sin(a), -0.8),
                    0.115,
                )
            for s in (-1, 1):
                x = s * (w / 2 + 0.91)
                for y, r in [(2.39, 1), (h - 0.16, 0.84), (h + 1.52, 0.839), (h + 3.29, 0.86)]:
                    beam("Gilt", gilt, (x, y, 0), (x, y + 0.107, 0), r, 16)
                for y in (h + 0.67, h + 4.24):
                    box("Bracket", timber, x, y, 0, 1.91, 0.68, 1.92)
                    box("Molding", gilt, x, y, -0.99, 1.89, 0.52, 0.09)
        for j in range(16):
            a = (j / 8 - 1) * (w / 2 + 4.75)
            b = ((j + 1) / 8 - 1) * (w / 2 + 4.75)
            for shift, col, r in [(0, red, 0.51), (0.84, eave, 0.66)]:
                beam(
                    "Beam",
                    col,
                    (a, h + 4.38 + shift + (j / 8 - 1) ** 4, 0),
                    (b, h + 4.38 + shift + ((j + 1) / 8 - 1) ** 4, 0),
                    r,
                    8,
                )
        if evil:
            roof(h + 5.4, w * 0.88, 4.7, 3.6, True)
            for side in (-1, 1):
                for j in range(6):
                    x = side * (j + 0.5) * w / 12
                    y = h + 0.46 + (x / w) ** 2 * 1.7
                    tube(
                        k,
                        "Fang",
                        (232, 204, 154),
                        (x, y, -0.67),
                        (x * 0.96, y - 0.93 - (0.42 if j == 4 else 0), -0.84),
                        w * 0.041,
                        0.05,
                        9,
                    )
                for j in range(10):
                    p = lambda t: (side * (w * 0.5 + 1.4 + 2 * sin(t * pi)), h * t, -0.57)
                    tube(k, "Jaw", tint(red, 1.24), p(j * 0.1), p((j + 1) * 0.1), 1, 0.93, 8)
                lantern(side * (w * 0.5 + 2.44), h - 1.1, -1, 1.04)
        else:
            for j in range(12):
                p = lambda t: (w * (t - 0.5), h + 0.33 - 0.94 * sin(t * pi), -0.54)
                beam("Rope", gilt, p(j / 12), p((j + 1) / 12), 0.075)
                if j % 2:
                    x, y, z = p(j / 12)
                    box("Paper", (255, 240, 199), x, y - 0.21, z, 0.21, 0.44, 0.04)
    elif kind in ("temple", "pagoda", "pavilion"):
        width = max(w + 14, spec.get("width", 28))
        depth = spec.get("depth", 20)
        layers = spec.get("tiers", 4 if kind == "pagoda" else 1)
        if not 1 <= layers <= 7:
            raise ValueError("invalid tiers")
        box("Floor", timber, 0, -0.26, 0, width + 3, 0.52, depth + 3)
        for z in range(-int(depth / 2), int(depth / 2) + 1):
            box("Board", tint(timber, 1.06 + 0.045 * (z % 2)), 0, 0.007, z, width + 2, 0.026, 0.95)
        for s in (-1, 1):
            for t in (-1, 1):
                x = s * (width / 2 - 0.45)
                z = t * (depth / 2 - 0.45)
                beam("Post", red, (x, 0, z), (x, h + 2.3, z), 0.56, 12)
                beam("Base", stone, (x, 0, z), (x, 0.65, z), 0.82, 10)
                for j in range(3):
                    box(
                        "Bracket",
                        gilt if j == 1 else timber,
                        x,
                        h + 0.04 + j * 0.53,
                        z,
                        1.6 + j * 0.68,
                        0.48,
                        1.6 + j * 0.68,
                    )
            if kind != "pavilion":
                box("Wall", timber, s * (width / 2 - 1), h / 2, 0, 0.65, h, depth - 2)
                half = (width - w) / 2 - 1
                cx = s * (w / 2 + half / 2)
                box("Wall", red, cx, h / 2, -depth / 2 + 1, half, h, 0.43)
                box("Glow", lamp, cx, h * 0.55, -depth / 2 + 0.72, half - 0.96, h * 0.64, 0.13)
                for j in range(6):
                    box(
                        "Lattice",
                        timber,
                        cx + (j - 2.5) * (half - 1.11) / 5,
                        h * 0.55,
                        -depth / 2 + 0.61,
                        0.113,
                        h * 0.66,
                        0.11,
                    )
                for j in range(9):
                    box(
                        "Lattice",
                        timber,
                        cx,
                        h * (0.23 + 0.08 * j),
                        -depth / 2 + 0.54,
                        half - 0.77,
                        0.118,
                        0.12,
                    )
            lantern(s * (w / 2 + 1.25), h - 1.03, -depth / 2 - 0.72, 0.92)
        if kind != "pavilion":
            box("Wall", timber, 0, h / 2, depth / 2 - 1, width - 2, h, 0.54)
            box("Altar", red, 0, 1.46, depth / 2 - 4, width * 0.5, 2.92, 2.2)
            for i in (-1, 0, 1):
                dome(k, "Gilt", gilt, (i * 3, 2.92, depth / 2 - 4), 0.88, 1.6, 10, 4)
        if not simple:
            import architecture

            architecture.temple(
                k,
                box,
                beam,
                lantern,
                w,
                h,
                width,
                depth,
                timber,
                red,
                gilt,
                stone,
                eave,
                lamp,
                evil,
                kind == "pavilion",
            )
        for j in range(layers):
            ratio = 0.81**j
            y = h + j * 8.5
            if j:
                box("Wall", timber, 0, y - 2.01, 0, (width - 1) * ratio, 6.5, (depth - 1) * ratio)
            for off, col, t in [(0.34, red, 0.65), (0.86, gilt, 0.31), (1.53, timber, 0.94)]:
                box("Beam", col, 0, y + off, 0, (width + 1) * ratio, t, (depth + 1) * ratio)
            roof(
                y + 2.34,
                (width / 2 + 4) * ratio,
                (depth / 2 + 4) * ratio,
                6.9 * ratio,
                evil and j == layers - 1,
            )
            if j:
                for s in (-1, 1):
                    box(
                        "Glow",
                        lamp,
                        0,
                        y - 1.19,
                        s * (depth - 0.93) * ratio / 2,
                        width * 0.62 * ratio,
                        2.06,
                        0.12,
                    )
                    for i in range(-6, 7):
                        box(
                            "Lattice",
                            red,
                            i * width * 0.05 * ratio,
                            y - 1.19,
                            s * (depth - 0.52) * ratio / 2,
                            0.16,
                            2.4,
                            0.26,
                        )
            if j == layers - 1 and layers > 1:
                tip = y + 2.34 + 6.9 * ratio
                tube(k, "Finial", gilt, (0, tip, 0), (0, tip + 5.3, 0), 0.36, 0.02)
                for i in range(5):
                    dome(k, "Finial", eave, (0, tip + 0.8 + i * 0.63, 0), 0.67 - 0.08 * i, 0.41, 10, 3)
    elif kind == "woodBridge":
        length = spec.get("length", 30)
        width = max(spec.get("width", 12), need[0] / scale + 2)
        n = math.ceil(length / 1.1)
        for i in range(n):
            box(
                "Floor",
                tint(timber, 1.06 + 0.12 * sin(i * 7)),
                0,
                -0.22,
                (i + 0.5) * length / n - length / 2,
                width,
                0.44,
                length / n - 0.019,
            )
        for s in (-1, 1):
            x = s * (width / 2 - 0.38)
            box("Rail", timber, x, -0.61, 0, 0.78, 0.82, length + 0.09)
            posts = math.ceil(length / 4)
            for j in range(posts + 1):
                z = (j / posts - 0.5) * length
                box("Post", red, x, 1.35, z, 0.38, 4.38, 0.38)
                box("Cap", gilt, x, 3.61, z, 0.52, 0.23, 0.52)
                if j % 3 == 0:
                    lantern(x, 4.39, z, 0.53)
            for y in (1.1, 2.81):
                box("Rail", red, x, y, 0, 0.28, 0.32, length + 0.3)
    elif kind == "stoneLantern":
        for y1, y2, r1, r2 in [
            (0, 0.48, 1.53, 1.32),
            (0.48, 0.87, 1.04, 0.6),
            (0.87, 3.7, 0.51, 0.41),
            (3.7, 4.27, 0.63, 1.32),
            (4.27, 4.5, 1.32, 1.3),
            (6.3, 6.8, 1.84, 0.78),
            (6.8, 7.32, 0.68, 0.12),
        ]:
            tube(k, "Stone", stone, (0, y1, 0), (0, y2, 0), r1, r2, 8)
        box("Glow", lamp, 0, 5.4, 0, 1.41, 1.8, 1.41)
        for x in (-0.78, 0.78):
            for z in (-0.78, 0.78):
                box("Frame", stone, x, 5.4, z, 0.22, 1.84, 0.22)
    elif kind == "paperLantern":
        beam("Post", red, (0, 0, 0), (0, 4.75, 0), 0.24)
        lantern(0, 5.91, 0)
        box("Cap", eave, 0, 7.27, 0, 2.32, 0.23, 2.32)
    elif kind == "zen":
        box("Sand", (221, 206, 178), 0, 0.04, 0, 16, 0.25, 12)
        for s in (-1, 1):
            box("Trim", stone, 8 * s, 0.17, 0, 0.34, 0.46, 12.55)
            box("Trim", stone, 0, 0.17, 6 * s, 15.78, 0.46, 0.34)
        for j in range(8 if simple else 17):
            r = 2.12 + j * 0.21
            arc0 = lambda t: (r * 1.33 * cos(t), 0.156, r * sin(t))
            for i in range(48):
                a, b = tau * i / 48, tau * (i + 1) / 48
                k.face(
                    "SandLine",
                    (192, 169, 143),
                    arc0(a),
                    ((r + 0.08) * 1.33 * cos(a), 0.206, (r + 0.08) * sin(a)),
                    ((r + 0.08) * 1.33 * cos(b), 0.206, (r + 0.08) * sin(b)),
                    arc0(b),
                )
        for j, (x, z, scale) in enumerate([(-0.7, 0.2, 1.04), (1.63, 0.55, 0.49), (0.77, -1.38, 0.33)]):
            rock = prop("rock", j)
            for role, faces in rock.groups.items():
                for tri, normal, color in faces:
                    k.face(
                        role,
                        tint(color, 0.72),
                        *[(x + a * scale, 0.19 + b * scale, z + c * scale) for a, b, c in tri],
                    )
    return k
