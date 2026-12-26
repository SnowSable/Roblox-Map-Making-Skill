"""Procedural leaf, blossom and grass assets. Project coordinates use Y up and front -Z."""

from __future__ import annotations

import argparse
import json
import math
import random
import struct
import zlib
from math import cos, hypot, pi, sin, tau
from pathlib import Path

from kit_geometry import UP, Kit, add, cross, mul, radial, tint, unit


def mix(a, b, t):
    return add(mul(a, 1 - t), mul(b, t))


def rgb(a, b, t):
    return tint(mix(a, b, t), 1)


def png(n, data):
    def chunk(name, b):
        return struct.pack(">I", len(b)) + name + b + struct.pack(">I", zlib.crc32(name + b))

    raw = b"".join(b"\0" + data[i : i + n * 4] for i in range(0, len(data), n * 4))
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", n, n, 8, 6, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(raw, 5))
        + chunk(b"IEND", b"")
    )


from functools import lru_cache
@lru_cache(maxsize=12)
def bark(cherry, species=None):
    """Periodic vertical grain and short horizontal lenticels."""
    n = 256
    rand = random.Random(246)
    out = bytearray()
    for j in range(n):
        y = j * tau / n
        for i in range(n):
            x = tau * i / n + 0.041 * sin(y * 2) + 0.025 * sin(i * 0.2 + y * 3)
            tone = (
                0.82
                + 0.07 * sin(x * 14 + y)
                + 0.062 * sin(x * 33 + sin(y * 4))
                + 0.032 * sin(x * 72 + y * 3)
                + rand.uniform(-0.05, 0.05)
            )
            out.extend(
                (
                    *tint(
                        (245, 240, 227)
                        if species == "birch"
                        else (134, 97, 91)
                        if cherry
                        else (148, 124, 102),
                        tone,
                    ),
                    255,
                )
            )
    for j in range(180):
        x, y = rand.randrange(n), rand.randrange(n)
        for i in range(rand.randint(3, 19 if cherry else 8)):
            for dy, c in enumerate(((78, 55, 50, 255), (162, 132, 116, 255))):
                offset = ((x + i) % n + n * ((y + dy + i // 8) % n)) * 4
                out[offset : offset + 4] = bytes(c)
    return png(n, out)


@lru_cache(maxsize=12)
def atlas(kind, species=None):
    """Four independently composed RGBA sprays. Every cell starts at the bottom middle."""
    n = 512
    rng = random.Random(617)
    cherry = kind in ("sakura", "orchard")
    gold = kind == "golden"
    base = {
        "golden": (230, 187, 68),
        "garden": (79, 152, 71),
        "woodland": (72, 132, 74),
        "pine": (49, 116, 83),
    }.get(kind, (255, 185, 204))
    base = {"autumn": (225, 112, 28), "maple": (192, 53, 42), "birch": (138, 176, 70)}.get(species, base)
    if species == "palm":
        # Shape is geometric. Axial midrib and veins belong to each individual leaflet.
        pixels=bytearray()
        for v in range(128):
            for u in range(128):
                f=abs(u-63.5)/64
                tone=1-.18*f+.18*(f<.045)+.047*sin(v*.38+f*16)+.044*sin(f*48)
                pixels.extend((int(86*tone),int(149*tone),int(59*tone),255))
        return png(128,pixels)
    pixels = bytearray(bytes((*base, 0)) * n**2)

    def dab(x, y, r, col):
        for j in range(round(y - r), round(y + r) + 1):
            for i in range(round(x - r), round(x + r) + 1):
                if (i - x) ** 2 + (j - y) ** 2 <= r * r and 0 <= i < 256 and 0 <= j < 256:
                    index = (ox + i + n * (oy + j)) * 4
                    pixels[index : index + 4] = bytes((*col, 255))

    def line(x, y, u, v, w, col):
        count = int(hypot(u - x, v - y) * 1.3) + 1
        for i in range(count + 1):
            dab(x + (u - x) * i / count, y + (v - y) * i / count, w, col)

    def bloom(x, y, r):
        a = rng.random() * tau
        color = rgb((255, 238, 233), (251, 137, 169), rng.uniform(0, 0.8))
        if species == "wisteria":
            color = (185, 137, 230)
        for i in range(5):
            t = a + i * tau / 5
            dab(
                x + r * 0.53 * cos(t),
                y + r * 0.53 * sin(t),
                r * 0.46,
                tint(color, rng.uniform(0.94, 1.05)),
            )
            line(x, y, x + r * 0.59 * cos(t), y + r * 0.59 * sin(t), 0.88, (240, 132, 157))
        dab(x, y, r * 0.25, (179, 45, 85))
        for i in range(5):
            dab(x + r * 0.21 * cos(i * 1.257), y + r * 0.21 * sin(i * 1.257), 0.97, (255, 199, 98))

    def leaf(x, y, a, length):
        c, s = cos(a), sin(a)
        color = tint(base, rng.uniform(0.8, 1.22))
        span = length * (0.21 if gold else 0.32)
        for i in range(int(length) + 1):
            t = i / length
            w = span * sin(pi * t) ** 0.84 * (1.18 - 0.4 * t) * (1 + 0.045 * sin(t * 64))
            for j in range(-int(w), int(w) + 1):
                u = round(x + c * i - s * j)
                v = round(y + s * i + c * j)
                if 0 <= u < 256 and 0 <= v < 256:
                    pos = (ox + u + n * (oy + v)) * 4
                    factor = (
                        0.83
                        + 0.24 * t
                        + (0.085 if j < 0 else 0)
                        + 0.12 * (abs(j) < 1)
                        + 0.06 * (sin((i - abs(j) * 0.81) * 0.74) > 0.83)
                    )
                    pixels[pos : pos + 4] = bytes((*tint(color, factor), 255))

    for ox, oy in ((0, 0), (256, 0), (0, 256), (256, 256)):
        stem = (95, 63, 54)
        if kind == "pine":
            # Paint a full twig with a dark stem, side shoots and brighter needle tips.
            line(128, 254, 128, 13, 2.7, stem)
            for layer in range(10):
                for sign in (-1, 1):
                    y = 241 - layer * 22 + rng.uniform(-4, 4)
                    reach = (92 - 7 * layer) * rng.uniform(0.88, 1.13)
                    x2 = 128 + reach * sign
                    y2 = max(14, y - rng.uniform(40, 75))
                    line(128, y, x2, y2, 1.85, (58, 86, 54))
                    for j in range(29):
                        t = j / 29
                        xx, yy = 128 + t * sign * reach, y + (y2 - y) * t
                        theta = math.atan2(y2 - y, sign * reach) + (-1) ** j * rng.uniform(0.45, 1.23)
                        length = rng.uniform(12, 24) * (1 - 0.33 * t)
                        color = rgb(
                            (28, 81, 59), (99, 166, 104), min(1, 0.62 * t + rng.uniform(0.02, 0.43))
                        )
                        if species == "snowpine" and j % 3:
                            color = (188, 222, 226)
                        line(xx, yy, xx + cos(theta) * length, yy + sin(theta) * length, 1.55, color)
            continue
        drift = rng.uniform(-18, 18)
        line(128, 255, 128 + drift, 46, 1.7, stem)
        for i in range(7):
            side = (-1) ** i
            y = 225 - i * 26
            x = 128 + drift * (255 - y) / 209
            endx = x + side * rng.uniform(48, 75) * (1 - i * 0.045)
            endy = y - rng.uniform(29, 53)
            line(x, y, endx, endy, 1.22, stem)
            if cherry:
                for j in range(6):
                    t = (j + 1) / 6
                    xx = x + (endx - x) * t + rng.uniform(-10, 10)
                    yy = y + (endy - y) * t + rng.uniform(-9, 9)
                    if j % 3 == 0:
                        dab(xx, yy, 5.4, (191, 54, 96))
                    else:
                        bloom(xx, yy, rng.uniform(9, 17))
            else:
                for j in range(3):
                    t = 0.18 + j * 0.345
                    a = (-0.29 if j == 1 else -1.18) + rng.uniform(-0.36, 0.22)
                    u, v = x + (endx - x) * t, y + (endy - y) * t
                    size = min(rng.uniform(38, 61) if gold else rng.uniform(56, 87), v - 5)
                    if size > 10:
                        leaf(u, v, a if side == 1 else -pi - a, size)
        if cherry:
            bloom(128 + drift, 40, 17)
        else:
            leaf(128 + drift, 58, -1.55, 53)
    return png(n, pixels)


EXTRA_TREES = {
    "willow": "woodland",
    "maple": "garden",
    "wisteria": "orchard",
    "birch": "golden",
    "redwood": "pine",
    "dead": "woodland",
    "ancient": "garden",
    "autumn": "garden",
    "snowpine": "pine",
    "palm": "woodland",
    "scrub": "woodland",
}


def natural(kind, seed, height, density, far, damage=0, windward=-1):
    if not 0<=damage<=1:raise ValueError('damage must be between 0 and 1')
    def broken(angle, index):
        return damage>0 and cos(angle)*windward>.1 and (index*.61803399+.31)%1<damage

    species = kind
    kind = EXTRA_TREES.get(species, species)
    k = Kit()
    rng = random.Random(seed)
    foliage = random.Random(seed + 383)
    cherry = kind in ("sakura", "orchard")
    forked = kind == "garden" or cherry
    golden = kind == "golden"
    k.textures = {"Wood": bark(cherry, species), "Foliage": atlas(kind, species)}

    def stem(points, r0, r1, sides, flare=False):
        before = len(k.groups["Wood"])
        tone = rng.randint(181, 221) if cherry else rng.randint(196, 246)
        widths = [r0 + (r1 - r0) * (j / (len(points) - 1)) ** 0.78 for j in range(len(points))]
        if flare:
            widths[0] = r0 * 1.46
            widths[1] = r0 * 1.06
        k.branch(points, widths, sides, (tone,) * 3, rng)
        uv = k.uv["Wood"]
        def endcap(reverse):
            rim=[(.5+.46*cos(i*tau/sides),.5+.46*sin(i*tau/sides)) for i in range(sides)]
            if reverse:rim.reverse()
            for i in range(1,sides-1):
                uv.extend((rim[0],rim[i],rim[i+1]))
        endcap(True)
        v = 0
        for p, q in zip(points, points[1:]):
            v1 = v + math.dist(p, q) / max(0.15, 9 * r0)
            for j in range(sides):
                u0, u1 = j / sides, (j + 1) / sides
                uv.extend([(u0, v), (u1, v), (u1, v1), (u0, v), (u1, v1), (u0, v1)])
            v = v1
        endcap(False)
        assert len(k.groups["Wood"]) > before

    def spray(origin, direction, size):
        # A shallow ridge keeps a spray visible when the camera crosses its plane.
        axis = unit(direction)
        across = cross(axis, UP if abs(axis[1]) < 0.94 else (1, 0, 0))
        side = unit(across)
        roll = foliage.uniform(-1.58, 1.58)
        side = add(mul(side, cos(roll)), mul(cross(axis, side), sin(roll)))
        normal = cross(axis, side)
        left = mul(side, -0.53 * size)
        color = round(min(255, (182 + origin[1] * 75) * foliage.uniform(0.84, 1.15)))
        tile = foliage.randrange(4)
        u, v = (tile % 2) * 0.5, (tile // 2) * 0.5
        # Six unique corners. The inner crease and both sides must share endpoints.
        end = add(origin, mul(axis, size))
        p = [origin,end]
        for sign in (1,-1):
            offset=add(mul(left,sign),mul(normal,size*.145))
            p.extend([add(origin,offset),add(end,offset)])
        uv=[(u+.25,v+.499),(u+.25,v+.006),(u+.006,v+.499),(u+.006,v+.006),
            (u+.494,v+.499),(u+.494,v+.006)]
        for face in ((0,2,3),(0,3,1),(0,5,4),(0,1,5),(2,4,5),(2,5,3),(0,4,2),(1,3,5)):
            k.face("Foliage",(color,)*3,*(p[t] for t in reversed(face)))
            coords=[uv[t] for t in face]
            if face[0]==0 and face[1]==4:coords[0]=(u+.25,v+.487)
            if face[0]==1:coords[0]=(u+.25,v+.018)
            k.uv["Foliage"].extend(reversed(coords))

    def path(a, b, steps, bow=0.0, noise=0.012):
        pts = [a]
        for i in range(1, steps):
            t = i / steps
            p = mix(a, b, t)
            pts.append(
                add(
                    p,
                    (
                        rng.uniform(-noise, noise),
                        bow * sin(pi * t) + rng.uniform(-noise, noise),
                        rng.uniform(-noise, noise),
                    ),
                )
            )
        return pts + [b]

    angle = rng.random() * tau
    radius = {
        "pine": 0.018,
        "golden": 0.017,
        "woodland": 0.021,
        "garden": 0.034,
        "sakura": 0.023,
        "orchard": 0.053,
    }[kind]
    radius *= {"ancient": 2.12, "redwood": 1.75}.get(species, 1)
    fork_y = {"garden": 0.39, "sakura": 0.24, "orchard": 0.33}.get(kind, 0.93)
    trunk = [(0, -0.017, 0), (0, 0.036, 0)]
    for j in range(1, 10):
        t = j / 9
        trunk.append(
            radial(
                angle + sin(t * 7) * 0.9, (0.039 if cherry else 0.016) * t, 0.036 + t * (fork_y - 0.036)
            )
        )
    if species=="scrub":
        trunk=[(x,y*.28,z) for x,y,z in trunk]
    stem(trunk, radius, radius * 0.78 if forked else 0.002, 12 if not far else 7, flare=True)
    for j in range(7 if not far else 4):
        a = j * tau / (4 if far else 7) + angle
        stem(
            [
                trunk[1],
                radial(a, 1.4 * radius, 0.009),
                radial(a + 0.14, radius * rng.uniform(2, 3.6), -0.012),
            ],
            radius * 0.56,
            0.002,
            5,
        )

    # Each lateral starts on an existing wood joint. Leaders carry their own child tiers.
    branches = []
    if species == "palm":
        for j in range(10 if far else 15):
            angle = j * 2.4
            extent = rng.uniform(0.24, 0.39)
            frond = [
                add(trunk[-1], radial(angle, extent * t, 0.13 * sin(t * pi) + (0.12 - 0.024 * j) * t))
                for t in (0, 0.25, 0.5, 0.75, 1)
            ]
            if broken(angle,j):
                stem(frond[:2],.006,.003,4)
                continue
            stem(frond, 0.006, 0.001, 4)
            count = 9 if far else 15
            for m in range(1,count):
                u=m/count
                a=min(3,int(4*u))
                p=mix(frond[a],frond[a+1],4*u-a)
                for s in (-1, 1):
                    length=extent*(.09+.26*sin(u*pi)**.65)*foliage.uniform(.91,1.09)
                    direction=radial(angle+s*(1.3-.88*u),length,-length*(.34+.65*u))
                    half=mul(radial(angle-.8*s,1,0),extent*.45/count)
                    lift=(0,length*.054,0)
                    end=add(p,direction)
                    points=[p,end]
                    for sign in (1,-1):
                        points.extend([add(p,add(mul(half,sign),lift)),add(end,add(mul(half,.14*sign),mul(lift,.28)))])
                    tone=foliage.randint(191,250)
                    uv=[(.5,.96),(.5,.04),(.01,1),(.43,0),(.99,1),(.57,0)]
                    for face in ((0,2,3),(0,3,1),(0,5,4),(0,1,5),(2,4,5),(2,5,3),(0,4,2),(1,3,5)):
                        ordered=face if s>0 else face[::-1]
                        k.face("Foliage",(tone,)*3,*(points[t] for t in ordered))
                        k.uv["Foliage"].extend(uv[t] for t in ordered)
    elif kind == "pine":
        for level in range(10):
            t = level / 9
            y = 0.271 + t * 0.626  # Leave room for the downward sweep and needle cards.
            idx = (y - 0.036) / (0.93 - 0.036) * 9
            start = mix(trunk[int(idx) + 1], trunk[int(idx) + 2], idx % 1)
            count = 5 if far else 7
            for j in range(count):
                a = angle + level * 2.32 + j * tau / count + rng.uniform(-0.2, 0.2)
                length = (0.232 * (1 - t) ** 0.88 + 0.021) * rng.uniform(0.79, 1.14)
                tilt = -0.21 + 0.94 * t**2
                if species == "redwood":
                    length *= 0.58
                limb = [start] + [
                    add(start, radial(a, length * u, length * (tilt * u - 0.12 * sin(pi * u))))
                    for u in (0.32, 0.68, 1)
                ]
                if broken(a,j+level*5):
                    stem(limb[:2],.005,.002,4)
                    continue
                stem(limb, 0.006 * (1 - t) + 0.0015, 0.0008, 3 if far else 4)
                for node in limb[1::2] if far else limb:
                    amount = max(1, int((2.5 if far else 3.35) * density + foliage.random()))
                    for i in range(amount):
                        direction = a + (-1) ** i * foliage.uniform(0.16, 1.32)
                        pitch = tilt + foliage.uniform(-0.79, 0.36)
                        size = (0.137 - 0.081 * t) * foliage.uniform(0.81, 1.19) * (1.24 if far else 1)
                        spray(node, radial(direction, 1, pitch), size)
        for i in range(7):
            spray(trunk[-1], radial(i * 2.4, 0.24, 1), 0.071)
    elif species=="scrub":
        for j in range(14):
            a=angle+2.4*j
            base=trunk[1+j%2]
            end=add(base,radial(a,rng.uniform(.65,1.04),rng.uniform(.24,.66)))
            branches.append((base,end,a,.016))
    elif forked:
        arms = 4 if cherry else 2
        for j in range(arms):
            a = angle + j * tau / arms + rng.uniform(-0.15, 0.15)
            extent = (0.34 if cherry else 0.185) * rng.uniform(0.8, 1.15)
            end = add(
                trunk[-1],
                radial(a, extent, (0.72 if cherry else 0.82) - fork_y + rng.uniform(-0.055, 0.06)),
            )
            arm = path(trunk[-1], end, 6, -0.055 if cherry else 0.012, 0.023 if cherry else 0.009)
            stem(arm, radius * (0.55 if cherry else 0.68), 0.004, 8)
            for step in range(2, 7):
                b = a + (-1) ** step * rng.uniform(0.7, 1.95)
                spread = rng.uniform(0.12, 0.225) if cherry else rng.uniform(0.08, 0.165)
                top = add(arm[step], radial(b, spread, rng.uniform(0.068, 0.175)))
                branches.append((arm[step], top, b, 0.010 if cherry else 0.012))
        if cherry:
            branches.append((trunk[-1], add(trunk[-1], (0.015, 0.61, 0.01)), angle, 0.014))
    else:
        for j in range(17):
            t = j / 16
            a = angle + j * 2.4 + rng.uniform(-0.4, 0.4)
            base = trunk[3 + round(t * 6)]
            length = (0.385 if golden else 0.4) * (1 - t * 0.82) * rng.uniform(0.78, 1.13)
            rise = (0.055 + 0.137 * t if golden else 0.047 + 0.065 * t) * rng.uniform(0.7, 1.3)
            branches.append((base, add(base, radial(a, length, rise)), a, 0.009 - 0.006 * t))
    for root, end, a, r in branches:
        if broken(a,int(abs(a)*10)):
            stem([root,mix(root,end,.37)],r,.004,4)
            continue
        limb = path(root, end, 4, -0.022 if cherry else -0.013)
        stem(limb, r, 0.0016, 4 if far else 6)
        for j in range(2 if far else 1, 5):
            b = a + (-1) ** j * rng.uniform(0.43, 1.49)
            tip = add(limb[j], radial(b, rng.uniform(0.045, 0.118), rng.uniform(0.018, 0.113)))
            twig = path(limb[j], tip, 2, -0.011, 0.009)
            stem(twig, r * 0.45, 0.0008, 3 if far else 4)
            if species == "dead":
                continue
            if species in ("willow", "wisteria") and j >= 3:
                last = tip
                length = rng.uniform(0.18, 0.35)
                for l in range(3):
                    hanging = add(last, radial(b, 0.012, -length / 3))
                    stem([last, hanging], 0.0014, 0.0007, 3)
                    spray(last, radial(b, 0.14, -1), length * 0.5)
                    last = hanging
            for sign in (-1, 1):
                start = twig[1 if sign < 0 else 2]
                d = b + sign * rng.uniform(0.65, 1.6)
                finish = add(start, radial(d, rng.uniform(0.032, 0.07), rng.uniform(0.02, 0.067)))
                if not far:
                    stem([start, finish], 0.0017, 0.00045, 3)
                else:
                    finish = start
                base_size = {
                    "garden": 0.151,
                    "golden": 0.096,
                    "woodland": 0.112,
                    "sakura": 0.103,
                    "orchard": 0.129,
                }[kind]
                desired = (
                    density
                    * (
                        {
                            "garden": 4.45,
                            "golden": 2.15,
                            "woodland": 2.45,
                            "sakura": 2.17,
                            "orchard": 3.42,
                        }[kind]
                    )
                    * (0.65 if far else 1)
                )
                count = int(desired + foliage.random())
                for h in range(count):
                    origin = mix(start, finish, foliage.uniform(0.14, 1))
                    direction = d + foliage.uniform(-1.9, 1.9)
                    pitch = foliage.uniform(-0.55, 1.45) if not golden else foliage.uniform(0.05, 2.25)
                    spray(
                        origin,
                        radial(direction, 1, pitch),
                        base_size * foliage.uniform(0.67, 1.25) * (1.37 if far else 1),
                    )
    if species == "dead":
        del k.textures["Foliage"]
    elif not k.groups["Foliage"]:
        raise ValueError("increase foliage density")
    peak = max(p[1] for group in k.groups.values() for tri, _, _ in group for p in tri)
    for name, faces in k.groups.items():
        k.groups[name] = [(tuple(mul(p, height / peak) for p in points), n, c) for points, n, c in faces]
    return k


def grass(kind, seed, height, density, far, width, wind, origin=(0, 0), surface=None):
    """A tile with independent blade geometry. A surface callback may return None for keep-outs."""
    k = Kit()
    meadow = kind == "meadow"
    rng = random.Random(seed)
    count = round(width**2 * (25 if meadow else 19) * density * (0.47 if far else 1))
    if not 1 <= count <= 100000:
        raise ValueError("use smaller nonempty grass tiles (1-100000 blades per call)")
    cluster = 1 if meadow else 5
    wind = math.radians(wind)
    tris = 1 if far else (3 if meadow else 5)
    for j in range(count):
        if j % cluster == 0:
            rx, rz = rng.uniform(-0.5, 0.5) * width, rng.uniform(-0.5, 0.5) * width
            drift = rng.uniform(-0.65, 0.65)
        x, z = rx, rz
        if not meadow:
            x += rng.uniform(-0.26, 0.26)
            z += rng.uniform(-0.26, 0.26)
        wx, wz = x + origin[0], z + origin[1]
        ground = surface(wx, wz) if surface else 0
        if ground is None:
            continue
        wave = (
            sin(0.57 * wx + 0.21 * wz + sin(0.45 * wz)) * 0.55
            + 0.38 * cos(0.62 * wz - 0.17 * wx)
            + 0.07 * sin(1.44 * wx)
        )
        tone = max(0, min(1, (wave - 0.31) * 2.3))
        if meadow:
            col = rgb((106, 187, 65), (217, 219, 78), tone)
        else:
            col = rgb((76, 111, 53), (144, 162, 85), 0.30 + wave * 0.26)
        col = tint(col, rng.uniform(0.78, 1.21))
        angle = wind + 0.45 * wave + drift * (1 if meadow else 2.3) + rng.uniform(-0.4, 0.4)
        lean = rng.uniform(0.32, 0.89) if meadow else rng.uniform(0.18, 0.85)
        length = height * rng.uniform(0.59, 1.23)
        half = height * (0.079 if meadow else 0.101) * rng.uniform(0.72, 1.26) * (1.5 if far else 1)
        side = angle + pi / 2 + rng.uniform(-1.35, 1.35)
        foot = (x, ground - 0.045 * height, z)
        group = "Foliage" if count * tris <= 19000 else f"Grass_{j // (19000 // tris):02}"

        def point(t, foot=foot, angle=angle, lean=lean, length=length):
            rise = t - (0.57 * t**3 if not meadow and lean > 0.67 else 0.09 * t * t)
            return add(foot, radial(angle, lean * length * t**1.62, length * rise))

        def edge(t, side=side, half=half, point=point):
            spread = radial(side + t * 0.52, half * (1 - 0.66 * t))
            return add(point(t), spread), add(point(t), mul(spread, -1))

        left, right = edge(0)
        bottom = tint(col, 0.48 if not far else 0.65)
        for t in [] if far else [0.56] if meadow else [0.4, 0.73]:
            l2, r2 = edge(t)
            top = tint(col, 0.49 + 0.61 * t)
            k.face(group, (bottom, bottom, top), left, right, r2)
            k.face(group, (bottom, top, top), left, r2, l2)
            bottom = top
            left, right = l2, r2
        k.face(group, (bottom, bottom, tint(col, 1.19)), left, right, point(1))
    if not k.groups:
        raise ValueError("no grass after keep-out filtering")
    return k


def spray_detail(seed, scale=1):
    """Short twig with cupped five-petal flowers. Use selectively for foreground shots."""
    k = Kit()
    rng = random.Random(seed)

    def ball(p, r, color):
        if r > 0.04:
            rows = []
            for h, width in ((-0.98, 0.08), (-0.48, 0.76), (0.19, 0.97), (0.79, 0.78), (1.18, 0.25)):
                row = [add(p, radial(i * tau / 10, r * width, h * r)) for i in range(10)]
                if rows:
                    for j in range(10):
                        k.face(
                            "Foliage",
                            tint(color, 1 + 0.17 * h + 0.092 * (j % 2)),
                            rows[-1][j - 1],
                            row[j - 1],
                            row[j],
                            rows[-1][j],
                        )
                rows.append(row)
            k.face("Foliage", color, *rows[0])
            k.face("Foliage", color, *reversed(rows[-1]))
            return
        ring = [add(p, radial(i * tau / 6, r)) for i in range(6)]
        for i in range(6):
            k.face("Foliage", color, add(p, (0, r * 1.16, 0)), ring[i], ring[i - 1])
            k.face("Foliage", tint(color, 0.86), add(p, (0, -r, 0)), ring[i - 1], ring[i])

    def flower(p, n, r):
        side = unit(cross(n, UP))
        y = cross(n, side)

        def axis(a):
            return add(mul(side, cos(a)), mul(y, sin(a)))

        def pt(a, x, z, w):
            return add(p, mul(add(add(mul(axis(a), x), mul(axis(a + pi / 2), z)), mul(n, w)), r))

        phase = rng.random() * tau
        for i in range(5):
            a = phase + i * tau / 5
            curl = rng.uniform(0.14, 0.4)
            color = rgb((255, 191, 201), (255, 231, 220), rng.random())
            prev = None
            for j, (dist, width) in enumerate(
                ((0.028, 0.036), (0.28, 0.197), (0.58, 0.365), (0.812, 0.342), (0.95, 0.21))
            ):
                row = []
                for h in range(-3, 4):
                    u = h / 3
                    x = dist + (0.06 * sin(abs(u) * pi) - 0.053 * u * u if j == 4 else 0)
                    w = curl * dist**2 + 0.086 * u * u * dist + 0.064 * dist * u + 0.042 * dist
                    row.append(pt(a, x, u * width, w))
                if prev:
                    for m in range(6):
                        shade = rgb((193, 62, 98), color, [0, 0.54, 0.86, 0.98, 1][j])
                        inner = rgb((180, 53, 85), color, [0, 0.13, 0.68, 0.9, 0.99][j])
                        k.face("Foliage", (inner, shade, shade), prev[m], row[m], row[m + 1])
                        k.face("Foliage", (inner, shade, inner), prev[m], row[m + 1], prev[m + 1])
                prev = row
        ball(p, r * 0.14, (183, 61, 75))
        for j in range(15):
            a = phase + j * 2.4
            tip = pt(a, rng.uniform(0.12, 0.35), 0, rng.uniform(0.24, 0.51))
            k.branch([pt(a, 0.05, 0, 0.017), tip], [r * 0.012, r * 0.007], 3, (255, 206, 169), rng)
            ball(tip, r * 0.025, (216, 132, 41))

    branch = [
        (0, 0, 0),
        (-0.21, 0.28, 0.06),
        (-0.12, 0.59, 0.035),
        (-0.27, 0.89, 0.04),
        (-0.23, 1.15, 0.02),
    ]
    k.branch(branch, [0.039, 0.034, 0.028, 0.022, 0.012], 9, (88, 57, 56), rng)
    sites = [
        (0.03, 0.29, -0.18),
        (-0.47, 0.49, -0.05),
        (-0.16, 0.64, -0.37),
        (0.18, 0.75, -0.08),
        (-0.51, 0.91, -0.08),
        (-0.22, 1.11, -0.25),
        (0.044, 1.26, 0.05),
    ]
    for i, end in enumerate(sites):
        start = branch[min(4, 1 + i // 2)]
        k.branch([start, end], [0.014, 0.008], 5, (143, 59, 70), rng)
        flower(
            end, unit((rng.uniform(-0.67, 0.67), rng.uniform(-0.22, 0.68), -1)), rng.uniform(0.185, 0.25)
        )
    for i, j in enumerate((1, 2, 3, 4)):
        start = branch[j]
        tip = add(start, ((-0.33 if i % 2 == 0 else 0.26), 0.11, 0.035))
        k.branch([start, tip], [0.011, 0.007], 4, (123, 65, 57), rng)
        ball(tip, 0.087, (184, 58, 86))
        ball(add(tip, (0, 0.054, 0)), 0.053, (241, 122, 145))
    for group, faces in k.groups.items():
        k.groups[group] = [(tuple(mul(p, scale) for p in tri), n, c) for tri, n, c in faces]
    return k


def make(kind, seed=7, height=None, density=1, far=False, width=12, wind=18, origin=(0, 0)):
    if kind == "flowers":
        return spray_detail(seed, height if height is not None else 1)
    if kind in ("meadow", "tuft"):
        return grass(kind, seed, height if height is not None else 1, density, far, width, wind, origin)
    return natural(kind, seed, height if height is not None else 24, density, far)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "kind",
        choices=[
            *EXTRA_TREES,
            "pine",
            "garden",
            "woodland",
            "golden",
            "sakura",
            "orchard",
            "flowers",
            "meadow",
            "tuft",
        ],
    )
    parser.add_argument("out", type=Path)
    parser.add_argument(
        "--height", type=float, help="tree or blade height, or size multiplier for flowers"
    )
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--density", type=float, default=1)
    parser.add_argument("--far", action="store_true")
    parser.add_argument("--width", type=float, default=12, help="grass patch side in studs")
    parser.add_argument("--wind", type=float, default=18, help="grass lean in degrees from +X toward +Z")
    parser.add_argument(
        "--origin", type=float, nargs=2, default=(0.0, 0.0), help="world X Z for grass coloration"
    )
    parser.add_argument(
        "--textures", action="store_true", help="also save the bark and cutout PNGs beside the tree"
    )
    a = parser.parse_args()
    if (
        a.out.suffix.lower() != ".glb"
        or not 0.15 <= a.density <= 2
        or not 0.1 <= a.width <= 128
        or (a.height is not None and not 0.025 <= a.height <= 500)
        or not all(math.isfinite(x) for x in (*a.origin, a.wind))
    ):
        parser.error("use .glb, density 0.15–2, width 0.1–128 and height 0.025–500")
    kit = make(a.kind, a.seed, a.height, a.density, a.far, a.width, a.wind, a.origin)
    paths = {a.out: kit.glb()}
    if a.textures:
        for name, data in kit.textures.items():
            paths[a.out.with_name(a.out.stem + "_" + name + ".png")] = data
    for path in paths:
        if path.exists():
            raise FileExistsError(path)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    for path, data in paths.items():
        with path.open("xb") as f:
            f.write(data)
    print(
        json.dumps(
            {"files": list(map(str, paths)), "triangles": {g: len(t) for g, t in kit.groups.items()}}
        )
    )

def habit(kit,height,age,exposure):
    """Deform each shared point consistently while keeping root contact and UVs."""
    scale={"young":.65,"adult":1,"old":1.18}[age]
    if not -1<=exposure<=1:raise ValueError("exposure must be signed and normalised")
    def drift(p):
        x,y,z=p
        f=max(0,y/height)
        return (x*scale+exposure*.29*height*f*f, y*(1-.08*abs(exposure)*f), z*scale)
    for group,faces in list(kit.groups.items()):
        kit.groups[group]=[]
        for tri,normal,col in faces:kit.face(group,col,*map(drift,tri))
