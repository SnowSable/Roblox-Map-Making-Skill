"""Cost estimates for generated GLBs and edits to fresh Roblox XML copies. No FPS prediction."""

import argparse
import collections
import hashlib
import json
import math
import struct
import xml.etree.ElementTree as ET
from pathlib import Path

PROFILES = {
    "low_mobile": (120000, 10000, 256, 40, 3, 240, 48, 0.32),
    "mobile": (240000, 20000, 512, 65, 5, 480, 96, 0.55),
    "desktop": (450000, 50000, 1024, 85, 12, 900, 256, 0.8),
    "high": (900000, 90000, 1024, 140, 24, 1600, 512, 1),
    "cinematic": (2000000, 200000, 2048, 250, 48, 3500, 1024, 1),
}


def profile(name):
    return dict(
        zip(
            ("scene", "asset", "texture", "lod", "lights", "batches", "textureMiB", "density"),
            PROFILES[name],
        )
    )


def read(path):
    b = Path(path).read_bytes()
    magic, ver, size, n, typ = struct.unpack_from("<4sIII4s", b)
    if (magic, ver, size, typ) != (b"glTF", 2, len(b), b"JSON"):
        raise ValueError("invalid GLB header")
    return json.loads(b[20 : 20 + n]), memoryview(b)[28 + n :]


def glb(path, target="desktop", scene=False):
    doc, raw = read(path)
    counts = collections.Counter()
    roots = doc.get("scenes", [{}])[doc.get("scene", 0)].get("nodes", [])

    def visit(index, seen):
        if index in seen:
            raise ValueError("cyclic node graph")
        node = doc["nodes"][index]
        if "mesh" in node:
            counts[node["mesh"]] += 1
        for child in node.get("children", []):
            visit(child, seen | {index})

    for i in roots:
        visit(i, set())
    costs = []
    warnings = []
    surfaces = collections.Counter()
    images = set()
    pixels = 0
    for i, uses in counts.items():
        mesh = doc["meshes"][i]
        tri = 0
        for p in mesh["primitives"]:
            n = doc["accessors"][p.get("indices", p["attributes"]["POSITION"])]["count"]
            if p.get("mode", 4) != 4:
                warnings.append(["unmeasured_mode", i])
                continue
            tri += n // 3
            if "material" in p:
                mode = doc["materials"][p["material"]].get("alphaMode", "OPAQUE")
                if mode in ("BLEND", "MASK"):
                    surfaces[mode] += uses * n // 3
            if (
                "material" in p
                and doc["materials"][p["material"]].get("normalTexture")
                and "TANGENT" not in p["attributes"]
            ):
                warnings.append(["missing_tangents", i])
        costs.append(
            dict(
                name=mesh.get("name", str(i)),
                faces=tri,
                instances=uses,
                total=tri * uses,
                primitives=len(mesh["primitives"]) * uses,
            )
        )
        if tri > 19000:
            warnings.append(["large_batch", i, tri])
    for image in doc.get("images", []):
        if "bufferView" not in image:
            warnings.append(["external_image", image.get("name")])
            continue
        v = doc["bufferViews"][image["bufferView"]]
        start = v.get("byteOffset", 0)
        data = raw[start : start + v["byteLength"]]
        key = hashlib.sha256(data).digest()
        if key in images:
            continue
        images.add(key)
        if bytes(data[:4]) == b"\x89PNG":
            w, h = struct.unpack_from(">II", data, 16)
            pixels += w * h
        else:
            warnings.append(["unmeasured_texture", image.get("name")])
    limits = profile(target)
    total = sum(c["total"] for c in costs)
    batches = sum(c["primitives"] for c in costs)
    mib = round(pixels * 4 * 4 / 3 / 1048576, 2)
    for key, value in [
        ("scene" if scene else "asset", total),
        ("batches", batches),
        ("textureMiB", mib),
    ]:
        if value > limits[key]:
            warnings.append([key, value, limits[key]])
    return dict(
        profile=target,
        placedTriangles=total,
        uniqueTriangles=sum(c["faces"] for c in costs),
        placedPrimitives=batches,
        materials=len(doc.get("materials", [])),
        uniqueImages=len(images),
        rgbaMipEstimateMiB=mib,
        largest=sorted(costs, key=lambda r: -r["total"])[:12],
        warnings=warnings,
        alphaTriangles=dict(surfaces),
        checkOverdraw=bool(surfaces),
        requiresDeviceTest=True,
    )


def batch(kit, styles, roles):
    """Join only compatible static geometry inside one prototype. Preserve all dynamic and surface roles."""
    special = {
        "Glow",
        "Foam",
        "Falls",
        "Marking",
        "Glass",
        "Water",
        "Foliage",
        "Ground",
        "Curb",
        "CurbSide",
        "Paving",
        "Road",
        "Pane",
        "Door",
        "Wheel",
        "Railing",
        "Voile",
        "Fabric",
        "Slat",
        "Bloom",
        "RoomBack",
        "Display",
    }
    destinations = {}
    joined = {}
    for role in list(kit.groups):
        if "Leaf" in role or role in ("EntryGlass","Paper","Shade","LampGlass","Bulb","Rib","Iron","DoorFrame","DoorSteel") or role in special or role.startswith("Grass") or role in kit.textures or getattr(kit,"uv",{}).get(role):
            continue
        tile = styles.get(role, roles.get(role))
        key = (
            tile,
            role in ("Post", "Pillar", "Pilaster", "Shutter"),
            role in ("Molding", "Roof"),
            role
            in (
                "Arch",
                "Roof",
                "SandLine",
                "Tile",
                "Frame",
                "Plaster",
                "Reveal",
                "Lead",
                "Lace",
                "Slate",
                "Trim",
                "Barge",
                "Eave",
            ),
        )
        if role in ("Molding", "Roof", "Shingle", "Ridge", "Plank", "Fold", "Vent", "Paver", "EdgeTrim") or role.startswith("Form_"):
            continue
        dst = destinations.setdefault(key, role)
        if role == dst:
            continue
        kit.groups[dst].extend(kit.groups.pop(role))
        joined.setdefault(dst, [dst]).append(role)
    return joined


