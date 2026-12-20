"""Ground-aware scenery, architecture and facade ageing. Local +Y is up."""

import math, random
import numpy as np
from PIL import Image
from kit_geometry import Kit, tint
from pieces import tube

KINDS = {
    "backdrop",
    "waterfall",
    "bank",
    "strata",
    "rockArch",
    "awning",
    "roofPlant",
    "serviceRun",
    "fireEscape",
    "wires",
    "shelter",
    "signal",
    "railway",
    "barrier",
    "overpass",
    "roadTunnel",
    "parking",
    "drain",
    "pedestrianBridge",
    "bikeLane",
    "streetGraphic",
    "dressing",
}
DECOR = {
    "backdrop",
    "waterfall",
    "bank",
    "awning",
    "roofPlant",
    "serviceRun",
    "wires",
    "railway",
    "parking",
    "drain",
    "bikeLane",
    "streetGraphic",
}


def field(t, y, x, z):
    if t.get("heightmap"):
        with Image.open(t["heightmap"]) as src:
            a = np.asarray(
                src.convert("F").resize((x.shape[1], x.shape[0]), Image.Resampling.BILINEAR), float
            )
        a -= a.min()
        y += a / max(1, np.max(a)) * float(t.get("amplitude", 30))
    for ridge in t.get("ridges", []):
        cx, cz, length, width, rise, angle = ridge
        if min(length, width) <= 0:
            raise ValueError("ridge length and width must be positive")
        s, c = math.sin(math.radians(angle)), math.cos(math.radians(angle))
        u = (x - cx) * c + (z - cz) * s
        v = (z - cz) * c - (x - cx) * s
        shape = np.maximum(0, 1 - np.abs(v / width + 0.14 * np.sin(u * 0.22)) - (u / length) ** 2)
        y += rise * shape**1.25 * (0.89 + 0.09 * np.cos(u * 0.5) + 0.065 * np.sin(v * 0.89 + u * 0.23))
    for cx, cz, r, d in t.get("gullies", []):
        if r <= 0:
            raise ValueError("gully radius")
        y -= d * np.exp(-((x - cx) ** 2 + (z - cz) ** 2) / r**2)


def age(k, amount, tier, seed):
    if tier in ("low", "slop", "far") or not amount:
        return
    if not 0 <= amount <= 1:
        raise ValueError("patina must be 0..1")
    for role, faces in k.groups.items():
        if role not in (
            "Masonry",
            "Stone",
            "Wall",
            "Roof",
            "Tile",
            "Timber",
            "Frame",
            "Iron",
            "Coping",
            "Brick",
            "Wood",
            "Road",
            "Paving",
            "Post",
            "Gutter",
            "Trim",
            "Quoin",
            "Metal",
            "Shingle",
        ) and not role.endswith(("_Wood", "_Steel")):
            continue
        metal = role in ("Iron", "Gutter", "Metal") or role.endswith("_Steel")
        for i, (pts, n, c) in enumerate(faces):
            x, y, z = [sum(a) / 3 for a in zip(*pts)]
            streak = (0.5 + 0.5 * math.sin(3 * x + seed + 4 * z + 0.1 * y)) ** 6
            low = math.exp(-abs(y) * 0.75)
            noise = 0.5 + 0.5 * math.sin(0.51 * x + 1.28 * y + z + seed)
            f = amount * min(0.87, 0.09 + 0.55 * low + 0.21 * noise + 0.34 * streak)
            stain = (
                (118, 54, 27) if metal else (55, 72, 36) if low > 0.2 and noise > 0.35 else (68, 54, 43)
            )
            faces[i] = (pts, n, tuple(round(a * (1 - f) + b * f) for a, b in zip(c, stain)))


