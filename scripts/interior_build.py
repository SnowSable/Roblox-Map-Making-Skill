"""Construct interior shell, openings, lit ceilings, furniture instances and independent collision."""

from math import ceil, cos, pi, sin

from furnish import PALETTE, SIZE, lathe, make, tone
from interior_plan import chunks, plan
from kit_geometry import Kit
from pieces import tube


def build(o, need, simple):
    import window_dressing, window_glass

    idx = 0
    k = Kit()
    p = k.indoor = plan(o, need)
    c = p["brief"]
    use = c["use"]
    W, H, D = p["size"]
    F = len(p["levels"])
    wood, edge, cream, accent, gold = PALETTE[c["style"]]
    ink = tone(wood, 0.54)
    p["collision"] = []
    if (o.get("_depth") == "built" and not o.get("_studTier")
        and o.get("floorFinish") not in (False,"plain")):
        k.floorRecess = .069
    simple = simple or c["simple"]
    flat = o.get("flatFacade", False)
    industrial = c["style"] == "industrial"
    if industrial and c.get("team") == "red":
        accent = (215, 54, 47)

    def point(x, y, z):
        return x - W / 2, y, z

    def box(role, color, x, y, z, w, h, d, solid=False):
        if min(w, h, d) <= 0:
            raise ValueError("bad " + role + " dimensions")
        visual_height = h - (getattr(k,"floorRecess",0) if role == "Floor" else 0)
        k.box(role, color, point(x, y + visual_height / 2, z), (w, visual_height, d))
        if solid:
            p["collision"].append([role, x, y, z, w, h, d])

    def rod(a, b, r, col, role="Hardware"):
        tube(k, role, col, point(*a), point(*b), r, n=6 if simple else 10)

    def disk(x, y, z, r, h, col, g="Detail", n=20):
        lathe(k, g, col, x - W / 2, y, z, [(0, r), (h, r)], n)

    for lvl in p["levels"]:
        y = lvl["y"]
        for a, b, d, e in lvl["slabs"]:
            box("Floor", tone(edge, 0.85), (a + d) / 2, y - 0.48, (b + e) / 2, d - a, 0.48, e - b, True)
            if y:
                box("Ceiling", cream, (a + d) / 2, y - 0.51, (b + e) / 2, d - a, 0.03, e - b)
        if not y:
            for t in (1.24, 1.49):
                for side in (t, W - t):
                    box("Inlay", gold, side, y + 0.009, D / 2, 0.075, 0.012, D - 2 * t)
                for z in (t, D - t):
                    box("Inlay", gold, W / 2, y + 0.009, z, W - 2 * t, 0.012, 0.075)
    unified = (not simple and not flat and not o.get("_studTier")
               and o.get("_tier","high") in ("hero","high") and o.get("_depth","built")!="bake")
    if unified:
        import envelope, masonry
        spec = dict(o)
        masonry.prepare(spec, False)
        envelope.build(k,spec,W,D,H,p["walls"],spec.get("wall",cream),wood,edge,p)
        masonry.veneer(k,spec,W,H*F,D)
        idx = len(p["windows"])
    for wall in p["walls"]:
        if unified and wall["outer"]:
            continue
        xdir = wall["axis"] == "x"
        y = wall["level"] * H

        def band(g, col, at, bot, width, height, depth, offset=0, solid=False):
            x, z = (at, wall["z"] + offset) if xdir else (wall["x"] + offset, at)
            box(g, col, x, y + bot, z, width if xdir else depth, height, depth if xdir else width, solid)

        for a, b, gap in chunks(wall):
            m = (a + b) / 2
            width = b - a
            if not gap:
                band("Wall", cream, m, 0, width, H - 0.48, 0.76, solid=True)
                if flat:
                    continue
                band("Base", ink, m, 0, width, 0.43, 1)
                band("Panel", wood, m, 0.43, width, 2.48, 0.84)
                band("Trim", edge, m, 2.91, width, 0.18, 1.02)
                band("Inlay", gold, m, 3.09, width, 0.055, 0.91)
                band("Beam", wood, m, H - 1.55, width, 1.06, 1.12)
                if width > 2:
                    count = ceil(width / 7)
                    for j in range(count):
                        a1 = a + (j + 0.5) * width / count
                        band("Post", wood, a1, 0, 0.52, H - 0.48, 1.04)
                        band("Trim", edge, a1, H - 2.13, 0.81, 0.6, 1.27)
                        band("Hardware", gold, a1, H - 2.23, 0.86, 0.1, 1.32)
                        if not simple and width / count > 3:
                            for sign in [-1, 1]:
                                band(
                                    "Frame",
                                    edge,
                                    a1 + sign * width / count * 0.26,
                                    0.65,
                                    width / count * 0.32,
                                    1.96,
                                    0.86,
                                )
                                band(
                                    "Panel",
                                    wood,
                                    a1 + sign * width / count * 0.26,
                                    0.78,
                                    width / count * 0.32 - 0.21,
                                    1.7,
                                    0.88,
                                )
                continue
            bottom = gap["bottom"]
            h = gap["height"]
            top = bottom + h
            band("Wall", cream, m, top, width, H - 0.48 - top, 0.76, solid=True)
            fitted=False
            if not bottom and (gap["kind"]=="closed" or gap["id"] in o.get("doorways",{})):
                from entrances import fit
                px,pz=(m,wall["z"]) if xdir else (wall["x"],m)
                angle=(0 if pz<D/2 else 180) if xdir else (-90 if px<W/2 else 90)
                cfg=o.get("doorways",{}).get(gap["id"],o.get("entry",{}))
                fit(k,dict(entry=cfg),(width,h),(px-W/2,y,pz),o.get("_tier","high"),"steel" if industrial else "panel",angle,"Entry"+str(len(getattr(k,"entries",[]))),gap["kind"]=="closed")
                fitted=True
            if flat:
                if bottom:
                    band("Wall", cream, m, 0, width, bottom, 0.76, solid=True)
                    band("Pane", (98, 173, 210), m, bottom, width, h, 0.76, solid=True)
                elif gap["kind"] == "closed" and not fitted:
                    band("Door", wood, m, 0, width, h, 0.76, solid=True)
                continue
            band("Frame", wood, m, top - 0.04, width + 0.68, 0.52, 1.22)
            band("Trim", gold, m, top + 0.48, width + 0.9, 0.085, 1.26)
            for u in (a, b):
                band("Frame", wood, u, 0, 0.41, top, 1.04, solid=True)
                band("Hardware", gold, u, 0.16, 0.46, 0.27, 1.1)
            if bottom:
                band("Wall", wood, m, 0, width, bottom, 0.76, solid=True)
                band("Trim", edge, m, bottom - 0.24, width + 0.62, 0.24, 1.43)
                px, pz = (m, wall["z"]) if xdir else (wall["x"], m)
                sign = 1 if (pz < D / 2 if xdir else px < W / 2) else -1
                if o.get("glass") == "open":
                    continue
                if o.get("window", {}).get("shape") == "arch":
                    from fanlight import insert

                    insert(
                        k,
                        o,
                        idx,
                        px - W / 2,
                        y + bottom,
                        pz,
                        width,
                        h,
                        o.get("_tier", "medium" if simple else "high"),
                        use,
                        True,
                        wall["axis"],
                        sign,
                        0.76,
                    )
                    p["collision"].append(
                        [
                            "Glass",
                            px,
                            y + bottom,
                            pz,
                            width if xdir else 0.075,
                            h,
                            0.075 if xdir else width,
                        ]
                    )
                    idx += 1
                    continue
                if o.get("glass") != "open":

                    def pane(a, b):
                        return point(px + a if xdir else px, y + bottom + b, pz if xdir else pz + a)

                    k.face(
                        "Glass",
                        (168, 213, 243),
                        pane(-width / 2, 0),
                        pane(-width / 2, h),
                        pane(width / 2, h),
                        pane(width / 2, 0),
                    )
                    p["collision"].append(
                        [
                            "Glass",
                            px,
                            y + bottom,
                            pz,
                            width if xdir else 0.075,
                            h,
                            0.075 if xdir else width,
                        ]
                    )
                    window_dressing.dress(
                        k,
                        o,
                        idx,
                        px - W / 2,
                        y + bottom,
                        pz,
                        width,
                        h,
                        o.get("_tier", "medium" if simple else "high"),
                        use,
                        True,
                        wall["axis"],
                        sign,
                    )
                    idx += 1
                for j in [-1, 1]:
                    band("Frame", wood, m + j * width / 6, bottom, 0.124, h, 0.21)
                for j in [1, 2]:
                    band("Frame", wood, m, bottom + h * j / 3, width, 0.122, 0.24)
            elif fitted:
                continue
            else:
                band("Glow" if industrial else "Inlay", accent, m, top + 0.15, width - 0.32, 0.12, 1.26)
                band("Inlay", gold, m, 0.012, width, 0.029, 0.95)
                if industrial:
                    for u in (a, b):
                        band("Inlay", accent, u, 0.51, 0.43, h - 0.6, 1.1)
    box("Ceiling", cream, W / 2, F * H - 0.48, D / 2, W, 0.48, D, True)
    box("Roof", ink, W / 2, F * H, D / 2, W + 2, 0.59, D + 2)
    box("Fascia", edge, W / 2, F * H + 0.59, D / 2, W + 1.5, 0.18, D + 1.5)
    if not simple and not o.get("_studTier"):
        from surface_depth import fitted_roof
        fitted_roof(k,o,W,D,F*H+.77)
    for l in range(F):
        for j in range(1, ceil(D / 8)):
            z = D * j / ceil(D / 8)
            start = 0 if l == F - 1 or z > 39 else 10 if use == "inn" else W
            if start < W:
                box("Beam", wood, (W + start) / 2, (l + 1) * H - 1.18, z, W - start, 0.66, 0.53, True)
    for s in p["stairs"]:
        # Inset diagonal stringer and graduated wainscot under each flight.
        for side in [-1, 1]:
            x = s["x"] + side * 4.04
            for y, col in [(0, ink), (-0.5, edge), (-0.77, gold)]:
                rod(
                    (x, 1 + y, s["start"] + 1),
                    (x, H - 0.3 + y, s["end"]),
                    0.11 if y != -0.77 else 0.044,
                    col,
                    "Rail",
                )
            for j in range(2, s["count"], 3):
                h = j * s["rise"] - 0.96
                if h > 0:
                    box("Post", wood, x, 0, s["start"] + (j + 0.4) * s["run"], 0.17, h, 0.42)

        x = s["x"]
        dz = s["run"]
        dy = s["rise"]
        for j in range(s["count"]):
            z = s["start"] + (j + 0.5) * dz
            y = dy * (j + 1)
            box("Tread", edge, x, 0, z, 8, y, dz, True)
            box("Inlay", gold, x, y - 0.115, z - dz / 2, 8, 0.09, 0.05)
            for a in [x - 3.91, x + 3.91]:
                box("Railing", wood, a, y, z, 0.23, 3.43, 0.24, True)
                if j:
                    rod((a, y - dy + 3.35, z - dz), (a, y + 3.35, z), 0.165, edge, "Rail")
                    rod((a, y - dy + 1.68, z - dz), (a, y + 1.68, z), 0.08, gold)
    for x, z, u, v in p.get("rails", []):
        box("Railing", wood, (x + u) / 2, H, (z + v) / 2, u - x, 1.02, v - z, True)
        box("Rail", edge, (x + u) / 2, H + 3.13, (z + v) / 2, u - x + 0.15, 0.26, v - z + 0.15, True)
        n = ceil(max(u - x, v - z) / 1.6)
        for j in range(n + 1):
            a, b = (x + u) / 2, (z + v) / 2
            if u - x > 1:
                a = x + j * (u - x) / n
            else:
                b = z + j * (v - z) / n
            box("Railing", wood, a, H + 1.02, b, 0.18, 2.11, 0.18)
            box("Hardware", gold, a, H + 2.87, b, 0.24, 0.15, 0.24)

    def medallion(x, z, y, r):
        for j, (t, col) in enumerate(
            [
                (1, ink),
                (0.98, gold),
                (0.955, accent),
                (0.89, ink),
                (0.87, accent),
                (0.4, wood),
                (0.35, gold),
                (0.31, ink),
            ]
        ):
            disk(x, y + 0.015 + j * 0.005, z, r * t, 0.005, col, "Inlay", 56)
        for i in range(12):
            a = i * pi / 6
            disk(x + cos(a) * r * 0.92, y + 0.031, z + sin(a) * r * 0.92, 0.106, 0.01, cream)

    if use == "objective":
        medallion(W / 2, D / 2, 0, 7)
        for i in range(8):
            a = i * pi / 4
            rod(
                (W / 2 + cos(a) * 7, H * 2 - 3, D / 2 + sin(a) * 7),
                (W / 2 + cos(a + pi / 4) * 7, H * 2 - 3, D / 2 + sin(a + pi / 4) * 7),
                0.12,
                gold,
                "Glow",
            )
        for x in [11, W - 11]:
            for z in [12, 32]:
                box("Inlay", accent, x, 0.027, z, 0.2, 0.018, 9)
    elif use == "spawn":
        for pad in p["pads"]:
            medallion(pad["x"], pad["z"], 0, 2.21)
        for x in [10, W - 10]:
            for j in range(3):
                for t in [-1, 1]:
                    z = 4 + 1.54 * j + (20 if x == W / 2 else 0)
                    rod((x, 0.06, z), (x + t * 1.45, 0.06, z + 1), 0.093, accent, "Inlay")
        for x, z in [(W / 2, 13.54), (13, 13.54), (W - 13, 13.54)]:
            box("Panel", ink, x, 4, z, 8, 5, 0.17)
            for i in [-1, 1]:
                d = 1 if x > W / 2 else -1
                rod(
                    (x + 2 * d, 6.5, z + 0.11),
                    (x - d * 0.5, 6.5 + i * 1.86, z + 0.11),
                    0.24,
                    accent,
                    "Inlay",
                )
                rod((x, 6.5, z + 0.11), (x - d * 1.95, 6.5 + i * 1.39, z + 0.11), 0.11, gold, "Glow")
    elif use in ("inn", "bar", "house") and not c.get("custom"):
        for x, z in [(17, 15), (W - 10, 14)] if use != "house" else [(10, 25)]:
            for i, col in enumerate([ink, accent, gold, accent]):
                box("Inlay", col, x, 0.005 + i * 0.004, z, 12 - i * 0.42, 0.004, 11 - i * 0.42)

    positions = [
        (W * 0.5, 17, 0),
        (W * 0.3, 29, 0),
        (W * 0.72, 30, 0),
        (W * 0.5, D - 6, 0),
        (W * 0.21, 9, 0),
        (W * 0.81, 9, 0),
    ]
    if use in ("inn", "bar"):
        positions = [
            (25, D - 14, 0),
            (18, D - 16, 0),
            (32, D - 16, 0),
            (17, 15, 0),
            (W - 10, 14, 0),
            (W - 8, D - 12, 0),
            (7, D - 10, 0),
        ]
    if use == "house":
        positions = [(13, 11, 0), (10, 25, 0), (21, 31, 0), (39, 10, 0), (38, 28, 0)]
    if F == 2:
        positions.extend([(20, D - 6, 1), (W - 11, D - 6, 1)])
        if use == "inn":
            positions.extend([(17 + 15 * j, 11, 1) for j in range(3)])
        else:
            positions.extend([(W / 2, 20, 1), (W / 2, 30, 1)])
    if use == "objective":
        for side in (-1, 1):
            for z in [7, 18, 29]:
                x = W - 0.57 if side == 1 else 0.57
                box("Panel", accent, x, H + 1, z, 0.2, 10.4, 5.5)
                for dz in [-2.46, 2.46]:
                    box("Hardware", gold, x - side * 0.11, H + 1, z + dz, 0.08, 10.4, 0.1)
                for sign in [-1, 1]:
                    for j in [-1, 1]:
                        rod(
                            (x - side * 0.2, H + 6.2 + sign * 2.7, z),
                            (x - side * 0.2, H + 6.2, z + j * 1.51),
                            0.095,
                            gold,
                        )
        for j in range(12):
            a = j * pi / 6
            x = W / 2 + cos(a) * 6.2
            z = D / 2 + sin(a) * 6.2
            rod((x, H * 2 - 3, z), (x, H * 2 - 0.52, z), 0.06, gold)
            disk(x, H * 2 - 4, z, 0.21, 0.97, gold, "Glow")
        for x in [W / 2 - 7, W / 2 + 7]:
            for i in range(3):
                box("Hardware", gold, x + i * 0.14, H + 1, D - 0.56, 0.09, 9, 0.08)
        for x in [W / 2 - 8, W / 2 + 8]:
            rod((x, H + 1, D - 0.52), (x, H + 10, D - 0.52), 0.08, gold, "Glow")
    if use == "spawn":
        for x in [4, W - 4]:
            for z in [14, 21, 28]:
                box("Glow", cream, x, H - 1.4, z, 5, 0.15, 0.34)
            for side in [-1, 1]:
                box("Inlay", accent, x + side * 2.8, 0.018, 18, 0.22, 0.016, 23)
    if not flat and use in ("house", "inn", "bar"):
        # Edge light and warm pools on leaded windows and at the hearth.
        if use == "house" and not c.get("custom"):
            p["lamps"].append(
                dict(at=[4.1, 2, 12], color=[1, 0.29, 0.06], power=450, radius=0.9, range=12)
            )
        for w in p["walls"]:
            for g in w["gaps"]:
                if g["kind"] != "window":
                    continue
                a = g["at"]
                east = w["axis"] == "z"
                y = H * w["level"] + g["bottom"]
                x = (W - 1 if w["x"] else 1) if east else a
                z = a if east else 1
                if len(p["lamps"]) < (2 if use == "inn" else 3):
                    p["lamps"].append(
                        dict(at=[x, y + 3, z], color=[0.57, 0.78, 1], power=960, radius=1.7, range=15)
                    )
                # A fitted dressing already owns the header and both gathered leaves.
                if getattr(k, "dressings", None) or o.get("glass") == "open":
                    continue
                for j in [-1, 1]:
                    for m in range(4):
                        t = a + j * (g["width"] / 2 - 0.4 + 0.21 * m)
                        box(
                            "Fabric",
                            tone(accent, 0.88 + 0.12 * (m % 2)),
                            x if east else t,
                            y - 0.82,
                            t if east else z,
                            0.25 if east else 0.22,
                            g["height"] + 1.15,
                            0.22 if east else 0.25,
                        )
                rod(
                    (
                        x if east else a - g["width"] / 2 - 0.7,
                        y + g["height"] + 0.45,
                        a - g["width"] / 2 - 0.7 if east else z,
                    ),
                    (
                        x if east else a + g["width"] / 2 + 0.7,
                        y + g["height"] + 0.45,
                        a + g["width"] / 2 + 0.7 if east else z,
                    ),
                    0.085,
                    gold,
                )
    if c.get("custom"):
        positions = [(W / 2, D / 2, 0)]
    for x, z, l in c.get("lights", positions):
        if not (1 < x < W - 1 and 1 < z < D - 1 and 0 <= l < F):
            raise ValueError("light outside room")
        top = (l + 1) * H - 0.54
        if F == 2 and l == 0 and z < 36 and (use != "inn" or x <= 10):
            top += H
        bottom = top - 2.27
        rod((x, top, z), (x, bottom + 1, z), 0.069, ink)
        disk(x, bottom, z, 0.64, 1.05, (255, 221, 150), "Glow", 8)
        for j in [0, 1]:
            disk(x, bottom + 1.03 * j, z, 0.81, 0.14, wood)
        for j in range(4):
            a = j * pi / 2
            rod(
                (x + 0.62 * cos(a), bottom, z + 0.62 * sin(a)),
                (x + 0.62 * cos(a), bottom + 1, z + 0.62 * sin(a)),
                0.05,
                ink,
            )
        p["lamps"].append(
            dict(
                at=[x, bottom - 0.65, z],
                color=[0.55, 0.8, 1] if industrial else [1, 0.69, 0.39],
                power=(3800 if top > 20 and l == 0 else 1730)
                * (0.48 if c["state"] == "abandoned" else 1),
                radius=1.32,
                range=23,
            )
        )
    k.assets = {}
    for s in p["stations"]:
        n = s["asset"]
        seed = s.get("seed", c["seed"])
        key = (n, seed)
        if key not in k.assets:
            k.assets[key] = make(n, c["style"], seed, simple, c["state"])
        w, h, d = SIZE[n]
        if s["yaw"] % 180:
            w, d = d, w
        p["collision"].append([s["id"], s["x"], s["level"] * H, s["z"], w, h, d])
    window_glass.apply(k, o.get("window", {}).get("finish", "clear"))
    return k
