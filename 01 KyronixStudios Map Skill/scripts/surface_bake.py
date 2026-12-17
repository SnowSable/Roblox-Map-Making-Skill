"""Unique atlas for moving and rigid surfaces, procedural channels and optional Cycles detail transfer."""

import math
import struct
import zlib

import bmesh
import bpy
import numpy as np


def select(obs):
    bpy.ops.object.select_all(action="DESELECT")
    for ob in obs:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]


def unwrap(obs, method, pad, angle=59):
    select(obs)
    if method != "smart":
        for ob in obs:
            bm = bmesh.new()
            bm.from_mesh(ob.data)
            for edge in bm.edges:
                edge.seam = not edge.is_manifold or edge.calc_face_angle() > math.radians(53)
            # Each closed smooth shell needs relief cuts. Mark back-facing meridians on curved strips.
            for edge in bm.edges:
                if len(edge.link_faces) == 2:
                    a, b = edge.link_faces
                    if a.normal.x * b.normal.x <= 0 and max(a.normal.y, b.normal.y) < -0.3:
                        edge.seam = True
            bm.to_mesh(ob.data)
            bm.free()
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    if method == "smart":
        bpy.ops.uv.smart_project(
            angle_limit=math.radians(angle), island_margin=0.001, correct_aspect=True
        )
    else:
        bpy.ops.uv.unwrap(
            method={"angle": "ANGLE_BASED", "conformal": "CONFORMAL"}[method], margin=0.002
        )
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(rotate=True, margin_method="FRACTION", margin=pad, shape_method="AABB")
    bpy.ops.object.mode_set(mode="OBJECT")


def png(path, arr):
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)

    a = (np.clip(arr, 0, 1) * 255 + 0.5).astype(np.uint8)
    header = struct.pack(
        ">2I5B", a.shape[1], a.shape[0], 8, 0 if a.ndim == 2 else 2 if a.shape[2] == 3 else 6, 0, 0, 0
    )
    path.write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(b"".join(b"\0" + row.tobytes() for row in a[::-1]), 4))
        + chunk(b"IEND", b"")
    )


