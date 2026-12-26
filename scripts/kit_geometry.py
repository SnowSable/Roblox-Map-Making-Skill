"""Shared mesh, GLB and Roblox XML writers for the map tools."""

from __future__ import annotations

import json
import math
import struct
import xml.etree.ElementTree as ET
from collections import defaultdict
from math import cos, sin, tau

UP = (0, 1, 0)


def add(a, b):
    return tuple(x + y for x, y in zip(a, b))


def mul(a, k):
    return tuple(x * k for x in a)


def cross(a, b):
    x, y, z = a
    u, v, w = b
    return y * w - z * v, z * u - x * w, x * v - y * u


def unit(a):
    return mul(a, 1 / math.hypot(*a))


def radial(angle, radius, height=0):
    return radius * cos(angle), height, radius * sin(angle)


def tint(rgb, f):
    return tuple(max(0, min(255, round(c * f))) for c in rgb)


class Kit:
    def __init__(self):
        self.groups = defaultdict(list)
        self.blocks = []
        self.textures = {}
        self.uv = defaultdict(list)

    def face(self, group, color, *points):
        for b, c in zip(points[1:], points[2:]):
            a = points[0]
            normal = unit(cross(add(b, mul(a, -1)), add(c, mul(a, -1))))
            self.groups[group].append(((a, b, c), normal, color))

    def box(self, role, color, center, size, tilt=0):
        """Rotate around local X. Keep the exact same transforms for the Part export."""
        self.blocks.append((role, color, center, size, tilt))
        co, si = cos(tilt), sin(tilt)
        v = []
        for i in range(8):
            x, y, z = (s * (0.5 if i & (1 << j) else -0.5) for j, s in enumerate(size))
            v.append(add(center, (x, y * co - z * si, z * co + y * si)))
        for ids in ((0, 2, 3, 1), (4, 5, 7, 6), (0, 4, 6, 2), (1, 3, 7, 5), (0, 1, 5, 4), (2, 6, 7, 3)):
            self.face(role, color, *(v[i] for i in ids))

    def branch(self, path, widths, sides, color, rng):
        """Transport a cross section along a tapered centreline. Continuous rings avoid elbow gaps."""
        last, across = None, (1, 0, 0)
        tones = [rng.uniform(0.81, 1.15) for _ in range(sides)]
        for i, (p, r) in enumerate(zip(path, widths)):
            axis = unit(add(path[min(i + 1, len(path) - 1)], mul(path[max(0, i - 1)], -1)))
            if math.hypot(*cross(axis, across)) < 0.01:
                across = (0, 0, 1) if abs(axis[2]) < 0.95 else UP
            side = unit(cross(axis, across))
            across = cross(side, axis)
            ring = [
                add(p, add(mul(across, r * cos(j * tau / sides)), mul(side, r * sin(j * tau / sides))))
                for j in range(sides)
            ]
            if last:
                for j in range(sides):
                    self.face("Wood", tint(color, tones[j]), last[j - 1], last[j], ring[j], ring[j - 1])
            else:
                self.face("Wood", color, *reversed(ring))
            last = ring
        self.face("Wood", color, *last)

    def display_normal(self,name,p,normal):
        ground=getattr(self,'ground_normals',None) if name.split("_")[0]=="Ground" else None
        smooth=ground[p] if ground else getattr(self,'range_normals',{}).get(tuple(p),normal)
        # Never interpolate through an opposing face at a cliff, an overhang or a cap.
        if smooth is normal:return normal
        return smooth if sum(a*b for a,b in zip(normal,smooth))>.18 else normal

    def glb(self):
        """Interleaved float attributes, one primitive per functional group, shared origin."""
        data = bytearray()
        doc = dict(
            asset={"version": "2.0"},
            scene=0,
            scenes=[{"nodes": []}],
            nodes=[],
            meshes=[],
            accessors=[],
            bufferViews=[],
            materials=[],
        )
        for i, (name, faces) in enumerate(self.groups.items()):
            start = len(data)
            coords = []
            textured = name in self.textures
            stride = 44 if textured else 36
            if textured and len(self.uv[name]) != 3 * len(faces):
                raise ValueError(f"UV count mismatch for {name}")
            ground = getattr(self, "ground_normals", None) if name.split("_")[0]=="Ground" else None
            for tri, normal, rgb in faces:
                for corner, p in enumerate(tri):
                    shade = rgb[corner] if isinstance(rgb[0], tuple) else rgb
                    linear = [
                        ((c / 255 + 0.055) / 1.055) ** 2.4 if c > 10 else c / 3294.6 for c in shade
                    ]
                    shading_normal = self.display_normal(name,p,normal) if ground or hasattr(self,"range_normals") else normal
                    data.extend(struct.pack("<9f", *p, *shading_normal, *linear))
                    if textured:
                        data.extend(struct.pack("<2f", *self.uv[name][len(coords)]))
                    coords.append(p)
            doc["bufferViews"].append(
                dict(
                    buffer=0,
                    byteOffset=start,
                    byteLength=len(data) - start,
                    byteStride=stride,
                    target=34962,
                )
            )
            attrs = {}
            for j, key in enumerate(("POSITION", "NORMAL", "COLOR_0")):
                attrs[key] = len(doc["accessors"])
                acc = dict(
                    bufferView=i, byteOffset=12 * j, componentType=5126, count=len(coords), type="VEC3"
                )
                if j == 0:
                    acc.update(min=list(map(min, zip(*coords))), max=list(map(max, zip(*coords))))
                doc["accessors"].append(acc)
            doc["materials"].append(
                dict(
                    name=name,
                    doubleSided=(name == "Foliage" or name.startswith("Canopy")) or name.startswith("Grass_"),
                    pbrMetallicRoughness={"metallicFactor": 0, "roughnessFactor": 0.84},
                )
            )
            if textured:
                attrs["TEXCOORD_0"] = len(doc["accessors"])
                doc["accessors"].append(
                    dict(bufferView=i, byteOffset=36, componentType=5126, count=len(coords), type="VEC2")
                )
            doc["meshes"].append(dict(name=name, primitives=[dict(attributes=attrs, material=i)]))
            doc["nodes"].append(dict(mesh=i, name=name))
            doc["scenes"][0]["nodes"].append(i)
        unique_images={}
        for name, png in self.textures.items():
            mat = doc["materials"][list(self.groups).index(name)]
            index = len(doc.setdefault("textures", []))
            mat["pbrMetallicRoughness"]["baseColorTexture"] = {"index": index}
            if (name == "Foliage" or name.startswith("Canopy")):
                mat.update(alphaMode="MASK", alphaCutoff=0.42)
            if getattr(self,'reuse_images',False):
                key=(bytes(png),getattr(self,'tile_policy',{}).get(name))
                if key in unique_images:
                    mat["pbrMetallicRoughness"]["baseColorTexture"]["index"]=unique_images[key]
                    continue
                unique_images[key]=index
            doc["textures"].append({"source": index})
            doc.setdefault("images", []).append(
                dict(bufferView=len(doc["bufferViews"]), mimeType="image/png", name=name)
            )
            doc["bufferViews"].append(dict(buffer=0, byteOffset=len(data), byteLength=len(png)))
            data.extend(png)
            data.extend(b"\x00" * (-len(data) % 4))
        doc["buffers"] = [{"byteLength": len(data)}]
        meta = json.dumps(doc, separators=(",", ":")).encode()
        meta += b" " * (-len(meta) % 4)
        return (
            struct.pack("<4sIII4s", b"glTF", 2, len(meta) + len(data) + 28, len(meta), b"JSON")
            + meta
            + struct.pack("<I4s", len(data), b"BIN\0")
            + data
        )

    def model(self):
        root = ET.Element("roblox", version="4")
        model = ET.SubElement(root, "Item", {"class": "Model", "referent": "RBX0"})
        ET.SubElement(ET.SubElement(model, "Properties"), "string", name="Name").text = "StreetBay"
        for i, (role, color, pos, size, a) in enumerate(self.blocks, 1):
            part = ET.SubElement(model, "Item", {"class": "Part", "referent": f"RBX{i}"})
            props = ET.SubElement(part, "Properties")

            def prop(tag, key, value, props=props):
                ET.SubElement(props, tag, name=key).text = str(value)

            prop("string", "Name", f"{role}_{i:03}")
            prop("bool", "Anchored", "true")
            prop("bool", "CanCollide", str(role in ("Wall", "Pane")).lower())
            prop("bool", "CanTouch", "false")
            if max(size) <= 0.5:
                prop("bool", "CastShadow", "false")
            prop("Color3uint8", "Color3uint8", int.from_bytes(bytes([255, *color]), "big"))
            for key in ("TopSurface", "BottomSurface"):
                prop("token", key, 0)
            cf = ET.SubElement(props, "CoordinateFrame", name="CFrame")
            sz = ET.SubElement(props, "Vector3", name="size")
            for axis, value, span in zip("XYZ", pos, size):
                ET.SubElement(cf, axis).text = f"{value:.9g}"
                ET.SubElement(sz, axis).text = f"{span:.9g}"
            for j, val in enumerate((1, 0, 0, 0, cos(a), -sin(a), 0, sin(a), cos(a))):
                ET.SubElement(cf, f"R{j // 3}{j % 3}").text = f"{val:.10g}"
        ET.indent(root)
        return ET.tostring(root, encoding="utf-8")
