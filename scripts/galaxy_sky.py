"""Seeded celestial backgrounds. The six exports sample one continuous spherical field."""

import math
import numpy as np
from PIL import Image
from pathlib import Path

# Background, dust, ionised gas, core, morphology
STYLES = {
    "celestial": ("09091f", "453088", "ed569e", "ffcfca", "band"),
    "deep": ("020410", "162346", "435991", "b0dbff", "spiral"),
    "astral": ("020625", "122dae", "00cfff", "c3ffff", "knots"),
    "fantasy": ("100b31", "382782", "a653da", "ffbeff", "band"),
    "shattered": ("050719", "263567", "da6059", "ffe6c2", "spiral"),
    "paradise": ("0a1131", "4055af", "ad8ded", "ffeddc", "band"),
    "crimson": ("0b0106", "58081e", "ee1d20", "ffb37c", "knots"),
    "horizon": ("050510", "242049", "ed7335", "fff2d5", "eclipse"),
    "dream": ("170d38", "6941a9", "eb82e1", "ffefca", "paint"),
    "alien": ("02141d", "075661", "26e3ab", "e0fb86", "knots"),
    "spiral": ("070621", "3f3195", "ad62fd", "fff2ff", "spiral"),
    "aurora": ("030c25", "073589", "3acdc6", "e0ffe8", "band"),
}
FACES = ("Ft", "Bk", "Lf", "Rt", "Up", "Dn")


def noise(rng):
    grid = rng.random((64, 64, 64), dtype=np.float32)

    def field(x, y, z):
        def cell(x):
            i = np.floor(x)
            d = x - i
            return i.astype(np.int32) & 63, d * d * (3 - 2 * d)

        i, u = cell(x)
        j, v = cell(y)
        k, w = cell(z)

        def layer(a):
            def line(b):
                return grid[a, b, i] * (1 - u) + grid[a, b, (i + 1) & 63] * u

            return line(j) * (1 - v) + line((j + 1) & 63) * v

        return layer(k) * (1 - w) + layer((k + 1) & 63) * w

    return field


def colors(cfg):
    a = cfg.get("colors", STYLES[cfg["style"]][:4])
    if len(a) != 4 or any(len(v) != 6 for v in a):
        raise ValueError("galaxy.colors needs four RRGGBB strings")
    return np.array([list(bytes.fromhex(c)) for c in a], dtype=np.float32)