def tiles(k, c, p, q, r, s, style, rng):
    # Each tile conforms to its own trapezoid on a slope, with exposed lip and side returns.
    if style == "metal":
        tube(k, "Ridge", tint(c, 1.27), p, q, 0.055, n=6)
        return
    rows = max(1, math.ceil(math.dist(p, q) / (1.23 if style == "slate" else 1.63)))
    cols = max(1, math.ceil(math.dist(p, s) / 1.48))

    def point(u, t, h):
        return tuple(
            (1 - t) * (a + (b - a) * u) + t * (d + (e - d) * u) + (h if i == 1 else 0)
            for i, (a, b, d, e) in enumerate(zip(p, s, q, r))
        )

    for j in range(rows):
        for i in range(cols):
            u, v = (i + 0.008) / cols, (i + 0.992) / cols
            t, b = j / rows, (j + 0.997) / rows
            a1 = point(u, t, 0.112)
            b1 = point(v, t, 0.112)
            a2 = point(u, b, 0.039)
            b2 = point(v, b, 0.039)
            col = tint(c, rng.uniform(0.82, 1.16))
            k.face("Shingle", col, a1, a2, b2, b1)
            k.face("Shingle", tint(col, 0.62), point(u, t, 0), a1, b1, point(v, t, 0))
            for x, A, B in [(u, a1, a2), (v, b1, b2)]:
                k.face("Shingle", tint(col, 0.79), A, point(x, t, 0), point(x, b, 0), B)


def extras(k, s, w, h, end):
    tier = s.get("_tier", "high")
    if tier in ("slop", "low", "far"):
        return
    details = s.get("roofDetails", [])
    if "chimney" in details:
        x = w * 0.28
        z = end * 0.66
        rise = s.get("rise", min(w, end) * 0.34)
        y = h + rise + 0.82
        k.box("Stone", (103, 83, 70), (x, (h + y) * 0.5, z), (1.85, y - h, 1.72))
        for j in range(2):
            k.box("Coping", (194, 178, 156), (x, y - j * 0.44, z), (2.23, 0.25, 2.12))
        if tier in ("hero", "high"):
            for i in [-1, 1]:
                tube(
                    k, "Iron", (62, 54, 48), (x + i * 0.46, y, z), (x + i * 0.46, y + 0.68, z), 0.32, n=12
                )
    if "gutter" in details:
        for sign in (-1, 1):
            x = sign * (w / 2 + 1.55)
            xx = sign * (w / 2 + 0.27)
            c = (72, 75, 78)
            tube(k, "Gutter", c, (x, h + 0.24, -1.58), (x, h + 0.24, end + 1.58), 0.18, n=8)
            p = [
                (x, h + 0.24, end - 1),
                (x, h - 0.55, end - 1),
                (xx, h - 1.22, end - 1),
                (xx, 0.61, end - 1),
                (xx + sign * 0.52, 0.25, end - 1),
            ]
            for a, b in zip(p, p[1:]):
                tube(k, "Gutter", c, a, b, 0.139, n=9)
            for j in range(1, int(h), 4):
                k.box("Iron", c, (xx, j, end - 1), (0.51, 0.1, 0.42))


