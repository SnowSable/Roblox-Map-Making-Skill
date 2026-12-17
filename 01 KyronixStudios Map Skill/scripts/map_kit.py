"""Seeded leafy trees and usable wall bays. Standard library only. Y up, front -Z."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from botanical import natural
from kit_geometry import Kit, tint


def tree(kind="oak", height=24, seed=7, far=False):
    """Existing commands always build branch-supported foliage, including distant trees."""
    style = {"oak": "garden", "blossom": "sakura", "pine": "pine"}[kind]
    return natural(style, seed, height, 1, far)


def facade(style="shop", bays=3, floors=2, far=False):
    """8 stud bays, 11 stud storeys. Ground centre is an open 5 x 8.25 entrance."""
    k = Kit()
    wall, stone, wood, trim, pane, accent = {
        "shop": (
            (188, 93, 65),
            (246, 206, 151),
            (69, 53, 55),
            (255, 237, 202),
            (55, 104, 123),
            (30, 125, 129),
        ),
        "shoji": (
            (245, 213, 164),
            (145, 77, 47),
            (79, 45, 40),
            (121, 58, 44),
            (255, 185, 90),
            (44, 80, 87),
        ),
        "town": (
            (129, 170, 155),
            (233, 211, 173),
            (50, 59, 71),
            (255, 239, 203),
            (61, 95, 126),
            (48, 87, 101),
        ),
    }[style]
    width = 8 * bays
    box = k.box
    for f in range(floors):
        y = f * 11
        # Make a continuous wall between openings, so a bay never covers a neighbour.
        start = -width / 2
        for j in range(bays):
            x = (j - bays // 2) * 8
            entry = f == 0 and j == bays // 2
            display = f == 0 and style == "shop"
            w = 5 if entry else (6 if display else 4.5)
            low = 0 if entry else (1.1 if display else 3)
            high = 8.25 if entry else 8
            h = high - low
            mid = y + (low + high) / 2
            left, right = x - w / 2, x + w / 2
            box("Wall", wall, ((left + start) / 2, y + 5.5, 0.5), (left - start, 11, 1))
            start = right
            box("Wall", wall, (x, y + (high + 11) / 2, 0.5), (w, 11 - high, 1))
            if low:
                box("Wall", wall, (x, y + low / 2, 0.5), (w, low, 1))
            for side in (-1, 1):
                box("Joinery", trim, (x + side * (w / 2 + 0.16), mid, -0.115), (0.32, h, 0.23))
                if not far and not entry:
                    box("Joinery", wood, (x + side * (w / 2 - 0.06), mid, 0.225), (0.12, h, 0.45))
            box("Joinery", stone, (x, y + high + 0.19, -0.2), (w + 1.04, 0.38, 0.4))
            if entry:
                if style == "shop" and not far:
                    box("Joinery", wood, (x, y + 9.58, -0.17), (6.1, 1.35, 0.34))
                    box("Joinery", accent, (x, y + 9.58, -0.394), (5.76, 1.07, 0.108))
                    for side in (-1, 1):
                        box("Joinery", stone, (x + side * 2.55, y + 9.58, -0.5), (0.18, 0.63, 0.104))
                for side in (-1, 1):
                    box(
                        "Joinery",
                        stone,
                        (x + side * (w / 2 + 0.27), y + 0.47, -0.395),
                        (0.54, 0.94, 0.33),
                    )
                continue
            box("Joinery", stone, (x, y + low - 0.18, -0.345), (w + 1, 0.36, 0.69))
            if style != "shoji" and not far:
                # A brighter transom catches the sky while the lower pane stays dark.
                box("Pane", pane, (x, y + low + h * 0.36, 0.49), (w, h * 0.72, 0.08))
                box("Pane", tint(pane, 1.43), (x, y + low + h * 0.86, 0.49), (w, h * 0.28, 0.08))
            else:
                box("Pane", pane, (x, mid, 0.49), (w, h, 0.08))
            if far:
                continue
            columns, rows = (5, 5) if style == "shoji" else (3 if display else 2, 2)
            for i in range(1, columns):
                box("Joinery", wood, (left + w * i / columns, mid, 0.367), (0.115, h, 0.166))
            for i in range(1, rows):
                line = y + low + h * (i / rows if style == "shoji" else 0.72)
                box("Joinery", wood, (x, line, 0.22), (w - 0.24, 0.115, 0.128))
            if display:
                # Raised leading edge stays above eye height. Stripes share one slope.
                for i in range(9):
                    col = accent if i % 2 == 0 else trim
                    px = x + (i - 4) * 0.8
                    box("Awning", col, (px, y + 8.13, -1.52), (0.8, 0.14, 2.8), -0.31)
                    box("Awning", col, (px, y + 7.49, -2.85), (0.8, 0.26, 0.14))
            elif style == "town":
                for side in (-1, 1):
                    sx = x + side * (w / 2 + 0.82)
                    box("Joinery", accent, (sx, mid, -0.09), (0.91, h, 0.18))
                    for offset in (-1.8, 1.8):
                        box("Joinery", stone, (sx, mid + offset, -0.245), (0.91, 0.13, 0.13))
        box("Wall", wall, ((start + width / 2) / 2, y + 5.5, 0.5), (width / 2 - start, 11, 1))
        box("Joinery", stone, (0, y + 10.55, -0.22), (width, 0.34, 0.44))
        if not far:
            for side in (-1, 1):
                box("Joinery", wood, (side * (width / 2 - 0.25), y + 5.1, -0.16), (0.45, 10.2, 0.32))
    roof = floors * 11
    if style == "shoji" and not far:
        for j in range(bays * 4):
            x = 2 * j - width / 2 + 1
            box("Joinery", wood, (x, roof - 0.14, -0.57), (0.27, 0.28, 1.14))
            box("Joinery", stone, (x, roof - 0.14, -1.19), (0.3, 0.3, 0.1))
    box("Joinery", wood, (0, roof + 0.18, 0.04), (width, 0.36, 2.52))
    box("Joinery", accent, (0, roof + 0.55, -0.13), (width + 0.6, 0.38, 3.26))
    return k


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("kind", choices=["oak", "blossom", "pine", "shop", "town", "shoji"])
    ap.add_argument("out", type=Path, help=".glb for any kit or .rbxmx for facades")
    ap.add_argument("--far", action="store_true", help="reduced silhouette and trim detail")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--height", type=float, default=24)
    ap.add_argument("--bays", type=int, choices=[1, 3, 5, 7, 9], default=3)
    ap.add_argument("--floors", type=int, choices=range(1, 9), default=2)
    args = ap.parse_args()
    path = args.out
    is_tree = args.kind in ("oak", "blossom", "pine")
    ext = path.suffix.lower()
    if ext != ".glb" and (is_tree or ext != ".rbxmx"):
        ap.error("use .glb for trees, .glb or .rbxmx for wall bays")
    if not 2 <= args.height <= 500:
        ap.error("tree height must be between 2 and 500 studs")
    kit = (
        tree(args.kind, args.height, args.seed, args.far)
        if is_tree
        else facade(args.kind, args.bays, args.floors, args.far)
    )
    payload = kit.glb() if ext == ".glb" else kit.model()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as out:
        out.write(payload)
    print(
        json.dumps(
            {
                "path": str(path),
                "triangles": {g: len(t) for g, t in kit.groups.items()},
                "parts": len(kit.blocks) if ext == ".rbxmx" else len(kit.groups),
            }
        )
    )


if __name__ == "__main__":
    main()
