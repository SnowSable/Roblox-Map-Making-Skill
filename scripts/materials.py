"""Bake tileable stylized material maps and attach box-projected UVs to the generated geometry."""

import hashlib
import json
import math
import struct
from io import BytesIO

import finishes, relief, map_vault, field_materials
import numpy as np
from PIL import Image

ROLES = {
    **relief.TILES,
    **field_materials.ROLES,
    "Ground": "moss",
    "Outcrop": "granite",
    "Paving": "stone",
    "Road": "cobble",
    "Wall": "brick",
    "Roof": "tiles",
    "Foundation": "stone",
    "Tread": "timber",
    "Floor": "timber",
    "Trim": "timber",
    "Board": "timber",
    "Frame": "timber",
    "Wood": "timber",
    "Fabric": "fabric",
    "Voile": "fabric",
    "Stone": "stone",
    "Curb": "stone",
    "Post": "timber",
    "Arch": "stone",
    "DoorFrame":"cedar","DoorSteel":"metal","Iron":"metal",
    "Metal": "metal",
    "Wheel": "metal",
}


def encode(values):
    stream = BytesIO()
    Image.fromarray(np.clip(values, 0, 255).astype("uint8")).save(stream, "PNG")
    return stream.getvalue()


ARCH = {
    "Gable": "stucco",
    "Post": "lacquer",
    "Beam": "lacquer",
    "Board": "cedar",
    "Wall": "stucco",
    "Trim": "cedar",
    "Frame": "cedar",
    "Stone": "granite",
    "Base": "granite",
    "Roof": "slate",
    "Tile": "slate",
    "Floor": "boards",
    "Fascia": "cedar",
    "Eave": "cedar",
    "Bracket": "cedar",
    "Seat": "cedar",
    "Lattice": "cedar",
    "Pillar": "cedar",
    "Gilt": "bronze",
    "Finial": "bronze",
    "Cap": "bronze",
    "Rail": "lacquer",
    "Joinery": "cedar",
    "Plaster": "stucco",
    "Quoin": "granite",
    "Foundation": "ashlar",
    "Chimney": "ashlar",
    "Molding": "band",
    "Railing": "cedar",
    "Altar": "lacquer",
    "Plaque": "cedar",
    "Pilaster": "granite",
    "Counter": "cedar",
    "Shelf": "cedar",
    "Reveal": "stucco",
    "Slate": "slate",
    "Shutter": "cedar",
    "Panel": "cedar",
    "Ceiling": "cedar",
    "Tread": "cedar",
    "Barge": "cedar",
    "Pier": "granite",
    "Coping": "granite",
}


def bake_size(kind, requested):
    if kind in field_materials.SPAN:return requested
    if kind in relief.SPAN or kind in set(ARCH.values()) | {"boards"}:
        return requested
    return min(requested, 512)


import functools

