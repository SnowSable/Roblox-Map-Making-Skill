"""Explicit directional light presets. Never inferred from quality or props."""

import math


def apply(brief, art, look):
    cfg = brief.get("lighting", {})
    preset = cfg.get("preset")
    if preset not in ("sunlitValley", "goldenStreet", "golden"):
        return
    high = art["features"].get("effects") == "high"
    flat = art["features"].get("effects") == "low"
    lane = preset == "goldenStreet"
    camera = brief["views"][0]
    x, _, z = [b - a for a, b in zip(camera["eye"], camera["target"])]
    angle = math.degrees(math.atan2(x, z)) + (4 if lane else 2)
    settings = dict(
        sun=6.9 if lane else 5.4,
        altitude=8 if lane else 14,
        azimuth=angle,
        sky=[0.52, 0.69, 1],
        sunColor=[1, 0.51, 0.19] if lane else [1, 0.73, 0.44],
        softness=1.65 if lane else 2.6,
        ambient=0.54 if lane else 0.77,
        clock=17.5 if lane else 17,
        exposure=0.18,
        haze=0,
    )
    settings.update(cfg)
    look.update(settings)
    if "clouds" in look:
        look["clouds"].update(altitude=look["altitude"], azimuth=look["azimuth"], golden=True)
    look["solar"] = dict(
        volume=cfg.get("mist", 0.00095 if lane else 0.00072)
        if high and brief.get("profile") != "low_mobile"
        else 0,
        halo=1 if high else 0.6 if not flat else 0.25,
        rays=0.16 if high else 0.06 if not flat else 0,
        bloom=0.29 if high else 0.13 if not flat else 0,
        shade=[0.39, 0.44, 0.56] if lane else [0.5, 0.55, 0.68],
        glare=1.6 if lane else 1.15,
    )
    if not 0 <= look["solar"]["volume"] <= 0.03:
        raise ValueError("use mist between 0 and .03")


def setup(scene, bg, sky, eye):
    import bpy

    cfg = sky["solar"]
    tree = scene.world.node_tree
    nodes = tree.nodes
    link = tree.links.new
    a, h = map(math.radians, (sky["azimuth"], sky["altitude"]))
    v = nodes.new("ShaderNodeTexCoord")
    dot = nodes.new("ShaderNodeVectorMath")
    dot.operation = "DOT_PRODUCT"
    dot.inputs[1].default_value = (math.sin(a) * math.cos(h), -math.cos(a) * math.cos(h), math.sin(h))
    link(v.outputs["Generated"], dot.inputs[0])
    pos = nodes.new("ShaderNodeMath")
    pos.operation = "MAXIMUM"
    pos.inputs[1].default_value = 0
    link(dot.outputs["Value"], pos.inputs[0])
    previous = bg.inputs[0].links[0].from_socket if bg.inputs[0].links else None
    base = nodes.new("ShaderNodeRGB")
    base.outputs[0].default_value = (*sky["sky"], 1)
    for power, amount in [(9, 0.65), (45, 3.5), (240, 13.0), (2300, 39), (17000, 175)]:
        curve = nodes.new("ShaderNodeMath")
        curve.operation = "POWER"
        link(pos.outputs[0], curve.inputs[0])
        curve.inputs[1].default_value = power
        mix = nodes.new("ShaderNodeMixRGB")
        mix.blend_type = "ADD"
        link(curve.outputs[0], mix.inputs[0])
        link(previous or base.outputs[0], mix.inputs[1])
        val = amount * cfg["halo"]
        mix.inputs[2].default_value = (val, val * 0.695, val * 0.32, 1)
        previous = mix.outputs[0]
    # Expose the disc to the camera and glossy reflections without doubling the sun's diffuse energy.
    path = nodes.new("ShaderNodeLightPath")
    combine = nodes.new("ShaderNodeMath")
    combine.operation = "MAXIMUM"
    link(path.outputs["Is Camera Ray"], combine.inputs[0])
    link(path.outputs["Is Glossy Ray"], combine.inputs[1])
    blend = nodes.new("ShaderNodeMixRGB")
    link(combine.outputs[0], blend.inputs[0])
    link(base.outputs[0], blend.inputs[1])
    link(previous, blend.inputs[2])
    link(blend.outputs[0], bg.inputs[0])
    if cfg["volume"]:
        bpy.ops.mesh.primitive_cube_add(location=(eye[0], -eye[2], 26), scale=(220, 220, 64))
        cube = bpy.context.object
        cube.name = "Preview only - sunlit air"
        cube.display_type = "WIRE"
        mat = bpy.data.materials.new("Forward scattering mist")
        mat.use_nodes = True
        tree = mat.node_tree
        tree.nodes.remove(tree.nodes.get("Principled BSDF"))
        vol = tree.nodes.new("ShaderNodeVolumeScatter")
        vol.inputs["Density"].default_value = cfg["volume"]
        vol.inputs["Anisotropy"].default_value = 0.77
        vol.inputs["Color"].default_value = (1, 0.9, 0.79, 1)
        tree.links.new(vol.outputs[0], tree.nodes.get("Material Output").inputs["Volume"])
        cube.data.materials.append(mat)
        scene.cycles.volume_bounces = 2
