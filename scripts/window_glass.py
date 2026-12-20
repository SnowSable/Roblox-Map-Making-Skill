"""One physical pane with deterministic surface variation, UVs and optical presets."""

from functools import lru_cache
import math, random, io
from PIL import Image, ImageDraw
import map_vault

# RGB, alpha, roughness, metallic
PRESETS = {
    "clear": ((185, 215, 231), 0.23, 0.14, 0.1),
    "reflective": ((143, 192, 220), 0.5, 0.07, 0.62),
    "tinted": ((66, 109, 140), 0.43, 0.16, 0.24),
    "frosted": ((211, 230, 232), 0.81, 0.76, 0.04),
    "dirty": ((149, 156, 139), 0.42, 0.47, 0.07),
    "antique": ((163, 199, 168), 0.32, 0.32, 0.09),
    "stained": ((255, 239, 213), 0.68, 0.22, 0.14),
    "wired": ((177, 189, 185), 0.4, 0.32, 0.17),
    "cracked": ((192, 208, 213), 0.35, 0.26, 0.11),
    "broken": ((175, 209, 208), 0.27, 0.23, 0.15),
    "dusty": ((198, 183, 157), 0.47, 0.54, 0.03),
    "condensation": ((194, 221, 225), 0.54, 0.42, 0.09),
    "rain": ((155, 190, 218), 0.36, 0.15, 0.16),
    "patterned": ((206, 214, 219), 0.53, 0.37, 0.13),
}


@lru_cache(None)
def pattern(name):
    rng = random.Random(396)
    im = Image.new("RGBA", (512, 512), "white")
    d = ImageDraw.Draw(im)
    if name in ("stained", "wired", "patterned"):
        step = 64 if name != "wired" else 32
        for y in range(-step, 540, step):
            for x in range(-step, 540, step):
                fill = (
                    rng.choice(["#f4ab4a", "#5376a9", "#8bc3cc", "#ad4760"])
                    if name == "stained"
                    else None
                )
                d.polygon(
                    [(x, y), (x + step, y - step), (x + step * 2, y), (x + step, y + step)],
                    fill,
                    outline="#3b3936",
                    width=4 if fill else 1,
                )
    if name in ("cracked", "broken"):
        for i in range(12):
            x, y = 306, 222
            for j in range(10):
                a = i * 0.524 + rng.uniform(-0.45, 0.45)
                b, c = x + math.cos(a) * 38, y + math.sin(a) * 38
                d.line((x, y, b, c), "#627889", 2)
                x, y = b, c
        if name == "broken":
            d.polygon(
                [
                    (
                        306 + math.cos(i * 0.524) * rng.uniform(50, 144),
                        222 + math.sin(i * 0.524) * rng.uniform(70, 167),
                    )
                    for i in range(12)
                ],
                (255, 255, 255, 0),
            )
    if name in ("dirty", "dusty", "antique", "frosted", "rain", "condensation"):
        wet = name in ("rain", "condensation")
        for i in range(1700 if wet else 24000):
            x, y = rng.randrange(512), rng.randrange(512)
            r = rng.randrange(1, 5) if wet else 1
            c = rng.randrange(141 if wet or min(x, y, 512 - x, 512 - y) < 38 else 202, 250)
            d.ellipse((x, y, x + r, y + r * 2), fill=(c, c, c))
            if wet and i % 18 == 0:
                d.line((x, y, x - 2, y + r * 12), "#ced8dc", 1)
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return buf.getvalue()


def apply(k, name):
    if "Glass" not in k.groups:
        return
    color, alpha, rough, metal = PRESETS[name]
    k.glazing = (alpha, rough, metal)
    faces = k.groups["Glass"]
    if name not in ("clear", "reflective", "tinted"):
        path = map_vault.optional("Windows/Depth/Glass/" + name + ".png")
        k.textures["Glass"] = path.read_bytes() if path else pattern(name)
        for tri, n, _ in faces:
            k.uv["Glass"].extend([((x if abs(n[2]) > 0.5 else z) / 4.5, -y / 5) for x, y, z in tri])
    k.groups["Glass"] = [(t, n, color) for t, n, _ in faces]
