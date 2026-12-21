"""Stratified terrain landmarks, with separate broad collision shelves."""

import math
import random
from kit_geometry import Kit, tint

KINDS = {"canyonWall", "rockWall", "mesa", "butte", "ridge", "cliff"}
PALETTES = {
    "sandstone": (186, 94, 59),
    "ochre": (206, 142, 76),
    "basalt": (75, 73, 87),
    "granite": (133, 132, 129),
    "limestone": (186, 169, 139),
}


def mesh(spec, tier, stud, far):
    kind = spec["kind"]
    wall = kind in ("canyonWall", "rockWall", "ridge", "cliff")
    w = spec.get("width", 72 if wall else 26)
    d = spec.get("depth", 24 if wall else 22)
    h = spec.get("height", 48 if kind == "butte" else 28)
    if any(not math.isfinite(f) or f <= 0 for f in (w, h, d)):
        raise ValueError("Choose positive rock dimensions")
    stone = spec.get(
        "geology", "granite" if kind in ("rockWall", "cliff") else "sandstone"
    )
    if stone not in PALETTES:
        raise ValueError("Unknown rock geology")
    rgb = spec.get("color", PALETTES[stone])
    if len(rgb) != 3 or any(type(c) != int or not 0 <= c <= 255 for c in rgb):
        raise ValueError("Use RGB bytes")
    k = Kit()
    rng = random.Random(spec.get("seed", 7))
    level = 1 if far or tier in ("low", "slop") else 2 if tier == "medium" else 3
    peak = {
        "butte": 0.49,
        "mesa": 0.73,
        "ridge": 0.14,
        "canyonWall": 0.68,
        "rockWall": 0.78,
        "cliff": 0.78,
    }[kind]
    # Chosen strata share heights across an outcrop. Narrow lips interrupt softer beds.
    profile = [
        (0, 1),
        (0.21, 0.85),
        (0.38, 0.7),
        (0.61, 0.52),
        (0.79, 0.29),
        (0.96, 0.05),
        (1, 0),
    ]
    if kind == "butte":
        profile = [
            (0, 1),
            (0.18, 0.59),
            (0.27, 0.38),
            (0.36, 0.16),
            (0.83, 0.09),
            (0.95, 0.05),
            (1, 0),
        ]
    if kind == "ridge":
        profile = [(0, 1), (0.22, 0.64), (0.49, 0.42), (0.78, 0.18), (1, 0)]
    if level == 1:
        profile = profile[::2]
    k.shelves = []
    stops = [(t, peak + (1 - peak) * a) for t, a in profile]
    for j, ((lo, a), (hi, b)) in enumerate(zip(stops, stops[1:])):
        k.shelves.append(
            (
                0,
                lo * h,
                0,
                w * (0.89 + 0.055 * b if wall else 0.89 * b),
                (hi - lo) * h,
                d * 0.89 * b,
            )
        )
    if stud:
        n = (4 + level * 2) if wall else level + 2
        heights = [
            1 - rng.random() * (0.36 if kind == "ridge" else 0.09) for _ in range(n)
        ]
        heights[n // 2] = 1
        for j, ((lo, a), (hi, b)) in enumerate(zip(stops, stops[1:])):
            for i in range(n):
                x = (i + 0.5 - n / 2) * w / n
                if not wall and abs(x) > w * b * 0.5:
                    continue
                top = heights[i] * h
                depth = d * (a * 0.63 + b * 0.37) * rng.uniform(0.89, 1)
                c = tint(rgb, rng.uniform(0.86, 1.1) * (0.77 + 0.4 * lo))
                k.box(
                    "Outcrop",
                    c,
                    (x, top * (lo + hi) / 2, 0),
                    (w / n, top * (hi - lo), depth),
                )
                if level > 1:
                    k.box(
                        "Outcrop",
                        tint(c, 1.16),
                        (x, top * (hi - 0.007), 0),
                        (w / n, 0.014 * top, depth * 1.05),
                    )
        return k

    sides = (16, 36, 72)[level - 1]
    phase = rng.random() * math.tau

    def power(v):
        return math.copysign(abs(v) ** (0.43 if wall else 0.57), v)

    shape = []
    for i in range(sides):
        a = math.tau * i / sides
        u, v = power(math.cos(a)), power(math.sin(a))
        scallop = (
            0.94
            + 0.065 * math.sin(5 * a + phase)
            + 0.05 * math.cos(11 * a - phase)
            + rng.uniform(-0.043, 0.043)
        )
        topography = (
            0.059 * math.sin(u * 6 + phase)
            + 0.032 * math.sin(v * 8 + u * 4)
            + 0.024 * math.sin(a * 9)
            + rng.uniform(-0.019, 0.019)
        )
        if kind == "ridge":
            topography *= 3
        if not wall:
            topography *= 0.38
        shape.append((u, v, scallop, topography))
    last = None

    def ring(t, r, shade):
        nonlocal last
        pts = []
        for i, (u, v, scale, wave) in enumerate(shape):
            x = u * w * 0.5 * (0.89 + 0.11 * r if wall else r) * (0.38 + 0.62 * scale)
            shift = math.sin(phase + i * 0.54 + t * 4)
            erosion = math.sin(i * 1.28 + phase) * math.cos(t * 9 + i * 0.44)
            z = (
                v
                * d
                * 0.5
                * r
                * (scale + 0.036 * math.cos(t * 19 + i * 0.89) + 0.058 * erosion)
            )
            x += 0.034 * w * r * shift if not wall else 0
            y = h * t * (1 + wave * (0.16 + 0.84 * t**6)) + h * 0.019 * math.sin(
                t * math.pi
            ) * math.sin(u * 7 + phase)
            pts.append((x, y, z))
        if last is None:
            center = (0, 0, 0)
            for i in range(sides):
                k.face("Outcrop", rgb, center, pts[i - 1], pts[i])
        else:
            for i in range(sides):
                hue = shade * (
                    0.98
                    + 0.055 * math.cos(i * 2.9 + phase)
                    + rng.uniform(-0.024, 0.024)
                )
                k.face(
                    "Outcrop", tint(rgb, hue), last[i - 1], pts[i - 1], pts[i], last[i]
                )
        last = pts

    ring(0, 1, 0.8)
    for j, ((lo, a), (hi, b)) in enumerate(zip(stops, stops[1:])):
        tone = rng.uniform(0.78, 0.96) + 0.16 * hi
        if level > 1:
            ring(lo + (hi - lo) * 0.64, b + 0.18 * (a - b), tone)
            ring(lo + (hi - lo) * 0.77, b * 0.976, tone * 0.81)
        if level == 3:
            ring(lo + (hi - lo) * 0.82, b * rng.uniform(0.988, 1.029), tone * 0.78)
            ring(lo + (hi - lo) * 0.93, b * rng.uniform(1.001, 1.042), tone * 1.08)
        ring(hi, b, tone * 1.11)
    for i in range(sides):
        k.face("Outcrop", tint(rgb, 1.22), (0, h, 0), last[i], last[i - 1])
    if level > 1:
        # Broken rock at the foot. Stay within the footprint and off the centre lane.
        for i in range(5 * level):
            x = rng.uniform(-0.7, 0.7)
            z = rng.choice([-1, 1]) * (0.93 if wall else 0.96 * math.sqrt(1 - x * x))
            radius = min(w, d, h) * rng.uniform(0.019, 0.116)
            foot = [
                (
                    x * w * 0.5 + math.cos(a) * radius * rng.uniform(0.77, 1.2),
                    0,
                    z * d * 0.5 + math.sin(a) * radius * rng.uniform(0.77, 1.2),
                )
                for a in range(6)
            ]
            lift = radius * rng.uniform(0.48, 1.16)
            cap = [
                (u + 0.28 * (x * w * 0.5 - u), lift, v + 0.28 * (z * d * 0.5 - v))
                for u, _, v in foot
            ]
            c = tint(rgb, rng.uniform(0.7, 1.18))
            for m in range(6):
                k.face("Outcrop", c, foot[m - 1], cap[m - 1], cap[m], foot[m])
            k.face("Outcrop", tint(c, 1.17), *reversed(cap))
            k.face("Outcrop", c, *foot)
    return k
