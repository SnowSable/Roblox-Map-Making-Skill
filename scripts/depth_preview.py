"""Blender --background --python depth_preview.py -- <depth_library output> [quick]"""

from pathlib import Path
import bpy, sys, math, json
from mathutils import Vector

root = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
quick = "quick" in sys.argv
out = root / "Depth Studies"


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def load(file, x=0, y=0):
    bpy.ops.object.select_all(action="DESELECT")
    bpy.ops.import_scene.gltf(filepath=str(file))
    for obj in bpy.context.selected_objects:
        if not obj.parent:
            obj.location += Vector((x, y, 0))


def studio(plane=True):
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.samples = 5 if quick else 12
    s.cycles.use_denoising = True
    s.cycles.transparent_max_bounces = 24
    s.world = bpy.data.worlds.new("Cool daylight")
    s.world.use_nodes = True
    bg = s.world.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (0.56, 0.71, 0.97, 1)
    bg.inputs[1].default_value = 0.76
    if plane:
        bpy.ops.mesh.primitive_plane_add(size=180, location=(0, 0, -0.02))
        mat = bpy.data.materials.new("Limestone")
        mat.diffuse_color = (0.32, 0.315, 0.295, 1)
        bpy.context.object.data.materials.append(mat)
    bpy.ops.object.light_add(type="SUN")
    sun = bpy.context.object
    sun.rotation_euler = (math.radians(-42), 0.47, -0.28)
    sun.data.energy = 3.8
    sun.data.angle = 0.16
    sun.data.color = (1, 0.87, 0.67)
    bpy.ops.object.camera_add()
    s.camera = bpy.context.object
    return s, sun, bg


def view(s, eye, target, span, name, aspect=2, wide=1100, perspective=False):
    cam = s.camera
    cam.location = eye
    cam.rotation_euler = (Vector(target) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
    cam.data.type = "PERSP" if perspective else "ORTHO"
    cam.data.ortho_scale = span
    cam.data.lens = span
    s.render.resolution_x = wide
    s.render.resolution_y = round(wide / aspect)
    s.render.resolution_percentage = 75 if quick else 100
    s.render.filepath = str(out / (name + ".png"))
    bpy.ops.render.render(write_still=True)


def save(p):
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(p), compress=True, check_existing=False)


reset()
for j, n in enumerate(("boxwood", "broadleaf", "conifer", "wild", "woodland", "juniper", "hedge")):
    load(
        root / "Bushes" / "Models" / (n + "_high.glb"),
        (5.6 - j * 3.7) if j < 4 else (4.8 - (j - 4) * 5.35),
        2 if j < 4 else -3,
    )
s, _, _ = studio()
view(s, (3, 24, 14), (0, 0, 1), 18, "Shrub gallery", 2.04, 1280)
if not quick:
    save(root / "Bushes" / "Shrub gallery.blend")
reset()
for j, file in enumerate(("Curtains/linen_house", "Blinds/venetian_bedroom", "Curtains/draped_shop")):
    load(root / "Windows" / "Depth" / (file + ".glb"), (1 - j) * 12)
s, _, _ = studio()
view(s, (6, 40, 12), (0, 0, 6), 39, "Window gallery", 2.42, 1440)
if not quick:
    view(s, (0, 19, 5.5), (0, 0, 5.5), 12, "Arch detail", 0.73, 720)
    save(root / "Windows" / "Depth" / "Window gallery.blend")
    view(s, (16, 10, 5), (12, 0, 4), 43, "Curtain detail", 1.25, 820, True)
    view(s, (4, 10, 5), (0, 0, 4), 43, "Blind detail", 1.25, 820, True)
if not quick:
    reset()
    for j, pattern in enumerate(["fan", "sunburst", "grid", "plain"]):
        load(
            root / "Windows" / "Depth" / "Architectural Frames" / ("fanlight_" + pattern + ".glb"),
            (1.5 - j) * 12,
        )
    s, _, _ = studio()
    view(s, (0, 40, 6), (0, 0, 6), 48, "Fanlights", 4, 1600)
for tier in ["high"] if quick else ["high", "medium", "low", "slop", "auto"]:
    reset()
    load(out / tier / "World.glb")
    s, sun, bg = studio(False)
    view(s, (-2, 59, 16), (-5, 0, 7), 29, tier + " street", 2.55, 1340, True)
    if tier == "high" and not quick:
        for light in json.loads((out / tier / "manifest.json").read_text())["lighting"].get(
            "localLights", []
        ):
            x, y, z = light["at"]
            bpy.ops.object.light_add(type="POINT", location=(x, -z, y))
            lamp = bpy.context.object
            lamp.data.color = (1, 0.53, 0.23)
            lamp.data.energy = 220
            lamp.data.shadow_soft_size = 0.55
        save(out / "Street.blend")
        bg.inputs[1].default_value = 0.095
        sun.data.energy = 0.33
        sun.data.color = (0.38, 0.51, 1)
        view(s, (-2, 59, 16), (-5, 0, 7), 29, "Night street", 2.55, 1340, True)
if not quick:
    for rel in json.loads((out / "studies.json").read_text()):
        p = root / rel
        if p.parent.name == "Models" and not p.stem.endswith("_high"):
            continue
        reset()
        load(p)
        save(p.with_suffix(".blend"))
