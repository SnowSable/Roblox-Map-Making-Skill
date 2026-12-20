"""Standalone and repeatable cut-through arched bays. Front -Z, Y up. See references/windows.md."""

from __future__ import annotations

import argparse
import json
from math import cos, pi, sin, tau
from pathlib import Path

from kit_geometry import Kit, tint
from pieces import tube


def arc(k, role, col, x, y, ri, ro, z0, z1, segments=48, a=0, b=pi):
    def pt(i, r, z):
        angle = a + (b - a) * i / segments
        return (x + r * cos(angle), y + r * sin(angle), z)

    for i in range(segments):
        for u, v, p, q in [(ri, ri, z0, z1), (ro, ro, z1, z0), (ri, ro, z1, z1), (ro, ri, z0, z0)]:
            k.face(role, col, pt(i, u, p), pt(i, v, q), pt(i + 1, v, q), pt(i + 1, u, p))
    if b - a < tau - 0.001:
        for i, first, last in [(0, z1, z0), (segments, z0, z1)]:
            k.face(role, col, pt(i, ri, first), pt(i, ri, last), pt(i, ro, last), pt(i, ro, first))


def bay(style="arcade", bays=1, glass="clear", far=False, seat=True, depth=None, options=None):
    if style not in ("arcade", "gable", "dormer") or not 1 <= bays <= 16:
        raise ValueError("invalid bay configuration")
    if glass not in ("clear", "open", "night", "sky"):
        raise ValueError("glass mode")
    stone = style == "arcade"
    d = depth if depth is not None else (2.35 if stone else 0.84)
    if d < 0.55:
        raise ValueError("wall depth must be >= 0.55")
    import window_glass, window_dressing

    opts = dict(options or {}, glass=glass)
    k = Kit()
    width = 11 if stone else 12
    r = 3.15 if stone else 2.87
    y0 = 0.48 if stone else 0.78
    spring = 15.4 if stone else 6.72
    crest = spring + r
    top = crest + 1.03 if style != "gable" else spring + 0.1
    plaster = (182, 172, 154) if stone else (176, 179, 164)
    pale = (213, 201, 180) if stone else (245, 241, 224)
    frame = (111, 71, 45) if stone else (238, 235, 222)
    line = (47, 42, 42) if stone else (240, 238, 227)
    z = d - 0.42
    n = 24 if far else 56

    def box(role, c, x, y, z, w, h, l):
        if min(w, h, l) > 0.00001:
            k.box(role, c, (x, y, z), (w, h, l))

    def panel(coords, col=plaster, depth=d):
        # Extrude a convex filler across the entire wall. The curved reveal is never capped.
        k.face("Plaster", col, *[(x, y, 0) for x, y in reversed(coords)])
        k.face("Plaster", col, *[(x, y, depth) for x, y in coords])
        for (x, y), (u, v) in zip(coords, coords[1:] + coords[:1]):
            k.face("Reveal", col, (x, y, 0), (u, v, 0), (u, v, depth), (x, y, depth))

    for idx in range(bays):
        x = (idx - (bays - 1) / 2) * width
        edge = width / 2
        sideWidth = edge - r

        def ceiling(local):
            return 12.93 - abs(local) * 1.1 if style == "gable" else top

        for side in (-1, 1):
            cx = x + side * (r + sideWidth / 2)
            box("Plaster", plaster, cx, top / 2, d / 2, sideWidth, top, d)
            if style == "gable":
                panel(
                    [
                        (x + side * r, top),
                        (x + side * edge, top),
                        (x + side * edge, ceiling(edge)),
                        (x + side * r, ceiling(r)),
                    ]
                )
        box("Plaster", plaster, x, y0 / 2, d / 2, 2 * r, y0, d)
        # Chord-matched spandrels. The open half circle remains visible from either side.
        for i in range(n):
            a, b = pi * i / n, pi * (i + 1) / n
            u, v = r * cos(a), r * cos(b)
            panel(
                [
                    (x + v, spring + r * sin(b)),
                    (x + u, spring + r * sin(a)),
                    (x + u, ceiling(u)),
                    (x + v, ceiling(v)),
                ]
            )
        # Front, fillet, rebate and glass stop step inward on independent planes.
        for j, (inset, band, front, back, gain) in enumerate(
            [
                (0, 0.17, -0.25, 0.13, 0.76),
                (0.155, 0.103, -0.31, -0.13, 1.31),
                (0.243, 0.127, -0.174, 0.14, 0.88),
                (0.345, 0.083, -0.21, 0.08, 1.21),
            ]
        ):
            if far and j in (1, 3):
                continue
            rad = r - inset
            col = tint(frame, gain)
            arc(k, "Frame", col, x, spring, rad - band, rad, z + front, z + back, n)
            for side in (-1, 1):
                box(
                    "Frame",
                    col,
                    x + side * (rad - band / 2),
                    (0.5 * (spring + y0)),
                    z + (front + back) / 2,
                    band,
                    spring - y0,
                    back - front,
                )
            box(
                "Frame",
                col,
                x,
                y0 + inset + band / 2,
                z + (front + back) / 2,
                2 * (rad - band),
                band,
                back - front,
            )
        inner = r - (0.35 if far else 0.397)
        crossY = spring
        bottom = y0 + (0.35 if far else 0.4)
        if glass == "clear" and (options or not far):
            window_dressing.dress(
                k,
                dict(opts, _head=1 + (inner + 0.34) / (crossY - bottom)),
                idx,
                x,
                bottom,
                z + 0.12,
                2 * inner,
                crossY - bottom,
                opts.get("_tier", "far" if far else "high"),
                real=not opts.get("facadeOnly", False),
            )
        if glass != "open":
            group = {"night": "Glow", "sky": "Pane", "clear": "Glass"}[glass]
            hue = {"night": (255, 195, 113), "sky": (118, 163, 185), "clear": (165, 197, 206)}[glass]
            # Only one glazing layer. A second transparent layer would over-darken the fanlight.
            k.face(
                group,
                hue,
                (x - inner, bottom, z + 0.12),
                (x - inner, spring, z + 0.12),
                (x + inner, spring, z + 0.12),
                (x + inner, bottom, z + 0.12),
            )
            for i in range(n):
                a, b = pi * i / n, pi * (i + 1) / n
                k.face(
                    group,
                    hue,
                    (x, spring, z + 0.12),
                    (x + inner * cos(b), spring + inner * sin(b), z + 0.12),
                    (x + inner * cos(a), spring + inner * sin(a), z + 0.12),
                )
        for off, gain, thickness in [(0, 1, 0.27), (0.14, 1.22, 0.05), (-0.14, 0.78, 0.055)]:
            box("Frame", tint(frame, gain), x, crossY + off, z - 0.106, 2 * inner, thickness, 0.23)
        box(
            "Frame",
            frame,
            x,
            (bottom + spring) / 2,
            z - 0.07,
            0.126,
            spring - bottom,
            0.21,
        )
        for j in [-1, 1]:
            box(
                "Lead",
                line,
                x + j * inner * 0.5,
                (bottom + crossY) / 2,
                z + 0.017,
                0.069,
                crossY - bottom,
                0.088,
            )
        rows = 6 if stone else 2
        for j in range(1, rows):
            box(
                "Lead",
                line,
                x,
                bottom + (crossY - bottom) * j / rows,
                z + 0.068,
                2 * inner,
                0.069,
                0.053,
            )
        from fanlight import tracery

        tracery(k, x, spring, inner, z + 0.032, line, opts.get("window", {}).get("fanlight", "fan"), n)
        box("Sill", pale, x, y0 - 0.136, d / 2 - 0.14, 2 * r + 0.47, 0.272, d + 0.31)
        if stone and seat and not far:
            box("Seat", (145, 104, 72), x, 0.96, 0.56, 3.52, 0.22, 1.05)
            box("Seat", (193, 177, 146), x, 1.14, 0.56, 3.42, 0.16, 1)
            for side in (-1, 1):
                for off in (0.17, 0.94):
                    tube(
                        k,
                        "Frame",
                        frame,
                        (x + side * 1.59, 0.02, off),
                        (x + side * 1.35, 0.93, off),
                        0.068,
                        n=7,
                    )
        if not stone:
            for j in range(3):
                arc(
                    k,
                    "Trim",
                    pale,
                    x,
                    spring,
                    r + j * 0.121,
                    r + 0.116 + j * 0.121,
                    -0.22 + j * 0.041,
                    0.04,
                    n,
                )
                for side in (-1, 1):
                    box(
                        "Trim",
                        pale,
                        x + side * (r + 0.055 + j * 0.121),
                        (spring + y0) / 2,
                        -0.09 + j * 0.04,
                        0.12,
                        spring - y0,
                        0.21,
                    )
            if style == "gable":
                for side in (-1, 1):

                    def slope(t, a, z):
                        return (x + side * (6.3 * t), 13.16 - 6.93 * t - a, z)

                    for j in range(3):
                        tube(
                            k,
                            "Barge",
                            tint(pale, 1 - 0.07 * j),
                            slope(0, j * 0.14, -0.38),
                            slope(1, j * 0.14, -0.38),
                            0.124,
                            n=8,
                        )
                    for j in range(20):
                        t = j / 20
                        u = (j + 1) / 20
                        k.face(
                            "Slate",
                            tint((89, 85, 79), 0.87 + 0.12 * (j % 2)),
                            slope(t, -0.15, -0.62),
                            slope(u, -0.15, -0.62),
                            slope(u, -0.15, d + 1),
                            slope(t, -0.15, d + 1),
                        )
                        if not far:
                            tube(
                                k,
                                "Slate",
                                (120, 114, 100),
                                slope(t, -0.15, -0.62),
                                slope(t, -0.15, d + 1),
                                0.052,
                                n=5,
                            )
                            cx, cy, cz = slope(t + 0.025, 0.57, -0.25)
                            arc(k, "Lace", pale, cx, cy, 0.121, 0.192, cz - 0.045, cz + 0.045, 12, 0, tau)
                            tube(
                                k,
                                "Lace",
                                pale,
                                (cx, cy - 0.13, cz),
                                (cx, cy - 0.39, cz),
                                0.067,
                                0.019,
                                6,
                            )
            if not far and opts.get("window", {}).get("laceTrim", False):
                for side in (-1, 1):
                    for j in range(3):
                        cx = x + side * (inner - 0.17 - 0.27 * j)
                        arc(
                            k,
                            "Lace",
                            pale,
                            cx,
                            bottom + 0.3 + 0.21 * j,
                            0.075,
                            0.116,
                            z - 0.164,
                            z - 0.103,
                            16,
                            0,
                            tau,
                        )
                        tube(
                            k,
                            "Lace",
                            pale,
                            (cx, bottom, z - 0.138),
                            (cx, bottom + 0.26 + 0.21 * j, z - 0.138),
                            0.04,
                            n=5,
                        )
    if stone:
        for j in range(bays + 1):
            x = (j - bays / 2) * width
            w = width - 2 * r - 0.15
            box("Plaster", plaster, x, top / 2, -0.12, w, top, 0.24)
            for y, depth, h in [
                (0.24, 0.66, 0.48),
                (1.17, 0.48, 0.14),
                (2.22, 0.55, 0.23),
                (2.53, 0.4, 0.14),
                (spring - 1.78, 0.4, 0.24),
                (spring - 0.3, 0.57, 0.19),
                (spring, 0.66, 0.24),
                (top - 0.27, 0.52, 0.27),
            ]:
                box("Trim", pale, x, y, -depth * 0.5 - 0.21, w + 0.13, h, depth)
            if far:
                continue
            for side in (-1, 1):
                px = x + side * (w / 2 - 0.22)
                tube(k, "Trim", pale, (px, 0.55, -0.52), (px, spring, -0.52), 0.135, n=10)
                for y in (0.65, 2.31, spring - 1.86, spring - 0.51):
                    tube(k, "Trim", pale, (px, y - 0.19, -0.52), (px, y + 0.15, -0.52), 0.224, 0.16, n=10)
                box("Trim", pale, x + side * (w / 2 - 0.69), 8.05, -0.318, 0.146, 9.49, 0.16)
            for y in (3.3, 12.8):
                box("Trim", pale, x, y, -0.318, w - 1.23, 0.16, 0.16)
    window_glass.apply(k, opts.get("window", {}).get("finish", "clear"))
    return k