def panorama(cfg, width):
    rng = np.random.default_rng(cfg["seed"])
    field = noise(rng)
    dark, dust, gas, core = colors(cfg)
    h = width // 2
    out = np.empty((h, width, 3), np.uint8)
    form = cfg.get("form", STYLES[cfg["style"]][-1])
    if form not in ("band", "spiral", "eclipse", "knots", "paint"):
        raise ValueError("unknown galaxy form")
    # World coordinates use +Y up. Default main view looks down -Z.
    a = (
        ((np.arange(width, dtype=np.float32) + 0.5) / width - 0.5) * math.tau
        + math.pi / 2
        - math.radians(cfg.get("yaw", 0))
    )
    roll = math.radians(cfg.get("tilt", 28))
    pitch = math.radians(cfg.get("elevation", 17))
    for start in range(0, h, 96):
        lat = (
            0.5
            - (np.arange(start, min(h, start + 96), dtype=np.float32)[:, None] + 0.5)
            / h
        ) * math.pi
        x = np.sin(a) * np.cos(lat)
        y = np.sin(lat) * math.cos(pitch) - np.cos(a) * np.cos(lat) * math.sin(pitch)
        z = np.cos(a) * np.cos(lat) * math.cos(pitch) + np.sin(lat) * math.sin(pitch)
        u = x * math.cos(roll) + y * math.sin(roll)
        v = y * math.cos(roll) - x * math.sin(roll)

        def n(s):
            return field(x * s + 8, y * s + 15, z * s + 31) - 0.5

        warp = n(3) * 0.38 + n(7) * 0.15 + n(19) * 0.049
        d = v + warp
        fb = sum(
            n(s) * amp
            for s, amp in [
                (5, 0.86),
                (13, 0.65),
                (29, 0.44),
                (65, 0.29),
                (121, 0.22),
                (285, 0.15),
                (560, 0.09),
            ]
        )
        fb += 0.17 * (field(75 * u, 135 * d, 94 * z) - 0.5)
        fog = np.exp(-5 * d * d) * (0.52 + 0.63 * fb)
        strand = np.exp(-40 * d * d) * np.maximum(0.02, 0.51 + fb * 1.2) ** 2
        lane = np.clip(0.19 + 0.9 * np.abs(8 * d) + fb, 0, 1)
        hot = np.maximum(0.0, fb - 0.07) ** 2 * np.exp(-12 * d * d) * 2
        if form == "knots":
            strand *= 0.35 + 2 * np.exp(-40 * (np.abs(u) - 0.43) ** 2)
            fog *= 0.8
        if form in ("spiral", "eclipse"):
            U = u - 0.17
            V = v * 1.83
            r = np.sqrt(U * U + V * V + 0.00001)
            front = np.clip(3 * z, 0, 1)
            spiral = np.cos(2 * np.arctan2(V, U) + 11 * np.log(r + 0.15) + warp * 7)
            arms = (0.56 + 0.44 * spiral) ** 3
            fog *= 0.5
            strand = strand * 0.19 + front * np.exp(-3 * r) * (
                0.3 + arms * 1.8
            ) * np.maximum(0.09, 1 + fb * 1.4)
            lane = 0.7 + 0.3 * spiral
            hot = front * (1.7 * np.exp(-65 * r * r) + 0.4 * arms * np.exp(-4 * r))
            if form == "eclipse":
                r = np.sqrt(U * U + (v * 1.14) ** 2) * 1.75
                ring = np.exp(-(((r - 0.258) / 0.019) ** 2))
                hot = front * (1.28 * ring + np.exp(-(((r - 0.26) / 0.12) ** 2)) * 0.38)
                hot += (
                    front
                    * np.exp(-(((v + 0.024 * np.sin(11 * U)) / 0.012) ** 2))
                    * np.exp(-(U**2) * 8)
                    * 0.7
                )
                strand *= np.exp(-(((r - 0.32) / 0.28) ** 2))

        def layer(f, col):
            return f[:, :, None] * col

        light = (
            layer(fog + np.maximum(fb, 0) * 0.16, dust)
            + layer(strand * lane, gas)
            + layer(hot, core)
        )
        if form == "paint":
            light = np.floor(light / 14) * 14
        img = dark + light * cfg.get("intensity", 1.23)
        if form == "eclipse":
            img[(r < 0.23) & (z > 0)] = [2, 1, 6]
        out[start : start + len(lat)] = np.clip(img, 0, 255)
    # Equal solid-angle samples. Wrap halos across the panorama cut.
    count = int(cfg.get("stars", 1) * width * 5.2)
    lon = rng.random(count) * math.tau
    sy = np.arccos(rng.uniform(-1, 1, count)) / math.pi
    xx = ((lon / math.tau) * width).astype(int)
    yy = (sy * h).astype(int)
    star = rng.power(0.56, count)
    img = out.astype(np.float32)
    np.add.at(img, (yy, xx), star[:, None] * [160, 176, 215])
    for i in range(min(count, width // 4)):
        rad = (0.55 + rng.power(0.38) * 2.7) * max(1, width / 1800)
        feature = i < max(4, width // 85)
        if feature:
            rad *= 2.7
        stretch = 1 / max(0.18, math.sin(sy[i] * math.pi))
        dx = np.arange(-math.ceil(rad * stretch * 2), math.ceil(rad * stretch * 2) + 1)
        dy = np.arange(-math.ceil(rad * 2), math.ceil(rad * 2) + 1)
        dy = dy[(yy[i] + dy >= 0) & (yy[i] + dy < h)]
        X = dx / stretch
        Y = dy[:, None]
        q = (X**2 + Y**2) / (rad * rad)
        halo = 0.26 * np.exp(-q * 1.6) + 1.6 * np.exp(-q * 42)
        if feature:
            halo += (
                0.55 * np.exp(-q * 1.2) * (np.exp(-(X**2) * 3) + np.exp(-(Y**2) * 3))
            )
        img[np.ix_(yy[i] + dy, (xx[i] + dx) % width)] += layer(
            halo, [rng.uniform(128, 245), 180, 255]
        )
    if form == "eclipse":
        img[(out == [2, 1, 6]).all(axis=2)] = [2, 1, 6]
    return np.clip(img, 0, 255).astype(np.uint8)


def cube(img, face, size):
    # View from inside, top and bottom meet front at bottom and top respectively.
    a = np.linspace(-1, 1, size, dtype=np.float32)
    x, y = np.meshgrid(a, -a)
    o = np.ones_like(x)
    X, Y, Z = {
        "Ft": (x, y, -o),
        "Bk": (-x, y, o),
        "Lf": (-o, y, -x),
        "Rt": (o, y, x),
        "Up": (x, o, y),
        "Dn": (x, -o, -y),
    }[face]
    h, w = img.shape[:2]
    u = (np.arctan2(Z, X) / math.tau + 0.5) * w - 0.5
    v = np.clip((0.5 - np.arctan2(Y, np.hypot(X, Z)) / math.pi) * h - 0.5, 0, h - 1)
    i = np.floor(u).astype(int)
    j = np.floor(v).astype(int)

    def row(k):
        t = (u - i)[:, :, None]
        return img[k, i % w] * (1 - t) + img[k, (i + 1) % w] * t

    t = (v - j)[:, :, None]
    return np.rint(row(j) * (1 - t) + row(np.minimum(j + 1, h - 1)) * t).astype(
        np.uint8
    )


def export(cfg, folder):
    folder = Path(folder)
    folder.mkdir(exist_ok=True, parents=True)
    n = cfg["faceSize"]
    img = panorama(cfg, n * 4)
    Image.fromarray(img).save(folder / "Panorama.png")
    for f in FACES:
        Image.fromarray(cube(img, f, n)).save(folder / (f + ".png"))
    return dict(
        mean=round(float(img.mean()), 2),
        clipped=round(float((img.min(axis=2) >= 250).mean()), 6),
        faceSize=n,
        skyBytes=sum(f.stat().st_size for f in folder.glob("*.png")),
    )
