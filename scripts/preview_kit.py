"""Blender background preview of one or more GLBs. Run only with --factory-startup -b."""

import argparse
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

if not bpy.app.background or "--factory-startup" not in sys.argv:
    raise SystemExit("Run in a separate factory-startup background Blender process.")
p = argparse.ArgumentParser(description=__doc__)
p.add_argument("out", type=Path)
p.add_argument("assets", type=Path, nargs="+")
p.add_argument("--angles", type=float, nargs="+", default=[-24, 66, 156, 246])
p.add_argument("--elevation", type=float, default=10.75)
p.add_argument("--zoom", type=float, default=1, help="increase to inspect a smaller central area")
p.add_argument("--grass-ground", action="store_true", help="preview on a dark green ground plane")
p.add_argument("--pixels", type=int, default=640)
a = p.parse_args(sys.argv[sys.argv.index("--") + 1 :])
a.out.mkdir(parents=True, exist_ok=True)
scene = bpy.context.scene
for ob in list(scene.objects):
    bpy.data.objects.remove(ob, do_unlink=True)
scene.render.engine = "CYCLES"
scene.cycles.samples = 7
scene.cycles.transparent_max_bounces = 44
scene.cycles.use_denoising = True
scene.render.resolution_x = scene.render.resolution_y = a.pixels
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.view_settings.view_transform = "Standard"
scene.world.use_nodes = True
sky = scene.world.node_tree.nodes.get("Background")
sky.inputs[0].default_value = (0.63, 0.75, 0.9, 1)
sky.inputs[1].default_value = 0.87
bpy.ops.object.light_add(type="SUN", rotation=(0.58, -0.48, -0.2))
bpy.context.object.data.energy = 2.1
bpy.context.object.data.angle = 0.18
bpy.ops.object.camera_add()
cam = scene.camera = bpy.context.object
cam.data.type = "ORTHO"
cam.data.clip_end = 5000
if a.grass_ground:
    bpy.ops.mesh.primitive_plane_add(size=100, location=(0, 0, 0))
    mat = bpy.data.materials.new("Grass ground")
    mat.use_nodes = True
    mat.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value = (
        0.036,
        0.076,
        0.014,
        1,
    )
    bpy.context.object.data.materials.append(mat)
for path in a.assets:
    before = set(scene.objects)
    bpy.ops.import_scene.gltf(filepath=str(path.resolve()))
    objects = set(scene.objects) - before
    bpy.context.view_layer.update()
    points = [o.matrix_world @ v.co for o in objects if o.type == "MESH" for v in o.data.vertices]
    hi, lo = (Vector(list(map(fn, zip(*points)))) for fn in (max, min))
    center = (hi + lo) / 2
    print(path.name, len(points), "dimensions", list(hi - lo))
    for angle in a.angles:
        output = a.out / f"{path.stem}_{angle:g}.png"
        if output.exists():
            raise FileExistsError(output)
        theta = math.radians(angle)
        ray = Vector(
            (math.sin(theta), math.cos(theta), math.tan(math.radians(a.elevation)))
        ).normalized()
        cam.location = center + ray * (hi - lo).length * 2
        rot = (-ray).to_track_quat("-Z", "Y")
        cam.rotation_euler = rot.to_euler()
        inverse = rot.inverted()
        cam.data.ortho_scale = 2.2 * max(
            max(abs(v.x), abs(v.y)) for v in (inverse @ (pt - center) for pt in points)
        )
        cam.data.ortho_scale /= a.zoom
        scene.render.filepath = str(output.resolve())
        bpy.ops.render.render(write_still=True)
    for ob in objects:
        bpy.data.objects.remove(ob, do_unlink=True)
