"""Deterministic PBR microstructure. Geometry supplies the joints on near walls."""

import numpy as np
from PIL import Image

TILES = {
    "BrickFace": "clay",
    "BlockFace": "concrete",
    "TileFace": "glaze",
    "LimestoneFace": "limestone",
    "Mortar": "mortar",
    "DistantBrick": "farbrick",
    "DistantBlock": "farblock",
    "DistantTile": "fartile",
    "DistantLimestone": "farlimestone",
    "RoadAsphalt": "asphalt",
    "LanePaint": "paint",
    "Gutter": "concrete",
    "IronDrain": "metal",
    "Spall": "plaster",
    "Chipped": "peeling",
    "Rust": "rust",
    "Jamb": "cedar",
    "Slots": None,
    "Repair": "asphalt",
    "Seal": None,
    "CatEye": None,
}
SPAN = {
    "plaster": 15,
    "peeling": 10.5,
    "rust": 3,
    "clay": 3.8,
    "concrete": 5,
    "limestone": 6,
    "glaze": 5,
    "mortar": 3,
    "asphalt": 12,
    "paint": 4,
    "farbrick": 6.4,
    "farblock": 8.8,
    "fartile": 6.2,
    "farlimestone": 9.4,
}


def generate(kind, encode, size):
    n = min(size, 1024)
    rng = np.random.default_rng(1763)

    def noise(w, h=None):
        a = rng.standard_normal((h or w, w), dtype="f")
        return np.asarray(
            Image.fromarray(np.tile(a, (3, 3))).resize((3 * n, 3 * n), Image.Resampling.BICUBIC)
        )[n : 2 * n, n : 2 * n]

    y, x = np.mgrid[:n, :n].astype("f") / n
    long = noise(4) * 0.6 + noise(9) * 0.3 + noise(18) * 0.1
    chips = noise(36) * 0.52 + noise(92) * 0.24 + noise(min(213, n)) * 0.24
    grain = rng.standard_normal(x.shape, dtype="f")
    pores = np.clip((-chips + 0.38 * grain - 1.06) * 2, 0, 1)
    dirt = np.clip((-long - 0.35 * chips - 0.45) * 1.45, 0, 1)
    value = 224 + long * 14 + chips * 19 + grain * 7 - 34 * pores
    height = 0.061 * chips + 0.02 * grain - 0.09 * pores
    rough = 0.79 + 0.08 * chips + 0.07 * long
    warmth = 0.014 * chips + 0.055 * dirt
    metal = np.zeros_like(x)
    if kind in ("peeling", "rust", "plaster"):
        streak = noise(49, 5) * 0.32 + noise(141, 11) * 0.21
        ridge = noise(8) * 0.5 + long * 0.68 + chips * 0.47
        limit = 0.63 if kind == "peeling" else 0.73 if kind == "plaster" else -0.12
        chip = np.clip(17 * (ridge + streak * 0.24 - limit), 0, 1)
        edge = np.exp(-(((ridge + streak * 0.24 - limit) * 10) ** 2))
        height += -0.26 * chip + 0.087 * edge + 0.037 * streak
        value = 219 + 13 * grain + chips * 19 + 22 * streak - 74 * dirt - 86 * chip + 19 * edge
        warmth = 0.09 * dirt + 0.46 * chip
        rough = 0.6 + 0.29 * chip + 0.061 * chips
        if kind == "rust":
            metal = 0.91 * (1 - chip)
        if kind == "plaster":
            warmth *= 0.45
    elif kind == "asphalt":
        fissure = np.minimum(abs(noise(6) + 0.16 * chips), abs(noise(5) + 0.06 * chips))
        crack = np.clip(1 - fissure * 18, 0, 1) * np.clip(1.8 * dirt, 0, 1)
        grit = np.clip((chips + grain * 0.5 - 0.75) * 1.5, 0, 1)
        repair = np.clip((noise(4, 7) + 0.18 * chips - 1) * 15, 0, 1)
        value = (
            209 + long * 20 + chips * 23 + grain * 10 + grit * 29 - 126 * crack - 19 * repair - 30 * pores
        )
        height = 0.075 * chips + 0.054 * grit + 0.043 * grain - 0.23 * crack - 0.049 * repair
        rough = 0.76 + 0.085 * chips + 0.1 * long - 0.16 * repair
    elif kind == "paint":
        pit = np.clip((dirt + pores * 0.82 + grain * 0.17 - 0.53) * 3, 0, 1)
        value = 236 + grain * 10 - 143 * pit
        height = 0.035 * grain - 0.15 * pit
        rough = 0.58 + 0.18 * pit
    elif kind in ("glaze", "fartile"):
        stain = np.clip(0.5 * noise(27, 3) + dirt - 0.63, 0, 1)
        value = 231 + 8 * long + chips * 7 - 62 * stain - 64 * pores
        height = 0.032 * noise(9) + 0.009 * grain - 0.08 * pores
        rough = 0.235 + 0.46 * stain + 0.28 * pores
        warmth = 0.21 * stain
    elif kind in ("limestone", "farlimestone"):
        strata = noise(8, 88) * 0.55 + noise(20, 156) * 0.45
        value += strata * 10 - 11 * dirt
        height += strata * 0.051
        rough += .045*strata-.05*dirt
    elif kind in ("clay", "farbrick"):
        scale = noise(35, 109)
        value += scale * 10 - 27 * dirt
        height += 0.047 * scale
        warmth += 0.082 * long
        rough += .05*scale-.095*dirt
    elif kind=="mortar":
        sand=noise(165)
        height=.028*sand+.039*grain-.063*pores
        value=215+7*long+8*sand+13*grain-18*pores
        rough=.884+.035*sand+.034*grain
    if kind.startswith("far"):
        cols, rows = {"farbrick": (5, 12), "farblock": (4, 8), "fartile": (5, 5), "farlimestone": (4, 8)}[
            kind
        ]
        b = rows * y + 0.006 * chips
        a = cols * x + (np.floor(b) % 2) * (0.5 if kind != "fartile" else 0) + 0.004 * chips
        edge = np.minimum((0.5 - abs(a % 1 - 0.5)) * rows / cols, 0.5 - abs(b % 1 - 0.5))
        face = np.clip((edge - 0.022) * 27, 0, 1)
        tone = np.cos((np.floor(a) % cols) * 19 + (np.floor(b) % rows) * 4)
        value = value * (0.53 + 0.47 * face) + tone * 17
        height += face * 0.42 + 0.045 * tone
        rough = rough * face + 0.94 * (1 - face)
    norm = np.stack(
        [
            (np.roll(height, 1, 1) - np.roll(height, -1, 1)) * 1.65,
            (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * 1.65,
            np.ones_like(x),
        ],
        axis=2,
    )
    norm /= np.linalg.norm(norm, axis=2, keepdims=True)
    return [
        encode(np.stack([value * (1 + 0.4 * warmth), value, value * (1 - warmth)], axis=2)),
        encode((norm + 1) * 127.5),
        encode(np.stack([np.ones_like(x), rough, metal], axis=2) * 255),
    ]
