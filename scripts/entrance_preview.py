"""Run in Blender against an entrance_library output folder."""

from pathlib import Path
import bpy, sys, json, math
from mathutils import Vector

root = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
dest = root / "Entrance Studies"
quick = "quick" in sys.argv
catalog = json.loads((dest / "catalogue.json").read_bytes())
paths = {Path(p).name: root / (p + ".glb") for p in catalog}


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0


def load(file, x=0, y=0, z=0):
    bpy.ops.object.select_all(action="DESELECT")
    bpy.ops.import_scene.gltf(filepath=str(file))
    for v in bpy.context.selected_objects:
        if not v.parent:
            v.location += Vector((x, y, z))
        if v.name.startswith(("Paper", "Shade", "Rib", "Bulb", "LampGlass")) or any(
            "__" + t in v.name for t in ("Paper", "Shade", "Rib", "Bulb", "LampGlass")
        ):
            v.visible_shadow = False


def point(at, c, power=45):
    bpy.ops.object.light_add(type="POINT", location=at)
    l = bpy.context.object.data
    l.energy = power
    l.color = c
    l.shadow_soft_size = 0.32


def one(name, x=0, z=0):
    p = paths[name]
    load(p, x, 0, z)
    data = json.loads(p.with_suffix(".json").read_bytes())
    for row in data["lights"]:
        a, b, c = row["at"]
        point((x + a, -c, b + z), row["color"], row["power"] * 0.82)
    return data


def finish(name, eye, aim, width, aspect, night=False, save=False):
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.samples = 5 if quick else 14
    s.cycles.use_denoising = True
    s.world = bpy.data.worlds.new("Sky")
    s.world.use_nodes = True
    bg = s.world.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (0.24, 0.35, 0.59, 1) if night else (0.59, 0.67, 0.84, 1)
    bg.inputs[1].default_value = 0.27 if night else 0.64
    for pos, rot in [
        ((0, 0, -0.035), 0),
        ((0, -21 if name.startswith("Cells") else -3.1, 0), math.pi / 2),
    ]:
        bpy.ops.mesh.primitive_plane_add(size=160, location=pos, rotation=(rot, 0, 0))
        m = bpy.data.materials.new("Backdrop")
        m.diffuse_color = (0.098, 0.127, 0.166, 1) if night else (0.31, 0.282, 0.243, 1)
        bpy.context.object.data.materials.append(m)
    bpy.ops.object.light_add(type="SUN")
    sun = bpy.context.object
    sun.rotation_euler = (-0.72, 0.42, 0.31)
    sun.data.energy = 0.92 if night else 3.25
    sun.data.angle = 0.18
    sun.data.color = (0.62, 0.72, 1) if night else (1, 0.83, 0.6)
    bpy.ops.object.light_add(type="AREA", location=(-4, 5, 8))
    key = bpy.context.object
    key.data.energy = 290 if night else 720
    key.data.shape = "DISK"
    key.data.size = 6
    key.rotation_euler = (Vector(aim) - key.location).to_track_quat("-Z", "Y").to_euler()
    bpy.ops.object.camera_add(location=eye)
    s.camera = cam = bpy.context.object
    cam.rotation_euler = (Vector(aim) - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = width
    s.render.resolution_x = 990 if quick else 1550
    s.render.resolution_y = round(s.render.resolution_x / aspect)
    s.render.resolution_percentage = 100
    s.render.filepath = str(dest / (name + ".png"))
    bpy.ops.render.render(write_still=True)
    if save and not quick:
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=str(dest / (name + ".blend")), compress=True)


