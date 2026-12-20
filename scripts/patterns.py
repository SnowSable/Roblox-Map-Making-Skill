"""Editable stress cases for the general builder. Produce ordinary JSON using the same public shape schema."""

import argparse
import json
import math
from pathlib import Path

PALETTE = {
    "Oak": dict(color="934E2B", surface="wood", wear=0.36),
    "Beam": dict(color="49232B", surface="wood", wear=0.46),
    "Iron": dict(color="394355", surface="metal", wear=0.56),
    "Brass": dict(color="F3B354", surface="metal", wear=0.22),
    "Canvas": dict(color="AD363A", surface="fabric"),
    "Stone": dict(color="BDAF9B", surface="stone", wear=0.4),
    "Jade": dict(color="247E79", surface="paint", wear=0.14),
    "Vermilion": dict(color="BE3527", surface="paint", wear=0.23),
    "Light": dict(color="FF9741", glow=2.7),
    "Ivory": dict(color="F4DFB8", surface="flat"),
    "Moss": dict(color="77A65C", surface="flat"),
}
CASES = [
    "wagon",
    "mikoshi",
    "walker",
    "crawler",
    "skiff",
    "chapel",
    "pagoda",
    "village",
    "cursed",
    "orb",
]


def design(case):
    parts = []
    motions = {}

    def add(name, k, at, m, **kw):
        parts.append(dict(id=name + str(len(parts)), shape=k, at=at, material=m, **kw))

    def box(name, p, s, m, **kw):
        add(name, "box", p, m, size=s, bevel=kw.pop("bevel", 0.045), **kw)

    def rod(name, a, b, r, m, **kw):
        add(name, "sweep", [0] * 3, m, path=[a, b], radius=r, segments=8, **kw)

    def body(name, p, r, h, m, **kw):
        add(name, "cylinder", p, m, radius=r, height=h, segments=kw.pop("segments", 16), **kw)

    if case in ("wagon", "mikoshi"):
        sacred = case == "mikoshi"
        length = 6.4 if sacred else 8.7
        accent = "Vermilion" if sacred else "Oak"
        box("Bed", [0, 1.73, 0], [4.84, 0.48, length], "Beam")
        for end in (-1, 1):
            for side in (-1, 1):
                x = side * 2.55
                y = 1.36
                z = end * (length / 2 - 1.44)
                group = "Wheel" + str(len(motions))
                motions[group] = dict(type="spin", axis=[1, 0, 0], pivot=[x, y, z], hz=-0.31)
                for r, h, m in [(1.36, 0.37, "Iron"), (1.24, 0.41, "Oak")]:
                    add(
                        "Rim",
                        "tube",
                        [x, y, z],
                        m,
                        radius=r,
                        inner=r - 0.142,
                        height=h,
                        rotate=[0, 0, 90],
                        segments=20,
                        group=group,
                        bevel=0.024,
                    )
                for j in range(6):
                    box(
                        "Spoke",
                        [x, y, z],
                        [0.23, 2.31, 0.12],
                        "Oak",
                        rotate=[j * 30, 0, 0],
                        group=group,
                        bevel=0.012,
                    )
                body("Hub", [x, y, z], 0.34, 0.63, "Brass", rotate=[0, 0, 90], group=group, bevel=0.035)
                box("Corner", [side * 2.21, 3.67, end * (length / 2 - 0.23)], [0.27, 3.87, 0.29], accent)
            body("Axle", [0, 1.36, z], 0.22, 5.3, "Iron", rotate=[0, 0, 90])
            box("Pole", [end * 1.44, 1.79, -length / 2 - 0.97], [0.22, 0.24, 3.7], "Beam")
        for side in (-1, 1):
            for j in range(4):
                box("Slat", [side * 2.21, 2.21 + j * 0.37, 0], [0.21, 0.324, length - 0.46], accent)
            box("Rail", [side * 2.25, 3.57, 0], [0.34, 0.14, length], "Brass")
        if not sacred:
            for end in (-1, 1):
                for j in range(4):
                    box(
                        "Board",
                        [0, 2.19 + j * 0.37, end * (length / 2 - 0.21)],
                        [4.25, 0.322, 0.2],
                        "Oak",
                    )
            for z in (-3.78, 0, 3.78):
                add(
                    "Band",
                    "sweep",
                    [0, 0, z],
                    "Iron",
                    path=[
                        [2.22 * math.cos(i * math.pi / 10), 3.58 + 2.34 * math.sin(i * math.pi / 10), 0]
                        for i in range(11)
                    ],
                    radius=0.106,
                    segments=7,
                )
            for z in (-2.36, 1.43):
                body("Barrel", [0, 3.25, z], 1.2, 2.54, "Oak", bevel=0.12)
                for y in (2.24, 4.31):
                    add("Hoop", "torus", [0, y, z], "Iron", radius=1.19, minor=0.074)
            add(
                "Banner",
                "cloth",
                [0, 4.52, -4.29],
                "Canvas",
                size=[2.99, 1.97, 0.19],
                folds=5,
                thickness=0.046,
            )
        else:
            box("Inner", [0, 4, 0], [4.04, 3.87, 5.57], "Ivory")
            for end in (-1, 1):
                box("Screen", [0, 4.3, end * 2.81], [3.42, 2.43, 0.14], "Light")
                for j in range(-4, 5):
                    box(
                        "Lattice",
                        [j * 0.407, 4.31, end * 2.93],
                        [0.079, 2.71, 0.073],
                        "Beam",
                        bevel=0.008,
                    )
                for j in range(-2, 3):
                    box("Bar", [0, 4.3 + j * 0.51, end * 2.94], [3.69, 0.079, 0.09], "Beam", bevel=0.01)
    if case in ("mikoshi", "pagoda", "cursed"):
        tower = case != "mikoshi"
        for i in range(3 if tower else 1):
            r = (4.9 - i * 0.82) if tower else 3.46
            y = (5.1 + i * 5) if tower else 6
            if tower:
                box("Chamber", [0, y - 2.51, 0], [r * 1.39, 5.14, r * 1.39], "Beam")
                for side in (-1, 1):
                    box("Screen", [0, y - 2.4, side * r * 0.708], [1.29 * r, 2.6, 0.15], "Light")
                    for t in range(-5, 6):
                        box(
                            "Grid",
                            [r * t * 0.12, y - 2.4, side * r * 0.738],
                            [0.093, 2.85, 0.13],
                            "Vermilion",
                            bevel=0.01,
                        )
                    for t in (-1, 1):
                        box(
                            "Column",
                            [r * side * 0.7, y - 2.42, r * t * 0.7],
                            [0.36, 5, 0.36],
                            "Vermilion",
                        )
            box("Beam", [0, y - 0.2, 0], [r * 1.63, 0.42, 1.65 * r], "Vermilion")
            box("Gold", [0, y + 0.08, 0], [r * 1.66, 0.143, 1.67 * r], "Brass")
            sections = []
            for f in (0, 0.05, 0.36, 0.74, 1):
                ext = r * (1 - 0.74 * f)
                sections.append(
                    [
                        [a * ext, y + 0.29 + 2.49 * f**2 + 0.97 * (1 - f) ** 3 * (a * b) ** 2, b * ext]
                        for a, b in [
                            (-1, -1),
                            (-0.5, -1),
                            (0, -1),
                            (0.5, -1),
                            (1, -1),
                            (1, -0.5),
                            (1, 0),
                            (1, 0.5),
                            (1, 1),
                            (0.5, 1),
                            (0, 1),
                            (-0.5, 1),
                            (-1, 1),
                            (-1, 0.5),
                            (-1, 0),
                            (-1, -0.5),
                        ]
                    ]
                )
            add("Roof", "loft", [0, 0, 0], "Iron", sections=sections)
            for j in range(0, 16, 2):
                add(
                    "Tile",
                    "sweep",
                    [0, 0.068, 0],
                    "Brass" if not j % 4 else "Iron",
                    path=[row[j] for row in sections],
                    radius=0.07,
                    segments=6,
                )
            for x in (-1, 1):
                for z in (-1, 1):
                    body("Lamp", [x * r * 0.8, y - 0.41, z * r * 0.8], 0.217, 0.81, "Light", bevel=0.064)
        body("Finial", [0, y + 3.48, 0], 0.52, 1.47, "Brass", topRadius=0.035)
        if case == "cursed":
            for s in (-1, 1):
                add(
                    "Tusk",
                    "sweep",
                    [0, 0, 0],
                    "Brass",
                    path=[[s * 3, 3.9, -4], [s * 6, 7, -3], [s * 6.62, 13, -1], [s * 5, 17, 0]],
                    radii=[0.81, 0.61, 0.29, 0.02],
                    segments=10,
                )
    if case == "walker":
        add("Pod", "sphere", [0, 4, 0], "Jade", scale=[2.34, 1.6, 2.63], segments=18, subdivide=1)
        for i in (-1, 0, 1):
            body("Eye", [i * 0.71, 4, -2.39], 0.36, 0.47, "Light", rotate=[90, 0, 0])
        for side in (-1, 1):
            for j in range(3):
                z = (j - 1) * 1.61
                x = side * 1.74
                group = "Leg" + str(len(motions))
                motions[group] = dict(
                    type="swing",
                    axis=[1, 0, 0],
                    pivot=[x, 3.71, z],
                    angle=9,
                    phase=((j + (side > 0)) % 2) * math.pi,
                    hz=0.63,
                )
                add(
                    "Leg",
                    "sweep",
                    [0, 0, 0],
                    "Iron",
                    path=[[x, 3.71, z], [x * 2, 4.79, z * 1.42], [x * 2.39, 0.54, z * 1.55]],
                    radii=[0.29, 0.42, 0.104],
                    segments=8,
                    group=group,
                )
                add(
                    "Knee",
                    "sphere",
                    [x * 2, 4.79, z * 1.42],
                    "Brass",
                    radius=0.48,
                    segments=10,
                    group=group,
                )
                body("Foot", [x * 2.39, 0.47, z * 1.55], 0.45, 0.36, "Iron", topRadius=0.2, group=group)
    if case == "crawler":
        box("Pan", [0, 1.61, 0], [5.78, 1.91, 8.84], "Iron", bevel=0.33)
        for s in (-1, 1):
            for j in range(-2, 3):
                body("Roller", [s * 2.72, 1, j * 1.66], 0.84, 1.09, "Brass", rotate=[0, 0, 90])
                body("Hub", [s * 3.29, 1, j * 1.66], 0.48, 0.18, "Iron", rotate=[0, 0, 90])
            for y in (0.116, 1.89):
                box(
                    "Track",
                    [s * 2.72, y, 0],
                    [1.28, 0.21, 0.44],
                    "Beam",
                    repeat=dict(count=16, step=[0, 0, 0.49]),
                    bevel=0.03,
                )
                parts[-1]["at"][2] = -3.68
        box("Cab", [0, 3.65, 1], [4.37, 2.61, 4.14], "Jade", bevel=0.29)
        box("Windscreen", [0, 3.92, -1.068], [3.82, 1.45, 0.18], "Iron")
        for x in [-1.6, 1.6]:
            body("Lamp", [x, 2, -4.49], 0.31, 0.13, "Light", rotate=[90, 0, 0])
    if case == "skiff":
        add(
            "Hull",
            "loft",
            [0, 0, 0],
            "Oak",
            sections=[
                [
                    [x * w, h, z * d]
                    for x, z in [
                        (0, -1),
                        (0.69, -0.62),
                        (1, 0.1),
                        (0.83, 1),
                        (-0.83, 1),
                        (-1, 0.1),
                        (-0.69, -0.62),
                    ]
                ]
                for w, h, d in [(0.38, 0.02, 3), (1.92, 1.35, 5.81), (2.02, 1.49, 6)]
            ],
        )
        body("Mast", [0, 4.5, 0], 0.128, 7, "Beam")
        add("Sail", "cloth", [0, 5.47, -0.2], "Canvas", size=[4.61, 4.6, 0.28], folds=2)
        rod("Spar", [-2.5, 7.74, 0], [2.5, 7.74, 0], 0.113, "Oak")
    if case == "chapel":
        box(
            "Tower",
            [0, 6, 0],
            [8, 12, 6],
            "Stone",
            cuts=[
                dict(shape="box", at=[0, 3, 0], size=[3, 6.1, 9]),
                dict(shape="cylinder", at=[0, 6, 0], height=10, radius=1.51, rotate=[90, 0, 0]),
            ],
        )
        body(
            "Spire",
            [0, 16.43, 0],
            5.8,
            9,
            "Iron",
            segments=4,
            faceted=True,
            topRadius=0.15,
            rotate=[0, 45, 0],
        )
        for s in (-1, 1):
            for z in (-3, 3):
                box("Pier", [s * 3.88, 6, z], [1, 12.3, 1], "Ivory")
                body("Pin", [s * 3.88, 13.53, z], 0.89, 3.49, "Iron", topRadius=0.015, segments=6)
        add("Rose", "torus", [0, 9.65, -3.07], "Brass", radius=1.41, minor=0.142, rotate=[90, 0, 0])
        for i in range(6):
            box("Gothic", [0, 9.65, -3.07], [0.101, 2.71, 0.22], "Ivory", rotate=[0, 0, 30 * i])
    if case == "village":
        for j in range(3):
            x = (j - 1) * 7
            box("Hut", [x, 1.95, 0], [5.3, 3.9, 5.31], "Ivory")
            body(
                "Roof",
                [x, 5, 0],
                4.73,
                2.3,
                ["Vermilion", "Jade", "Brass"][j],
                topRadius=0.1,
                segments=4,
                faceted=True,
                rotate=[0, 45, 0],
            )
            box("Door", [x, 1.34, -2.68], [1.38, 2.79, 0.21], "Beam")
    if case == "orb":
        add("Orb", "sphere", [0, 3, 0], "Light", radius=1.56)
        for j in range(3):
            add("Ring", "torus", [0, 3, 0], "Brass", rotate=[j * 60, 0, 36], radius=2 + 0.18 * j)
    extra = {}
    if case == "chapel":
        extra["colliders"] = [dict(base=[x, 0, 0], size=[2.5, 12, 6]) for x in (-2.75, 2.75)] + [
            dict(base=[0, 6, 0], size=[3, 6, 6])
        ]
    return dict(
        **extra,
        payload=case not in ("chapel", "pagoda", "cursed", "village"),
        materials={m: PALETTE[m] for m in sorted({p["material"] for p in parts})},
        motions=motions,
        parts=parts,
        textureSize=512,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("name", choices=CASES)
    p.add_argument("output", type=Path)
    a = p.parse_args()
    with a.output.open("x", encoding="utf8") as f:
        json.dump(design(a.name), f, indent=2)
