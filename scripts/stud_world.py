"""Stud variants. Chunky silhouettes, repeatable square relief and no per-stud geometry."""

from math import ceil, isfinite
from pathlib import Path
from kit_geometry import Kit, tint

TREES = {
    "garden",
    "woodland",
    "sakura",
    "orchard",
    "pine",
    "golden",
    "palm",
    "snowpine",
    "redwood",
    "dead",
    "maple",
}
PROPS = {
    "cliff",
    "rock",
    "fence",
    "flowers",
    "studSign",
    "studLamp",
    "studDock",
    "studIsland",
    "studBlocks",
}
TILE = "square_stud"


def attach(kit, folder, bank, spacing):
    """One tile per local stud. Keep the grid continuous over adjacent triangles."""
    import numpy as np
    from PIL import Image
    from io import BytesIO
    from materials import encode

    if not isfinite(spacing) or not 0.25 <= spacing <= 8:
        raise ValueError("studSpacing must be 0.25 to 8 local studs")
    if TILE not in bank:
        # Bevel a rounded square using its signed distance. Soft occlusion at the foot.
        y, x = (np.indices((64, 64)) + 0.5) / 64 - 0.5
        a, b = abs(x) - 0.215, abs(y) - 0.215
        d = (
            np.hypot(np.maximum(a, 0), np.maximum(b, 0))
            + np.minimum(np.maximum(a, b), 0)
            - 0.052
        )
        bevel = np.clip(0.52 - d / 0.082, 0, 1)
        h = bevel * bevel * (3 - 2 * bevel)
        dy, dx = np.gradient(h)
        normal = np.stack((-dx * 5, dy * 5, np.ones_like(x)), axis=2)
        normal /= np.linalg.norm(normal, axis=2, keepdims=True)
        shade = (
            220 + 14 * h - 45 * np.exp(-(((d - 0.042) / 0.043) ** 2)) + 202 * (dy + dx)
        )
        bank[TILE] = [
            encode(np.repeat(shade[:, :, None], 3, axis=2)),
            encode(127.5 * (1 + normal)),
            encode(np.stack((x * 0 + 255, 167 - h * 23, x * 0), axis=2)),
        ]
        for suffix, png in zip(("color", "normal", "orm"), bank[TILE]):
            (folder / f"{TILE}_{suffix}.png").write_bytes(png)
        for ch, suffix in [(1, "roughness"), (2, "metalness")]:
            Image.open(BytesIO(bank[TILE][2])).getchannel(ch).save(
                folder / f"{TILE}_{suffix}.png"
            )
    routed=any(role.startswith(("Sweep","ReturnRoof","ReturnGable")) for role in kit.groups)
    for name, faces in kit.groups.items():
        if (
            not faces
            or name in kit.textures
            or name
            in {"Pulse","StarFalls","Orbit","Glass", "EntryGlass", "LampGlass", "Glow", "Bulb", "Foam", "Voile"}
        ):
            continue
        kit.textures[name] = bank[TILE][0]
        if routed:
            key="route_studs"
            if key not in bank:
                bank[key]=[encode(np.tile(np.asarray(Image.open(BytesIO(raw))),(8,8,1))) for raw in bank[TILE]]
                for suffix,png in zip(("color","normal","orm"),bank[key]):
                    (folder/f"{key}_{suffix}.png").write_bytes(png)
                for ch,suffix in [(1,"roughness"),(2,"metalness")]:
                    Image.open(BytesIO(bank[key][2])).getchannel(ch).save(folder/f"{key}_{suffix}.png")
            kit.textures[name]=bank[key][0]
            if name.startswith(("Sweep","Earth","ReturnRoof","ReturnGable")) and kit.uv.get(name):continue
        # Stud projections deliberately replace any continuous cloth or board UVs.
        pitch=spacing*(8 if routed else 1)
        uv = kit.uv[name] = []
        for tri, n, _ in faces:
            axis = max(range(3), key=lambda j: abs(n[j]))
            i, j = ((2, 1), (0, 2), (0, 1))[axis]
            sign = 1 if axis == 1 else -1
            uv.extend((p[i] / pitch, sign * p[j] / pitch) for p in tri)