def inspect_xml(root, apply=False, decor=(), tiny=0.5, protect=()):
    """Mesh fidelity edits are limited to Workspace or model exports, never embedded tools or character rigs."""
    from map_auditor_lite import BASEPART_CLASSES

    if not math.isfinite(tiny) or tiny < 0:
        raise ValueError("invalid tiny threshold")
    actions = []
    totals = collections.Counter()
    unknown = []
    ids = set(decor)
    protected = set(protect)

    def walk(node, trail, skip):
        cls = node.get("class", "")
        p = node.find("Properties")
        if p is None:
            p = ET.Element("Properties")
        props = {v.get("name"): v for v in p}

        def get(k, default=""):
            return props[k].text if k in props else default

        name = get("Name", cls)
        path = "/".join([*trail, name])
        skip = skip or cls in ("Tool", "Accessory") or node.find("Item[@class='Humanoid']") is not None

        def change(field, kind, val, default):
            if get(field, default) == val:
                return
            actions.append([path, field, get(field, "inherited"), val])
            if apply:
                el = props.get(field)
                if el is None:
                    el = ET.SubElement(p, kind, {"name": field})
                el.text = val

        if not skip and cls in BASEPART_CLASSES and node.find("Properties") is not None:
            totals["parts"] += 1
            if get("Anchored", "false") != "true":
                totals["unanchored"] += 1
            if get("CanCollide", "true") == "true":
                totals["collidable"] += 1
            size = props.get("size", props.get("Size"))
            dims = [float(size.findtext(a, "0")) for a in "XYZ"] if size is not None else []
            hidden = float(get("Transparency", "0")) >= 1
            if hidden or (dims and min(dims) > 0 and max(dims) <= tiny):
                change("CastShadow", "bool", "false", "true")
            if cls in ("MeshPart", "UnionOperation", "PartOperation"):
                totals["meshParts"] += 1
                change("RenderFidelity", "token", "0", "")
                explicit = node.get("referent") in ids or path in ids
                inert = all(get(k) == "false" for k in ("CanCollide", "CanTouch", "CanQuery"))
                interactive = any(
                    child.get("class")
                    in {
                        "Script",
                        "LocalScript",
                        "ModuleScript",
                        "TouchTransmitter",
                        "ProximityPrompt",
                        "ClickDetector",
                        "DragDetector",
                        "Seat",
                        "VehicleSeat",
                    }
                    for child in node.iter("Item")
                )
                locked = node.get("referent") in protected or path in protected or interactive
                if not locked and (explicit or (inert and get("Anchored") == "true")):
                    change("CollisionFidelity", "token", "2", "")
                elif get("CollisionFidelity") != "2":
                    unknown.append(path)
        if cls in ("PointLight", "SpotLight", "SurfaceLight") and get("Enabled", "true") == "true":
            totals["lights"] += 1
            if get("Shadows", "false") == "true":
                totals["shadowLights"] += 1
        if cls == "ParticleEmitter" and get("Enabled", "true") == "true":
            totals["emitterRate"] += float(get("Rate", "20"))
        for child in node.findall("Item"):
            walk(child, [*trail, name], skip)

    top = root.findall("Item")
    world = [i for i in top if i.get("class") == "Workspace"]
    for item in world or top:
        walk(item, [], False)
    return dict(
        metrics=dict(totals),
        changes=actions,
        reviewContact=unknown,
        appliedToCopy=apply,
        requiresDeviceTest=True,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("--profile", choices=PROFILES, default="desktop")
    p.add_argument("--scene", action="store_true")
    p.add_argument("--copy", type=Path)
    p.add_argument("--decor", action="append", default=[])
    p.add_argument(
        "--protect",
        action="append",
        default=[],
        help="protect collision fidelity by exact path or referent",
    )
    p.add_argument("--tiny", type=float, default=0.5)
    p.add_argument("--report", type=Path)
    a = p.parse_args()
    if a.source.suffix.lower() == ".glb":
        if a.copy:
            p.error("use the Blender builder to batch GLB meshes")
        report = glb(a.source, a.profile, a.scene)
    else:
        tree = ET.parse(a.source)
        report = inspect_xml(tree.getroot(), bool(a.copy), a.decor, a.tiny, a.protect)
        if a.copy:
            if a.copy.suffix.lower() != a.source.suffix.lower():
                p.error("preserve XML format")
            with a.copy.open("xb") as f:
                tree.write(f, encoding="utf-8", xml_declaration=True)
            report["remaining"] = inspect_xml(
                ET.parse(a.copy).getroot(), False, a.decor, a.tiny, a.protect
            )["changes"]
    text = json.dumps(report, indent=2)
    if a.report:
        with a.report.open("x", encoding="utf8") as f:
            f.write(text)
    print(text)


if __name__ == "__main__":
    main()
