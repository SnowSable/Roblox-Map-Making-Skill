"""Repeatable, seamless building finishes. Albedo is multiplied by linear per-vertex paint."""

import numpy as np
from PIL import Image


def surface(kind, encode, size=512):
    rng = np.random.default_rng(4591)
    y, x = np.mgrid[:size, :size] / size

    def field(w, h=None):
        raw = rng.uniform(-1, 1, (h or w, w)).astype("float32")
        # Expand three copies so both the cubic filter and derivative wrap cleanly.
        return np.asarray(
            Image.fromarray(np.tile(raw, (3, 3))).resize((3 * size, 3 * size), Image.Resampling.BICUBIC)
        )[size : size * 2, size : size * 2]

    macro = field(4) * 0.55 + field(9) * 0.32 + field(19) * 0.13
    grain = field(47) * 0.5 + field(121) * 0.31 + field(224) * 0.19
    fleck = rng.normal(0, 0.19, x.shape)
    tau = 2 * np.pi
    rough = 0.77 + macro * 0.08 + grain * 0.11
    metal = np.zeros_like(x)
    warmth = 0.025 * macro
    if kind in ("cedar", "lacquer", "boards"):
        # Growth rings bend around knots. U follows the beam.
        d = ((x - 0.35 + 0.5) % 1 - 0.5) ** 2 * 13 + ((y - 0.7 + 0.5) % 1 - 0.5) ** 2 * 156
        q = y + 0.013 * field(3, 6) + 0.0022 * field(6, 25) + 0.06 * np.exp(-d)
        late = (0.5 + 0.5 * np.sin(tau * (q * 34 + 0.17 * field(4, 15)))) ** 4
        fibers = field(5, 160) * 0.48 + field(17, 230) * 0.34 + field(3, 38) * 0.49
        cut = np.clip((0.074 - np.abs((y * 5 + 0.5) % 1 - 0.5)) / 0.074, 0, 1) if kind == "boards" else 0
        worn = np.clip((macro + 0.5 * grain + 0.32 * fleck - 0.47) * 4, 0, 1)
        height = 0.085 * fibers - 0.075 * late - 0.063 * np.exp(-d) - 0.31 * cut
        val = 222 + 25 * fibers - 31 * late - 42 * cut + 16 * macro - 61 * np.exp(-d)
        warmth = 0.067 * (1 - fibers) + worn * 0.08
        if kind == "lacquer":
            rough = 0.36 + 0.16 * worn + 0.09 * macro + 0.05 * fibers
            val = 239 + 15 * fibers - 16 * late - 42 * worn
            height = height * 0.51 - 0.12 * worn
        else:
            rough = 0.61 + 0.09 * fibers + 0.11 * cut
    elif kind in ("slate", "ashlar"):
        slate = kind == "slate"
        rows = 8 if slate else 6
        v = y * rows + 0.012 * grain
        u = x * (7 if slate else 3) + 0.5 * (np.floor(v) % 2) + 0.009 * grain
        tile = np.sin((np.floor(u) % (7 if slate else 3)) * 48.2 + (np.floor(v) % rows) * 14.7)
        px = np.minimum(u % 1, 1 - u % 1)
        py = np.minimum(v % 1, 1 - v % 1)
        joint = np.minimum(px * (1 if slate else 2), py)
        edge = np.clip((joint - 0.006) * 18, 0, 1)
        height = edge * 0.36 + tile * 0.047 + grain * 0.049 + macro * 0.03
        if slate:
            height += 0.29 * (v % 1) * edge
        val = 163 + 64 * edge + 17 * tile + 19 * macro + 11 * grain + 9 * fleck
        if slate:
            val -= 24 * (1 - v % 1) ** 3
            rough -= 0.21
    elif kind == "bronze":
        oxide = np.clip((macro + 0.48 * grain - 0.16) * 3, 0, 1)
        metal = 1 - oxide
        rough = 0.31 + 0.43 * oxide + 0.08 * grain
        height = grain * 0.03 - 0.09 * oxide
        val = 239 - 86 * oxide + 12 * grain
        warmth = -0.41 * oxide
    elif kind == "band":
        # Shared raised molding: repeating diamond inlay, rolled edges and engraved borders.
        z = np.abs((x * 8) % 1 - 0.5) * 2 + np.abs(y - 0.5) * 3.65
        relief = np.exp(-(((z - 0.9) * 13) ** 2)) + np.exp(-(((np.abs(y - 0.5) - 0.38) * 49) ** 2))
        height = 0.16 * relief + 0.06 * grain + 0.06 * np.cos(y * tau * 3)
        rough = 0.47 + 0.15 * macro - 0.19 * relief
        metal = np.clip(relief * 1.4, 0, 1)
        val = 155 + 95 * relief + 17 * macro + 11 * grain
    else:
        pores = np.clip((-grain - 0.44 + fleck) * 2, 0, 1)
        height = 0.032 * macro + 0.04 * grain - 0.069 * pores + 0.012 * fleck
        val = 230 + 26 * macro + 16 * grain - 28 * pores + 9 * fleck
        if kind == "granite":
            height *= 1.68
            val += 24 * grain + 38 * fleck - 9
            warmth = 0.014 * grain
    rgb = np.stack((val * (1 + 0.52 * warmth), val, val * (1 - warmth)), axis=2)
    normal = np.stack(
        (
            (np.roll(height, 1, 1) - np.roll(height, -1, 1)) * 2.1,
            (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * 2.1,
            np.ones_like(x),
        ),
        axis=2,
    )
    normal /= np.linalg.norm(normal, axis=2, keepdims=True)
    return [
        encode(rgb),
        encode((normal + 1) * 127.5),
        encode(np.stack((np.ones_like(x), rough, metal), axis=2) * 255),
    ]


def tangents(doc, data, kit, attached):
    """Flat triangle soup has independent UV islands. Solve tangent + handedness per face."""
    for mesh in doc["meshes"]:
        name = mesh["name"]
        if name not in attached:
            continue
        pos = np.asarray([f[0] for f in kit.groups[name]])
        normals = np.asarray([f[1] for f in kit.groups[name]])
        uv = np.asarray(kit.uv[name]).reshape((-1, 3, 2))
        a, b = pos[:, 1] - pos[:, 0], pos[:, 2] - pos[:, 0]
        u, v = uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0]
        sign = np.where(u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0] < 0, -1, 1)[:, None]
        t = (a * v[:, 1:] - b * u[:, 1:]) * sign
        second = (b * u[:, :1] - a * v[:, :1]) * sign
        t /= np.maximum(1e-15, np.linalg.norm(t, axis=1, keepdims=True))
        w = np.where(np.sum(np.cross(normals, t) * second, axis=1) < 0, -1, 1)
        frames = np.repeat(np.column_stack((t, w)), 3, axis=0)
        if (getattr(kit,"ground_normals",None) and name.split("_")[0]=="Ground") or hasattr(kit,"range_normals"):
            smooth = np.asarray([kit.display_normal(name,p,n) for tri,n,_ in kit.groups[name] for p in tri],float)
            smooth /= np.maximum(1e-15,np.linalg.norm(smooth,axis=1,keepdims=True))
            tangent=frames[:,:3]
            tangent -= (tangent*smooth).sum(axis=1,keepdims=True)*smooth
            tangent /= np.maximum(1e-15,np.linalg.norm(tangent,axis=1,keepdims=True))
            frames[:,3]=np.where((np.cross(smooth,tangent)*np.repeat(second,3,axis=0)).sum(1)<0,-1,1)
        raw = frames.astype("<f4").tobytes()
        mesh["primitives"][0]["attributes"]["TANGENT"] = len(doc["accessors"])
        doc["accessors"].append(
            dict(bufferView=len(doc["bufferViews"]), componentType=5126, count=len(pos) * 3, type="VEC4")
        )
        doc["bufferViews"].append(
            dict(buffer=0, byteOffset=len(data), byteLength=len(raw), target=34962)
        )
        data.extend(raw)
