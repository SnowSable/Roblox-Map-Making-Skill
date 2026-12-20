"""Door and gate builder. Local front is -Z. All movable surface names share a leaf prefix."""

from math import pi, cos, sin, ceil
from random import Random
from kit_geometry import Kit, tint
from pieces import tube
from architecture import bevel
from windows import arc
from fanlight import tracery
from io import BytesIO
from PIL import Image, ImageDraw, ImageFont

KINDS = {"door", "gate", "cellFront", "cellDoor", "prisonGate", "entrance"}
FAMILIES = {
    "Residential": [
        "panel",
        "fourPanel",
        "hotel",
        "geometric",
        "diagonal",
        "minimal",
        "horizontal",
        "modernGlass",
        "vertical",
        "premium",
        "cottage",
        "french",
        "double",
        "arched",
        "barn",
        "medieval",
        "gothic",
        "shoji",
        "fantasy",
        "shop",
    ],
    "Steel": [
        "steel",
        "vented",
        "utility",
        "fire",
        "hospital",
        "security",
        "warehouse",
        "lab",
        "blast",
        "bunker",
        "roller",
    ],
    "Prison": [
        "cell",
        "observation",
        "service",
        "barred",
        "slidingCell",
        "cellFront",
        "corridor",
        "containment",
    ],
    "Gates": ["compound", "perimeter", "doubleGate", "gardenGate", "ironGate", "slidingGate"],
}
TYPES = sum(FAMILIES.values(), [])
PALETTE = {
    "oak": (202, 154, 95),
    "walnut": (111, 65, 41),
    "mahogany": (119, 49, 31),
    "pine": (218, 175, 118),
    "paint": (75, 116, 111),
    "weathered": (132, 106, 78),
    "ebony": (57, 38, 32),
    "steel": (95, 109, 125),
    "blue": (43, 73, 113),
    "galvanized": (166, 170, 163),
    "iron": (54, 55, 54),
    "bronze": (154, 104, 53),
    "white": (207, 203, 191),
}
GOLD = (218, 165, 82)
SILVER = (195, 201, 204)
DARK = (44, 40, 39)


def choose(o):
    return o.get(
        "design",
        {
            "gate": "ironGate",
            "prisonGate": "corridor",
            "cellFront": "cellFront",
            "cellDoor": "cell",
            "entrance": "arched",
        }.get(o.get("kind"), "panel"),
    )


def hardware(k, p, style, x, y, w, h, side, handle, metal, hi, hinged):
    def box(c, x, y, z, a, b, d):
        k.box(p + "Metal", c, (x, y, z), (a, b, d))

    def rod(a, b, r, col=metal):
        tube(k, p + "Metal", col, a, b, r, n=12 if hi else 6)

    if hinged and hi:
        for t in [0.14, 0.52, 0.86]:
            u = x - side * w / 2
            rod((u, t * h - 0.26, -0.17), (u, t * h + 0.26, -0.17), 0.067)
            box(metal, u + side * 0.13, t * h, -0.141, 0.26, 0.38, 0.05)
    if handle == "none":
        return
    for f in [-1, 1]:
        u = x + side * (w / 2 - min(0.45, w * 0.2))
        v = y
        box(tint(metal, 0.66), u, v, 0.16 * f, 0.224, 0.689, 0.078)
        if handle == "pull":
            for a in [-0.99, 0.99]:
                rod((u, v + a, 0.16 * f), (u, v + a, 0.44 * f), 0.057)
            rod((u, v - 1.09, 0.44 * f), (u, v + 1.09, 0.44 * f), 0.066)
        elif handle == "bar":
            box(metal, x, v, 0.33 * f, w * 0.88, 0.19, 0.18)
            for s in [-1, 1]:
                box(DARK, x + s * w * 0.37, v, 0.21 * f, 0.18, 0.31, 0.18)
        elif handle == "reader":
            box(DARK, u, v, 0.22 * f, 0.33, 0.72, 0.16)
            box((97, 209, 153), u, v + 0.17, 0.309 * f, 0.205, 0.048, 0.02)
        else:
            rod((u, v + 0.1, 0.16 * f), (u, v + 0.1, 0.39 * f), 0.085)
            if handle == "knob":
                rod((u, v + 0.1, 0.34 * f), (u, v + 0.1, 0.51 * f), 0.167)
            elif handle == "ring":
                for i in range(16):

                    def pt(j):
                        return u + 0.18 * cos(j * pi / 8), v - 0.075 + 0.18 * sin(j * pi / 8), 0.39 * f

                    rod(pt(i), pt(i + 1), 0.034)
            else:
                rod((u, v + 0.1, 0.39 * f), (u - side * min(w * 0.29, 0.68), v + 0.1, 0.39 * f), 0.069)
        if hi:
            rod((u, v - 0.16, 0.19 * f), (u, v - 0.16, 0.21 * f), 0.058, DARK)
            for a in [-0.29, 0.29]:
                rod((u, v + a, 0.193 * f), (u, v + a, 0.212 * f), 0.018)


