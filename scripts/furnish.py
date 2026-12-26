"""Editable activity groups. Floor pivot at footprint centre. Service face looks toward -Z."""

import random
from math import cos, radians, sin, tau

from kit_geometry import Kit, tint
from pieces import tube

# Reserved envelopes include pulled-out chairs and hardware.
SIZE = {
    "bar": (20, 5.2, 3.6),
    "backbar": (21, 10, 2.8),
    "stool": (2, 3, 2),
    "dining": (10, 4, 8),
    "kitchen": (11, 8, 3),
    "bed": (7, 5, 9),
    "wardrobe": (5, 8, 3),
    "sofa": (9, 4, 4),
    "hearth": (8, 10, 3),
    "bath": (9, 7, 4),
    "desk": (10, 6, 5),
    "bookcase": (9, 9, 2),
    "checkout": (9, 5, 3),
    "display": (9, 7, 3),
    "workbench": (11, 8, 3),
    "medical": (9, 5, 4),
    "resupply": (10, 8, 3),
    "console": (11, 8, 3),
    "cover": (9, 4, 3),
    "altar": (10, 7, 4),
    "bench": (8, 3, 2),
    "island": (9, 4, 4),
    "plant": (3, 6, 3),
    "trolley": (4, 4, 2),
    "coldstore": (9, 8, 3),
    "toolrack": (9, 8, 2),
    "locker": (9, 8, 3),
    "reading": (10, 4, 8),
}
PALETTE = {
    "timber": ((105, 54, 31), (178, 105, 56), (237, 209, 158), (42, 91, 79), (232, 169, 76)),
    "industrial": ((38, 51, 73), (97, 123, 147), (143, 163, 185), (26, 180, 218), (252, 157, 58)),
    "formal": ((62, 43, 48), (139, 84, 53), (230, 206, 170), (139, 39, 53), (247, 192, 99)),
    "coastal": ((74, 86, 89), (186, 144, 98), (241, 228, 200), (33, 125, 137), (229, 156, 81)),
}


def tone(c, v):
    return tuple(max(0, min(255, round(i * v))) for i in c)


def spin(p, yaw):
    a = radians(yaw)
    x, y, z = p
    return (x * cos(a) + z * sin(a), y, z * cos(a) - x * sin(a))


def stamp(k, source, at, yaw):
    for role, faces in source.groups.items():
        for points, n, c in faces:
            k.groups[role].append(
                (tuple(tuple(a + b for a, b in zip(at, spin(p, yaw))) for p in points), spin(n, yaw), c)
            )


def lathe(k, g, c, x, y, z, rings, n=12):
    prev = None
    for h, r in rings:
        ring = [(x + cos(tau * i / n) * r, y + h, z + sin(tau * i / n) * r) for i in range(n)]
        if prev is None:
            k.face(g, c, *ring)
        else:
            for i in range(n):
                k.face(g, c, prev[i - 1], ring[i - 1], ring[i], prev[i])
        prev = ring
    k.face(g, c, *reversed(prev))


