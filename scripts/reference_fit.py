"""Fit artist-identified landmarks across views and compare real matched renders. No network."""

from __future__ import annotations

import argparse
import copy
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps


def normalized(v):
    mag = np.linalg.norm(v)
    if mag < 1e-9:
        raise ValueError("degenerate camera direction")
    return v / mag


def basis(camera):
    eye = np.array(camera["eye"], float)
    front = normalized(np.array(camera["target"]) - eye)
    right = normalized(np.cross(front, [0, 1, 0]))
    up = np.cross(right, front)
    k = math.tan(math.radians(camera["fov"]) / 2)
    return eye, front, right, up, k


def project(camera, p):
    eye, f, r, u, k = basis(camera)
    d = np.asarray(p) - eye
    z = d @ f
    return np.array(
        [
            0.5 + 0.5 * (d @ r) / (max(z, 0.001) * k),
            0.5 - 0.5 * (d @ u) * camera["aspect"] / (max(z, 0.001) * k),
        ]
    )


def ray(camera, uv):
    eye, f, r, u, k = basis(camera)
    x, y = uv
    return eye, normalized(f + (2 * x - 1) * k * r + (1 - 2 * y) * k * u / camera["aspect"])


def calibrate(c, xyz):
    fixed = [(xyz[n], p) for n, p in c.get("pins", {}).items() if n in xyz]
    eye, f, _, _, _ = basis(c)
    theta = np.array([*eye, math.atan2(f[0], -f[2]), math.asin(f[1]), math.radians(c["fov"])])
    distance = np.linalg.norm(np.array(c["target"]) - eye)

    def params(v):
        yaw, pitch, fov = v[3:]
        d = np.array(
            [math.sin(yaw) * math.cos(pitch), math.sin(pitch), -math.cos(yaw) * math.cos(pitch)]
        )
        return dict(c, eye=v[:3].tolist(), target=(v[:3] + d * distance).tolist(), fov=math.degrees(fov))

    def residual(v):
        camera = params(v)
        return np.array([project(camera, x) - p for x, p in fixed]).flatten()

    if len(fixed) >= 4 and not c.get("locked"):
        damping = 0.001
        for _ in range(55):
            er = residual(theta)
            jac = np.column_stack([(residual(theta + dv) - er) / 1e-5 for dv in np.eye(6) * 1e-5])
            weight = 1 / np.maximum(1, np.abs(er) / 0.035)
            jt = jac.T * weight
            step = np.linalg.solve(jt @ jac + np.eye(6) * damping, jt @ er)
            trial = theta - step
            trial[4:] = np.clip(trial[4:], [-1.566, 0.14], [1.566, 2.61])
            if np.sum(weight * residual(trial) ** 2) < np.sum(weight * er**2):
                theta = trial
                damping = max(1e-9, damping / 2)
            else:
                damping = min(1e8, damping * 5)
            if np.linalg.norm(step) < 1e-7:
                break
    return params(theta), {
        "pinCount": len(fixed),
        "mode": "fit" if len(fixed) >= 4 and not c.get("locked") else "provided",
        "rmsUV": float(np.mean(residual(theta) ** 2) ** 0.5) if fixed else None,
    }


def photo(path):
    with Image.open(path) as im:
        return ImageOps.exif_transpose(im).convert("RGB")


def describe(image):
    sm = image.resize((128, 96))
    q = sm.quantize(7)
    palette = q.getpalette()
    arr = np.asarray(sm) / 255
    light = arr @ np.array([0.2126, 0.7152, 0.0722])
    return {
        "palette": [palette[3 * i : 3 * i + 3] for _, i in sorted(q.getcolors(), reverse=True)],
        "skyCandidate": (255 * np.median(arr[:14], axis=(0, 1))).astype(int).tolist(),
        "luminance": float(light.mean()),
        "contrast": float(light.std()),
        "sideLightHint": float(light[:, 64:].mean() - light[:, :64].mean()),
    }