def tree(kind, h, seed=7, far=False, tier="high"):
    if not isfinite(h) or h <= 0:
        raise ValueError("positive tree height required")
    k = Kit()
    bark = (124, 67, 39)
    leaf = {
        "golden": (228, 160, 33),
        "maple": (222, 97, 45),
        "sakura": (245, 126, 198),
        "orchard": (247, 146, 192),
        "pine": (32, 139, 86),
        "snowpine": (43, 132, 160),
        "woodland": (45, 167, 79),
        "palm": (68, 152, 58),
    }.get(kind, (111, 183, 55))

    def block(role, color, x, base, z, w, height, depth):
        k.box(
            role,
            color,
            (x * h / 16, (base + height / 2) * h / 16, z * h / 16),
            (w * h / 16, height * h / 16, depth * h / 16),
        )

    detailed = tier in ("medium", "high") and not far
    fine = tier == "high" and not far
    post = 13 if kind == "palm" else 10
    block("Bark", bark, 0, 0, 0, 2, post, 2)
    if detailed:
        block("Bark", tint(bark, 0.79), 0, 0, 0, 2.8, 2, 2.8)
    if fine:
        for s in (-1, 1):
            block("Bark", tint(bark, 0.81), s * 1.45, 0, 0, 1.1, 1.05, 1.3)
            block("Bark", tint(bark, 0.85), 0, 0, s * 1.45, 1.3, 1.05, 1.1)
        for j in range(3):
            block("Bark", tint(bark, 0.90), 0, 2.6 + 2 * j, 0, 2.07, 0.33, 2.07)
    if kind == "palm":
        block("Foliage", tint(leaf, 1.23), 0, 13, 0, 3, 3, 3)
        for dx, dz in [
            (1, 0),
            (-1, 0),
            (0, 1),
            (0, -1),
            (1, 1),
            (1, -1),
            (-1, 1),
            (-1, -1),
        ]:
            if not detailed and dx * dz:
                continue
            for j in range(3):
                dist = (2 + j * 2) * (0.72 if dx * dz else 1)
                block(
                    "Foliage",
                    tint(leaf, 1.12 - j * 0.13),
                    dx * dist,
                    13.7 - j * j * 0.7,
                    dz * dist,
                    2.3 if dx else 1.7,
                    1.5 if j < 2 else 2.3,
                    2.3 if dz else 1.7,
                )
        if fine:
            for dx, dz in [(1.13, 0), (-1.1, 0.3), (0, -1.2)]:
                block("Fruit", (241, 158, 49), dx, 12, dz, 1.15, 1.45, 1.15)
    elif kind in {"pine", "snowpine", "redwood"}:
        for j in range(4):
            width = 10 - j * 2.35
            block(
                "Foliage", tint(leaf, 0.74 + j * 0.13), 0, 4 + j * 3, 0, width, 3, width
            )
            if kind == "snowpine":
                block(
                    "Snow",
                    (224, 247, 255),
                    0,
                    6.4 + j * 3,
                    0,
                    width + 0.18,
                    0.6,
                    width + 0.18,
                )
    else:
        flip = 1 if seed % 2 else -1
        for sign in [-1, 1]:
            for j in range(3):
                block(
                    "Bark",
                    tint(bark, 0.86),
                    sign * (1 + j),
                    6 + j + (0.7 if sign == flip else 0),
                    0,
                    1.45,
                    2,
                    1.45,
                )
        if kind == "dead":
            block("Bark", bark, 0, 9, 0, 1.25, 7, 1.25)
            return k
        block("Foliage", tint(leaf, 0.78), 0, 9, 0, 8, 3, 7)
        block("Foliage", leaf, -0.5 * flip, 12, 0, 9, 2, 8)
        block("Foliage", tint(leaf, 1.15), -flip, 14, 0, 6, 2, 5)
        if detailed:
            block("Foliage", tint(leaf, 0.87), 3 * flip, 10, -2.3, 2.6, 2.7, 2.1)
            block("Foliage", tint(leaf, 0.92), 4 * flip, 10, 0.45, 4, 3.5, 5.45)
            block("Foliage", tint(leaf, 1.05), -3 * flip, 10, -3, 4, 3, 3)
            block("Foliage", tint(leaf, 0.94), 0, 10.55, -3.2, 3.3, 2.82, 2.25)
        if fine:
            for s in (-1, 1):
                block(
                    "Foliage", tint(leaf, 0.91), s * 2.75, 8.15, 2.7, 2.25, 2.32, 2.25
                )
                block("Foliage", tint(leaf, 0.87), s * 2.8, 8.4, -2.9, 2.02, 2.1, 2.28)
                block("Foliage", tint(leaf, 1.09), s * 2.55, 13.2, 2.5, 2.6, 1.82, 2.25)
                block(
                    "Foliage", tint(leaf, 1.2), s * 2.25, 13.13, -2.88, 2.25, 1.58, 2.05
                )
                for j in range(3):
                    block(
                        "Fruit" if kind == "orchard" else "LeafTip",
                        (248, 76, 56)
                        if kind == "orchard"
                        else tint(leaf, 1.12 - 0.09 * j),
                        s * (1.1 + j),
                        9.9 + 0.72 * j,
                        -3.51 - 0.13 * j,
                        0.84,
                        1.14,
                        1.22,
                    )
    return k