def main():
    from materials import ARCH, export

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("style", choices=["arcade", "gable", "dormer"])
    p.add_argument("output", type=Path)
    p.add_argument("--glass", choices=["clear", "open", "night", "sky"], default="clear")
    p.add_argument("--bays", type=int, default=1)
    p.add_argument("--depth", type=float)
    p.add_argument("--far", action="store_true")
    p.add_argument("--no-seat", action="store_true")
    p.add_argument("--fanlight", choices=["fan", "sunburst", "plain", "grid"], default="fan")
    p.add_argument("--treatment", default="auto")
    p.add_argument("--finish", default="clear")
    p.add_argument("--facade-only", action="store_true")
    a = p.parse_args()
    k = bay(
        a.style,
        a.bays,
        a.glass,
        a.far,
        not a.no_seat,
        a.depth,
        dict(
            facadeOnly=a.facade_only,
            window=dict(treatment=a.treatment, finish=a.finish, fanlight=a.fanlight),
        ),
    )
    if a.output.suffix.lower() != ".glb" or a.output.exists():
        raise ValueError("choose a fresh GLB path")
    maps = a.output.with_name(a.output.stem + "_maps")
    maps.mkdir(parents=True, exist_ok=False)
    data = export(k, maps, {}, dict(ARCH, Trim="granite"))
    with a.output.open("xb") as stream:
        stream.write(data)
    print(json.dumps({g: len(f) for g, f in k.groups.items()}))


if __name__ == "__main__":
    main()