def make(name, style, seed, simple=False, state="kept"):
    rng = random.Random(str(seed) + name)
    k = Kit()
    wood, edge, cream, cloth, gold = PALETTE[style]
    if state == "abandoned":
        wood, edge, cloth = [tone(c, 0.69) for c in (wood, edge, cloth)]
    ink = (31, 31, 37)
    paper = (246, 232, 194)
    steel = (93, 102, 106)
    W, H, D = SIZE[name]

    def b(c, x, y, z, w, h, d, g="Detail"):
        k.box(g, c, (x, y + h / 2, z), (w, h, d))

    def rod(a, p, r=0.06, c=gold):
        tube(k, "Hardware", c, a, p, r, n=6 if simple else 10)

    def pot(c, x, y, z, r, h, g="Detail"):
        lathe(
            k,
            g,
            c,
            x,
            y,
            z,
            [(0, r * 0.94), (0.12 * h, r), (0.94 * h, r), (h, r * 0.92)],
            8 if simple else 14,
        )

    def panel(x, y, z, w, h):
        b(edge, x, y, z, w, h, 0.1, "Panel")
        b(wood, x, y + 0.13, z - 0.075, w - 0.26, h - 0.26, 0.07, "Panel")
        if not simple:
            b(tone(edge, 0.78), x, y + 0.24, z - 0.12, w - 0.48, h - 0.48, 0.04, "Panel")

    def drink(x, y, z):
        h = rng.uniform(0.84, 1.32)
        r = rng.uniform(0.14, 0.22)
        c = rng.choice([(36, 88, 60), (126, 48, 31), (42, 84, 91), (176, 98, 37), (53, 46, 52)])
        lathe(
            k,
            "Glassware",
            c,
            x,
            y,
            z,
            [(0, r), (0.58 * h, r), (0.76 * h, r * 0.42), (0.99 * h, r * 0.42)],
            6 if simple else 9,
        )
        if not simple:
            pot(rng.choice([cream, cloth, gold]), x, y + 0.16 * h, z, r + 0.009, h * 0.27)
        pot(gold, x, y + 0.97 * h, z, r * 0.51, 0.07)

    def cup(x, y, z):
        pot(paper, x, y, z, 0.24, 0.5)
        pot(ink, x, y + 0.5, z, 0.205, 0.015)
        rod((x + 0.2, y + 0.1, z), (x + 0.34, y + 0.25, z), 0.04)
        rod((x + 0.34, y + 0.25, z), (x + 0.2, y + 0.4, z), 0.04)

    def cushion(c,x,y,z,w,h,d):
        if simple:
            b(c,x,y,z,w,h,d)
            return
        # A compressed seat, wrapped sidewall and projecting welt share the same corner radii.
        last = None
        def signed(v):
            return (1 if v>=0 else -1)*abs(v)**.37
        for rise,radius in ((0,.92),(.34,.981),(.43,1),(.54,.981),(.8,.945),(1,.77)):
            ring = [(x+signed(cos(a*tau/20))*radius*w/2,y+rise*h,
                     z+signed(sin(a*tau/20))*radius*d/2) for a in range(20)]
            if not last:
                k.face("Fabric",tint(c,.77),*ring)
            else:
                for i in range(20):
                    k.face("Fabric",tint(c,1.16 if rise==.43 else 1),last[i-1],ring[i-1],ring[i],last[i])
            last=ring
        k.face("Fabric",c,*reversed(last))

    def feet(w, d, h):
        for i in [-1, 1]:
            for j in [-1, 1]:
                b(wood, i * w / 2, 0, j * d / 2, 0.27, h, 0.27, "Post")
            if not simple:
                b(edge,i*w/2,h-.36,0,.19,.33,d-.23,"Board")
                b(edge,0,h-.36,i*d/2,w-.23,.33,.19,"Board")

    def case(w, h, d, n):
        foot=.23 if h>1 and not simple else 0
        b(wood, 0, foot, 0, w, h-foot, d, "Counter")
        if foot:
            b(ink,0,0,.12,w-.25,foot,d-.34,"Counter")
        for i in range(n):
            if h>.96:
                center=w*((i+.5)/n-.5)
                panel(center,.23,-d/2,w/n-.11,h-.45)
                if not simple:
                    b(gold,center,h-.62,-d/2-.164,.47,.087,.082,"Hardware")
        b(edge, 0, h, 0, w + 0.25, 0.26, d + 0.28, "Board")
        if not foot:
            b(ink, 0, 0.07, -d / 2, w + 0.05, 0.2, 0.19)

    def screen(x, y, z, w=2.4, h=1.4):
        b(ink, x, y, z, w, h, 0.26)
        b((16, 51, 72), x, y + 0.09, z - 0.14, w - 0.18, h - 0.18, 0.035)
        for i in range(3):
            b(cloth, x - 0.1 * w, y + h * (0.24 + i * 0.21), z - 0.17, w * (0.54 - i * 0.09), 0.056, 0.04)

    if name == "bar":
        case(19.5, 3.45, 2.45, 6)
        b(gold, 0, 3.24, -1.26, 19.6, 0.095, 0.1)
        rod((-9.6, 0.69, -1.66), (9.6, 0.69, -1.66), 0.095)
        for x in range(-9, 10, 3):
            rod((x, 0.47, -1.16), (x, 0.69, -1.66))
        for x in [-5.6, 4.8]:
            pot(gold, x, 3.71, 0.48, 0.18, 1.06)
            rod((x - 0.8, 4.64, 0.48), (x + 0.8, 4.64, 0.48), 0.115)
            for dx in [-0.55, 0, 0.55]:
                rod((x + dx, 4.64, 0.48), (x + dx, 4.36, 0.08), 0.07, ink)
        b(ink, 8, 3.71, 0, 1.6, 0.32, 1.2)
        screen(8, 4, 0.28, 1.35, 0.78)
        for x in [-8, -3, 2, 6]:
            cup(x, 3.71, -0.57)
        drink(-2.2, 3.71, 0.1)
    elif name == "coldstore":
        b(steel, 0, 0, 0, 8.8, 7.96, 2.7)
        for j in (-1, 1):
            b(cream, 2.16 * j, 0.41, -1.37, 4.25, 7.26, 0.12)
            b(ink, 0.41 * j, 2.8, -1.46, 0.18, 2.52, 0.08)
            for i in range(5):
                b(steel, 2.16 * j, 0.62 + 0.153 * i, -1.445, 2.9, 0.062, 0.03)
    elif name == "stool":
        for i in (-1, 1):
            for j in (-1, 1):
                rod((i * 0.59, 0.015, j * 0.59), (i * 0.39, 2.38, j * 0.39), 0.124, wood)
            rod((i * 0.53, 0.86, -0.53), (i * 0.53, 0.86, 0.53))
            rod((-0.53, 0.86, i * 0.53), (0.53, 0.86, i * 0.53))
        pot(edge, 0, 2.28, 0, 0.94, 0.23)
        pot(gold, 0, 2.51, 0, 0.91, 0.06)
        pot(cloth, 0, 2.57, 0, 0.89, 0.25)
    elif name in (
        "backbar",
        "display",
        "bookcase",
        "toolrack",
        "locker",
        "wardrobe",
        "resupply",
        "workbench",
        "console",
        "kitchen",
    ):
        w = W - 0.4
        if name in ("locker", "wardrobe"):
            case(w, H - 0.33, D - 0.55, 3)
            for i in (-1, 0, 1):
                b(gold, i * w / 3 + 0.38, 3.3, -D / 2 + 0.12, 0.13, 1, 0.22)
                if name == "locker":
                    for j in range(3):
                        b(ink, i * w / 3, 6 + 0.21 * j, -D / 2 + 0.13, 1.4, 0.09, 0.04)
            return k
        top = 3.36 if name not in ("bookcase", "display") else 0.76
        case(w, top - 0.26, D - 0.52, max(3, int(w / 3)))
        b(wood, 0, top, D / 2 - 0.25, w, H - top - 0.2, 0.29, "Board")
        for x in [-w / 2 + 0.1, w / 2 - 0.1]:
            b(edge, x, top, 0.33, 0.2, H - top - 0.15, D - 0.8, "Post")
        b(edge, 0, H - 0.32, 0.3, w + 0.25, 0.32, D - 0.64, "Board")
        if name in ("backbar", "bookcase", "display"):
            rows = 3 if name == "backbar" else 4
            for i in range(rows):
                y = top + i * (H - top - 0.27) / rows
                b(edge, 0, y, 0.3, w, 0.16, D - 0.65, "Shelf")
                for j in range(1, 4):
                    b(wood, w * (j / 4 - 0.5), y, 0.3, 0.16, (H - top - 0.27) / rows, D - 0.92, "Post")
                for j in range(4):
                    for n in range(3 if simple else int(w / 2.45)):
                        x = (j / 4 - 0.5) * w + 0.42 + n * 0.56
                        if x > (j / 4 - 0.25) * w - 0.27 or rng.random() < 0.19:
                            continue
                        if name == "backbar":
                            drink(x, y + 0.16, 0.1)
                        elif name == "bookcase":
                            h = rng.uniform(0.9, 1.6)
                            cover = rng.choice([cloth, cream, wood, edge, (115, 44, 35)])
                            if simple:
                                b(cover,x,y+.16,.1,.5,h,.92)
                            else:
                                b(paper,x,y+.18,.114,.404,h-.047,.83,"BookPages")
                                b(cover,x,y+.16,-.317,.49,h,.087,"Fabric")
                                for sign in (-1,1):
                                    b(cover,x+sign*.226,y+.16,.127,.043,h,.863,"Fabric")
                                b(gold,x,y+h-.09,-.37,.36,.038,.03,"Gilt")
                            b(gold, x, y + 0.4, -0.37, 0.49, 0.048, 0.03)
                        else:
                            b(
                                rng.choice([edge, cream, cloth]),
                                x,
                                y + 0.16,
                                0.12,
                                0.49,
                                rng.uniform(0.56, 1.13),
                                0.91,
                            )
            if name == "backbar":
                for x in [-7, 0, 7]:
                    b(gold, x, 9.65, -0.97, 3.2, 0.11, 0.12)
                    for j in range(-2, 3):
                        rod((x + j * 0.62, 9.67, -0.97), (x + j * 0.62, 9.18, -0.97), 0.035, paper)
                        pot(cream, x + j * 0.62, 8.86, -0.97, 0.21, 0.38)
        elif name in ("kitchen", "workbench", "toolrack"):
            if name == "kitchen":
                b(steel, -2, top, 0, 3, 0.075, 1.7)
                b(ink, -2, top + 0.075, 0, 2.6, 0.04, 1.4)
                rod((-2, top, 0.84), (-2, top + 1.35, 0.84), 0.1, steel)
                rod((-2, top + 1.35, 0.84), (-2, top + 1.35, 0), 0.1, steel)
                for x in [1.6, 3.2]:
                    pot(ink, x, top, 0, 0.69, 0.12)
                    pot(steel, x, top + 0.12, 0, 0.53, 0.72)
                for i in range(4):
                    panel(-3.75 + i * 2.5, 5.36, 0.54, 2.42, 2.28)
            else:
                rod((-3.7, 6, 0.44), (3.7, 6, 0.44))
                for i in range(-3, 4):
                    b(wood, i, 4.65, 0.35, 0.14, 1.4, 0.17)
                    b(steel, i, 5.9, 0.33, 0.66, 0.28, 0.35)
                b(cloth, 2, top, 0, 2.4, 0.86, 1.36)
                b(ink, 2, top + 0.66, 0, 2.5, 0.1, 1.4)
        elif name == "console":
            for x in [-3.3, 0, 3.3]:
                screen(x, 4.13, 0.34, 3.14, 2.8)
                b(ink, x, top, -0.43, 2.8, 0.13, 1)
                for i in range(8):
                    b(cream, x - 1.15 + i * 0.32, top + 0.13, -0.53, 0.21, 0.046, 0.45)
        else:
            for x in [-3, 0, 3]:
                b(cream, x, top, 0.61, 2.55, 3.75, 0.55)
                b(cloth, x, 4.85, 0.29, 1.8, 0.48, 0.11)
                b(cloth, x, 4.2, 0.29, 0.48, 1.78, 0.11)
                b(ink, x, top, -0.38, 2, 0.65, 1.15)
    elif name in ("dining", "reading"):
        feet(6, 2.35, 2.67)
        b(edge, 0, 2.67, 0, 7, 0.28, 3.28, "Board")
        for i in [-1, 1]:
            for j in [-1, 1]:
                x = i * 1.95
                z = j * 2.75
                for dx in [-0.72, 0.72]:
                    for dz in [-0.68, 0.68]:
                        b(wood, x + dx, 0, z + dz, 0.17, 1.72, 0.17)
                    b(wood, x + dx, 1.72, z + j * 0.81, 0.17, 2.08, 0.17)
                cushion(cloth, x, 1.72, z, 1.84, 0.21, 1.86)
                if not simple:
                    for sign in (-1,1):
                        b(wood,x,1.5,z+sign*.68,1.47,.22,.14,"Board")
                        b(wood,x+sign*.72,1.5,z,.14,.22,1.38,"Board")
                b(edge, x, 2.86, z + j * 0.81, 1.61, 0.82, 0.19)
                if name == "dining":
                    pot(paper, x, 2.95, j * 0.92, 0.55, 0.07)
                    cup(x + 0.92, 2.95, j * 0.93)
                else:
                    b(cream, x, 2.95, j * 0.83, 1.7, 0.14, 1.34)
                    b(cloth, x, 3.09, j * 0.83, 1.75, 0.06, 1.36)
        if not simple:
            pot(gold, 0, 2.95, 0, 0.35, 0.16)
            pot(paper, 0, 3.11, 0, 0.19, 0.66)
    elif name in ("bed", "medical", "sofa", "bench"):
        feet(W - 0.9, D - 0.8, 1.49)
        b(wood, 0, 1.42, 0, W - 0.1, 0.41, D - 0.05, "Board")
        b(cream, 0, 1.83, 0, W - 0.28, 0.54, D - 0.31)
        if name == "bed":
            panel(0, 1.33, 4.34, W - 0.08, 3.25)
            b(cloth, 0, 2.37, -1.18, 6.84, 0.38, 6.22)
            b(gold, 0, 2.75, -3, 6.84, 0.06, 0.29)
            for i in (-1, 1):
                b(paper, i * 1.62, 2.37, 3, 2.83, 0.54, 1.62)
        elif name == "medical":
            b(cloth, 2.9, 2.37, 0, 2, 0.37, 3.5)
            rod((-4, 0, 1.5), (-4, 4.97, 1.5))
            b(cream, -3.69, 3.7, 1.5, 0.65, 1.25, 0.31)
        else:
            b(cloth, 0, 1.89, D / 2 - 0.34, W - 0.2, H - 1.92, 0.64)
            if name == "sofa":
                for x in [-4, 4]:
                    b(wood, x, 1.78, 0, 0.83, 1.15, D - 0.14)
                for x in [-2.33, 0, 2.33]:
                    cushion(cloth, x, 2.37, -0.27, 2.26, 0.24, 3.1)
    elif name == "bath":
        b(paper, -1.9, 0, 0, 4.9, 2, 3.3)
        b(steel, -1.9, 2, 0, 4.4, 0.04, 2.9)
        b(cloth, -1.9, 2.04, 0, 4.1, 0.05, 2.6)
        b(wood, 2.44, 0, 0, 3.5, 2.95, 2.5)
        pot(paper, 2.44, 2.95, 0, 1.19, 0.46)
        b(gold, 2.44, 3.7, 1.72, 3.3, 3.22, 0.24)
        b((168, 201, 207), 2.44, 3.88, 1.55, 3, 2.84, 0.14)
    elif name == "hearth":
        b(ink, 0, 0, 0.95, 7.6, 9.81, 1, "Stone")
        for x in [-3, 3]:
            b(cream, x, 0, 0, 1.6, 5.5, 2.7, "Stone")
        b(edge, 0, 5.5, 0, 7.92, 0.52, 2.82, "Board")
        panel(0, 6.33, 0.27, 5.3, 3)
        for i in range(3):
            rod(
                (-1.9, 0.33 + 0.26 * i, -0.61 + i * 0.35),
                (1.94, 0.38 + 0.26 * i, -0.64 + i * 0.34),
                0.29,
                ink,
            )
        for i in range(-3, 4):
            h = rng.uniform(1.24, 2.89)
            lathe(
                k,
                "Glow",
                gold,
                i * 0.47,
                0.48,
                -0.21,
                [(0, 0.21), (0.43 * h, 0.39), (0.79 * h, 0.16), (h, 0.022)],
                7,
            )
    elif name == "plant":
        pot(edge, 0, 0, 0, 1.03, 1.6)
        for i in range(13):
            a = i * tau / 13
            r = rng.uniform(0.28, 1.28)
            tube(
                k,
                "Leaves",
                (60, 114, 72),
                (0, 1.55, 0),
                (cos(a) * r, rng.uniform(3.2, 5.88), sin(a) * r),
                0.31,
                0.02,
                n=5,
            )
    elif name == "altar":
        case(9.1, 2, 3.1, 3)
        for i in [-1, 1]:
            for j in range(4):
                pot(cream, i * (2.44 + j * 0.48), 2.26, 0, 0.19, 1.07 + 0.29 * j)
        pot(gold, 0, 2.26, 0, 1.1, 0.46)
        pot(cloth, 0, 2.72, 0, 0.58, 3.42)
        pot(gold, 0, 6.14, 0, 0.87, 0.41)
    elif name == "trolley":
        feet(3.3, 1.5, 3.5)
        for y in [0.26, 2.8]:
            b(steel, 0, y, 0, 4, 0.24, 2)
        for i in [-1, 1]:
            pot(paper, i, 3.04, 0, 0.55, 0.78)
    else:
        case(W - 0.5, 2.94, D - 0.57, 3)
        if name in ("checkout", "desk"):
            screen(-2, 3.6, 0.14)
            b(ink, -2, 3.2, 0.14, 0.36, 0.5, 0.23)
            cup(2, 3.2, 0)
        elif name == "cover":
            b(cloth, 0, 2.84, -D / 2 + 0.09, W - 0.4, 0.2, 0.16)
            b(steel, 0, 3.2, 0, W - 0.23, 0.58, D - 0.22)
        else:
            for i in [-1, 0, 1]:
                pot(cream, i * 1.2, 3.2, 0, 0.5, 0.55)
    return k