def fit(brief, folder):
    result = copy.deepcopy(brief)
    anchors = result.get("anchors", {})
    diagnostics = {"views": {}, "landmarks": {}, "conflicts": []}
    sight = {}
    for c in result["views"]:
        name = c["id"]
        diag = {}
        if "image" in c:
            path = (folder / c["image"]).resolve()
            c["image"] = str(path)
            im = photo(path)
            diag.update(describe(im))
            c["aspect"] = im.width / im.height
            for key, uv in c.get("swatches", {}).items():
                x, y = [round((s - 1) * v) for s, v in zip(im.size, uv)]
                sample = np.array(
                    im.crop((max(0, x - 3), max(0, y - 3), min(im.width, x + 4), min(im.height, y + 4)))
                )
                result.setdefault("palette", {}).setdefault(
                    key, np.median(sample, axis=(0, 1)).astype(int).tolist()
                )
        c.setdefault("aspect", 16 / 9)
        c.setdefault("fov", 60)
        fresh, stats = calibrate(c, anchors)
        c.update(fresh)
        diag.update(stats)
        diagnostics["views"][name] = diag
        if (stats["rmsUV"] or 0) > 0.035:
            diagnostics["conflicts"].append(name + " camera fit")
        for label, uv in c.get("pins", {}).items():
            if len(uv) != 2 or not all(0 <= v <= 1 for v in uv):
                raise ValueError("use normalized pin coordinates")
            sight.setdefault(label, []).append((c, uv, *ray(c, uv)))
    for label, obs in sight.items():
        p = anchors.get(label)
        method = "known"
        if p is None and len(obs) >= 2:
            a = np.zeros((3, 3))
            b = np.zeros(3)
            for _, _, eye, dir in obs:
                m = np.eye(3) - np.outer(dir, dir)
                a += m
                b += m @ eye
            if np.linalg.cond(a) < 2000:
                p = np.linalg.solve(a, b).tolist()
                method = "triangulated"
        if p is None and label in result.get("planes", {}):
            _, _, eye, dir = obs[0]
            if abs(dir[1]) > 0.001:
                p = (eye + dir * ((result["planes"][label] - eye[1]) / dir[1])).tolist()
                method = "assumed plane"
        if p is None:
            diagnostics["conflicts"].append(label + " insufficient parallax")
            continue
        errors = {c["id"]: float(np.linalg.norm(project(c, p) - uv)) for c, uv, _, _ in obs}
        good = max(errors.values()) <= result.get("pinTolerance", 0.045) and all(
            (np.array(p) - eye) @ direction > 0 for _, _, eye, direction in obs
        )
        if not good:
            diagnostics["conflicts"].append(label + " inconsistent views")
        diagnostics["landmarks"][label] = dict(
            point=p, method=method, errors=errors, accepted=bool(good)
        )
        if good:
            anchors[label] = p
    result["anchors"] = anchors
    for obj in result.get("instances", []):
        tag = obj.get("anchor")
        if tag and tag in anchors and not obj.get("protected"):
            x, y, z = anchors[tag]
            obj.update(x=x, z=z)
            if obj.get("useAnchorY"):
                obj["y"] = y
        if tag and tag not in anchors and ("x" not in obj or "z" not in obj):
            raise ValueError(
                f"{tag} unresolved. Review camera pins or provide an explicit fallback location"
            )
        if "span" in obj:
            a, b = obj["span"]
            if a in anchors and b in anchors and not obj.get("protected"):
                obj["scale"] = math.dist(anchors[a], anchors[b]) / obj["nominalLength"]
            elif a not in anchors or b not in anchors:
                diagnostics["conflicts"].append(obj["id"] + " unresolved span")
    return result, diagnostics


def compare(reference, render, regions=None):
    a, b = photo(reference), photo(render)
    if abs(math.log((a.width / a.height) / (b.width / b.height))) > 0.025:
        raise ValueError("reference and render aspect ratios differ")

    def channels(im, n):
        return (
            np.asarray(
                im.resize((n, max(8, round(n * a.height / a.width))), Image.Resampling.LANCZOS),
                dtype=float,
            )
            / 255
        )

    def metrics(x, y):
        luminance = np.array([0.2126, 0.7152, 0.0722])
        lx, ly = x @ luminance, y @ luminance
        edge = lambda z: np.hypot(*np.gradient(z))
        return [
            float(np.abs(x - y).mean()),
            float(np.abs(lx - ly).mean()),
            float(np.abs(edge(lx) - edge(ly)).mean()),
        ]

    arrays = [(channels(a, n), channels(b, n)) for n in (20, 64, 192)]
    color, light, edges = np.mean([metrics(x, y) for x, y in arrays], axis=0).tolist()
    x, y = arrays[-1]
    # Compare visible shape boundaries at a fixed resolution with one-pixel alignment tolerance.
    edge_loss = edges

    def boundary(a):
        grad = np.hypot(*np.gradient(a @ np.array([0.2126, 0.7152, 0.0722])))
        return grad > 0.082

    def dilate(m):
        p = np.pad(m, 1)
        return np.logical_or.reduce(
            [p[i : i + m.shape[0], j : j + m.shape[1]] for i in range(3) for j in range(3)]
        )

    ea, eb = boundary(x), boundary(y)
    mismatch = float(((ea & ~dilate(eb)).sum() + (eb & ~dilate(ea)).sum()) / max(1, ea.sum() + eb.sum()))
    zones = {}
    for name, (u, v, r, s) in (regions or {}).items():
        if not (0 <= u < r <= 1 and 0 <= v < s <= 1):
            raise ValueError("invalid review rectangle")
        h, w = x.shape[:2]
        sl = np.s_[int(v * h) : math.ceil(s * h), int(u * w) : math.ceil(r * w)]
        zones[name] = float(np.abs(x[sl] - y[sl]).mean())
    loss = 0.43 * color + 0.32 * light + 0.25 * min(1, edges * 3)
    loss = 0.87 * loss + 0.13 * mismatch
    if zones:
        loss = 0.7 * loss + 0.3 * float(np.mean(list(zones.values())))
    return dict(
        loss=loss,
        similarity=round(100 * max(0, 1 - loss), 2),
        color=color,
        lighting=light,
        edges=edge_loss,
        boundaryMismatch=mismatch,
        regions=zones,
        deltaRGB=np.round((x - y).mean(axis=(0, 1)) * 255, 2).tolist(),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("brief", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    data, stats = fit(json.loads(args.brief.read_text(encoding="utf-8-sig")), args.brief.parent)
    args.out.mkdir(parents=True, exist_ok=False)
    for fn, doc in [("blueprint", data), ("fit", stats)]:
        (args.out / (fn + ".json")).write_text(json.dumps(doc, indent=2), encoding="utf8")
