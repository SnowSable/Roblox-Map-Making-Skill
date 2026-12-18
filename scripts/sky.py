"""Layered sky panoramas for Blender, paired with Terrain.Clouds controls for Studio."""

import math
import numpy as np
from PIL import Image

# coverage, density, sRGB tint for Roblox, world wind in studs/s, stretch
PRESETS = {
    "wind": (0.63, 0.43, [225, 234, 247], [18, 0, 5], 3.15),
    "sunset": (0.54, 0.51, [255, 210, 159], [8, 0, -4], 1.88),
    "fair": (0.39, 0.39, [245, 249, 255], [5, 0, 1], 1.27),
    "storm": (0.86, 0.72, [142, 156, 177], [25, 0, 9], 2.3),
    "bank": (0.26, 0.34, [255, 230, 199], [8, 0, 2], 1.4),
}


def settings(brief, art, look):
    request = brief.get("clouds", look.get("clouds", "auto"))
    text = brief.get("concept", "").lower()
    if request == "auto":
        if "cloudless" in text or "clear sky" in text:
            request = False
        elif "sunset" in text or "golden hour" in text:
            request = "sunset"
        elif "storm" in text or brief.get("weather") == "rain":
            request = "storm"
        elif "wind" in text and "cloud" in text:
            request = "wind"
        elif ("cloud" in text or art["style"] == "realistic") and art["features"]["mood"] == "day":
            request = "fair"
        else:
            request = False
    if not request:
        look.pop("clouds", None)
        return
    opts = request if isinstance(request, dict) else {"preset": "fair" if request is True else request}
    name = opts.get("preset", "fair")
    if name not in PRESETS:
        raise ValueError("cloud preset " + str(name))
    c, d, t, w, s = PRESETS[name]
    cfg = dict(preset=name, cover=c, density=d, color=t, wind=w, stretch=s, seed=43)
    cfg.update(opts)
    if not (
        0 <= cfg["cover"] <= 1
        and 0 <= cfg["density"] <= 1
        and 0.4 <= cfg["stretch"] <= 6
        and len(cfg["wind"]) == len(cfg["color"]) == 3
        and all(0 <= n <= 255 for n in cfg["color"])
    ):
        raise ValueError("cloud parameters")
    if len(cfg.get("banks", [])) > 8:
        raise ValueError("limit local banks to eight per zone")
    for item in cfg.get("banks", []):
        if (
            len(item["center"]) != 3
            or len(item["size"]) != 3
            or min(item["size"]) <= 0
            or not 0 < item.get("density", 0.48) <= 2
        ):
            raise ValueError("cloud bank dimensions or density")
    if name == "sunset":
        for key, val in dict(
            altitude=10, azimuth=-165, sunColor=[1, 0.588, 0.295], ambient=1.17, clock=17.6
        ).items():
            if key not in brief.get("lighting", {}):
                look[key] = val
    if name == "storm" and "sun" not in brief.get("lighting", {}):
        look["sun"] = 1.05
    cfg.update(altitude=look.get("altitude", 42), azimuth=look.get("azimuth", 45))
    look["clouds"] = cfg