def prop(o, tier="high"):
    kind = o["kind"]
    detailed = tier in ("high", "medium")
    fine = tier == "high"
    k = Kit()
    wood = (154, 83, 50)
    grass = (109, 197, 62)

    def box(role, c, x, y, z, w, h, d):
        k.box(role, c, (x, y + h / 2, z), (w, h, d))

    if kind in ("bush", "shrub", "topiary"):
        h = o.get("height", 2.4)
        w = o.get("width", 1.4 * h)
        c = {
            "autumn": (231, 129, 40),
            "snow": (191, 241, 245),
            "corrupted": (165, 88, 211),
        }.get(o.get("species"), (73, 171, 51))
        box("Crown", tint(c, 0.74), 0, 0, 0, w, h * 0.48, w * 0.78)
        box("Crown", c, -0.08 * w, h * 0.48, 0, w * 0.8, h * 0.34, w * 0.72)
        box(
            "Crown", tint(c, 1.19), -0.13 * w, h * 0.82, 0, w * 0.48, h * 0.18, w * 0.54
        )
        if detailed:
            for sign in (-1, 1):
                box(
                    "Crown",
                    tint(c, 0.9),
                    sign * w * 0.36,
                    h * 0.33,
                    -w * 0.32,
                    w * 0.24,
                    h * 0.38,
                    w * 0.27,
                )
        if fine:
            for i in range(4):
                box(
                    "Tip",
                    tint(c, 1.18),
                    w * (i - 1.5) * 0.22,
                    h * (0.45 + 0.1 * (i % 2)),
                    -w * 0.37,
                    w * 0.15,
                    h * 0.28,
                    w * 0.17,
                )
    elif kind in ("cliff", "studIsland", "rock"):
        rock = kind == "rock"
        w = o.get("width", 3 if rock else 14)
        d = o.get("depth", w * 0.8)
        h = o.get("height", 2.3 if rock else 10)
        stone = o.get("color", (120, 137, 190) if rock else (152, 79, 47))
        for j in range(3):
            box(
                "Stone",
                tint(stone, 0.77 + 0.115 * j),
                0,
                h * 0.3 * j,
                0,
                w * (1 - j * 0.09),
                h * 0.3,
                d * (1 - j * 0.075),
            )
        box(
            "Stone" if rock else "Sod",
            tint(stone, 1.13) if rock else grass,
            0,
            h * 0.9,
            0,
            w * 0.9,
            h * 0.1,
            d * 0.94,
        )
        if not rock:
            for j in range(4):
                size = h * (0.15 + 0.07 * ((j + o.get("seed", 7)) % 3))
                box(
                    "Sod",
                    tint(grass, 0.95),
                    w * (j - 1.5) * 0.22,
                    h * 0.9 - size,
                    -0.435 * d,
                    w * 0.118,
                    size,
                    0.06 * d,
                )
        if detailed and not rock:
            for i in range(4):
                box(
                    "Stone",
                    tint(stone, 0.81 + 0.045 * i),
                    w * (i - 1.5) * 0.215,
                    0,
                    -d * 0.46,
                    w * 0.207,
                    h * (0.48 + 0.09 * (i % 3)),
                    d * 0.16,
                )
            if fine:
                for i in range(8):
                    box(
                        "Chip",
                        tint(stone, 1.11 - 0.12 * (i % 2)),
                        w * (i - 3.5) * 0.102,
                        h * (0.19 + 0.07 * (i % 3)),
                        -d * 0.55,
                        w * 0.068,
                        h * 0.09,
                        d * 0.05,
                    )
    elif kind == "fence":
        w = o.get("length", 10)
        count = max(1, ceil(w / 5))
        if not 0.8 <= w <= 500:
            raise ValueError("fence length must be 0.8 to 500")
        for j in range(count + 1):
            box("Post", wood, (w - 0.6) * (j / count - 0.5), 0, 0, 0.6, 3, 0.6)
            if detailed:
                box(
                    "Cap",
                    tint(wood, 1.22),
                    (w - 0.6) * (j / count - 0.5),
                    3,
                    0,
                    0.74,
                    0.25,
                    0.74,
                )
            if fine:
                for y in (0.77, 1.98):
                    box(
                        "Bolt",
                        (68, 60, 64),
                        (w - 0.6) * (j / count - 0.5),
                        y,
                        -0.39,
                        0.19,
                        0.19,
                        0.12,
                    )
        for y in (0.6, 1.8):
            box("Rail", tint(wood, 1.13), 0, y, -0.15, w - 0.55, 0.5, 0.38)
    elif kind == "studSign":
        box("Post", wood, 0, 0, 0, 1, 7, 1)
        box("Frame", (104, 121, 220), 0, 6, 0, 9, 3, 1)
        box("Panel", (45, 53, 113), 0, 6.4, -0.54, 8.2, 2.2, 0.12)
        if detailed:
            box("Frame", (60, 51, 67), 0, 0, 0, 1.6, 0.9, 1.6)
            box("Trim", (221, 151, 65), 0, 7.56, 0, 1.26, 0.35, 1.26)
        if fine:
            box("Trim", (255, 183, 69), 0, 9, 0, 0.56, 0.47, 0.56)
            for y in (6.02, 8.89):
                box("Frame", (61, 55, 71), 0, y, 0, 1.62, 0.1, 1.62)
    elif kind == "studDock":
        for j in range(10):
            box(
                "Deck",
                tint((217, 150, 89), 0.94 + 0.06 * (j % 2)),
                0,
                -0.5,
                j - 4.5,
                7,
                0.5,
                0.98,
            )
        for x in (-3, 3):
            for z in (-4, 0, 4):
                box("Post", wood, x, -2, z, 0.8, 3.5, 0.8)
                box("Trim", (242, 235, 204), x, 1, z, 0.86, 0.32, 0.86)
    elif kind == "studLamp":
        box("Post", wood, 0, 0, 0, 1, 8, 1)
        box("Frame", (62, 55, 71), 0, 8, 0, 2, 0.5, 2)
        box("Glow", (255, 208, 98), 0, 8.5, 0, 1.45, 2, 1.45)
        for x in (-0.73, 0.73):
            for z in (-0.73, 0.73):
                box("Frame", (73, 56, 69), x, 8.5, z, 0.18, 2, 0.18)
        box("Frame", (82, 64, 75), 0, 10.5, 0, 2.3, 0.5, 2.3)
        box("Frame", (103, 75, 84), 0, 11, 0, 1.25, 0.5, 1.25)
    elif kind == "flowers":
        h = o.get("height", 1.5)
        box("Stem", (59, 152, 49), 0, 0, 0, 0.17 * h, 0.75 * h, 0.17 * h)
        box("Petal", (247, 106, 51), 0, 0.7 * h, 0, 0.68 * h, 0.24 * h, 0.68 * h)
        box("Centre", (255, 209, 52), 0, 0.94 * h, 0, 0.32 * h, 0.1 * h, 0.32 * h)
    elif kind == "studBlocks":
        blocks = o["blocks"]
        if not 1 <= len(blocks) <= 1024:
            raise ValueError("use 1 to 1024 boxes per reusable component")
        for b in blocks:
            x, y, z = b["base"]
            w, h, d = b["size"]
            color = b["color"]
            if len(color) != 3 or any(
                type(c) != int or not 0 <= c <= 255 for c in color
            ):
                raise ValueError("use RGB bytes")
            box("Block", tuple(color), x, y, z, w, h, d)
    else:
        raise ValueError("unsupported block component " + kind)
    if any(
        not all(map(isfinite, p + size)) or min(size) <= 0
        for _, _, p, size, _ in k.blocks
    ):
        raise ValueError("check block dimensions and positions")
    return k