@functools.lru_cache(maxsize=56)
def bake(kind, size=512):
    if kind in field_materials.SPAN:return field_materials.tile(kind,size,encode)
    import galaxy_geo
    if kind in galaxy_geo.TILES:return galaxy_geo.tile(kind,bake_size(kind,size),encode)
    if kind=="wash_sand":
        from canyon_floor import sand_tile
        return sand_tile(encode,bake_size(kind,size))
    if kind in relief.SPAN:
        return relief.generate(kind, encode, size)
    if kind in set(ARCH.values()) | {"boards"}:
        return finishes.surface(kind, encode, size)
    size = bake_size(kind, size)
    y, x = np.mgrid[0:size, 0:size] / size
    rng = np.random.default_rng(997)
    a, b = x * np.pi * 2, y * np.pi * 2
    fiber = np.sin(32 * b + np.sin(3 * a) * 2 + 0.7 * np.cos(b * 5))
    noise = (
        sum(
            np.cos(i * a + j * b + rng.uniform(0, 6.28))
            for i, j in [(5, 4), (11, 7), (19, -6), (38, 29), (72, -45), (61, 7)]
        )
        / 6
    )
    height = noise * 0.08
    rough = 0.82 + noise * 0.08
    if kind in ("brick", "tiles", "cobble", "stone"):
        n = {"brick": 5, "tiles": 7, "stone": 3, "cobble": 9}[kind]
        v = y * n * (2 if kind == "brick" else 1)
        u = x * n + 0.5 * (np.floor(v) % 2)
        gap = np.minimum(0.5 - np.abs(u % 1 - 0.5), 0.5 - np.abs(v % 1 - 0.5))
        joint = np.clip((gap + 0.009 * noise) * 14, 0, 1)
        height += joint * 0.68 + 0.12 * np.sin(np.floor(u) % n * 5 + np.floor(v) * 13)
        if kind == "tiles":
            height += 0.24 * np.cos(u * 2 * np.pi)
        if kind == "cobble":
            rough -= np.clip(0.4 + 0.55 * np.sin(a + np.sin(b)), 0, 0.7)
    elif kind == "timber":
        height += 0.52 + 0.19 * fiber + 0.095 * np.sin(89 * b + 5 * np.cos(a * 2))
        height *= np.minimum(1, (0.5 - np.abs(y * 5 % 1 - 0.5)) * 34)
    elif kind == "fabric":
        height += 0.51 + 0.14 * np.cos(84 * b) * np.sin(84 * a)
    elif kind == "metal":
        height += 0.68 + noise * 0.03
        rough *= 0.39
    elif kind == "moss":
        height += 0.57 + 0.12 * np.sin(2 * b + np.sin(a) * 2) + 0.22 * noise
    else:
        raise ValueError("unrecognized surface " + kind)
    val = 169 + 90 * height + rng.normal(0, 2, x.shape)
    rgb = np.stack([val] * 3, axis=2)
    norm = np.stack(
        [
            (np.roll(height, 1, 1) - np.roll(height, -1, 1)) * 0.82,
            (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * 0.82,
            np.ones_like(x),
        ],
        axis=2,
    )
    norm /= np.linalg.norm(norm, axis=2)[:, :, None]
    orm = np.stack([np.ones_like(x), rough, np.full_like(x, 0.73 if kind == "metal" else 0)], axis=2)
    return [encode(rgb), encode(127.5 * (norm + 1)), encode(255 * orm)]


def read_glb(data):
    end = 20 + struct.unpack_from("<I", data, 12)[0]
    return json.loads(data[20:end]), bytearray(data[end + 8 :])


def pack(doc, data):
    doc["buffers"] = [{"byteLength": len(data)}]
    js = json.dumps(doc, separators=(",", ":"), allow_nan=False).encode()
    js += b" " * (-len(js) % 4)
    return (
        struct.pack("<4sIII4s", b"glTF", 2, 28 + len(js) + len(data), len(js), b"JSON")
        + js
        + struct.pack("<I4s", len(data), b"BIN\0")
        + data
    )


def repeat_span(tile):
    return {**relief.SPAN,**field_materials.SPAN,"cedar":5.5,"lacquer":6,"bronze":3,
            "granite":4,"wash_sand":27,"slate":8,"stucco":7}.get(tile,9)

def texture_budget(tile,ceiling,plan):
    if not plan:return ceiling
    # Keep one resolution per finish across all assets in the build.
    size=plan.get("sizes",{}).get(tile)
    if size is not None:
        if size not in (128,256,512,1024,2048): raise ValueError("Invalid finish resolution")
        return min(size,ceiling)
    if "distance" in plan:
        distance=float(plan["distance"])
        if distance<=0 or not 1<float(plan.get("fov",65))<170:raise ValueError("Check texture camera")
        target=plan.get("screenWidth",1600)/(2*distance*math.tan(math.radians(plan.get("fov",65))/2))
    else:target=plan.get("targetPixelsPerStud",128)
    if target<=0:raise ValueError("Texture density must be positive")
    budget=ceiling if tile in plan.get("priority",[]) else min(ceiling,512)
    return min(budget,2**max(7,math.ceil(math.log2(target*repeat_span(tile)))))

def export(kit, folder, bank, styles, limit=19000, resolution=512, density=None, cavity=None):
    # Preserve the source spray quadrant and grain direction. This also corrects
    # the hidden end caps of thick leaves and the long thin sides of folded blades.
    from surface_mapping import condition
    for key in ('Wood','Foliage','GrassGrowth'):
        if kit.uv.get(key) and kit.groups.get(key) and key in kit.textures:
            condition(kit.groups[key],kit.uv[key],None if key=='Foliage' else 0)
    # Split before serializing so each chunk retains the original UV range and semantic group.
    split = {}
    for key, faces in list(kit.groups.items()):
        if not faces:
            continue
        # Split the workshop's generated rocks on complete closed groups.
        period = {'Crag': 768, 'CragPebble': 72}.get(key, 1)
        batch_limit = (limit // period) * period if limit >= period and len(faces)%period==0 else limit
        if len(faces) > batch_limit:
            for i in range(batch_limit, len(faces), batch_limit):
                name = f"{key}_{i // batch_limit}"
                kit.groups[name] = faces[i : i + batch_limit]
                split[name] = key
                if kit.uv.get(key):
                    kit.uv[name] = kit.uv[key][i * 3 : (i + batch_limit) * 3]
                if key in kit.textures:kit.textures[name] = kit.textures[key]
            del faces[batch_limit:]
            if kit.uv.get(key):
                del kit.uv[key][batch_limit * 3 :]
    ceiling=resolution
    attached = {}
    for name, faces in kit.groups.items():
        role = split.get(name, name)
        default=ROLES.get(role)
        if "Leaf" in role:default={"Wood":"cedar","Cross":"cedar","Steel":"metal","Metal":"metal"}.get(role.split("_")[-1])
        tile = styles.get(role,default)
        if not tile or name in kit.textures:
            continue
        resolution=texture_budget(tile,ceiling,density)
        if tile not in bank:
            paths = [
                map_vault.optional(f"Finishes/{resolution}/{tile}_{channel}.png")
                for channel in ("color", "normal", "orm")
            ]
            if not any(paths) and resolution==256:
                from galaxy_geo import TILES
                if tile in TILES:
                    paths=[map_vault.optional(f"Galaxy/Materials/{tile}/{tile}_{ch}.png") for ch in ("color","normal","orm")]
            # Reuse a matching native bake if a larger custom set is absent.
            actual = resolution
            if not any(paths) and bake_size(tile, resolution) < resolution:
                actual = bake_size(tile, resolution)
                paths = [map_vault.optional(f"Finishes/{actual}/{tile}_{channel}.png")
                         for channel in ("color", "normal", "orm")]
            if all(paths):
                bank[tile] = [p.read_bytes() for p in paths]
                if any(Image.open(BytesIO(raw)).size != (actual, actual) for raw in bank[tile]):
                    raise ValueError("vault texture dimensions")
            else:
                bank[tile] = bake(tile, resolution)
            if cavity is not None and tile in ('ashlar','cobble','oak','slate_face'):
                if not 0<=cavity<=1:raise ValueError('Cavity strength outside 0..1')
                # Converging tangent normals locate concave marks. Flat faces remain white.
                n=np.asarray(Image.open(BytesIO(bank[tile][1])).convert('RGB'),float)/127.5-1
                bend=(np.roll(n[...,0],1,1)-np.roll(n[...,0],-1,1)+np.roll(n[...,1],-1,0)-np.roll(n[...,1],1,0))
                packed=np.array(Image.open(BytesIO(bank[tile][2])).convert('RGB'))
                packed[...,0]=np.minimum(packed[...,0],255-np.minimum(85,np.maximum(0,bend-.025)*110))
                bank[tile][2]=encode(packed)
            for suffix, png in zip(("color", "normal", "orm"), bank[tile]):
                (folder / f"{tile}_{suffix}.png").write_bytes(png)
            orm = Image.open(BytesIO(bank[tile][2]))
            for channel, suffix in [(1, "roughness"), (2, "metalness")]:
                orm.getchannel(channel).save(folder / f"{tile}_{suffix}.png")
        kit.textures[name] = bank[tile][0]
        attached[name] = tile
        uv = kit.uv[name]
        if uv:
            if len(uv)!=3*len(faces):raise ValueError("UV count mismatch for "+name)
            continue
        for pts, n, _ in faces:
            drop = max(range(3), key=lambda i: abs(n[i]))
            for x, y, z in pts:
                u, v = z if drop == 0 else x, -z if drop == 1 else -y
                if (role in ("Post", "Pillar", "Pilaster", "Shutter","DoorFrame") or role.endswith("_Wood")) and drop != 1:
                    u, v = -v, u
                if role in ("Roof","Shingle") and drop == 1 and abs(n[0]) > abs(n[2]):
                    u, v = v, u
                if role == "Molding" and drop != 1:
                    lo = min(p[1] for p in pts)
                    hi = max(p[1] for p in pts)
                    uv.append((u / 6, (hi - y) / max(hi - lo, 0.001)))
                else:
                    span = {
                        **relief.SPAN, **field_materials.SPAN,
                        "cedar": 5.5,
                        "lacquer": 6,
                        "bronze": 3,
                        "granite": 4,
                        "wash_sand": 27,
                        "slate": 8,
                        "stucco": 7,
                    }.get(tile, 9)
                    if tile in ("peeling", "plaster"):
                        # Offset each door rail, stile and plank in the same wrap without splitting its UVs.
                        phase = 0 if tile == "plaster" else round(z * 8) * 0.17 if drop == 2 else 0
                        uv.append((u / span + 0.39 + phase, v / span + 0.17 + phase))
                    else:
                        uv.append((u / span, v / span))
    if hasattr(kit, "atlas_name"):
        tile = "shrub_" + kit.atlas_name
        if tile not in bank:
            raw = kit.textures["Foliage"]
            pixels = np.asarray(Image.open(BytesIO(raw)), dtype=float)
            lum = pixels[:, :, :3].mean(2) / 255
            v, u = np.gradient(lum)
            normal = np.stack((-u * 1.9, -v * 1.9, np.ones_like(u)), axis=2)
            normal /= np.linalg.norm(normal, axis=2, keepdims=True)
            bank[tile] = [
                raw,
                encode((normal + 1) * 127.5),
                encode(np.stack([np.full_like(u, 255), 185 - 42 * lum, np.zeros_like(u)], axis=2)),
            ]
        for suffix, png in zip(("color", "normal", "orm"), bank[tile]):
            dest = folder / f"{tile}_{suffix}.png"
            if not dest.exists():
                dest.write_bytes(png)
        for c, suffix in ((1, "roughness"), (2, "metalness")):
            Image.open(BytesIO(bank[tile][2])).getchannel(c).save(folder / f"{tile}_{suffix}.png")
        for role in kit.textures:
            if split.get(role, role) == "Foliage":
                attached[role] = tile
    if "square_stud" in bank:
        for name,png in kit.textures.items():
            if png is bank["square_stud"][0]:
                attached[name]="square_stud"
    if "route_studs" in bank:
        attached.update({name:"route_studs" for name,png in kit.textures.items() if png is bank["route_studs"][0]})
    if "live_blade" in bank:
        attached.update({name:"live_blade" for name,png in kit.textures.items() if png is bank["live_blade"][0]})
    kit.reuse_images=True
    # A shared byte payload may have different physical meanings. Keep incompatible uses distinct.
    kit.tile_policy={name:(repeat_span(tile),'srgb','repeat') for name,tile in attached.items()}
    doc, data = read_glb(kit.glb())
    kit.finish_keys = dict(attached)
    kit.source_roles = split
    finishes.tangents(doc, data, kit, attached)
    indices = {}
    for mat in doc["materials"]:
        name = mat["name"]
        role = split.get(name, name)
        if role in ("Sage", "Sprig", "Reed", "Shingle","Skyline","Snow","Roof", "Arch", "Ground", "Water", "Foam", "CurbSide", "Falls", "Foliage"):
            mat["doubleSided"] = True
        if role in ("Pulse","Orbit","StarFalls","CosmicMetal","Inlay") or role.startswith("Ground"):
            mat["doubleSided"]=True
        if role in ("Pulse","StarFalls","Orbit"):
            c=kit.groups[name][0][2]
            mat["emissiveFactor"]=[(v/255)**2*(.26 if role=="Orbit" else .84) for v in c]
        if role.startswith("Orb") and role!="Orbit":
            mat["emissiveTexture"]=dict(mat["pbrMetallicRoughness"]["baseColorTexture"])
            strength=1 if role=="OrbSun" else .38 if role in ("OrbLava","OrbShattered") else .12
            mat["emissiveFactor"]=[strength]*3
        if role=="Form_backlight":
            mat["emissiveFactor"]=[1,.74,.39]
        if role=="Glow":
            mat["emissiveFactor"] = [1, 0.54, 0.18] if role == "Glow" else [0.14, 0.19, 0.2]
        if role in (
            "SandLine",
            "Tile",
            "Frame",
            "Plaster",
            "Reveal",
            "Lead",
            "Lace",
            "Slate",
            "Glass",
            "Pane",
            "Trim",
            "Barge",
            "Eave",
        ):
            mat["doubleSided"] = True
        if role == "Voile":
            mat.update(doubleSided=True, alphaMode="BLEND")
            mat["pbrMetallicRoughness"].update(baseColorFactor=[1, 1, 1, 0.72])
        if role in ("Fabric", "Slat", "Bloom", "Foliage"):
            mat["doubleSided"] = True
            if role == "Foliage" and name in kit.textures:
                mat.update(alphaMode="MASK", alphaCutoff=0.42)
        if role in ("Paper","Rib","Shade","Bulb","UnlitPaper","Iron","Stone","Post") or role.endswith("_Shade"):
            mat["doubleSided"]=True
            if role in ("Shade","Bulb"):
                c=kit.groups[name][0][2]
                mat["emissiveFactor"]=[(v/255)**2*(1 if role=="Bulb" else .59) for v in c]
            if role=="Paper" and "baseColorTexture" in mat["pbrMetallicRoughness"]:
                mat["emissiveTexture"]=dict(mat["pbrMetallicRoughness"]["baseColorTexture"])
                mat["emissiveFactor"]=[.88,.72,.51]
        if role in ("EntryGlass","LampGlass") or role.endswith("_Glass"):
            mat.update(doubleSided=True,alphaMode="BLEND")
            mat["pbrMetallicRoughness"].update(roughnessFactor=.14,baseColorFactor=[1,1,1,.2 if role=="LampGlass" else .33])
        if role == "Glass":
            alpha, rough, metal = getattr(kit, "glazing", (0.34, 0.14, 0.28))
            mat["pbrMetallicRoughness"].update(
                roughnessFactor=rough, metallicFactor=metal, baseColorFactor=[1, 1, 1, alpha]
            )
            mat["alphaMode"] = "BLEND"
        if attached.get(name)=="glazing":
            mat.update(doubleSided=True,alphaMode="BLEND")
            mat["pbrMetallicRoughness"].update(metallicFactor=0,baseColorFactor=[1,1,1,0.46])
        if role == "Water" and attached.get(name)!="square_stud":
            mat["pbrMetallicRoughness"].update(
                roughnessFactor=0.063, metallicFactor=0.0, baseColorFactor=[1, 1, 1, 0.85]
            )
            mat["alphaMode"] = "BLEND"
        if name not in attached:
            continue
        tile = attached[name]
        if tile not in indices:
            ids = []
            for suffix, png in zip(("Normal", "ORM"), bank[tile][1:]):
                ids.append(len(doc["textures"]))
                doc["textures"].append({"source": len(doc["images"])})
                doc["images"].append(
                    {
                        "bufferView": len(doc["bufferViews"]),
                        "mimeType": "image/png",
                        "name": tile + suffix,
                    }
                )
                doc["bufferViews"].append({"buffer": 0, "byteOffset": len(data), "byteLength": len(png)})
                data.extend(png)
                data.extend(b"\0" * (-len(data) % 4))
            indices[tile] = ids
        normal, orm = indices[tile]
        mat["normalTexture"] = {"index": normal, "scale": 0.88 if tile in relief.SPAN else 0.52}
        mat["pbrMetallicRoughness"].update(
            metallicRoughnessTexture={"index": orm}, metallicFactor=1, roughnessFactor=1
        )
        if cavity is not None and tile in ('ashlar','cobble','oak','slate_face'):
            mat['occlusionTexture']=dict(index=orm,strength=cavity)
        elif tile in field_materials.mineral.SPAN:
            mat['occlusionTexture']=dict(index=orm,strength=.62)
        if tile in ("flow","glazing"):mat["pbrMetallicRoughness"]["metallicFactor"]=0
    return pack(doc, data)


def combine(folder, instances):
    """Retain one mesh per library part. Repeated instances reference its node transform."""
    output = {
        key: []
        for key in ("nodes", "meshes", "materials", "bufferViews", "accessors", "textures", "images")
    }
    output.update(asset={"version": "2.0"}, scene=0, scenes=[{"nodes": []}])
    binary = bytearray()
    ids = {}
    hierarchy = {}
    output["samplers"] = []
    for obj in instances:
        asset = obj["asset"]
        if asset not in ids:
            doc, blob = read_glb((folder / (asset + ".glb")).read_bytes())
            offset = {k: len(output[k]) for k in output if isinstance(output[k], list)}
            ids[asset] = []
            if obj.get("custom"):
                hierarchy[asset] = (
                    doc["nodes"],
                    doc["scenes"][doc.get("scene", 0)]["nodes"],
                    offset["meshes"],
                )
                output["samplers"].extend(doc.get("samplers", []))
                for ext in doc.get("extensionsUsed", []):
                    if ext not in output.setdefault("extensionsUsed", []):
                        output["extensionsUsed"].append(ext)
            for v in doc["bufferViews"]:
                v["byteOffset"] = v.get("byteOffset", 0) + len(binary)
            for a in doc["accessors"] + doc.get("images", []):
                a["bufferView"] += offset["bufferViews"]
            for t in doc.get("textures", []):
                t["source"] += offset["images"]
                if "sampler" in t:
                    t["sampler"] += offset["samplers"]
            for mat in doc["materials"]:
                for props in (mat, mat.get("pbrMetallicRoughness", {})):
                    for key, value in props.items():
                        if key.endswith("Texture"):
                            value["index"] += offset["textures"]
            for i, mesh in enumerate(doc["meshes"]):
                ids[asset].append((mesh["name"], i + offset["meshes"]))
                for p in mesh["primitives"]:
                    p["material"] += offset["materials"]
                    if "indices" in p:
                        p["indices"] += offset["accessors"]
                    for key in p["attributes"]:
                        p["attributes"][key] += offset["accessors"]
            for key in ("meshes", "materials", "bufferViews", "accessors", "textures", "images"):
                output[key].extend(doc.get(key, []))
            binary.extend(blob)
        angle = math.radians(obj["yaw"]) / 2
        parent = dict(
            name=obj["id"],
            translation=obj["base"],
            scale=[obj["scale"]] * 3,
            rotation=[0, math.sin(angle), 0, math.cos(angle)],
            children=[],
        )
        output["scenes"][0]["nodes"].append(len(output["nodes"]))
        output["nodes"].append(parent)
        if asset in hierarchy:
            nodes, roots, mesh_index = hierarchy[asset]
            start = len(output["nodes"])
            for row in nodes:
                n = dict(row)
                n["name"] = obj["id"] + "__" + n.get("name", "Part")
                if "mesh" in n:
                    n["mesh"] += mesh_index
                if "children" in n:
                    n["children"] = [i + start for i in n["children"]]
                output["nodes"].append(n)
            parent["children"] = [i + start for i in roots]
            continue
        for name, index in ids[asset]:
            parent["children"].append(len(output["nodes"]))
            output["nodes"].append(dict(name=obj["id"] + "__" + name, mesh=index))
    for key in ("images", "textures", "samplers"):
        if not output[key]:
            del output[key]
    # Shared trim and finish maps are embedded only once, including across different models.
    bank = {}
    compact = bytearray()
    images = {v["bufferView"] for v in output.get("images", [])}
    for i, v in enumerate(output["bufferViews"]):
        raw = binary[v["byteOffset"] : v["byteOffset"] + v["byteLength"]]
        if i in images:
            key = hashlib.sha256(raw).digest()
            if key in bank:
                v["byteOffset"] = bank[key]
                continue
            bank[key] = len(compact)
        v["byteOffset"] = len(compact)
        compact.extend(raw)
        compact.extend(b"\0" * (-len(compact) % 4))
    return pack(output, compact)