def atlas(obs, recipes, size, dst, padding):
    # Rasterize evaluated faces in their shared UV space. Sample wear and grain in object coordinates.
    N = size
    mids = np.full((N, N), -1, dtype=np.int32)
    pos = np.zeros((N, N, 3), np.float32)
    curve = np.zeros((N, N), np.float32)
    stats = dict(uvDegenerate=0, subPixel=0, overlapPixels=0, outOfRange=0)
    density = []
    ratios = []
    for ob in obs:
        mesh = ob.data
        uv = mesh.uv_layers.active.data
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bm.verts.ensure_lookup_table()
        bends = np.array(
            [max([abs(e.calc_face_angle(0)) for e in v.link_edges] + [0]) / math.pi for v in bm.verts],
            np.float32,
        )
        bm.free()
        for tri in mesh.loop_triangles:
            points = np.array([mesh.vertices[i].co[:] for i in tri.vertices])
            coords = np.array([uv[i].uv[:] for i in tri.loops]) * N
            if coords.min() < -0.01 or coords.max() > N + 0.01:
                stats["outOfRange"] += 1
            (u, v), (a, b), (c, d) = coords
            a -= u
            b -= v
            c -= u
            d -= v
            det = a * d - b * c
            if abs(det) < 1e-7 or tri.area < 1e-12:
                stats["uvDegenerate"] += 1
                continue
            density.append(math.sqrt(abs(det) * 0.5 / tri.area))
            A, B = points[1] - points[0], points[2] - points[0]
            dx = (A * d - B * b) / det
            dy = (B * a - A * c) / det
            f = (dx @ dx + dy @ dy) * abs(det) / (4 * tri.area)
            ratios.append(float(f + math.sqrt(max(0, f * f - 1))))
            x0, y0 = np.maximum(np.floor(coords.min(0)).astype(int), 0)
            x1, y1 = np.minimum(np.ceil(coords.max(0)).astype(int), N)
            yp, xp = np.mgrid[y0:y1, x0:x1]
            s = ((xp + 0.5 - u) * d - (yp + 0.5 - v) * c) / det
            t = ((yp + 0.5 - v) * a - (xp + 0.5 - u) * b) / det
            use = (s >= 0) & (t >= 0) & (s + t <= 1)
            if not np.any(use):
                stats["subPixel"] += 1
                continue
            idx = yp[use], xp[use]
            s = s[use]
            t = t[use]
            stats["overlapPixels"] += int(
                np.sum((mids[idx] >= 0) & (s > 1e-5) & (t > 1e-5) & (s + t < 0.99999))
            )
            mids[idx] = tri.material_index
            pos[idx] = points[0] + s[:, None] * A + t[:, None] * B
            q, r, l = bends[list(tri.vertices)]
            curve[idx] = q + (r - q) * s + (l - q) * t
    if not density:
        raise ValueError("no usable UVs")
    stats.update(
        coverage=float((mids >= 0).mean()),
        texelsPerStud=[float(x) for x in np.percentile(density, [5, 50, 95])],
        p95Stretch=float(np.percentile(ratios, 95)),
    )
    # Dilate attributes into gutters to protect islands under minification.
    for i in range(padding):
        mask = mids < 0
        yy, xx = np.where(mask)
        for a, b in [(0, 1), (0, -1), (1, 0), (-1, 0)]:
            y = (yy + a).clip(0, N - 1)
            x = (xx + b).clip(0, N - 1)
            use = (mids[y, x] >= 0) & ~mask[y, x]
            dest = (yy[use], xx[use])
            src = (y[use], x[use])
            mids[dest] = mids[src]
            pos[dest] = pos[src]
            curve[dest] = curve[src]
    base = np.zeros_like(pos)
    metal = np.zeros_like(curve)
    rough = np.full_like(curve, 0.75)
    height = np.full_like(curve, 0.5)
    emit = np.zeros_like(pos)
    opacity = np.ones_like(curve)
    rng = np.random.default_rng(716)
    for i, p in enumerate(recipes):
        area = mids == i
        if not area.any():
            continue
        x, y, z = pos[area].T
        key = p.get("surface", "paint")
        color = np.array([int(p["color"][j : j + 2], 16) / 255 for j in (0, 2, 4)])
        noise = rng.standard_normal(x.shape).astype(np.float32)
        wave = np.sin(x * 3.4 + np.sin(2 * y) + z) * np.cos(z * 7.5 - y * 2)
        fiber = np.sin(35 * (x if p.get("grain") == "vertical" else z + y * 0.3) + wave * 3)
        if key == "wood":
            grain = 0.09 * fiber + 0.11 * wave + 0.017 * noise
        elif key == "stone":
            grain = 0.105 * wave + 0.054 * noise
        elif key == "fabric":
            grain = 0.047 * (np.cos(66 * x) + np.sin(68 * z)) + 0.03 * noise
        elif key == "flat":
            grain = np.zeros_like(x)
        else:
            grain = 0.014 * wave + 0.009 * noise
        wear = np.clip((curve[area] * 1.75 + noise * 0.13 + wave * 0.4 - 0.32) * p.get("wear", 0), 0, 1)
        base[area] = color * (1 + grain[:, None]) * (1 - wear[:, None]) + wear[:, None] * np.array(
            [0.61, 0.55, 0.49]
        )
        rough[area] = p.get("roughness", 0.35 if key == "metal" else 0.68) + grain + 0.15 * wear
        metal[area] = p.get("metal", 1 if key == "metal" else 0)
        height[area] += 0.6 * grain - 0.08 * wear
        opacity[area] = p.get("alpha", 1)
        if p.get("glow", 0) > 0:
            emit[area] = color
    yy, xx = np.mgrid[:N, :N]
    grid = (xx // max(2, N // 24) + yy // max(2, N // 24)) % 2
    checker = np.where(
        (mids >= 0)[:, :, None], 0.18 + grid[:, :, None] * 0.65, np.array([0.08, 0.12, 0.18])
    )
    orm = np.stack((np.ones_like(rough), rough, metal), axis=2)
    for name, arr in [
        ("color", np.dstack([base, opacity]) if np.min(opacity) < 1 else base),
        ("metalness", metal),
        ("roughness", rough),
        ("orm", orm),
        ("emissive", emit),
        ("curvature", curve),
        ("height", height),
        ("opacity", opacity),
        ("checker", checker),
    ]:
        png(dst / (name + ".png"), arr)
    return stats


def material(dst, kind, glow):
    mat = bpy.data.materials.new("Atlas_" + kind)
    mat.use_nodes = True
    tree = mat.node_tree
    s = tree.nodes.get("Principled BSDF")

    def image(key, color=False):
        node = tree.nodes.new("ShaderNodeTexImage")
        node.image = bpy.data.images.load(str(dst / (key + ".png")), check_existing=True)
        node.image.colorspace_settings.name = "sRGB" if color else "Non-Color"
        return node

    def link(a, i, b, j):
        tree.links.new(a.outputs[i], b.inputs[j])

    tex = image("color", True)
    link(tex, 0, s, "Base Color")
    if kind == "glass":
        link(tex, 1, s, "Alpha")
    orm = image("orm")
    split = tree.nodes.new("ShaderNodeSeparateColor")
    link(orm, 0, split, 0)
    link(split, 1, s, "Roughness")
    link(split, 2, s, "Metallic")
    if glow:
        link(image("emissive", True), 0, s, "Emission Color")
        s.inputs["Emission Strength"].default_value = glow
    if (dst / "ao.png").exists():
        # The glTF exporter recognizes a named occlusion input on this node group.
        group = bpy.data.node_groups.get("glTF Material Output")
        if not group:
            group = bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree")
            group.interface.new_socket(name="Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
        output = tree.nodes.new("ShaderNodeGroup")
        output.node_tree = group
        link(image("ao"), 0, output, "Occlusion")
    if (dst / "normal.png").exists():
        norm = tree.nodes.new("ShaderNodeNormalMap")
        link(image("normal"), 0, norm, "Color")
        link(norm, 0, s, "Normal")
    return mat


def bake(obs, masters, size, dst, pad, cage):
    """Transfer geometric detail from high to active low mesh. Bake per group in one atlas."""
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 4
    scene.render.bake.use_clear = False
    scene.render.bake.margin = pad
    scene.render.bake.use_selected_to_active = True
    scene.render.bake.cage_extrusion = cage
    scene.render.bake.max_ray_distance = cage * 3
    scene.render.bake.normal_g = "POS_Y"
    for kind in ("NORMAL", "AO"):
        target = bpy.data.images.new(kind, size, size, alpha=False, is_data=True)
        target.generated_color = (0.5, 0.5, 1, 1) if kind == "NORMAL" else (1, 1, 1, 1)
        for ob in obs:
            mat = bpy.data.materials.new("BakeTarget")
            mat.use_nodes = True
            node = mat.node_tree.nodes.new("ShaderNodeTexImage")
            node.image = target
            mat.node_tree.nodes.active = node
            ob.data.materials.clear()
            ob.data.materials.append(mat)
            select([ob, *masters[ob.name]])
            bpy.ops.object.bake(
                type=kind,
                use_selected_to_active=True,
                use_clear=False,
                margin=pad,
                cage_extrusion=cage,
                max_ray_distance=cage * 3,
            )
        target.filepath_raw = str(dst / (kind.lower() + ".png"))
        target.file_format = "PNG"
        target.save()
    scene.render.bake.use_selected_to_active = False
