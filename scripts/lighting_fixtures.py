"""Y-up reusable lighting assemblies. Mount at local origin, outward toward -Z."""

from math import sin, cos, pi, tau
from functools import lru_cache
from random import Random
from io import BytesIO
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import map_vault
from kit_geometry import Kit, tint
from pieces import tube

FAMILIES = {
    "Japanese": [
        "chochin",
        "festival",
        "sakuraPaper",
        "redPaper",
        "andon",
        "pagodaLamp",
        "stoneGarden",
        "paperRow",
    ],
    "Traditional": [
        "oil",
        "victorian",
        "gas",
        "wallLantern",
        "streetLamp",
        "tripleLamp",
        "candle",
        "torch",
        "chandelier",
    ],
    "Industrial": ["cage", "prisonLight", "pendant", "flood", "fluorescent"],
    "Modern": ["bollard", "sconce", "strip", "beacon", "shopLight"],
    "Fantasy": ["crystal", "cursed"],
}
STYLES = sum(FAMILIES.values(), [])
KINDS = {"lamp", "lantern", "fixture", "paperLantern", "stoneLantern", *STYLES}
DARK = (42, 40, 39)
BRASS = (189, 126, 55)
WOOD = (89, 46, 28)
STONE = (148, 144, 130)


def choose(o, theme=""):
    name = o.get("fixture", o.get("style", o["kind"]))
    jp = any(s in theme.casefold() for s in ("japan", "kyoto", "asian", "shrine", "izakaya"))
    return {
        "lamp": "pagodaLamp" if jp else "streetLamp",
        "lantern": "chochin" if jp else "victorian",
        "fixture": "andon" if jp else "sconce",
        "paperLantern": "chochin",
        "stoneLantern": "stoneGarden",
        "japanese": "chochin",
        "asian": "andon",
    }.get(name, name)