def roof(k, kind, color, w, d, h, rise, tier):
    if rise <= 0:
        raise ValueError("positive stepped roof rise required")
    tiers = 3 if kind == "pagoda" else 1
    n = max(3, min(16, ceil(rise * {"high": 2, "medium": 1.3}.get(tier, 0.75))))
    for layer in range(tiers):
        for j in range(n):
            t = j / n
            width = (w + 3) * (1 - 0.92 * t) * 0.76**layer
            depth = (d + 3) * (1 if kind == "gable" else 1 - 0.82 * t) * 0.76**layer
            k.box(
                "Roof",
                tint(color, 0.84 + 0.24 * t),
                (0, h + 0.38 + rise * (layer + (j + 0.5) / n), d / 2),
                (width, rise / n, depth),
            )


def export(spec, folder, *, spacing=1, maps=None):
    """Write a portable textured mesh and a script-free editable Roblox model."""
    import json
    import xml.etree.ElementTree as ET
    import visual_quality as visual
    import materials

    q = visual.mode(spec.get("quality", "studmedium"))
    if q not in visual.STUD_MODES:
        raise ValueError("select a stud mode for this block exporter")
    tier = visual.base(q)
    kind = spec["kind"]
    if kind == "tree" or kind in TREES:
        spec = dict({"height": 16}, **spec)
        k = tree(kind, spec["height"], spec.get("seed", 7), False, tier)
    else:
        k = prop(spec, tier)
    visual.palette(k, q)
    folder = Path(folder)
    folder.mkdir(exist_ok=True, parents=True)
    maps = Path(maps) if maps else folder / "materials"
    maps.mkdir(exist_ok=True, parents=True)
    name = kind + "_" + q
    bank = {}
    attach(k, maps, bank, spacing)
    mesh = materials.export(k, maps, bank, {g: None for g in k.groups})
    xml = ET.fromstring(k.model())
    xml.find("./Item/Properties/string").text = name
    for part, block in zip(xml.findall("./Item/Item"), k.blocks, strict=True):
        props = part.find("Properties")
        for old in list(props.findall("token")):
            props.remove(old)
        for axis in ("Top", "Bottom", "Front", "Back", "Right", "Left"):
            ET.SubElement(props, "token", name=axis + "Surface").text = "3"
        # Roblox PartShape.Block, Plastic, and native square stud surface.
        ET.SubElement(props, "token", name="shape").text = "1"
        ET.SubElement(props, "token", name="Material").text = "256"
        if q == "studslop":
            rgb = visual.bright(block[1])
            props.find("Color3uint8").text = str(
                int.from_bytes(bytes([255, *rgb]), "big")
            )
        props.find("bool[@name='CanCollide']").text = str(
            block[0] in {"Deck", "Post", "Rail", "Stone", "Sod", "Bark", "Block"}
        ).lower()
    ET.indent(xml)
    (folder / (name + ".rbxmx")).write_bytes(ET.tostring(xml, encoding="utf-8"))
    (folder / (name + ".glb")).write_bytes(mesh)
    info = dict(
        recipe=dict(spec, quality=q),
        studSpacing=spacing,
        blocks=len(k.blocks),
        triangles=sum(map(len, k.groups.values())),
        materials=k.finish_keys,
    )
    (folder / (name + ".json")).write_text(
        json.dumps(info, indent=2) + "\n", encoding="utf-8"
    )
    return info