def plaque(k, p, x, y, text):
    text = str(text)[:8]
    im = Image.new("RGB", (256, 96), (49, 44, 39))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((3, 3, 252, 92), 9, outline=(200, 151, 75), width=4)
    try:
        font = ImageFont.truetype("arialbd.ttf", min(65, 332 // max(len(text), 1)))
    except OSError:
        font = ImageFont.load_default(size=min(65, 332 // max(len(text), 1)))
    d.text((128, 48), text, font=font, fill=(253, 217, 149), anchor="mm")
    raw = BytesIO()
    im.save(raw, "PNG")
    g = p + "Plate"
    k.textures[g] = raw.getvalue()
    k.face(
        g,
        (255, 255, 255),
        (x + 0.55, y - 0.205, -0.236),
        (x - 0.55, y - 0.205, -0.236),
        (x - 0.55, y + 0.205, -0.236),
        (x + 0.55, y + 0.205, -0.236),
    )
    k.uv[g] = [(0, 1), (1, 1), (1, 0), (0, 1), (1, 0), (0, 0)]


def mechanism(o, style):
    slide = style in (
        "slidingCell",
        "corridor",
        "slidingGate",
        "cellFront",
        "shoji",
        "blast",
        "containment",
        "warehouse",
    )
    motion = o.get(
        "motion",
        "slide"
        if slide
        else "lift"
        if style == "roller"
        else "sealed"
        if style == "perimeter"
        else "swing",
    )
    return motion


def make(o, tier="high", opening=None):
    style = choose(o)
    if style not in TYPES:
        raise ValueError("unknown door design " + str(style))
    steel = style not in FAMILIES["Residential"]
    gate = style in FAMILIES["Gates"] + ["barred", "slidingCell", "corridor", "cellFront"]
    pair = o.get(
        "double",
        style in ("double", "arched", "doubleGate", "compound", "blast", "french", "containment"),
    )
    motion = mechanism(o, style)
    if motion not in ("sealed", "swing", "pivot", "slide", "lift", "fold", "roll", "open"):
        raise ValueError("invalid door motion")
    hi = tier in ("high", "hero")
    flat = tier in ("low", "slop", "far")
    W, H = opening or (o.get("width", 9 if pair else 5.45), o.get("height", 8.75))
    if not 2.5 <= W <= 60 or not 4 <= H <= 50:
        raise ValueError("check door opening dimensions")
    col = PALETTE[o.get("finish", "steel" if steel else "oak" if style == "cottage" else "walnut")]
    wood = o.get("color", col)
    metal = SILVER if steel else GOLD
    if tier == "slop":
        wood = (62, 146, 243) if steel else (241, 121, 27)
    k = Kit()
    k.entries = []
    k.fixed = []
    rng = Random(o.get("seed", 7))

    def box(g, c, x, y, z, w, h, d):
        k.box(g, c, (x, y, z), (w, h, d))

    def fixed(x, y, z, w, h, d):
        k.fixed.append([x, y, z, w, h, d])

    def rail(g, c, x, y, z, w, h, d):
        if hi:
            bevel(k, g, c, x, y, z, w, h, d, 0.045)
        else:
            box(g, c, x, y, z, w, h, d)

    frame = tint(wood, 0.73)
    frameRole = "DoorSteel" if steel else "DoorFrame"
    if o.get("frame", True):
        for s in (-1, 1):
            rail(frameRole, frame, s * (W / 2 + 0.174), H / 2, 0, 0.348, H, 0.64)
            fixed(s * (W / 2 + 0.174), 0, 0, 0.348, H, 0.64)
            if not flat:
                box(frameRole, tint(wood, 1.21), s * (W / 2 + 0.116), H / 2, -0.354, 0.124, H, 0.081)
                box(frameRole, DARK, s * (W / 2 + 0.022), H / 2, 0.176, 0.044, H, 0.051)
        rail(frameRole, frame, 0, H + 0.17, 0, W + 0.72, 0.34, 0.64)
        fixed(0, H, 0, W + 0.72, 0.34, 0.64)
        if not gate:
            box("Iron", metal, 0, 0.024, 0, W, 0.048, 0.58)
    if style == "cellFront":
        for s in (-1, 1):
            span = o.get("sideWidth", 2.6)
            if span < 0.65:
                raise ValueError("cell front needs at least 0.65 studs of side bars")
            x = s * (W / 2 + 0.35 + span / 2)
            fixed(x, 0, 0.23, span, H, 0.19)
            for y in (0.19, H * 0.42, H - 0.11):
                box("DoorSteel", wood, x, y, 0.23, span, 0.23, 0.18)
            for i in range(ceil(span / 0.42)):
                u = x + s * (i * 0.42 - span / 2 + 0.15)
                tube(k, "DoorSteel", wood, (u, 0, 0.23), (u, H, 0.23), 0.062, n=10 if hi else 5)
    if motion in ("slide", "lift", "fold", "roll"):
        box(
            "DoorSteel", frame, 0, H + 0.37, -0.39, W * (2 if motion == "slide" else 1) + 0.65, 0.64, 0.75
        )
        if hi:
            box("Iron", metal, 0, H + 0.13, -0.81, W + 0.42, 0.06, 0.09)
    if o.get("transom", style == "arched"):
        if opening:
            raise ValueError("reserve an arched transom above a standalone entrance")
        r = W / 2
        y = H + 0.34
        arc(k, frameRole, frame, 0, y, r, r + 0.35, -0.3, 0.3, 48)
        arc(k, frameRole, wood, 0, y, r + 0.06, r + 0.22, -0.37, -0.27, 48)
        tracery(k, 0, y, r, -0.11, metal, o.get("fanlight", "fan"))
        for i in range(48):

            def pt(j):
                return r * cos(j * pi / 48), y + r * sin(j * pi / 48), 0

            k.face("EntryGlass", (182, 210, 228), (0, y, 0), pt(i + 1), pt(i))
        fixed(0, y, 0, W, r, 0.14)
        if o.get("surround"):
            for j in range(23):
                arc(
                    k,
                    "Stone",
                    tint((184, 158, 128), rng.uniform(0.88, 1.12)),
                    0,
                    y,
                    r + 0.36,
                    r + 0.9,
                    -0.42,
                    0.52,
                    3,
                    pi * j / 23 + 0.002,
                    pi * (j + 1) / 23 - 0.002,
                )
            for s in [-1, 1]:
                rail("Stone", (197, 171, 141), s * (r + 0.627), H + 0.17, -0.081, 0.69, 0.35, 1.01)
                for j in range(9):
                    rail(
                        "Stone",
                        (184, 158, 128),
                        s * (r + 0.627),
                        H * (j + 0.5) / 9,
                        -0.081,
                        0.54,
                        H / 9 - 0.02,
                        0.84,
                    )
    if motion == "open":
        return k
    parts = 2 if pair else 1
    if not 1 <= o.get("angle", 94) <= 175 or o.get("seconds", 1.15) <= 0:
        raise ValueError("invalid door angle or duration")
    if motion == "fold":
        parts = 2
    if motion == "roll":
        parts = 12
    for i in range(parts):
        p = "Leaf" + str(i) + "_"
        w = (W / parts if motion != "roll" else W) - 0.051
        h = (H / parts if motion == "roll" else H) - (0.024 if motion == "roll" else 0.099)
        x = (i - (parts - 1) / 2) * W / parts if motion != "roll" else 0
        base = 0.062 if motion != "roll" else i * H / parts + 0.012
        side = 1 if (i == 0 if parts > 1 else o.get("hinge", "left") == "left") else -1
        pivot = x - side * (w / 2 - (w * 0.16 if motion == "pivot" else 0))
        depth = -0.543 if motion in ("slide", "roll", "lift") else 0
        k.entries.append(
            dict(
                prefix=p,
                mode=motion,
                pivot=[pivot, 0, -0.142],
                center=[x, base + h / 2, depth],
                size=[w, h, 0.26],
                side=side,
                travel=w + 0.2,
                angle=o.get("angle", 94),
                index=i,
                opening=[W, H],
                locked=o.get("locked", False),
                team=o.get("team", ""),
                key=o.get("key", ""),
                seconds=o.get("seconds", 1.15),
                autoClose=o.get("autoClose", 0),
                barred=gate,
            )
        )
        g = p + ("Steel" if steel else "Wood")

        def slab(cx, cy, width, height, c=wood):
            if width > 0.001 and height > 0.001:
                box(g, c, cx, cy, 0, width, height, 0.24)

        y = base + h / 2
        if motion == "roll":
            slab(x, y, w, h, tint(wood, 0.95 + 0.05 * (i % 2)))
            box(g, frame, x, base + 0.042, -0.137, w, 0.072, 0.063)
        elif gate:
            for s in [-1, 1]:
                slab(x + s * (w / 2 - 0.127), y, 0.254, h)
            for yy in [base + 0.165, base + h - 0.165, base + h * 0.42]:
                slab(x, yy, w - 0.49, 0.28)
            if style in ("compound", "perimeter"):
                for sign in [-1, 1]:
                    for j in range(-13, 14):
                        a = max(-0.5, -0.5 - j / 14)
                        b = min(0.5, 0.5 - j / 14)
                        if not flat:
                            tube(
                                k,
                                g,
                                wood,
                                (x + a * w, y + sign * (a + j / 14) * h, 0),
                                (x + b * w, y + sign * (b + j / 14) * h, 0),
                                0.024,
                                n=4,
                            )
                tube(
                    k,
                    g,
                    frame,
                    (x - w * 0.45, base + 0.24, -0.15),
                    (x + w * 0.45, base + h - 0.24, -0.15),
                    0.08,
                    n=6,
                )
            else:
                count = max(3, round((w - 0.5) / 0.44))
                for j in range(count):
                    u = x + (j - (count - 1) / 2) * (w - 0.52) / count
                    if flat:
                        box(g, wood, u, y, 0, 0.112, h, 0.11)
                    else:
                        tube(
                            k,
                            g,
                            wood,
                            (u, base + 0.22, 0),
                            (u, base + h - 0.22, 0),
                            0.061,
                            n=10 if hi else 6,
                        )
                    if style in ("gardenGate", "ironGate"):
                        tube(
                            k,
                            p + "Metal",
                            metal,
                            (u, base + h - 0.04, 0),
                            (u, base + h + 0.31, 0),
                            0.097,
                            0.006,
                            7,
                        )
            slab(x + side * (w / 2 - 0.4), h * 0.46, 0.72, 1.15, frame)
        else:
            # Build the door skin around actual sight apertures and service openings.
            cut = []
            if style in (
                "cottage",
                "modernGlass",
                "french",
                "shop",
                "hospital",
                "lab",
                "security",
                "observation",
                "cell",
                "service",
                "shoji",
                "fire",
            ):
                a, b = {
                    "cottage": (0.28, 0.23),
                    "cell": (0.12, 0.26),
                    "service": (0.39, 0.19),
                    "hospital": (0.24, 0.36),
                    "security": (0.25, 0.21),
                    "modernGlass": (0.2, 0.55),
                    "french": (0.77, 0.72),
                    "shop": (0.79, 0.78),
                    "shoji": (0.84, 0.84),
                    "fire": (0.14, 0.32),
                }.get(style, (0.63, 0.46))
                cut.append(
                    (
                        x + (0.18 * w if style == "modernGlass" else 0),
                        h * min(0.74, 0.95 - b / 2),
                        w * a,
                        h * b,
                        "pane",
                    )
                )
            if style in ("utility", "vented", "service", "lab"):
                cut.append((x, h * 0.255, w * 0.55, h * 0.22, "hatch" if style == "service" else "vent"))
            cursor = base
            for u, v, a, b, kind in sorted(cut, key=lambda q: q[1]):
                low = v - b / 2
                slab(x, (low + cursor) / 2, w, low - cursor)
                cursor = v + b / 2
                for s in [-1, 1]:
                    width = (w - a) / 2 - s * (u - x)
                    slab(u + s * (a + width) / 2, v, width, b)
                    rail(g, frame, u + s * (a / 2 + 0.05), v, 0, 0.11, b + 0.18, 0.35)
                    rail(g, frame, u, v + s * (b / 2 + 0.05), 0, a, 0.11, 0.35)
                if kind == "pane":
                    k.face(
                        p + ("Shade" if style == "shoji" else "Glass"),
                        (202, 218, 215),
                        (u - a / 2, low, 0),
                        (u - a / 2, cursor, 0),
                        (u + a / 2, cursor, 0),
                        (u + a / 2, low, 0),
                    )
                    if style in ("french", "shoji", "cottage", "shop"):
                        if style == "cottage":
                            pts = [
                                (u, low, 0),
                                (u - a * 0.49, v, 0),
                                (u, cursor, 0),
                                (u + a * 0.49, v, 0),
                                (u, low, 0),
                            ]
                            for start, end in zip(pts, pts[1:]):
                                tube(k, g, frame, start, end, 0.044, n=6)
                        else:
                            for j in range(1, 4):
                                box(g, wood, u, v + (j - 2) * b * 0.25, 0, a, 0.064, 0.112)
                            for j in [-1, 1]:
                                box(g, wood, u + j * a / 6, v, 0, 0.064, b, 0.112)
                elif kind == "vent":
                    box(g, DARK, u, v, 0.086, a, b, 0.057)
                    for j in range(10 if hi else 4):
                        n = 10 if hi else 4
                        k.box(
                            g, wood, (u, low + (j + 0.5) * b / n, -0.043), (a, 0.053, b / n * 1.25), 0.64
                        )
                else:
                    box(g, frame, u, low, -0.49, a, 0.13, 1.08)
                    for s in [-1, 1]:
                        box(p + "Metal", metal, u + s * a * 0.38, low, -0.11, 0.17, 0.21, 0.38)
            slab(x, (base + h + cursor) / 2, w, base + h - cursor)
            if not flat and not cut:
                if style in (
                    "panel",
                    "fourPanel",
                    "hotel",
                    "double",
                    "gothic",
                    "fantasy",
                    "arched",
                    "premium",
                ):
                    for f in [-1, 1]:
                        for j in [-1, 1]:
                            for row in [-1, 1]:
                                cx = x + j * w * 0.213
                                cy = y + row * h * 0.233
                                a = w * 0.343
                                b = h * 0.396
                                box(g, tint(wood, 0.84), cx, cy, f * 0.138, a, b, 0.044)
                                for l in range(2 if hi else 1):
                                    for s in [-1, 1]:
                                        c = tint(wood, 1.15 - l * 0.22)
                                        box(
                                            g,
                                            c,
                                            cx + s * (a / 2 - l * 0.072),
                                            cy,
                                            f * (0.166 + 0.033 * l),
                                            0.082,
                                            b - 0.144 * l + 0.068,
                                            0.079,
                                        )
                                        box(
                                            p + "Cross",
                                            c,
                                            cx,
                                            cy + s * (b / 2 - l * 0.072),
                                            f * (0.166 + 0.033 * l),
                                            a - 0.144 * l,
                                            0.082,
                                            0.079,
                                        )
                elif style in (
                    "vertical",
                    "medieval",
                    "barn",
                    "horizontal",
                    "warehouse",
                    "blast",
                    "containment",
                ):
                    for j in range(9):
                        if style in ("vertical", "medieval", "barn"):
                            box(
                                g,
                                tint(wood, rng.uniform(0.84, 1.12)),
                                x + w * (j - 4) / 9,
                                y,
                                -0.144,
                                w / 9 - 0.024,
                                h,
                                0.054,
                            )
                        else:
                            box(
                                g,
                                tint(wood, rng.uniform(0.84, 1.12)),
                                x,
                                y + h * (j - 4) / 9,
                                -0.144,
                                w,
                                h / 9 - 0.029,
                                0.056,
                            )
                    if style in ("barn", "medieval"):
                        for j in [-1, 1]:
                            box(g, frame, x, y + j * 0.36 * h, -0.21, w, 0.23, 0.102)
                        tube(
                            k,
                            g,
                            frame,
                            (x - 0.43 * w, y - 0.36 * h, -0.24),
                            (x + 0.43 * w, y + 0.36 * h, -0.24),
                            0.125,
                            n=4,
                        )
                elif style in ("minimal", "geometric", "diagonal", "bunker"):
                    for j in range(1 if style == "minimal" else 4):
                        a = w * (0.32 - 0.055 * j)
                        b = h * (0.415 - 0.055 * j)
                        for s in [-1, 1]:
                            box(p + "Metal", metal, x + s * a, y, -0.142, 0.048, b * 2, 0.045)
                            box(p + "Metal", metal, x, y + s * b, -0.142, a * 2, 0.048, 0.045)
                    if style == "diagonal":
                        tube(
                            k,
                            g,
                            wood,
                            (x - w * 0.42, y - h * 0.24, -0.18),
                            (x + w * 0.42, y + h * 0.24, -0.18),
                            0.18,
                            n=4,
                        )
            if style in ("vented", "utility", "fire", "steel", "hospital") and hi:
                box(p + "Metal", metal, x, base + 0.43, -0.143, w - 0.18, 0.67, 0.042)
                box(p + "Metal", DARK, x - side * w * 0.29, h - 0.31, -0.26, w * 0.28, 0.28, 0.29)
                tube(
                    k,
                    p + "Metal",
                    metal,
                    (x - side * w * 0.28, h - 0.18, -0.36),
                    (x, h - 0.06, -0.28),
                    0.037,
                    n=7,
                )
        if hi and style in ("fantasy", "gothic", "bunker", "blast", "containment"):
            for f in [-1, 1]:
                for a in [-1, 1]:
                    tube(
                        k,
                        p + "Metal",
                        metal,
                        (x, y + f * h * 0.12, -0.26),
                        (x + a * w * 0.415, y + f * h * 0.38, -0.26),
                        0.083,
                        n=6,
                    )
            if style in ("bunker", "containment"):
                for j in range(24):

                    def pt(t):
                        return x + 0.79 * cos(t * pi / 12), y + 0.79 * sin(t * pi / 12), -0.35

                    tube(k, p + "Metal", metal, pt(j), pt(j + 1), 0.074, n=7)
                    if j % 4 == 0:
                        tube(k, p + "Metal", frame, (x, y, -0.35), pt(j), 0.048, n=6)
        if hi and style in ("medieval", "barn", "ironGate"):
            for f in [-1, 1]:
                box(p + "Metal", DARK, x - side * w * 0.19, y + f * h * 0.36, -0.31, w * 0.6, 0.18, 0.08)
                for j in range(4):
                    u = x - side * w * (0.44 - j * 0.148)
                    tube(
                        k,
                        p + "Metal",
                        metal,
                        (u, y + f * h * 0.36, -0.355),
                        (u, y + f * h * 0.36, -0.407),
                        0.044,
                        n=6,
                    )
        if hi and (o.get("wear", 0) or o.get("finish") == "weathered"):
            for j in range(round(80 * o.get("wear", 0.75))):
                u = x + rng.choice([-1, 1]) * (w * 0.5 - rng.uniform(0.04, 0.195))
                v = rng.uniform(0.19, h * 0.22) if j % 2 else rng.uniform(0.19, h - 0.16)
                box(
                    p + "Metal",
                    rng.choice([(126, 77, 43), (89, 61, 45), (162, 132, 97)]),
                    u,
                    v,
                    -0.126,
                    rng.uniform(0.012, 0.066),
                    rng.uniform(0.028, 0.179),
                    0.013,
                )
        if motion != "roll":
            handle = o.get(
                "handle",
                "bar"
                if style in ("fire", "hospital")
                else "reader"
                if style in ("security", "lab", "blast")
                else "pull"
                if style in ("premium", "modernGlass", "shop", "minimal") or gate
                else "ring"
                if style in ("medieval", "gothic", "fantasy")
                else "knob"
                if style == "cottage"
                else "lever",
            )
            hardware(
                k,
                p,
                style,
                x,
                h * 0.46,
                w,
                h,
                side,
                handle,
                metal,
                hi and not flat,
                motion in ("swing", "pivot"),
            )
            if style in ("hotel", "cell", "service", "cellFront") or "number" in o:
                plaque(k, p, x, h * 0.913, o.get("number", "101"))
            if hi and style in ("hotel", "premium"):
                tube(k, p + "Metal", GOLD, (x, h * 0.741, -0.12), (x, h * 0.741, -0.22), 0.087, n=16)
            if hi and steel:
                for s in (-1, 1):
                    for j in range(7):
                        a = x + s * (w / 2 - 0.136)
                        b = 0.28 + j * (h - 0.56) / 6
                        tube(k, p + "Metal", metal, (a, b, -0.12), (a, b, -0.157), 0.043, n=6)
        if depth:
            for role in list(k.groups):
                if role.startswith(p):
                    k.groups[role] = [
                        ([(xx, yy, zz + depth) for xx, yy, zz in pts], n, c)
                        for pts, n, c in k.groups[role]
                    ]
    return k