def panorama(cfg, path, width=2048):
    # Spherical view through a finite horizontal deck. Accumulate optical depth
    # from the sunlit top down, advecting the shadow field between slices.
    rng = np.random.default_rng(cfg["seed"])

    def mix(a, b, f):
        return a + (b - a) * f

    def clamp(x):
        return np.clip(x, 0, 1)

    def sample(a, u, v):
        n, m = a.shape
        u = u * m
        v = v * n
        i = np.floor(u).astype("i")
        j = np.floor(v).astype("i")
        f = (u - i).astype("f")
        g = (v - j).astype("f")
        i %= m
        j %= n
        I = (i + 1) % m
        J = (j + 1) % n
        return mix(mix(a[j, i], a[j, I], f), mix(a[J, i], a[J, I], f), g)

    q = width // 4
    size = max(512, width // 2)

    def fbm(seed):
        out = np.zeros((size, size), "f")
        for i in range(7):
            m = seed * 2**i
            a = rng.standard_normal((m, m), dtype="f")
            arr = np.asarray(
                Image.fromarray(np.tile(a, (3, 3))).resize((size * 3, size * 3), Image.Resampling.BICUBIC)
            )
            out += arr[size : size * 2, size : size * 2] * (0.65**i)
        return out

    field = fbm(9)
    curl = fbm(17)
    angle = (np.arange(width, dtype="f") + 0.5) / width * math.tau - math.pi
    elev = (q - 0.5 - np.arange(q, dtype="f")[:, None]) / q * math.pi / 2
    up = np.sin(elev)
    flat = np.cos(elev)
    az = math.atan2(cfg["wind"][2], cfg["wind"][0])
    u = flat * np.cos(angle + az) / (0.078 + up) / cfg["stretch"]
    v = flat * np.sin(angle + az) / (0.078 + up)
    warm = cfg["preset"] == "sunset"
    storm = cfg["preset"] == "storm"
    horizon = np.array([255, 223, 174] if warm else [197, 216, 236], dtype="f")
    zenith = np.array([46, 66, 124] if warm else [35, 92, 174], dtype="f")
    sky = mix(horizon, zenith, up[..., None] ** 0.59)
    lit = np.array(cfg["color"], dtype="f")
    shadow = np.array([115, 78, 68] if warm else [66, 79, 110], dtype="f")
    cover = cfg["cover"]
    wisps = clamp((sample(curl, u * 0.046, v * 0.24) - 0.89) * 0.34) * cover
    sky = mix(sky, lit, wisps[..., None])
    warp = sample(curl, u * 0.31, v * 0.31) * 0.018
    tau = np.zeros_like(u)
    light = np.zeros_like(u)
    for h in np.linspace(1, 0, 15, dtype="f"):
        scale = 0.158 * (1 + 0.22 * h)
        shape = sample(field, u * scale + warp * 0.46, v * scale + warp)
        shape += 0.39 * sample(curl, u * scale * 1.71 + 0.021 * h, v * scale * 1.69 - 0.018 * h)
        mass = clamp((shape + (cover - 0.5) * 3.35 + 0.095 - (h - 0.44) ** 2 * 5.8) * 1.85) * min(
            1, cover * 6
        )
        depth = mass * cfg["density"] * 0.36 / (up + 0.29)
        shade = np.exp(-tau * 0.78)
        tau += depth
        light += depth * (0.2 + 0.8 * shade) * (0.52 + 0.48 * h)
    glow = clamp(light / (tau + 0.0001) * 1.95 + 0.13 * warp * 42)
    cloud = mix(shadow, lit, glow[..., None])
    sky = mix(sky, cloud, (1 - np.exp(-tau))[..., None])
    sky = mix(horizon, sky, clamp(up * 8)[..., None])
    if warm:
        forward = np.maximum(0, np.cos(angle + 1.57)) * flat
        glow = forward**16
        sky = mix(sky, np.array([255, 210, 117]), (0.49 * glow)[..., None])
    if storm:
        sky *= 0.75
    image = np.empty((2 * q, width, 3), np.uint8)
    image[:q] = np.clip(sky, 0, 255)
    image[q:] = np.clip(
        sky[-1:] * (0.31 + 0.69 * np.exp(-np.arange(q)[:, None, None] / (0.13 * q))), 0, 255
    )
    Image.fromarray(image).save(path)


def bank_sprite(path):
    n = 512
    rng = np.random.default_rng(160)
    y, x = np.mgrid[-1:1:512j, -1:1:512j]
    field = np.zeros((n, n))
    for i in range(6):
        m = 6 * 2**i
        field += (
            np.asarray(
                Image.fromarray(rng.standard_normal((m, m), dtype="f")).resize(
                    (n, n), Image.Resampling.BICUBIC
                )
            )
            * 0.61**i
        )
    a = np.clip((1 - x * x - y * y) * 1.55 - 0.41 + 0.27 * field, 0, 1) * np.clip(
        (1 - x * x - y * y) * 2, 0, 1
    )
    col = np.clip(222 + 17 * field - 24 * y, 108, 255)
    Image.fromarray(np.stack([col, col, col, a * 235], axis=2).astype("uint8")).save(path)


def export(look, folder):
    cfg = look.get("clouds")
    if not cfg:
        return
    import map_vault

    cfg["panorama"] = "materials/Sky.png"
    target = folder / "Sky.png"
    ref = map_vault.optional("Skies/" + cfg["preset"] + ".png")
    preset = PRESETS[cfg["preset"]]
    if (
        ref
        and cfg["seed"] == 43
        and tuple(cfg[k] for k in ("cover", "density", "color", "wind", "stretch")) == preset
    ):
        target.write_bytes(ref.read_bytes())
    else:
        panorama(cfg, target)
    if cfg.get("banks"):
        bank_sprite(folder / "CloudBank.png")