if __name__ == "__main__":
    import argparse, json
    import visual_quality as visual

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "component", help="A block kind or a local JSON component recipe"
    )
    parser.add_argument("out", type=Path)
    parser.add_argument("--quality", type=visual.mode, choices=visual.STUD_MODES)
    parser.add_argument("--spacing", type=float)
    parser.add_argument("--seed", type=int)
    args = parser.parse_args()
    obj = {"kind": args.component}
    spacing = 1
    if args.component.endswith(".json"):
        data = json.loads(Path(args.component).read_text(encoding="utf-8-sig"))
        obj = data.get("recipe", data)
        spacing = data.get("studSpacing", 1)
    if args.quality:
        obj["quality"] = args.quality
    if args.seed is not None:
        obj["seed"] = args.seed
    args.out.mkdir(parents=True, exist_ok=False)
    print(
        json.dumps(
            export(
                obj,
                args.out,
                spacing=args.spacing if args.spacing is not None else spacing,
            ),
            indent=2,
        )
    )

def oriented_boxes(unit,operations,bank):
    """Apply a single local grid to rotated blocks, including their caps and undersides."""
    import numpy as np
    by_id={o['id']:o for o in operations if o.get('type')=='box' and o.get('id')}
    for window in unit.owners:
        op=by_id.get(window['owner'])
        role=window['role']
        if not op or window['count']!=12 or not op.get('yaw',0)%90:continue
        parts=[p for p in unit.parts if p['owner']==window['owner'] and p['role']==role]
        if len(parts)!=1:continue
        tex=unit.k.textures.get(role)
        tile=next((k for k in (TILE,'route_studs') if k in bank and tex is bank[k][0]),None)
        if not tile:continue
        basis=np.array(parts[0]['axes'])
        pivot=parts[0]['center']
        for j in range(window['first'],window['first']+12):
            tri,n,_=unit.k.groups[role][j]
            xyz=np.round((np.array(tri)-pivot)@basis.T,6)
            axis=int(np.argmax(abs(basis@np.array(n))))
            u,v=((2,1),(0,2),(0,1))[axis]
            pitch=8 if tile=='route_studs' else 1
            unit.k.uv[role][3*j:3*j+3]=[(p[u]/pitch,(1 if axis==1 else -1)*p[v]/pitch) for p in xyz]
