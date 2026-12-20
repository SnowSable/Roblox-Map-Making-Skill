"""Modular civic pieces in studs. Walkable decks use matching box proxies."""

import math


def build(k, o, hi, flat, b, rod, fix):
    t = o["kind"]
    iron = (57, 68, 71)
    steel = (145, 158, 160)
    rust = (145, 66, 42)
    cream = (226, 215, 182)
    glass = (150, 195, 193)
    L = o.get("length", 18)
    if L < 4:
        raise ValueError("street module length must be >=4")
    if t == "signal":
        rod((0, 0, 0), (0, 10, 0), 0.17)
        b("Metal", iron, 0, 9, -0.39, 1.34, 3.84, 0.61)
        for i, c in enumerate([(243, 61, 32), (251, 188, 55), (37, 197, 113)]):
            y = 10.17 - 1.16 * i
            rod((0, y, -0.7), (0, y, -0.78), 0.43, c if o.get("state", 0) == i else (47, 47, 43))
            if not flat:
                b("Metal", iron, 0, y + 0.48, -0.94, 1.12, 0.07, 0.57)
        fix(0, 0, 0, 0.45, 11, 0.48)
    elif t == "shelter":
        for x in (-5, 5):
            for z in (-2.5, 2.5):
                rod((x, 0, z), (x, 9, z), 0.14)
                fix(x, 0, z, 0.28, 9, 0.28)
        b("Roof", iron, 0, 9, 0, 11, 0.48, 6)
        fix(0, 8.76, 0, 11, 0.48, 6)
        b("Glass", glass, 0, 4, 2.5, 9.88, 7.88, 0.12)
        fix(0, 0, 2.5, 9.88, 8, 0.12)
        for j in range(3):
            b("Wood", rust, 0, 2, 1 + j * 0.46, 7, 0.19, 0.415)
        for x in [-3, 3]:
            b("Metal", steel, x, 1, 1.46, 0.2, 2, 1.35)
        fix(0, 0, 1.46, 7, 2.1, 1.4)
        if hi:
            for x in [-3.5, 0, 3.5]:
                b("Metal", iron, x, 4.5, 2.4, 0.12, 9, 0.22)
            b("Bulb", cream, 0, 8.61, 0, 6, 0.12, 0.42)
    elif t in ("railway", "bikeLane", "barrier", "parking", "wires"):
        if t == "railway":
            for x in (-2, 2):
                b("Metal", steel, x, 0.29, 0, 0.21, 0.23, L)
                if hi:
                    b("Metal", iron, x, 0.2, 0, 0.36, 0.12, L)
            for j in range(int(L / 1.5)):
                b("Wood", rust, 0, 0.089, j * 1.5 - L / 2 + 0.65, 5.9, 0.178, 0.54)
        if t == "bikeLane":
            for x in [-2, 2]:
                b("Paint", cream, x, 0.03, 0, 0.123, 0.04, L)
            for z in [-1, 1]:
                for j in range(12):

                    def p(i):
                        return (
                            0.55 * math.sin(i * math.pi / 6),
                            0.042,
                            z + 0.55 * math.cos(i * math.pi / 6),
                        )

                    rod(p(j), p(j + 1), 0.064, cream)
            rod((0, 0.04, -1), (0.64, 0.04, 0), 0.07, cream)
            rod((0.64, 0.04, 0), (0, 0.04, 1), 0.07, cream)
        if t == "parking":
            for x in range(-12, 13, 8):
                b("Paint", cream, x, 0.022, 0, 0.16, 0.036, L)
            for x in [-8, 0, 8]:
                b("Stone", (161, 162, 152), x, 0.21, L / 2 - 0.8, 5, 0.4, 0.55)
                fix(x, 0, L / 2 - 0.8, 5, 0.4, 0.55)
        if t == "barrier":
            b("Metal", steel, 0, 2, 0, 0.24, 0.64, L)
            fix(0, 0, 0, 0.45, 2.32, L)
            for j in range(math.ceil(L / 3.5)):
                b("Metal", iron, 0, 1, j * 3.5 - L / 2 + 0.21, 0.31, 2.22, 0.3)
            if hi:
                for y in [1.75, 2.25]:
                    b("Metal", cream, 0, y, 0, 0.33, 0.07, L)
        if t == "wires":
            for z in [-L / 2, L / 2]:
                rod((0, 0, z), (0, 16, z), 0.24, rust)
                b("Wood", iron, 0, 15.6, z, 4, 0.26, 0.25)
                fix(0, 0, z, 0.5, 16, 0.5)
            for x in [-1.7, 0, 1.7]:

                def pt(i):
                    return x, 15.72 - math.sin(math.pi * i / 12) * L * 0.052, L * (i / 12 - 0.5)

                for j in range(12):
                    rod(pt(j), pt(j + 1), 0.046)
    elif t == "drain":
        b("Metal", iron, 0, 0.032, 0, 1.5, 0.06, 2.8)
        for j in range(11 if hi else 5):
            b("Metal", steel, 0, 0.083, (j / (10 if hi else 4) - 0.5) * 2.57, 1.42, 0.045, 0.102)
    elif t in ("pedestrianBridge", "roadTunnel", "overpass"):
        w = o.get("width", 9 if t == "pedestrianBridge" else 21)
        h = o.get("height", 12)
        b("Stone", steel, 0, h, 0, w + 0.9, 0.7, L)
        fix(0, h - 0.35, 0, w + 0.9, 0.7, L)
        for x in [-w / 2, w / 2]:
            if t == "roadTunnel":
                b("Stone", steel, x, h / 2, 0, 0.85, h, L)
                fix(x, 0, 0, 0.85, h, L)
                if not flat:
                    for j in range(int(L / 4)):
                        b("Bulb", cream, x * 0.87, h - 1, j * 4 - L / 2 + 2, 0.21, 0.42, 2.8)
            else:
                for z in [-L * 0.42, L * 0.42]:
                    b("Stone", iron, x, h / 2, z, 0.9, h, 1.8)
                    fix(x, 0, z, 0.9, h, 1.8)
                fix(x, h + 0.35, 0, 0.23, 3, L)
                for y in [1.46, 3.3]:
                    rod((x, h + y, -L / 2), (x, h + y, L / 2), 0.112)
                for j in range(math.ceil(L / 2) + 1):
                    z = L * (j / math.ceil(L / 2) - 0.5)
                    rod((x, h, z), (x, h + 3.3, z))
    elif t == "awning":
        for j in range(12):
            k.box(
                "Cloth",
                rust if j % 2 else cream,
                ((j - 5.5) * 0.65, 0.54, -1.5),
                (0.65, 0.115, 3.21),
                -0.34,
            )
        b("Cloth", rust, 0, -0.18, -3, 7.8, 0.42, 0.12)
        for x in [-3.7, 3.7]:
            rod((x, -1, 0), (x, 0, -2.9))
    elif t == "roofPlant":
        b("Metal", steel, 0, 1.23, 0, 4, 2.46, 3.7)
        rod((0, 2.4, 0), (0, 2.56, 0), 1.55)
        if not flat:
            for i in range(13):
                b("Metal", iron, 0, 0.26 + i * 0.16, -1.9, 3.6, 0.072, 0.12)
            for i in range(10):
                x = 1.34 * math.sin((i - 5) * 0.26)
                span = math.sqrt(1.55**2 - x * x)
                rod((x, 2.6, -span), (x, 2.6, span), 0.046, steel)
    elif t == "serviceRun":
        for x in (-1.15, -0.83):
            rod((x, 0, 0), (x, 8, 0), 0.121, steel)
            rod((x, 8, 0), (2, 8, x + 1), 0.121, steel)
            for y in [1, 3, 6]:
                b("Metal", iron, x, y, 0, 0.31, 0.12, 0.37)
        b("Metal", iron, 0.31, 3, 0, 1.8, 2.36, 0.72)
        b("Metal", steel, 0.31, 3, -0.38, 1.64, 2.19, 0.13)
        if hi:
            for j in range(6):
                b("Metal", iron, 0.31, 2.26 + 0.14 * j, -0.47, 1.1, 0.048, 0.065)
    elif t == "fireEscape":
        for i in range(17):
            x = (i - 8) * 0.78
            y = i * 0.57 + 0.15
            b("Metal", iron, x, y, 0, 0.8, 0.25, 5)
            fix(x, y - 0.125, 0, 0.8, 0.25, 5)
            if i % 2 == 0:
                for z in [-2.41, 2.41]:
                    rod((x, y, z), (x, y + 3, z))
        for z in [-2.41, 2.41]:
            rod((-6.24, 3.15, z), (6.24, 12.27, z), 0.11)
    else:
        raise ValueError(t)