def mesh(o, tier):
    k = Kit()
    rng = random.Random(o.get("seed", 7))
    kind = o["kind"]
    high = tier in ("high", "hero")
    flat = tier in ("low", "slop", "far")
    k.fixed = []
    wood = (114, 75, 47)
    dark = (46, 53, 60)
    green = (48, 100, 62)
    stone = (133, 126, 118)

    def box(role, col, x, y, z, a, b, c):
        k.box(role, col, (x, y, z), (a, b, c))

    def rod(a, b, r=0.07, c=dark):
        tube(k, "Iron", c, a, b, r, n=8 if high else 5)

    def fix(x, y, z, a, b, c):
        k.fixed.append([x, y, z, a, b, c])

    def rock(x, y, z, r, h, color, n=8):
        rings = []
        for j, (rise, size) in enumerate([(-0.16, 0.84), (0.22, 1), (0.75, 0.8), (1, 0.49)]):
            ring = []
            for i in range(n):
                t = i * math.tau / n
                v = size * r * rng.uniform(0.83, 1.08)
                ring.append(
                    (x + v * math.sin(t) + r * rise * 0.15, y + h * rise, z + 0.77 * v * math.cos(t))
                )
            if rings:
                for i in range(n):
                    k.face(
                        "Stone",
                        tint(color, rng.uniform(0.78, 1.08)),
                        rings[-1][i - 1],
                        rings[-1][i],
                        ring[i],
                        ring[i - 1],
                    )
            rings.append(ring)
        k.face("Stone", color, *rings[-1])

    if kind == "backdrop":
        style = o.get("scene", "mountain")
        distance = o.get("radius", 116)
        count = 16 if flat else 32 if not high else 56
        for j in range(count):
            angle = math.tau * j / count
            r = distance * rng.uniform(0.93, 1.1)
            x, z = r * math.sin(angle), r * math.cos(angle)
            h = r * rng.uniform(0.12, 0.46) * o.get("riseScale", 1)
            col = tint((120, 142, 164), rng.uniform(0.78, 1.18))
            if style == "city":
                box("Skyline", col, x, h / 2 - 4, z, r * 0.15, h + 10, r * 0.16)
                if not flat:
                    box("Skyline", tint(col, 0.75), x, h - 2, z, r * 0.08, 8, r * 0.09)
            elif style == "forest":
                col = tint(green, rng.uniform(0.62, 1.36))
                if flat:
                    tube(k, "Pine", col, (x, -6, z), (x, h, z), r * 0.118, 0.22, 7)
                else:
                    for j in range(4 if high else 3):
                        tube(
                            k,
                            "Pine",
                            tint(col, 0.68 + j * 0.14),
                            (x, h * (j * 0.21) - 3, z),
                            (x, h * (0.6 + j * 0.15), z),
                            r * (0.104 - 0.022 * j),
                            0.14,
                            9,
                        )
            else:
                peak = (x, h, z)
                rad = r * 0.31

                def base(i):
                    return (
                        x + rad * math.cos(math.tau * i / 9),
                        -9,
                        z + rad * math.sin(math.tau * i / 9),
                    )

                def snow(i):
                    return tuple(
                        a + (b - a) * (0.22 + 0.095 * math.sin(i % 9 * 7 + j))
                        for a, b in zip(peak, base(i))
                    )

                for i in range(9):
                    if not flat and h > 0.29 * r and o.get("snow", True):
                        k.face(
                            "Snow",
                            tint((224, 233, 244), rng.uniform(0.85, 1)),
                            peak,
                            snow(i + 1),
                            snow(i),
                        )
                        k.face(
                            "Skyline",
                            tint(col, rng.uniform(0.71, 1.17)),
                            snow(i),
                            snow(i + 1),
                            base(i + 1),
                            base(i),
                        )
                    else:
                        k.face("Skyline", tint(col, rng.uniform(0.72, 1.12)), peak, base(i + 1), base(i))
    elif kind in ("rockArch", "strata"):
        for side in [-1, 1] if kind == "rockArch" else [0]:
            for i in range(4 if flat else 7):
                j = i * (1.75 if flat else 1)
                rock(
                    side * 9 + j * 0.18,
                    j * 2.1,
                    0,
                    rng.uniform(3.6, 4.8),
                    3.26,
                    tint(stone, rng.uniform(0.76, 1.13)),
                )
            fix(side * 9, 0, 0, 8, 15, 5)
        if kind == "rockArch":
            for x in [-6, 0, 6]:
                rock(x, 14.2, 0, 5.9, 3.72, stone)
            fix(0, 13.55, 0, 18, 4.1, 5)
        elif not flat:
            for _ in range(14):
                rock(rng.uniform(-5, 5), 0, rng.uniform(-4, -2), rng.uniform(0.3, 1.55), 1.2, stone, 6)
    elif kind == "waterfall":
        h = o.get("height", 14)
        w = o.get("width", 8)
        n = 4 if flat else 23 if high else 11
        for side in (-1, 1):
            for j in range(5 if not flat else 3):
                step = h / (5 if not flat else 3)
                rock(
                    side * (w * 0.59 + math.sin(j) * 0.64),
                    step * j,
                    1.36,
                    3.4 + math.cos(j),
                    step * 1.19,
                    tint(stone, 0.78 + 0.22 * rng.random()),
                )
            rock(side * w * 0.64, 0, -1.44, 3.56, 2.1, stone)
        rock(0, 0, 2.36, w * 0.62, h * 0.95, stone)
        for i in range(n):
            x = w * (i / n - 0.5)
            off = 0.21 * math.cos(i * 0.38) + rng.uniform(0, 0.13)
            col = tint((124, 198, 216), rng.uniform(0.94, 1.21))

            def p(i, t):
                return x + i * w / n + math.sin(8 * t + x) * 0.092, h * (1 - t * t), off - 3.17 * t - 1.3

            for j in range(7):
                k.face("Water", col, p(0, j / 7), p(1, j / 7), p(1, (j + 1) / 7), p(0, (j + 1) / 7))
            if not flat:
                tube(k, "Foam", (221, 240, 242), p(0.5, 0.05), p(0.5, 0.24), 0.036, n=4)
                for j in range(3):
                    rock(
                        x,
                        0.076,
                        -4.4 + rng.uniform(-1.35, 0.76),
                        rng.uniform(0.23, 0.79),
                        rng.uniform(0.12, 0.62),
                        (209, 236, 238),
                        6,
                    )
                if high:
                    for j in range(3):
                        t = rng.uniform(0.16, 0.85)

                        def front(u):
                            a, b, c = p(0.5, u)
                            return a, b, c - 0.09

                        tube(
                            k,
                            "Foam",
                            (224, 248, 250),
                            front(t),
                            front(t + rng.uniform(0.04, 0.15)),
                            rng.uniform(0.017, 0.049),
                            0.007,
                            n=4,
                        )
        if not flat:
            for i in range(5):
                for j in range(28):
                    if rng.random() < 0.19:
                        continue

                    def ripple(a, r):
                        return math.cos(a) * (w * 0.5 + r), 0.09 + 0.013 * i, -4.38 - math.sin(a) * r

                    a = j * math.pi / 28
                    r = 1.14 + i * 0.53
                    u = a + 0.11
                    k.face(
                        "Foam",
                        (173, 213, 218),
                        ripple(a, r),
                        ripple(u, r),
                        ripple(u, r + 0.086),
                        ripple(a, r + 0.055),
                    )
    elif kind == "bank":
        for i in range(4 if flat else 13):
            x = rng.uniform(-4, 4)
            z = rng.uniform(-1, 1)
            rock(x, 0, z, rng.uniform(0.25, 1.05), rng.uniform(0.26, 0.87), stone, 6)
            if not flat:
                for j in range(7):
                    a = j * math.tau / 7
                    k.face(
                        "Reed",
                        tint(green, rng.uniform(0.8, 1.3)),
                        (x - 0.09, 0, z),
                        (x + 0.09, 0, z),
                        (x + 0.65 * math.sin(a), rng.uniform(0.8, 2.8), z + 0.62 * math.cos(a)),
                    )
                tube(k, "Pad", green, (x, 0.03, z - 2), (x, 0.09, z - 2), 0.35, 0.41, 10)
    elif kind == "streetGraphic":
        from io import BytesIO
        from PIL import ImageDraw, ImageFont

        text = o.get("text", "HARBOR")
        w = o.get("width", 7)
        h = o.get("height", 2.05)
        y = o.get("mountHeight", 0)
        bg = tuple(o.get("inkBase", [26, 63, 69]))
        ink = tuple(o.get("ink", [249, 215, 149]))
        if o.get("post", False):
            rod((0, 0, 0), (0, y, 0), 0.137)
            fix(0, 0, 0, 0.32, y + h, 0.32)
        box("Trim", wood, 0, y + h / 2, 0, w + 0.19, h + 0.19, 0.22)
        im = Image.new("RGB", (768, 256), bg)
        d = ImageDraw.Draw(im)
        font = None
        for path in (
            ["C:/Windows/Fonts/msgothic.ttc", "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"]
            if not text.isascii()
            else ["arialbd.ttf", "DejaVuSans-Bold.ttf"]
        ):
            try:
                font = ImageFont.truetype(path, 125)
                break
            except OSError:
                pass
        if not font and not text.isascii():
            raise ValueError("install a font for the requested script")
        font = font or ImageFont.load_default(size=100)
        font = (
            font.font_variant(size=max(8, int(125 * min(1, 684 / max(1, d.textlength(text, font=font))))))
            if hasattr(font, "font_variant")
            else font
        )
        d.rounded_rectangle((12, 12, 755, 243), radius=14, outline=ink, width=6)
        d.text((382, 123), text, font=font, anchor="mm", fill=ink)
        data = BytesIO()
        im.save(data, "PNG")
        k.textures["Lettering"] = data.getvalue()
        k.face(
            "Lettering",
            (255, 255, 255),
            (w / 2, y, -0.12),
            (-w / 2, y, -0.12),
            (-w / 2, y + h, -0.12),
            (w / 2, y + h, -0.12),
        )
        k.uv["Lettering"] = [(0, 1), (1, 1), (1, 0), (0, 1), (1, 0), (0, 0)]
    elif kind == "dressing":
        import activity

        activity.build(k, o, high, flat)
    else:
        import civic

        civic.build(k, o, high, flat, box, rod, fix)
    return k
