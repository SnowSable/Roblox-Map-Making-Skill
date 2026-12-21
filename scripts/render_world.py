"""Headless Blender renderer for declared horizontal-FOV match cameras."""

import argparse
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

if not bpy.app.background or "--factory-startup" not in sys.argv:
    raise RuntimeError("use factory-startup background Blender")
p = argparse.ArgumentParser()
p.add_argument("folder", type=Path)
p.add_argument("--width", type=int, default=720)
p.add_argument("--samples", type=int, default=5)
args = p.parse_args(sys.argv[sys.argv.index("--") + 1 :])
root = args.folder.resolve()
manifest = json.loads((root / "manifest.json").read_text(encoding="utf8"))
dst = root / "renders"
dst.mkdir()
scene = bpy.context.scene
for obj in list(scene.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
bpy.ops.import_scene.gltf(filepath=str(root / "World.glb"))


def vec(p):
    return Vector((p[0], -p[2], p[1]))


if manifest.get("escort") and (root / "Payload.glb").exists():
    bpy.ops.import_scene.gltf(filepath=str(root / "Payload.glb"))
    truck = bpy.data.objects["Payload"]
    poses = manifest["escort"]["poses"]
    truck.location = vec(poses[0]["point"])
    truck.rotation_euler.z = math.radians(poses[0]["yaw"])
scene.render.engine = "CYCLES"
scene.cycles.samples = args.samples
scene.cycles.use_denoising = True
scene.cycles.transparent_max_bounces = 36
scene.cycles.max_bounces = 4
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.view_settings.view_transform = "Standard" if manifest["art"]["features"].get("quality") in ("slop","studslop") else "AgX"
sky = manifest["lighting"]
scene.view_settings.exposure = sky.get("exposure", 0)
scene.world.use_nodes = True
bg = scene.world.node_tree.nodes.get("Background")
bg.inputs[0].default_value = (*sky["sky"], 1)
bg.inputs[1].default_value = sky["ambient"]
if sky.get("galaxy"):
    tree=scene.world.node_tree
    tex=tree.nodes.new("ShaderNodeTexEnvironment")
    tex.image=bpy.data.images.load(str(root/"Galaxy"/"Panorama.png"))
    sky_bg=tree.nodes.new("ShaderNodeBackground")
    sky_bg.inputs[1].default_value=1.42
    mix=tree.nodes.new("ShaderNodeMixShader")
    rays=tree.nodes.new("ShaderNodeLightPath")
    tree.links.new(tex.outputs[0],sky_bg.inputs[0])
    tree.links.new(rays.outputs["Is Camera Ray"],mix.inputs[0])
    tree.links.new(bg.outputs[0],mix.inputs[1])
    tree.links.new(sky_bg.outputs[0],mix.inputs[2])
    tree.links.new(mix.outputs[0],tree.nodes.get("World Output").inputs["Surface"])
if sky.get("clouds"):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import cloud_nodes

    cloud_nodes.setup(scene, bg, root, sky["clouds"])
    if sky["clouds"].get("banks"):
        scene.cycles.volume_bounces = 2
if sky.get("solar"):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import daylight
    daylight.setup(scene,bg,sky,manifest["views"][0]["eye"])
bpy.ops.object.light_add(type="SUN")
sun = bpy.context.object
sun.data.energy = sky["sun"]
sun.data.color = sky.get("sunColor", [1, 0.89, 0.72])
sun.data.angle = math.radians(sky.get("softness", 8))
sun.rotation_euler = (math.radians(90 - sky["altitude"]), 0, math.radians(sky["azimuth"]))
if sky.get("haze", 0) > 0:
    nodes = scene.world.node_tree.nodes
    fog = nodes.new("ShaderNodeVolumeScatter")
    fog.inputs["Density"].default_value = sky["haze"]
    scene.world.node_tree.links.new(fog.outputs[0], nodes.get("World Output").inputs["Volume"])
for material in bpy.data.materials:
    if not material.node_tree:
        continue
    shader = material.node_tree.nodes.get("Principled BSDF")
    if shader and sky.get("galaxy") and any(tag in material.name for tag in ("Pulse","StarFalls","OrbSun")):
        shader.inputs["Emission Strength"].default_value=3.1
    if shader and material.name.startswith("Glow"):
        shader.inputs["Emission Color"].default_value = (
            (1, 0.085, 0.022, 1) if manifest["art"]["features"]["mood"] == "evil" else (1, 0.44, 0.125, 1)
        )
        shader.inputs["Emission Strength"].default_value = 4
    if shader and material.name.startswith("Water") and manifest["art"]["features"]["water"] != "low":
        tree = material.node_tree
        noise = tree.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 80
        noise.inputs["Detail"].default_value = 3
        bump = tree.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = sky.get("ripples", 0.19)
        bump.inputs["Distance"].default_value = 0.14
        tree.links.new(noise.outputs["Fac"], bump.inputs["Height"])
        tree.links.new(bump.outputs["Normal"], shader.inputs["Normal"])
light_limit = manifest.get("limits", {}).get("lights", 12)
local_lights = 0
for lamp in sky.get("localLights", [])[:light_limit]:
    bpy.ops.object.light_add(type="POINT", location=vec(lamp["at"]))
    bulb = bpy.context.object.data
    bulb.energy = lamp.get("power", 250)
    bulb.color = lamp.get("color", [1, 0.77, 0.38])
    bulb.shadow_soft_size = lamp.get("radius", 1)
    local_lights += 1
for r in manifest["instances"]:
    if local_lights >= light_limit:
        break
    kind = manifest["catalog"][r["asset"]]["kind"]
    recipe = manifest["catalog"][r["asset"]]["recipe"]
    if kind == "building" and recipe.get("lit"):
        angle = math.radians(r["yaw"])
        d = recipe.get("depth", 20) * r["scale"] * 0.38
        bpy.ops.object.light_add(
            type="POINT", location=vec(r["base"]) + vec((d * math.sin(angle), 6, d * math.cos(angle)))
        )
        local_lights += 1
        light = bpy.context.object.data
        light.energy = sky.get("lampPower", 140) * 9
        light.color = (1, 0.61, 0.28)
        light.shadow_soft_size = 2
    if not any(t["owner"]==r["id"] for t in manifest.get("fixtures",[])) and kind in (
        "lamp",
        "lantern",
        "stoneLantern",
        "paperLantern",
        "temple",
        "pavilion",
        "pagoda",
        "torii",
        "oniGate",
    ):
        bpy.ops.object.light_add(type="POINT", location=vec(r["base"]) + Vector((0, 0, 7 * r["scale"])))
        local_lights += 1
        light = bpy.context.object.data
        light.color = (
            (1, 0.082, 0.025) if manifest["art"]["features"]["mood"] == "evil" else (1, 0.54, 0.23)
        )
        light.energy = sky.get("lampPower", 140) * (
            5 if kind in ("temple", "oniGate", "torii", "pagoda") else 1
        )
        light.shadow_soft_size = 2
        bpy.context.object.location += Vector((0, -2, 0))
for view in manifest["views"]:
    if not view["id"].isascii() or not view["id"].replace("-", "").replace("_", "").isalnum():
        raise ValueError("invalid camera name")
    bpy.ops.object.camera_add(location=vec(view["eye"]))
    camera = scene.camera = bpy.context.object
    camera.name = view["id"]
    camera.rotation_euler = (vec(view["target"]) - camera.location).to_track_quat("-Z", "Y").to_euler()
    camera.data.sensor_fit = "HORIZONTAL"
    camera.data.lens = camera.data.sensor_width / (2 * math.tan(math.radians(view.get("fov", 60)) * 0.5))
    camera.data.clip_end = 10000
    scene.render.resolution_x = args.width
    scene.render.resolution_y = max(16, round(args.width / view.get("aspect", 16 / 9)))
    scene.render.filepath = str(dst / (view["id"] + ".png"))
    bpy.ops.render.render(write_still=True)
scene.render.filepath="//renders/"
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(root / "World.blend"),compress=True)
