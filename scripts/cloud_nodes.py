"""Blender world preview. The local bank uses a bounded noise volume, no visible shell."""

import bpy


def setup(scene, bg, root, cfg):
    tree = scene.world.node_tree
    tex = tree.nodes.new("ShaderNodeTexEnvironment")
    tex.image = bpy.data.images.load(str(root / "materials/Sky.png"))
    tex.image.pack()
    tree.links.new(tex.outputs["Color"], bg.inputs["Color"])
    if cfg["preset"] == "sunset" and not cfg.get("golden"):
        # A small visible solar disc and broad halo follow the Blender sun.
        import math

        nodes = tree.nodes
        v = nodes.new("ShaderNodeTexCoord")
        dot = nodes.new("ShaderNodeVectorMath")
        dot.operation = "DOT_PRODUCT"
        a, b = map(math.radians, (cfg["azimuth"], cfg["altitude"]))
        dot.inputs[1].default_value = (math.sin(a) * math.cos(b), -math.cos(a) * math.cos(b), math.sin(b))
        tree.links.new(v.outputs["Generated"], dot.inputs[0])
        pos = nodes.new("ShaderNodeMath")
        pos.operation = "MAXIMUM"
        pos.inputs[1].default_value = 0
        tree.links.new(dot.outputs["Value"], pos.inputs[0])
        previous = tex.outputs["Color"]
        for power, amount in [(32, 0.54), (380, 1.9), (15000, 18)]:
            curve = nodes.new("ShaderNodeMath")
            curve.operation = "POWER"
            tree.links.new(pos.outputs[0], curve.inputs[0])
            curve.inputs[1].default_value = power
            mix = nodes.new("ShaderNodeMixRGB")
            mix.blend_type = "ADD"
            tree.links.new(curve.outputs[0], mix.inputs[0])
            tree.links.new(previous, mix.inputs[1])
            mix.inputs[2].default_value = (amount, 0.76 * amount, 0.35 * amount, 1)
            previous = mix.outputs[0]
        tree.links.new(previous, bg.inputs["Color"])
    for index, bank in enumerate(cfg.get("banks", [])):
        x, y, z = bank["center"]
        w, h, d = bank["size"]
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x, -z, y))
        obj = bpy.context.object
        obj.name = "Rolling mist %02d" % index
        obj.scale = (w, d, h)
        mat = bpy.data.materials.new(obj.name)
        mat.use_nodes = True
        obj.data.materials.append(mat)
        nodes = mat.node_tree.nodes
        nodes.clear()

        def node(key):
            return nodes.new("ShaderNode" + key)

        link = mat.node_tree.links.new

        def math(op, a, b):
            n = node("Math")
            n.operation = op
            for socket, value in zip(n.inputs, [a, b]):
                if isinstance(value, (float, int)):
                    socket.default_value = value
                else:
                    link(value, socket)
            return n.outputs[0]

        p = node("TexCoord").outputs["Generated"]
        sep = node("SeparateXYZ")
        link(p, sep.inputs[0])
        transform = node("VectorMath")
        transform.operation = "MULTIPLY"
        link(p, transform.inputs[0])
        transform.inputs[1].default_value = (w / h, d / h, 1)
        noise = node("TexNoise")
        noise.inputs["Scale"].default_value = 3.8
        noise.inputs["Detail"].default_value = 6
        noise.inputs["Roughness"].default_value = 0.62
        noise.inputs["Distortion"].default_value = 0.39
        link(transform.outputs[0], noise.inputs["Vector"])
        mask = 1
        for i, ex in enumerate((8, 2, 2)):
            v = math("SUBTRACT", math("MULTIPLY", sep.outputs[i], 2), 1)
            mask = math("SUBTRACT", mask, math("POWER", math("ABSOLUTE", v, 0), ex))
        a = math("MULTIPLY", math("SUBTRACT", noise.outputs["Fac"], 0.59), 3.1)
        a = math("MAXIMUM", math("ADD", a, math("MULTIPLY", mask, 0.53)), 0)
        a = math("MULTIPLY", a, math("MAXIMUM", mask, 0))
        vol = node("VolumePrincipled")
        vol.inputs["Color"].default_value = (*bank.get("color", [0.97, 0.92, 0.83]), 1)
        vol.inputs["Anisotropy"].default_value = 0.18
        link(math("MULTIPLY", a, bank.get("density", 0.48) * 3), vol.inputs["Density"])
        link(vol.outputs[0], node("OutputMaterial").inputs["Volume"])
        for j, n in enumerate(nodes):
            n.location = (190 * (j // 5), -390 * (j % 5))
