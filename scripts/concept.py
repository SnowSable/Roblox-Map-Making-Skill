"""Fit separate components from aligned front/side silhouette observations. Use unlit cutouts or traced contours."""

import argparse
import copy
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps
from shapely import LineString, Polygon


def rows(source, root):
    # Each reference describes one continuous solid. Separate wheels, rails, windows etc first.
    if "polygon" in source:
        poly = Polygon(source["polygon"])
        if poly.is_empty or not poly.is_valid or poly.area <= 0:
            raise ValueError("invalid reference contour")
        x, y, X, Y = poly.bounds

        def span(t):
            h = y + (Y - y) * min(0.99999, max(0.00001, t))
            cut = poly.intersection(LineString([(x - 1, h), (X + 1, h)]))
            if cut.geom_type != "LineString":
                raise ValueError("split concavities into separate solids")
            return cut.bounds[0], cut.bounds[2]
    else:
        with Image.open(root / source["image"]) as im:
            rgba = np.asarray(ImageOps.exif_transpose(im).convert("RGBA"), dtype=float)
        H, W = rgba.shape[:2]
        if "crop" in source:
            x0, y0, x1, y1 = source["crop"]
            if not (0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1):
                raise ValueError("invalid normalized crop")
            rgba = rgba[int(y0 * H) : math.ceil(y1 * H), int(x0 * W) : math.ceil(x1 * W)]
        if "background" in source:
            mask = np.max(abs(rgba[:, :, :3] - source["background"]), axis=2) > source.get(
                "tolerance", 24
            )
        elif rgba[:, :, 3].min() == 255:
            raise ValueError("opaque reference needs background RGB or a traced polygon")
        else:
            mask = rgba[:, :, 3] > source.get("threshold", 127)
        ys, xs = np.where(mask)
        if not len(xs):
            raise ValueError("empty silhouette")
        x, X, y, Y = int(xs.min()), int(xs.max() + 1), int(ys.min()), int(ys.max() + 1)

        def span(t):
            line = mask[min(Y - 1, int(y + t * (Y - y)))]
            ids = np.flatnonzero(line)
            if not len(ids) or np.any(np.diff(ids) > source.get("maxGap", 2)):
                raise ValueError("separate disconnected or hollow components")
            return int(ids.min()), int(ids.max() + 1)

    def normalized(t):
        a, b = span(t)
        a = (a - 0.5 * (x + X)) / (X - x)
        b = (b - 0.5 * (x + X)) / (X - x)
        return (-b, -a) if source.get("flip", True) else (a, b)

    return normalized, (X - x) / (Y - y)


def fit_part(p, folder):
    front, w = rows(p["front"], folder)
    h = float(p["height"])
    width = p.get("width", w * h)
    if "side" in p:
        side, d = rows(p["side"], folder)
    else:
        if "depth" not in p:
            raise ValueError("one view needs explicit inferred depth")
        side = lambda t: (-0.5, 0.5)
        d = p["depth"] / h
    depth = p.get("depth", d * h)
    if min(width, depth, h) <= 0:
        raise ValueError("invalid dimensions")
    count = p.get("sides", 12)
    if not 4 <= count <= 128 or count % 4:
        raise ValueError("use a multiple of 4 sides")
    exponent = 2 / p.get("squareness", 2)

    def signed(a):
        return math.copysign(abs(a) ** exponent, a)

    def sample(t):
        return np.array([*front(1 - t), *side(1 - t)])

    # Iteratively add the row with greatest residual contour error. Stop at the reference pixel tolerance.
    samples = np.array([sample(i / 128) for i in range(129)])
    knots = [0, 128]

    def measure():
        approx = np.array([np.interp(np.arange(129), knots, samples[knots, j]) for j in range(4)]).T
        return np.max(np.abs(approx - samples), axis=1)

    initial = measure()
    while len(knots) < min(96, p.get("maxRows", 26)):
        diff = measure()
        if diff.max() <= p.get("tolerance", 0.013):
            break
        knots = sorted(set(knots + [int(diff.argmax())]))
    contours = []
    for idx in knots:
        a, b, c, d = samples[idx]
        if min(b - a, d - c) < 1e-4:
            b = a + 0.0002
            d = max(d, c + 0.0002)
        contours.append(
            [
                [
                    float(width * (a + b + (b - a) * signed(math.cos(t))) / 2),
                    h * idx / 128,
                    float(depth * (c + d + (d - c) * signed(math.sin(t))) / 2),
                ]
                for t in [i * math.tau / count for i in range(count)]
            ]
        )
    part = {
        k: v
        for k, v in p.items()
        if k
        not in (
            "front",
            "side",
            "width",
            "depth",
            "height",
            "sides",
            "squareness",
            "maxRows",
            "tolerance",
        )
    }
    part.update(shape="loft", sections=contours)
    return part, dict(
        id=p["id"],
        size=[width, h, depth],
        rows=len(knots),
        initialMaxError=float(initial.max()),
        finalMaxError=float(measure().max()),
        depthInferred="side" not in p,
        needsReview=bool(measure().max() > p.get("tolerance", 0.013)),
    )


def resolve(spec, folder):
    data = copy.deepcopy(spec)
    stats = []
    for i, item in enumerate(data["parts"]):
        if item["shape"] == "contour":
            data["parts"][i], diag = fit_part(item, folder)
            stats.append(diag)
    return data, stats


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("design", type=Path)
    ap.add_argument("out", type=Path)
    a = ap.parse_args()
    design, report = resolve(json.loads(a.design.read_text(encoding="utf-8-sig")), a.design.parent)
    a.out.mkdir(exist_ok=False, parents=True)
    for name, value in [("design", design), ("contours", report)]:
        (a.out / (name + ".json")).write_text(json.dumps(value, indent=2), encoding="utf8")
    print(json.dumps(report, indent=2))