@lru_cache(None)
def paper(art, text=""):
    """Wrapped paper with a continuous front motif, seam placed on the back."""
    preset={("red","\u796d"):"festivalRed",("ivory","\u55b6\u696d\u4e2d"):"welcome",("ivory","\u30e9\u30fc\u30e1\u30f3"):"ramen",("red","\u9152"):"sake"}.get((art,text))
    if preset:
        src=map_vault.optional("Lighting Fixtures/Japanese/"+preset+"_Paper.png")
        if src:return src.read_bytes()
    if not text:
        src = map_vault.optional("Lighting Fixtures/Paper/" + art + ".png")
        if src:
            return src.read_bytes()
    base = {
        "red": (226, 55, 25),
        "amber": (255, 150, 52),
        "ivory": (255, 228, 175),
        "blossom": (255, 231, 192),
    }[art]
    im = Image.new("RGB", (1024, 512), base)
    d = ImageDraw.Draw(im)
    rng = Random(485)
    for i in range(15000):
        x = rng.randrange(1024)
        y = rng.randrange(512)
        d.line((x, y, x + rng.randrange(2, 10), y), tint(base, rng.uniform(0.9, 1.05)))
    for i in range(0, 512, 11):
        d.line((0, i, 1024, i), tint(base, 0.79), 2)
        d.line((0, i + 2, 1024, i + 2), tint(base, 1.13))
    if art == "blossom":
        for shift in [-512, 0, 512]:

            def drawline(points, w):
                d.line([(x + shift, y) for x, y in points], (61, 35, 29), w, joint="curve")

            drawline([(604, 442), (542, 365), (507, 267), (460, 207), (449, 119), (404, 72)], 9)
            for x, y, u, v in [
                (545, 370, 449, 386),
                (521, 300, 589, 228),
                (479, 227, 391, 187),
                (446, 119, 528, 86),
                (471, 214, 556, 161),
                (508, 274, 416, 305),
                (545, 367, 628, 337),
            ]:
                drawline([(x, y), ((x + u) // 2, (y + v) // 2 + 14), (u, v)], 4)
                for j in range(3):
                    a = shift + u + rng.randint(-21, 21)
                    b = v + rng.randint(-23, 24)
                    r = rng.randint(6, 15)
                    red = rng.choice([(164, 28, 22), (210, 49, 30), (189, 37, 32)])
                    for k in range(5):
                        px = a + cos(k * tau / 5) * r
                        py = b + sin(k * tau / 5) * r * 0.84
                        d.ellipse((px - r * 0.84, py - r * 0.69, px + r * 0.84, py + r * 0.69), fill=red)
                    d.ellipse((a - 3, b - 3, a + 3, b + 3), (255, 198, 90))
    if text:
        if len(text) > 6:
            raise ValueError("use up to six characters per lantern")
        font = next(
            (
                p
                for p in [
                    "C:/Windows/Fonts/YuGothB.ttc",
                    "C:/Windows/Fonts/msgothic.ttc",
                    "/System/Library/Fonts/ヒラギノ角ゴシック W6.ttc",
                    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
                ]
                if Path(p).exists()
            ),
            None,
        )
        if not font:
            raise ValueError("install a CJK font for lettering or omit lettering")
        step = min(119, 360 // len(text))
        f = ImageFont.truetype(font, step - 6)
        for i, char in enumerate(text):
            if char == "ー":
                d.rounded_rectangle(
                    (
                        506,
                        252 + (i - (len(text) - 1) / 2) * step - step * 0.36,
                        518,
                        252 + (i - (len(text) - 1) / 2) * step + step * 0.36,
                    ),
                    5,
                    fill=(29, 23, 18),
                )
                continue
            d.text(
                (512, 252 + (i - (len(text) - 1) / 2) * step),
                char,
                font=f,
                fill=(29, 23, 18),
                anchor="mm",
                stroke_width=2,
                stroke_fill=(255, 217, 164),
            )
    buf = BytesIO()
    im.save(buf, "PNG")
    return buf.getvalue()


def make(o, tier="high"):
    style = choose(o, o.get("theme", ""))
    if style not in STYLES:
        raise ValueError("unknown fixture " + str(style))
    k = Kit()
    k.lights = []
    hi = tier in ("high", "hero")
    flat = tier in ("low", "slop", "far")
    n = 24 if hi else 12 if not flat else 6
    dark = o.get("metal", DARK)
    gold = o.get("accent", BRASS)
    kelvin = o.get(
        "kelvin",
        1950
        if style in ("torch", "oil", "candle")
        else 5000
        if style in FAMILIES["Industrial"] + FAMILIES["Modern"]
        else 2650,
    )
    if not 1500 <= kelvin <= 9000:
        raise ValueError("lamp kelvin range 1500..9000")
    t = min(1, (kelvin - 1500) / 5000)
    rgb = o.get(
        "lightColor",
        [0.36, 0.78, 1]
        if style == "crystal"
        else [1, 0.085, 0.03]
        if style in ("cursed", "beacon")
        else [1 - 0.26 * max(0, (kelvin - 6500) / 2500), 0.38 + t * 0.6, 0.085 + 0.915 * t],
    )
    glow = tuple(round(255 * v**0.52) for v in rgb)
    enabled = o.get("lit", True)
    G = "Bulb" if enabled else "Unlit"
    if not enabled:
        glow = (142, 139, 128)

    def light(x, y, z):
        if enabled:
            k.lights.append(
                dict(
                    at=[x, y, z],
                    color=rgb,
                    kelvin=kelvin,
                    power=o.get("power", 105),
                    range=o.get("range", 13),
                    brightness=o.get("brightness", 1.45),
                    radius=0.39,
                    shadows=o.get("shadows", False),
                    flicker=o.get("flicker", style in ["torch", "oil", "candle", "cursed"]),
                    nightOnly=o.get("nightOnly", False),
                    priority=o.get("priority", 1),
                )
            )

    def rod(a, b, r, col=dark, g="Iron", r2=None):
        tube(k, g, col, a, b, r, r2, 8 if hi else 5)

    def box(g, c, x, y, z, w, h, d):
        k.box(g, c, (x, y, z), (w, h, d))

    def turn(g, c, x, y, z, profile, N=n, uv=False):
        lo = profile[0][0]
        span = profile[-1][0] - lo

        def p(h, r, i):
            a = tau * (i / N - 0.5)
            return x - r * sin(a), y + h, z - r * cos(a)

        for (a, r), (b, s) in zip(profile, profile[1:]):
            for i in range(N):
                k.face(g, c, p(a, r, i), p(a, r, i + 1), p(b, s, i + 1), p(b, s, i))
                if uv:
                    u = i / N
                    v = (i + 1) / N
                    bot = 1 - (a - lo) / span
                    top = 1 - (b - lo) / span
                    k.uv[g].extend([(u, bot), (v, bot), (v, top), (u, bot), (v, top), (u, top)])
        if not uv:
            k.face(g, c, *(p(*profile[0], i) for i in reversed(range(N))))
            k.face(g, c, *(p(*profile[-1], i) for i in range(N)))

    def cap(x, y, z, r, c=dark):
        turn("Iron", c, x, y, z, [(0, r), (0.08, r), (0.13, r * 0.77)], min(n, 16))

    def bulb(x, y, z):
        turn("Iron", gold, x, y, z, [(0, 0.15), (0.22, 0.124)], 10)
        turn(
            G,
            glow,
            x,
            y,
            z,
            [(0.21, 0.079), (0.34, 0.15), (0.49, 0.168), (0.58, 0.124), (0.64, 0.024)],
            12 if hi else 6,
        )
        if hi:
            for i in range(3):
                cap(x, y + i * 0.059, z, 0.157 - i * 0.008, gold)

    def head(x, y, z):
        if flat:
            box(G, glow, x, y + 0.71, z, 0.91, 1.4, 0.91)
            box("Iron", dark, x, y + 1.46, z, 1.23, 0.15, 1.23)
        else:
            cap(x, y, z, 0.56)
            bulb(x, y + 0.29, z)
            for i in range(4):

                def pt(j, t):
                    a = pi * 0.25 + j * pi * 0.5
                    r = 0.58 + 0.287 * t
                    return (x + cos(a) * r, y + 0.09 + 1.37 * t, z + sin(a) * r)

                k.face("LampGlass", (255, 223, 163), pt(i, 0), pt(i, 1), pt(i + 1, 1), pt(i + 1, 0))
                rod(pt(i, 0), pt(i, 1), 0.052)
                if hi:
                    rod(pt(i, 0.08), pt(i + 1, 0.08), 0.022, gold)
                    rod(pt(i, 0.95), pt(i + 1, 0.95), 0.031, gold)
                    rod(pt(i, 1), (pt(i, 1)[0], y + 1.81, pt(i, 1)[2]), 0.064, gold, r2=0.009)
            box("Iron", dark, x, y + 1.48, z, 1.44, 0.125, 1.44)
            for i in range(4):

                def q(j):
                    a = pi * 0.25 + j * pi * 0.5
                    return x + cos(a), y + 1.53, z + sin(a)

                k.face("Iron", dark, q(i), (x, y + 2.02, z), q(i + 1))
            turn(
                "Iron",
                gold,
                x,
                y + 1.91,
                z,
                [(0, 0.135), (0.09, 0.18), (0.2, 0.103), (0.29, 0.123), (0.44, 0.015)],
                10,
            )
        light(x, y + 0.84, z)

    if style in FAMILIES["Japanese"][:4] + ["paperRow"]:
        count = o.get("count", 5 if style == "paperRow" else 1)
        if not 1 <= count <= 30:
            raise ValueError("lantern row count 1..30")
        art = o.get(
            "art",
            {"redPaper": "red", "sakuraPaper": "blossom", "festival": "amber", "paperRow": "amber"}.get(
                style, "ivory"
            ),
        )
        if art not in ("red", "amber", "ivory", "blossom"):
            raise ValueError("choose red, amber, ivory or blossom paper")
        spacing = o.get("spacing", 2.5)
        if count > 1 and spacing < (1.96 if style == "festival" else 1.62):
            raise ValueError("increase spacing to avoid overlapping lanterns")
        if count > 1:
            box("Post", WOOD, 0, 3.48, 0, count * spacing, 0.19, 0.2)
        for j in range(count):
            x = (j - (count - 1) / 2) * spacing
            r = 0.78 if style != "festival" else 0.95
            g = "Paper" if enabled else "UnlitPaper"
            if not flat:
                k.textures[g] = paper(art, o.get("lettering", ""))
                profile = [
                    (0.18, 0.44),
                    (0.28, 0.61),
                    (0.42, 0.71),
                    (0.62, r),
                    (2.02, r),
                    (2.27, 0.71),
                    (2.44, 0.57),
                    (2.51, 0.43),
                ]
                turn(g, (255, 250, 239), x, 0, 0, profile, 32 if hi else 16, True)
                if hi:
                    for l in range(19):
                        h = 0.62 + l * 0.077
                        turn(
                            "Rib",
                            (185, 107, 61) if art in ("red", "amber") else (227, 198, 152),
                            x,
                            h,
                            0,
                            [(0, r - 0.002), (0.006, r + 0.009), (0.011, r - 0.002)],
                            24,
                            True,
                        )
            else:
                turn(
                    G,
                    (255, 97, 52) if art == "red" else glow,
                    x,
                    0,
                    0,
                    [(0.18, 0.46), (0.47, r), (2.19, r), (2.55, 0.46)],
                    8,
                )
            cap(x, 0.076, 0, 0.48)
            cap(x, 2.49, 0, 0.48)
            rod((x, 2.57, 0), (x, 3.44, 0), 0.026)
            light(x, 1.31, 0)
    elif style in ("andon", "pagodaLamp", "stoneGarden"):
        stone = style == "stoneGarden"
        roof = style != "andon"
        y = 3.3 if stone else 0.31
        frame = STONE if stone else dark
        group = "Stone" if stone else "Post"
        if stone:
            turn(
                "Stone",
                STONE,
                0,
                0,
                0,
                [(0, 1.23), (0.28, 1.12), (0.65, 0.56), (2.7, 0.44), (3.11, 1.12), (3.3, 1.12)],
                8,
            )
        box("Shade" if enabled else "Unlit", glow, 0, y + 1.08, 0, 1.45, 2.08, 1.45)
        for a in (-1, 1):
            for b in (-1, 1):
                box(
                    group,
                    frame,
                    0.76 * a,
                    (y + 2.29) / 2,
                    0.76 * b,
                    0.138 if roof else 0.09,
                    y + 2.29 if not stone else 2.29,
                    0.138 if roof else 0.09,
                ) if not stone else box(group, frame, 0.76 * a, y + 1.06, 0.76 * b, 0.18, 2.14, 0.18)
            for t in [0.15, 0.45, 1.68, 1.98] if roof and not flat else [0.26, 1.85]:
                box(group, frame, 0, y + t, 0.749 * a, 1.52, 0.056, 0.065)
                box(group, frame, 0.749 * a, y + t, 0, 0.065, 0.056, 1.52)
            if not flat:
                for t in [-0.51, -0.26, 0, 0.26, 0.51] if roof else [-0.49, 0.49]:
                    box(group, frame, t, y + 1.07, 0.75 * a, 0.041, 2.13, 0.054)
                    box(group, frame, 0.75 * a, y + 1.07, t, 0.054, 2.13, 0.041)
        for t in [0, 2.15]:
            box(group, frame, 0, y + t, 0, 1.79, 0.151, 1.79)
        if roof:
            for h, r in [(2.18, 1.32), (3.06, 0.71)]:
                for i in range(4):

                    def p(f, t):
                        a = r * (1 - 0.79 * t)
                        b = a * (2 * f - 1)
                        return [(a, b), (b, -a), (-a, -b), (-b, a)][i]

                    def v(f, t):
                        a, b = p(f, t)
                        return a, y + h + 0.55 * t * t + 0.095 * (2 * f - 1) ** 4 * (1 - t), b

                    for j in range(4):
                        a = j / 4
                        b = (j + 1) / 4
                        for l in range(8):
                            k.face(
                                group,
                                frame,
                                v(l / 8, a),
                                v((l + 1) / 8, a),
                                v((l + 1) / 8, b),
                                v(l / 8, b),
                            )
                        if hi:
                            for l in range(8):
                                rod(v(l / 8, a), v(l / 8, b), 0.018, frame, group)
                box(group, frame, 0, y + h + 0.54, 0, r * 0.48, 0.04, r * 0.48)
            turn("Iron", frame, 0, y + 2.59, 0, [(0, 0.31), (0.5, 0.31)], 8)
            for i in range(8):
                box(
                    G,
                    glow,
                    0.315 * cos(i * pi / 4),
                    y + 2.91,
                    0.315 * sin(i * pi / 4),
                    0.096,
                    0.22,
                    0.096,
                )
            turn(group, frame, 0, y + 3.58, 0, [(0, 0.16), (0.15, 0.24), (0.37, 0.016)], 12)
        light(0, y + 1, 0)
    elif style in ("oil", "candle", "torch", "crystal", "cursed"):
        if style == "oil":
            turn(
                "Iron",
                dark,
                0,
                0,
                0,
                [(0, 0.63), (0.1, 0.64), (0.19, 0.49), (0.36, 0.47), (0.47, 0.58), (0.56, 0.41)],
                n,
            )
            turn(
                "LampGlass",
                (255, 218, 164),
                0,
                0.54,
                0,
                [(0, 0.39), (0.27, 0.57), (0.59, 0.58), (1.38, 0.38)],
                n,
            )
            turn(
                "Iron",
                dark,
                0,
                1.89,
                0,
                [(0, 0.45), (0.14, 0.61), (0.22, 0.57), (0.28, 0.35), (0.5, 0.34), (0.53, 0.47)],
                n,
            )
            for a in [-1, 1]:
                path = [(0.43, 0.32), (0.74, 0.83), (0.68, 1.72), (0.59, 2.08), (0.33, 2.16)]
                for (x, y), (xx, yy) in zip(path, path[1:]):
                    rod((a * x, y, 0), (a * xx, yy, 0), 0.071)
                if not flat:
                    for b in [-1, 1]:
                        for t in [0, 1]:
                            rod((a * 0.67, 0.75 + 0.76 * t, 0), (0, 1.19, b * 0.59), 0.022)
            for i in range(16):

                def hook(j):
                    return 0.69 * cos(j * pi / 16), 1.97 + 1.05 * sin(j * pi / 16), 0

                rod(hook(i), hook(i + 1), 0.027)
            cap(0, 0.57, 0, 0.26, gold)
            if hi:
                rod((0, 0.39, -0.42), (0, 0.39, -0.66), 0.062, gold)
                rod((0, 0.39, -0.62), (0, 0.39, -0.71), 0.115, gold)
                for i in range(12):
                    a = tau * i / 12
                    rod(
                        (0.35 * cos(a), 2.16, 0.35 * sin(a)),
                        (0.35 * cos(a), 2.33, 0.35 * sin(a)),
                        0.036,
                        gold,
                    )
        else:
            rod((0, 0, 0), (0, 0.71, 0), 0.167, WOOD if style == "torch" else gold)
        turn(
            G,
            glow,
            0,
            0.68,
            0,
            [(0, 0.047), (0.17, 0.185), (0.34, 0.157), (0.81, 0.008)],
            7 if style == "crystal" else 15,
        )
        light(0, 1.05, 0)
    elif style in FAMILIES["Industrial"] + FAMILIES["Modern"]:
        width, height, dep = {
            "strip": (4, 0.15, 0.12),
            "bollard": (0.68, 2.55, 0.68),
            "fluorescent": (4.3, 0.45, 0.57),
            "prisonLight": (2, 0.9, 0.47),
            "flood": (1.8, 1.28, 0.6),
            "shopLight": (3, 0.52, 0.41),
        }.get(style, (0.79, 1.61, 0.49))
        if style == "pendant":
            rod((0, 1, 0), (0, 3.2, 0), 0.032)
            turn("Iron", dark, 0, 0.67, 0, [(0, 1.02), (0.08, 1.05), (0.53, 0.28), (0.67, 0.25)])
            bulb(0, 0.11, 0)
            light(0, 0.33, 0)
        else:
            box("Iron", dark, 0, height / 2, 0, width, height, dep)
            y = height * (0.78 if style == "bollard" else 0.5)
            h = height * (0.32 if style == "bollard" else 0.76)
            box(G, glow, 0, y, -dep / 2, width * 0.87, h, 0.082)
            if style in ("cage", "prisonLight", "fluorescent") and not flat:
                for i in range(7):
                    x = width * (i - 3) / 7
                    rod((x, y - h * 0.55, -dep * 0.63), (x, y + h * 0.55, -dep * 0.63), 0.026)
                box("Iron", dark, 0, y, -dep * 0.65, width, 0.04, 0.051)
            light(0, y, -dep * 0.5 - 0.18)
    else:
        count = o.get("heads", 3 if style == "tripleLamp" else 5 if style == "chandelier" else 1)
        if count not in range(1, 7):
            raise ValueError("fixture heads must be 1..6")
        y = 0
        if style in ("streetLamp", "tripleLamp", "gas", "chandelier"):
            y = o.get("postHeight", 7.65)
            if style == "chandelier":
                rod((0, y - 1, 0), (0, y + 3.55, 0), 0.09, gold)
            else:
                turn(
                    "Iron",
                    dark,
                    0,
                    0,
                    0,
                    [
                        (0, 0.68),
                        (0.14, 0.71),
                        (0.25, 0.56),
                        (0.43, 0.48),
                        (1.3, 0.43),
                        (1.53, 0.24),
                        (y - 1.28, 0.138),
                        (y - 0.9, 0.26),
                        (y, 0.147),
                    ],
                    n,
                )
                for t, r in [(0.25, 0.56), (1.24, 0.48), (1.49, 0.31), (y - 1, 0.3), (y - 0.42, 0.215)]:
                    cap(0, t, 0, r, gold if t == 1.49 else dark)
        if style == "wallLantern":
            box("Iron", dark, 0, 1.08, 1.14, 0.41, 1.78, 0.158)
            rod((0, 0.28, 1.12), (0, 0.055, 0), 0.063)
            rod((0, 1.75, 1.12), (0, 1.56, 0.52), 0.051)
        for j in range(count):
            a = tau * j / count + 0.29
            x, z = (1.64 * cos(a), 1.64 * sin(a)) if count > 1 else (0, 0)
            if count > 1:
                for l in range(6):

                    def arm(i):
                        t = i / 6
                        return x * t, y - 1 + 0.97 * t**2, z * t

                    rod(arm(l), arm(l + 1), 0.078)
                rod((0, y - 0.26, 0), (x * 0.88, y - 0.25, z * 0.88), 0.041, gold)
            head(x, y, z)
    return k