for label, names, spacing, height, night in [
    ("Lanterns of Japan", ["sakuraPaper", "festivalRed", "pagodaLamp", "andon", "ramen"], 2.61, 2, True),
    ("Craft and glass", ["oil", "victorian", "wallLantern", "candle", "crystal"], 2.51, 1.6, True),
    ("Timber entrances", ["fourPanel", "arched", "cottage", "modernGlass"], 8.6, 6.7, False),
    ("Security doors", ["vented", "service", "barred", "cell"], 7.42, 4.9, False),
]:
    reset()
    for i, name in enumerate(names):
        one(
            name,
            ((len(names) - 1) * 0.5 - i) * spacing,
            1.0 if name in ("festivalRed", "sakuraPaper", "ramen") else 0,
        )
    finish(
        label,
        (2, 32, height + 4),
        (0, 0, height),
        len(names) * spacing + 1,
        2.46 if night else 2.06,
        night,
        True,
    )
if quick:
    sys.exit(0)
reset()
one("paperRow")
finish("Festival row", (2, 25, 4), (0, 0, 1.7), 13.2, 3.17, True, True)
for group in ["Residence", "Cells", "Lights"]:
    for tier in ["high", "medium", "low", "slop", "auto"]:
        reset()
        folder = dest / group / tier
        load(folder / "World.glb")
        doc = json.loads((folder / "manifest.json").read_bytes())
        for row in doc["lighting"].get("localLights", []):
            x, y, z = row["at"]
            point((x, -z, y), row["color"], row["power"])
        x, h, w = {"Residence": (0, 7.3, 32), "Cells": (-2, 5, 55), "Lights": (0, 5, 25)}[group]
        if group == "Lights" and tier == "high":
            finish("Lights daylight", (3, 42, h + 4), (x, 0, h), w, 2)
            reset()
            load(folder / "World.glb")
            for row in doc["lighting"].get("localLights", []):
                a, b, c = row["at"]
                point((a, -c, b), row["color"], row["power"])
        finish(
            group + " " + tier,
            (3, 42, h + 4),
            (x, 0, h),
            w,
            2 if group != "Cells" else 2.76,
            group == "Lights",
            tier == "high",
        )
for name, file in paths.items():
    reset()
    data = one(name)
    for leaf in data["doors"]:
        x, y, z = leaf["pivot"]
        bpy.ops.object.empty_add(type="PLAIN_AXES", location=(x, -z, y))
        e = bpy.context.object
        e.name = leaf["prefix"] + "Pivot"
        for ob in list(bpy.context.scene.objects):
            if ob.type == "MESH" and ob.name.startswith(leaf["prefix"]):
                ob.parent = e
                ob.matrix_parent_inverse = e.matrix_world.inverted()
        mode = leaf["mode"]
        if mode != "sealed":
            home = e.location.copy()
            w, h = leaf["opening"]
            for frame, t in [(1, 0), (12, 0.5), (24, 1), (42, 1), (54, 0.5), (66, 0)]:
                e.location = home
                e.rotation_euler.z = 0
                if mode in ("swing", "pivot"):
                    e.rotation_euler.z = math.radians(leaf["angle"] * leaf["side"] * t)
                elif mode == "slide":
                    e.location.x -= leaf["side"] * leaf["travel"] * t
                elif mode == "lift":
                    e.location.z += (h + 0.13) * t
                elif mode == "roll":
                    e.location.z += t * (h + 0.25 + leaf["index"] * 0.045 - leaf["center"][1])
                elif mode == "fold":
                    from mathutils import Matrix

                    a = math.radians(leaf["side"] * 88 * t)
                    cx, cy, cz = leaf["center"]
                    new = Vector(
                        (-w / 2 + (cx + w / 2) * math.cos(a), -cz + w * 0.25 * math.sin(abs(a)), cy)
                    )
                    e.location = new - Matrix.Rotation(a, 3, "Z") @ (Vector((cx, -cz, cy)) - home)
                    e.rotation_euler.z = a
                e.keyframe_insert(data_path="location", frame=frame)
                e.keyframe_insert(data_path="rotation_euler", frame=frame)
            bpy.context.scene.frame_end = 66
            bpy.context.scene.frame_set(1)
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(file.with_suffix(".blend")), compress=True)
