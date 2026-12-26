"""Fit hardware, folded fabric and slats in the frame's local coordinates."""

from math import cos, sin, pi, radians
from random import Random
from kit_geometry import Kit, tint
import window_interiors

CLOTH = ("linen", "sheer", "velvet", "blackout", "lace", "draped", "torn", "cafe", "roman", "noren")
BLINDS = ("venetian", "vertical", "wooden", "roller", "bamboo", "industrial", "security", "damaged")
STYLES = CLOTH + BLINDS + ("none", "auto", "curtains", "blinds")
DEFAULTS = {
    "office": "venetian",
    "lab": "vertical",
    "laboratory": "vertical",
    "bedroom": "blackout",
    "hotel": "draped",
    "bar": "cafe",
    "restaurant": "cafe",
    "shop": "none",
    "bakery": "none",
    "shoji": "bamboo",
    "japanese": "noren",
    "industrial": "industrial",
    "warehouse": "industrial",
    "palace": "velvet",
    "abandoned": "torn",
    "bathroom": "roller",
    "spawn": "none",
    "arena": "none",
    "modern": "sheer",
    "victorian": "lace",
    "horror": "torn",
    "gothic": "velvet",
    "scifi": "none",
}


def dress(target, o, idx, x, y, z, w, h, tier, use="house", real=True, axis="x", direction=1):
    if tier in ("low", "slop") or o.get("glass") in ("open", "sky", "night"):
        return
    cfg = dict(o.get("window", {}))
    if "windowsByIndex" in o:
        cfg.update(o["windowsByIndex"].get(str(idx), {}))
    use = cfg.get("use", use)
    rng = Random(str(o.get("seed", 7)) + "-" + str(idx))
    style = cfg.get("treatment", "auto")
    if style not in STYLES:
        raise ValueError("unknown window treatment " + style)
    if style == "auto":
        style = DEFAULTS.get(use, rng.choice(["linen", "sheer", "linen", "wooden"]))
    style = {"curtains": "linen", "blinds": "venetian"}.get(style, style)
    opening = cfg.get("open", rng.choice([0.18, 0.32, 0.59, 0.74]))
    angle = cfg.get("angle", 27)
    if not (0 <= opening <= 1 and -85 <= angle <= 85):
        raise ValueError("window open must be 0..1 and angle -85..85")
    full = tier in ("high", "hero")
    room = "real" if real else cfg.get("room", "shallow" if full else "backdrop")
    if room not in ("real", "shallow", "backdrop", "none"):
        raise ValueError("bad window room")
    lit = cfg.get("lit", o.get("lit", False) or (o.get("night", False) and rng.random() < 0.68))
    if tier == "far":
        style = "none"
        room = "real" if real else "backdrop"
    k = Kit()

    def box(role, col, x, y, z, a, b, c, tilt=0):
        k.box(role, col, (x, y, z), (a, b, c), tilt)

    metal = (80, 61, 45)
    ivory = (219, 202, 169)
    if full:
        for sign in [-1, 1]:
            box("Seal", (53, 47, 42), 0.489 * sign, 0.5, 0.092, 0.022, 1, 0.048)
            box("Seal", (53, 47, 42), 0, 0.5 + 0.49 * sign, 0.092, 0.96, 0.02, 0.048)
        box("Latch", metal, 0.443, 0.42, 0.134, 0.074, 0.019, 0.045)
        box("Latch", (190, 147, 74), 0.47, 0.42, 0.132, 0.026, 0.067, 0.047)
    if style in CLOTH:
        cloth = "Voile" if style in ("sheer", "lace") else "Fabric"
        col = cfg.get(
            "color",
            {
                "velvet": (128, 38, 50),
                "torn": (119, 100, 77),
                "noren": (45, 73, 107),
                "blackout": (65, 83, 102),
                "lace": (246, 229, 202),
                "sheer": (242, 233, 215),
            }.get(style, rng.choice([ivory, (137, 159, 158), (195, 149, 106)])),
        )
        top = 0.59 if style == "cafe" else 0.995
        box("Rail", metal, 0, top, 0.34, 1.048, 0.017, 0.044)
        folds = 18 if full else 10
        for s in [-1, 1]:
            if full:
                for j in range(6):
                    box(
                        "Rail",
                        metal,
                        s * (0.49 - j * (1 - opening) * 0.078),
                        top - 0.014,
                        0.34,
                        0.012,
                        0.044,
                        0.06,
                    )
                box("Rail", metal, 0.493 * s, top, 0.234, 0.022, 0.035, 0.22)
            phase = rng.random()

            def point(i, j):
                t = i / folds
                f = j / 6
                span = 0.487 * (1 - opening * 0.94)
                if cfg.get("side") in ("left", "right"):
                    span = 0.488 * (1 - 0.95 * opening) if (cfg["side"] == "left") == (s < 0) else 0.488
                if style == "draped":
                    span *= 1 - 0.65 * sin(pi * f) ** 2
                wave = cos(phase + t * 7 * pi + f * 0.37)
                rip = (0.12 * sin(t * 38) + 0.07 * cos(t * 19)) if style == "torn" else 0
                return (
                    s * (0.495 - span * t),
                    top * (1 - 0.966 * f) + f * f * (0.008 * wave + rip),
                    0.34 + 0.079 * wave * min(1,6*f) + 0.032 * sin(f * pi),
                )

            if full:
                from fabric_build import sheet
                thickness = .012 if cloth == "Voile" else .028 if style == "velvet" else .018
                repeat = 1.6 if cloth == "Voile" else 2.5
                sheet(k, cloth, folds, 6, point,
                      lambda i,j:(0,0,thickness*(1.55 if j==6 else 1)),
                      lambda i,j:(w*.52*i/folds/repeat,h*top*j/6/repeat),
                      lambda i,j:tint(col, .83 if j==5 else .97+.035*cos(phase+i)),
                      lambda i,j:(style=="torn" and j>=4 and i%7==0) or
                                 (style=="lace" and j==4 and i%2==1),
                      flip=s>0,thickness=thickness/repeat)
            for i in range(0 if full else folds):
                for j in range(6):
                    if style == "torn" and j >= 4 and i % 7 == 0:
                        continue
                    if style == "lace" and j == 4 and i % 2 == 1:
                        continue
                    k.face(
                        cloth,
                        tint(col, 0.87 + 0.12 * cos(phase + (i + 0.5) * 7 * pi / folds)),
                        point(i, j),
                        point(i + 1, j),
                        point(i + 1, j + 1),
                        point(i, j + 1),
                    )
            if style == "draped":
                box(
                    "Rail",
                    (194, 143, 66),
                    s * (0.495 - span0(opening) / 2),
                    0.51,
                    0.345,
                    span0(opening) + 0.015,
                    0.028,
                    0.208,
                )
    elif style in BLINDS:
        col = {
            "wooden": (138, 92, 58),
            "bamboo": (193, 152, 92),
            "industrial": (88, 98, 102),
            "security": (79, 86, 90),
        }.get(style, ivory)
        box("Rail", metal, 0, 0.97, 0.32, 0.982, 0.06, 0.14)
        if style == "vertical":
            n = 18 if full else 8
            for i in range(round(n * (1 - opening))):
                x = (i + 0.5) / n - 0.5
                dx = 0.49 * cos(radians(angle)) / n
                dz = 0.12 * sin(radians(angle))
                k.face(
                    "Slat",
                    tint(col, 0.91 + 0.075 * (i % 2)),
                    (x - dx, 0.05, 0.32 - dz),
                    (x + dx, 0.05, 0.32 + dz),
                    (x + dx, 0.94, 0.32 + dz),
                    (x - dx, 0.94, 0.32 - dz),
                )
        elif style == "roller":
            if opening < 1:
                box(
                    "Fabric",
                    col,
                    0,
                    0.94 - 0.45 * (1 - opening),
                    0.32,
                    0.967,
                    0.90 * (1 - opening),
                    0.023,
                )
        else:
            n = (30 if style == "bamboo" else 22) if full else 9
            for i in range(round(n * (1 - opening))):
                if style == "damaged" and i % 5 == 2:
                    continue
                box(
                    "Slat",
                    tint(col, 0.92 + 0.08 * (i % 2)),
                    0,
                    0.94 - (i + 0.5) * 0.9 / n,
                    0.32,
                    0.951,
                    0.21 / n,
                    0.96 / n,
                    radians(angle + (rng.randrange(-28, 28) if style == "damaged" else 0)),
                )
            if full and opening < 1:
                for s in [-1, 1]:
                    box(
                        "Rail",
                        metal,
                        s * 0.37,
                        0.94 - 0.45 * (1 - opening),
                        0.465,
                        0.005,
                        0.9 * (1 - opening),
                        0.009,
                    )
            box("Rail", col, 0, 0.92 - round(n * (1 - opening)) * 0.9 / n, 0.32, 0.96, 0.018, 0.115)
    if room in ("shallow", "backdrop"):
        window_interiors.furnish(
            k, use, 0.78 if room == "shallow" else 0.21, lit, rng, room == "shallow", o.get("_head", 1.1)
        )
    if cfg.get("planter") and full and (not o.get("kind") == "building" or not o.get("planters", True)):
        box("Planter", (149, 72, 43), 0, -0.027, -1.06, 0.86, 0.135, 0.45)
        for i in range(12):
            px = rng.uniform(-0.39, 0.39)
            box("Sprig", (68, rng.randrange(95, 155), 48), px, 0.094, -1.06, 0.038, 0.132, 0.054)
            box(
                "Sprig",
                rng.choice([(230, 124, 124), (236, 196, 107)]),
                px,
                0.163,
                -1.06,
                0.038,
                0.032,
                0.063,
            )
    if full and cfg.get("weathered", use in ("horror", "abandoned")):
        for i in range(16):
            box(
                "Patina",
                rng.choice([(103, 87, 65), (137, 111, 72), (105, 113, 83)]),
                rng.uniform(-0.46, 0.46),
                0.02,
                -0.032,
                rng.uniform(0.005, 0.043),
                rng.uniform(0.008, 0.04),
                0.005,
            )
    for role, faces in k.groups.items():

        def world(p):
            a, b, c = p
            if role in ("Display", "Glow", "RoomBack"):
                c = 0.59 + c * min(4.2, w * 0.79)
            elif role == "Slat" and style != "vertical":
                c = 0.32 + (c - 0.32) * min(h, 6)
            if axis == "x":
                return x + a * w, y + b * h, z + direction * c
            return x + direction * c, y + b * h, z - a * w

        for index,(tri, normal, color) in enumerate(faces):
            points = tuple(world(p) for p in (tri if direction == 1 else tri[::-1]))
            target.face(role, color, *points)
            if role in ("Fabric","Voile"):
                if k.uv.get(role):
                    tex = k.uv[role][3*index:3*index+3]
                    target.uv[role].extend(tex if direction == 1 else tex[::-1])
                else:
                    # Roller blinds include end faces and can share a batch with sewn curtains.
                    drop = max(range(3),key=lambda a:abs(normal[a]))
                    tex = [(u*w/2.5 if drop!=0 else t/2.5, -v*h/2.5 if drop!=1 else t/2.5)
                           for u,v,t in tri]
                    target.uv[role].extend(tex if direction == 1 else tex[::-1])
    if lit and room == "shallow":
        if not hasattr(target, "windowLights"):
            target.windowLights = []
        target.windowLights.append([x, y + h * 0.64, z + 1.5])
    if not hasattr(target, "dressings"):
        target.dressings = []
    target.dressings.append(dict(index=idx, use=use, treatment=style, open=opening, room=room, lit=lit))


def span0(opening):
    return 0.487 * (1 - opening * 0.94) * 0.35
