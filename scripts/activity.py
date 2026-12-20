"""Supported room-scale prop groupings. One bench footprint per activity."""

from pieces import tube
import random
from kit_geometry import tint

USES = (
    "kitchen",
    "bathroom",
    "bedroom",
    "office",
    "bar",
    "prison",
    "workshop",
    "restaurant",
    "tatami",
    "hospital",
    "military",
    "market",
    "shrine",
    "library",
    "bakery",
    "hotel",
    "abandoned",
)


def build(k, o, hi, flat):
    use = o.get("use", "market")
    if use not in USES:
        raise ValueError("unknown activity " + use)
    wood = (123, 77, 45)
    iron = (59, 66, 70)
    brass = (192, 134, 57)
    jade = (45, 110, 92)
    white = (221, 213, 185)
    blue = (82, 127, 148)
    red = (150, 61, 47)
    rng = random.Random(o.get("seed", 23))

    def b(c, x, y, z, w, h, d, role="Wood"):
        k.box(role, c, (x, y, z), (w, h, d))

    def cyl(c, x, y, z, r, h, r2=None):
        tube(k, "Metal", c, (x, y, z), (x, y + h, z), r, r if r2 is None else r2, n=14 if hi else 7)

    if use in ("bedroom", "prison", "hospital"):
        frame = wood if use == "bedroom" else iron
        for x in [-3.63, 3.63]:
            for z in [-1.94, 1.94]:
                cyl(frame, x, 0, z, 0.115, 8 if use == "prison" else 2.7)
        for y in [1.6, 6] if use == "prison" else [1.64]:
            b(frame, 0, y, 0, 7.5, 0.36, 4)
            b(white, 0, y + 0.45, 0, 7.32, 0.54, 3.8, "Cloth")
            b(blue if use != "bedroom" else red, 1, y + 0.78, 0, 5.34, 0.19, 3.87, "Cloth")
            if not flat:
                b(white, -2.62, y + 0.91, 0, 1.46, 0.41, 3, "Cloth")
                for x in [-1.33, -1.14, 2.79]:
                    b(jade, x, y + 0.887, 0, 0.08, 0.03, 3.87, "Cloth")
        if use == "prison":
            for x in [-3.5, -2]:
                cyl(iron, x, 0, -2, 0.089, 7)
            for j in range(6):
                b(iron, -2.75, 0.77 + j, -2, 1.55, 0.08, 0.14)
        if use == "hospital":
            cyl(iron, 3, 0, 2.17, 0.08, 6.8)
            b(iron, 3.41, 6.8, 2.17, 1, 0.08, 0.1)
            b(blue, 3.8, 6.22, 2.17, 0.48, 1, 0.24)
        return
    y = 1.28 if use == "tatami" else 3.15
    if use == "tatami":
        b((175, 162, 99), 0, 0.034, 0, 9, 0.068, 5.5, "Cloth")
        for x in [-4.38, 4.38]:
            b(jade, x, 0.077, 0, 0.18, 0.032, 5.5)
    if use in ("kitchen", "bathroom", "bar", "hotel", "bakery"):
        b(wood if use != "bathroom" else white, 0, (y - 0.22) / 2, 0, 7.74, y - 0.22, 2.8)
        if not flat:
            for x in [-2.82, -0.94, 0.94, 2.82]:
                b(tint(wood, 1.2) if use != "bathroom" else blue, x, y / 2, -1.436, 1.83, y - 0.38, 0.08)
                b(brass, x, y - 0.74, -1.54, 0.66, 0.085, 0.126)
    else:
        for x in [-3.5, 3.5]:
            for z in [-1.2, 1.2]:
                b(iron if use == "workshop" else wood, x, y / 2, z, 0.24, y, 0.24)
    b(white if use in ("kitchen", "bathroom") else wood, 0, y - 0.11, 0, 8, 0.22, 3.24)
    if use == "abandoned":
        b(iron, 0, y + 0.46, 0, 2.7, 0.92, 1.6)
        for x in [-3, -2, 2, 3]:
            b(white, x, y + 0.015, rng.uniform(-0.7, 0.7), 0.94, 0.03, 1.26)
    elif use in ("office", "hotel"):
        for x in [-1.7, 1.7] if use == "office" else [1]:
            b(iron, x, y + 0.45, 0.76, 0.19, 0.9, 0.22)
            b(iron, x, y + 1.53, 0.76, 3, 1.96, 0.21)
            b(blue, x, y + 1.53, 0.633, 2.76, 1.74, 0.05, "Glow")
            b(iron, x, y + 0.081, -0.73, 2.34, 0.162, 0.78)
            if hi:
                for i in range(12):
                    for j in range(4):
                        b(white, x - 1 + i * 0.18, y + 0.18, -1 + j * 0.173, 0.138, 0.041, 0.134)
    elif use in ("kitchen", "bathroom"):
        for x in [-1.81, 1.81]:
            cyl(steel := (162, 171, 166), x, y, -0.21, 1, 0.34, 1.19)
            cyl(iron, x, y + 0.34, -0.21, 0.99, 0.015)
            cyl(steel, x, y, 1.12, 0.095, 1.13)
            b(steel, x, y + 1.1, 0.76, 0.2, 0.19, 0.91)
            cyl(steel, x, y + 0.91, 0.36, 0.092, 0.22)
        if use == "bathroom":
            b(iron, 0, y + 2.14, 1.49, 6, 3.86, 0.14)
            b((153, 189, 198), 0, y + 2.14, 1.4, 5.76, 3.62, 0.06, "Glass")
    elif use in ("bar", "shrine", "tatami", "restaurant"):
        if use == "bar":
            for i in range(9 if not flat else 4):
                x = -3.31 + i * 0.81
                c = rng.choice([jade, brass, red])
                h = rng.uniform(0.75, 1.02)
                cyl(c, x, y, 0.79, 0.29, h, 0.24)
                cyl(c, x, y + h, 0.79, 0.127, 0.36)
                cyl(brass, x, y + h + 0.36, 0.79, 0.14, 0.072)
                if hi:
                    cyl(white, x, y + 0.23, 0.79, 0.3, 0.38)
        else:
            cyl(jade, 0, y, 0.47, 0.53, 0.75, 0.69)
            cyl(brass, 0, y + 0.75, 0.47, 0.71, 0.13, 0.31)
            tube(k, "Metal", jade, (0.47, y + 0.29, 0.47), (1.23, y + 0.78, 0.47), 0.19, 0.119, 9)
        for x in [-2.83, -1.39, 1.39, 2.83]:
            cyl(white, x, y, -0.74, 0.53, 0.055, 0.59)
            cyl(blue, x, y + 0.055, -0.74, 0.19, 0.36, 0.26)
            cyl(iron, x, y + 0.415, -0.74, 0.218, 0.012)
    elif use in ("workshop", "military"):
        for x in [-2, 1.67]:
            b(jade if use == "military" else red, x, y + 0.72, 0, 3.25, 1.44, 2.39)
            b(iron, x, y + 1.46, 0, 3.4, 0.17, 2.5)
            b(brass, x, y + 1.22, -1.24, 0.43, 0.48, 0.1)
            if not flat:
                for dx in [-1.2, 1.2]:
                    b(iron, x + dx, y + 0.74, -1.226, 0.126, 1.48, 0.074)
                b(iron, x, y + 1.68, 0, 1.13, 0.31, 0.19)
    elif use == "library":
        for i in range(21):
            h = rng.uniform(0.98, 1.82)
            b(rng.choice([jade, iron, red, brass]), -3.5 + i * 0.35, y + h / 2, 0, 0.338, h, 1.27)
            if hi:
                b(brass, -3.5 + i * 0.35, y + 0.35, -0.65, 0.31, 0.089, 0.043)
    else:
        for x in [-2.55, 0, 2.55]:
            b(wood, x, y + 0.21, 0, 2.44, 0.42, 2.4)
            for i in range(3):
                for j in range(3):
                    c = (198, 129, 48) if use == "bakery" else rng.choice([red, jade, brass])
                    cyl(c, x + (i - 1) * 0.74, y + 0.42, (j - 1) * 0.7, 0.27, 0.49, 0.34)
