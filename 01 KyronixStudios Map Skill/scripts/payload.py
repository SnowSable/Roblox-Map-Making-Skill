"""Blender background builder for modular escort vehicles. Dimensions in studs."""

import argparse
import json
import math
import sys
from math import cos, pi, sin, tau
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

if not bpy.app.background or "--factory-startup" not in sys.argv:
    raise RuntimeError("Run in a new background Blender with --factory-startup")
p = argparse.ArgumentParser(description=__doc__)
p.add_argument("out", type=Path)
p.add_argument("--design", type=Path)
p.add_argument("--render", action="store_true")
p.add_argument("--width", type=int, default=900)
p.add_argument("--samples", type=int, default=12)
args = p.parse_args(sys.argv[sys.argv.index("--") + 1 :])
config = json.loads(args.design.read_text(encoding="utf-8-sig")) if args.design else {}
defaults = dict(
    scale=1,
    length=10.8,
    hover=0.28,
    cargo="flux",
    detail="hero",
    drive="hover",
    paint="FFAA12",
    accent="08F5FF",
    armor="293653",
    ceramic="F3D7A7",
)
if set(config) - set(defaults):
    raise ValueError("unknown design key")
cfg = {**defaults, **config}
S = cfg["scale"]
L = cfg["length"]
H = cfg["hover"]
if not (0.05 <= S <= 10 and 10 <= L <= 18 and 0.08 <= H <= 2):
    raise ValueError("invalid scale, length or hover height")
if (
    cfg["cargo"] not in ("flux", "freight", "beacon")
    or cfg["drive"] not in ("hover", "wheels")
    or cfg["detail"] not in ("hero", "game", "simple")
):
    raise ValueError("unrecognized variant")
hero = cfg["detail"] == "hero"
fine = cfg["detail"] != "simple"
wheels = cfg["drive"] == "wheels"
if wheels:
    H = 0.12
out = args.out.resolve()
out.mkdir(parents=True, exist_ok=False)
scene = bpy.context.scene
for obj in list(scene.objects):
    bpy.data.objects.remove(obj, do_unlink=True)


def rgb(h):
    if len(h) != 6:
        raise ValueError("use six hex digits")
    return tuple((int(h[i : i + 2], 16) / 255) ** 2.2 for i in (0, 2, 4))


def material(name, h, metal=0.26, rough=0.38, power=0, alpha=1):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    s = m.node_tree.nodes.get("Principled BSDF")
    color = (*rgb(h), 1)
    m.diffuse_color = color
    for key, value in [
        ("Base Color", color),
        ("Roughness", rough),
        ("Metallic", metal),
        ("Alpha", alpha),
        ("Emission Color", color),
        ("Emission Strength", power),
    ]:
        s.inputs[key].default_value = value
    return m


gold = material("Ochre", cfg["paint"], 0.37, 0.31)
navy = material("Chassis", cfg["armor"], 0.42)
ivory = material("Ceramic", cfg["ceramic"], 0.27, 0.32)
iron = material("Titanium", "707785", 0.83, 0.29)
dark = material("Rubber", "151927", 0.19, 0.51)
black = material("Vent", "080E18", 0.08, 0.57)
brass = material("Fastener", "CF9960", 0.75)
blue = material(
    "Cell",
    "".join(f"{int(int(cfg['accent'][i : i + 2], 16) * 0.46):02x}" for i in (0, 2, 4)),
    0.77,
    0.28,
    0.19,
)
aqua = material("Flux", cfg["accent"], 0.09, 0.21, 4)
shell = material("Glass", cfg["accent"], 0.44, 0.16, 0, 0.13)
white = material("Headlight", "FFE8AC", 0.11, 0.22, 5)
red = material("Tail", "FF2917", 0.22, 0.22, 4)
amber = material("Marker", "FF7506", 0.12, 0.21, 2.2)
group = "Hull"
parts = []


def link(name, m, verts, faces, bevel=0, smooth=False):
    data = bpy.data.meshes.new(name)
    data.from_pydata(verts, [], faces)
    bm = bmesh.new()
    bm.from_mesh(data)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(data)
    bm.free()
    data.materials.append(m)
    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)
    if smooth:
        for f in data.polygons:
            f.use_smooth = len(f.vertices) == 4
    if bevel:
        b = obj.modifiers.new("Paint radius", "BEVEL")
        b.width = bevel
        b.segments = 3 if hero and bevel >= 0.055 else 2 if fine and bevel >= 0.035 else 1
        b.limit_method = "ANGLE"
        b.angle_limit = 0.49
        b.harden_normals = True
        normal = obj.modifiers.new("Panel normals", "WEIGHTED_NORMAL")
        normal.keep_sharp = True
    parts.append((obj, group))
    return obj


def rings(name, m, rows, b=0, smooth=False, loop=False):
    n = len(rows[0])
    end = n * (len(rows) - 1)
    faces = [] if loop else [tuple(range(n)), tuple(range(end, end + n))]
    for j in range(len(rows) if loop else len(rows) - 1):
        a = j * n
        c = (j + 1) % len(rows) * n
        for i in range(n):
            faces.append((a + i, a + (i + 1) % n, c + (i + 1) % n, c + i))
    return link(name, m, sum(rows, []), faces, b, smooth)


def rect(x, y, z, w, d, c):
    a = w / 2
    t = d / 2
    if not c:
        return [(x + u, y + v, z) for u, v in [(-a, -t), (a, -t), (a, t), (-a, t)]]
    c = min(a * 0.92, t * 0.92, c)
    return [
        (x + u, y + v, z)
        for u, v in [
            (-a + c, -t),
            (a - c, -t),
            (a, -t + c),
            (a, t - c),
            (a - c, t),
            (-a + c, t),
            (-a, t - c),
            (-a, -t + c),
        ]
    ]


def panel(name, m, x, y, z, w, d, h, b=0.04, c=0, taper=0):
    return rings(
        name, m, [rect(x, y, z - h / 2, w, d, c), rect(x, y, z + h / 2, w - taper, d - taper, c)], b
    )


def cyl(name, m, x, y, z, r, d, axis=2, n=16, b=0.016, inner=0):
    def row(t, r):
        return [
            tuple(
                Vector((x, y, z))
                + Vector(
                    [
                        (r * cos(a), r * sin(a), t),
                        (r * cos(a), t, r * sin(a)),
                        (t, r * cos(a), r * sin(a)),
                    ][(2 - axis) % 3]
                )
            )
            for a in [tau * (i + 0.5) / n for i in range(n)]
        ]

    rows = [row(-d / 2, r), row(d / 2, r)]
    if inner:
        rows.extend([row(d / 2, inner), row(-d / 2, inner)])
    return rings(name, m, rows, b, n >= 16, bool(inner))


def bolt(x, y, z, axis=0):
    if fine:
        cyl("Socket", iron, x, y, z, 0.065, 0.048, axis, 8, 0.009)
    if hero:
        cyl("Hex", dark, x, y, z, 0.029, 0.055, axis, 6, 0)


def badge(name, m, y, pts):
    rings(name, m, [[(x, t, z) for x, z in pts] for t in (y - 0.013, y + 0.013)], 0.008)


front = -L / 2
panel("Keel", dark, 0, 0, 0.86, 5.38, L - 0.27, 0.86, 0.13, 0.66, 0.07)
panel("Body", navy, 0, 0, 1.55, 5.77, L, 1.54, 0.12, 0.58, 0.14)
panel("Deck lip", iron, 0, 0, 2.28, 5.56, L - 0.22, 0.15, 0.045, 0.49)
panel("Non-slip deck", dark, 0, 0, 2.35, 5.26, L - 0.39, 0.09, 0.028, 0.48)
panel("Nose", gold, 0, front + 1.18, 1.74, 5.88, 2.63, 1.36, 0.095, 0.53, 0.36)
panel("Impact rail", dark, 0, front + 0.36, 1.04, 5.97, 1.14, 0.54, 0.079, 0.4)
panel("Battery", navy, 0, -front - 0.32, 1.51, 5.75, 1, 1.61, 0.09, 0.32, 0.09)
badge(
    "Chevron",
    ivory,
    front - 0.095,
    [(-0.81, 2.15), (-0.43, 2.15), (0, 1.73), (0.43, 2.15), (0.81, 2.15), (0, 1.41)],
)
panel("Tow socket", dark, 0, -front + 0.19, 1.23, 0.93, 0.22, 0.77, 0.065)
cyl("Recovery ring", iron, 0, -front + 0.39, 1.12, 0.39, 0.14, 1, 24, 0.03, 0.258)
for s in (-1, 1):
    for x in (1.07, 2.25):
        bolt(s * x, front - 0.232, 1.05, 1)
    for t in (-1, 1):
        y = t * (L / 2 + 0.106)
        panel("Headlamp surround", dark, s * 1.75, y, 1.79, 1.31, 0.23, 0.65, 0.08)
        panel("Reflector", iron, s * 1.75, y + t * 0.105, 1.79, 1.12, 0.075, 0.49, 0.03)
        panel("Lens", red if t == 1 else white, s * 1.75, y + t * 0.146, 1.79, 1.0, 0.062, 0.386, 0.027)
    panel("Marker base", dark, s * 2.23, front + 0.48, 2.421, 0.38, 0.41, 0.095, 0.035)
    panel("Indicator", amber, s * 2.23, front + 0.48, 2.506, 0.3, 0.33, 0.139, 0.028, 0.055, 0.06)
    group = "Skirt"
    panel("Side skirt", navy, s * 2.82, 0, 1.56, 0.59, L - 3.73, 1.64, 0.085, 0.22, 0.14)
    panel("Inspection seal", dark, s * 3.109, 0, 1.55, 0.09, 2.17, 1.16, 0.031)
    panel("Service hatch", navy, s * 3.163, 0, 1.55, 0.084, 2.02, 1.036, 0.029)
    for t in (-1, 1):
        for h in (1.17, 1.92):
            bolt(s * 3.22, t * 0.84, h)
        if fine:
            for j in range(3):
                panel("Louvre", black, s * 3.116, t * 1.91, 1.47 + 0.23 * j, 0.042, 1.25, 0.144, 0.017)
                panel("Vent lip", iron, s * 3.14, t * 1.91, 1.55 + 0.23 * j, 0.04, 1.18, 0.033, 0.009)
        panel("Sill", ivory, s * 3.037, t * 1.94, 0.989, 0.24, 1.78, 0.53, 0.032, 0.095)
        for j in range(3):
            y = t * (1.49 + j * 0.423)
            rings(
                "Hazard",
                dark,
                [
                    [
                        (x, y + v, z)
                        for v, z in [(-0.19, 0.79), (0.012, 0.79), (0.19, 1.186), (-0.012, 1.186)]
                    ]
                    for x in (s * 3.152, s * 3.17)
                ],
                0.006,
            )
    for t in (-1, 1):
        group = ("L" if s < 0 else "R") + ("Aft" if t > 0 else "Fore")
        y = t * (L / 2 - 1.68)
        x = 3.055 * s
        panel("Fender", ivory, x * 0.946, y, 2.087, 1.25, 2.13, 0.51, 0.065, 0.22, 0.23)
        for offset in (-0.69, 0.69):
            bolt(3.518 * s, y + offset, 2.065)
            cyl("Boot", dark, x, y + offset * 0.72, 1.52, 0.223, 0.99, 2, 12)
            if fine:
                for i in range(5):
                    cyl(
                        "Damper",
                        iron,
                        x,
                        y + offset * 0.72,
                        1.33 + i * 0.112,
                        0.247,
                        0.061,
                        2,
                        12,
                        0.012,
                    )
        if wheels:
            cyl("Tire", dark, x, y, 0.91, 1.03, 1.07, 0, 32, 0.071)
            cyl("Alloy", iron, x + s * 0.516, y, 0.91, 0.72, 0.16, 0, 24, 0.033)
            cyl("Hub", navy, x + s * 0.59, y, 0.91, 0.6, 0.13, 0, 24, 0.027)
            cyl("Ring", aqua, x + s * 0.658, y, 0.91, 0.41, 0.03, 0, 24, 0.006, 0.33)
        else:
            for z, w, d, h, m, taper in [
                (0.19, 1.43, 2.22, 0.38, dark, -0.21),
                (0.382, 1.662, 2.458, 0.149, aqua, 0),
                (0.54, 1.74, 2.49, 0.24, dark, 0),
                (0.897, 1.85, 2.62, 0.57, ivory, 0.35),
                (1.208, 1.17, 1.93, 0.19, dark, 0),
            ]:
                panel("Lift module", m, x, y, z, w, d, h, 0.042, 0.31, taper)
            for offset in (-0.79, 0.79):
                bolt(3.944 * s, y + offset, 0.787)
        group = "Hull"
        panel("Grip", dark, 1.794 * s, y, 2.443, 0.864, 1.31, 0.21, 0.052, 0.128, 0.18)
        if fine:
            for i in range(5):
                panel("Tread", iron, 1.794 * s, y + (i - 2) * 0.176, 2.551, 0.54, 0.063, 0.016, 0.004)
if fine:
    for j in range(8):
        for t in (-1, 1):
            panel(
                "Deck groove", iron, 0, t * (L / 2 - 0.456 - j * 0.17), 2.414, 2.18, 0.086, 0.032, 0.009
            )
group = "Cargo"
C = 0.29
R = L / 2 - 2.22
Z = 3.64
if cfg["cargo"] == "flux":
    N = 48 if hero else 32 if fine else 16
    for r, length, m in [
        (1.116, 2 * R, navy),
        (1.149, 2 * R - 0.071, blue),
        (1.32, 2 * R - 0.04, shell),
    ]:
        cyl("Pressure vessel", m, 0, C, Z, r, length, 1, N, 0.022)
    if fine:
        for t in (-1, 1):
            for y in (t * 0.59 * R, t * 0.24 * R):
                cyl("Seam", blue, 0, C + y, Z, 1.329, 0.042, 1, N, 0.004, 1.304)
            panel("Runner", iron, t * 2.15, C, 2.414, 0.74, 2 * R - 1.6, 0.089, 0.029, 0.18)
            panel("Grip", dark, t * 2.15, C, 2.458, 0.57, 2 * R - 1.9, 0.047, 0.021, 0.15)
            for i in range(10):
                panel(
                    "Tread",
                    navy,
                    t * 2.15,
                    C + (i - 4.5) * (2 * R - 2.2) / 10,
                    2.49,
                    0.46,
                    0.091,
                    0.039,
                    0.015,
                )
    for j in range(10):
        a = tau * j / 10
        cyl("Conduit", aqua, 1.203 * cos(a), C, Z + 1.203 * sin(a), 0.058, 2 * R - 0.04, 1, 10, 0)
    for t in (-1, 1):
        y = C + t * (R - 0.29)
        cyl("Cuff", gold, 0, y, Z, 1.476, 0.711, 1, 16, 0.043, 1.205)
        cyl("Gasket", dark, 0, y + t * 0.364, Z, 1.27, 0.195, 1, N, 0.023)
        cyl("Cap", iron, 0, y + t * 0.468, Z, 1.104, 0.173, 1, N, 0.03)
        cyl("Disk", navy, 0, y + t * 0.561, Z, 0.986, 0.09, 1, N, 0.021)
        cyl("Halo", aqua, 0, y + t * 0.614, Z, 0.874, 0.05, 1, N, 0.014, 0.769)
        cyl("Hub", dark, 0, y + t * 0.618, Z, 0.696, 0.059, 1, N, 0.012)
        badge("Crystal", aqua, y + t * 0.674, [(0, Z + 0.46), (0.34, Z), (0, Z - 0.46), (-0.34, Z)])
        if fine:
            for j in range(12):
                a = tau * j / 12
                bolt(1.361 * cos(a), y + t * 0.363, Z + 1.361 * sin(a), 1)
    panel("Spine", ivory, 0, C, Z + 1.34, 1.288, R * 2 - 0.986, 0.24, 0.063, 0.18)
    for t in (-1, 1):
        panel("Inset", dark, 0, C + t * R * 0.43, Z + 1.454, 0.75, 1.17, 0.093, 0.032, 0.21)
        for j in range(4):
            panel(
                "Vent", iron, 0, C + t * R * 0.43 + 0.21 * (j - 1.5), Z + 1.51, 0.52, 0.052, 0.018, 0.005
            )
    for s in (-1, 1):
        for t in (-1, 1):
            x = 1.308 * s
            y = C + t * (R - 0.873)
            panel("Cradle", navy, x, y, 2.842, 1.09, 1.16, 1.28, 0.069, 0.112, 0.381)
            panel("Latch", dark, x + s * 0.532, y, 2.732, 0.434, 0.64, 0.68, 0.038)
            panel("Clamp", gold, x + s * 0.753, y, 2.691, 0.166, 0.445, 0.573, 0.038)
            bolt(x + s * 0.845, y, 2.71)
        panel("Rail", navy, s * 1.085, C, 2.591, 0.36, R * 2, 0.45, 0.048)
elif cfg["cargo"] == "freight":
    panel("Case", gold, 0, C, Z, 3.82, 2 * R, 2.64, 0.14, 0.27, 0.21)
    for t in (-1, 1):
        panel("Strap", navy, 0, C + t * 0.59 * R, Z, 3.94, 0.36, 2.76, 0.07)
        panel("Seal", aqua, t * 1.918, C, Z, 0.093, 2.14, 0.28, 0.04)
else:
    cyl("Pedestal", navy, 0, C, 2.75, 1.99, 0.75, 2, 24, 0.076)
    cyl("Emitter", gold, 0, C, 3.39, 1.42, 0.61, 2, 16, 0.08)
    cyl("Signal", aqua, 0, C, 4.61, 0.756, 1.98, 2, 24, 0.06)
    for j in range(5):
        cyl("Guard", dark, 0, C, 3.82 + j * 0.411, 0.89, 0.126, 2, 24, 0.029)


# Keep the modifiers and bolt meshes in the source. Export only evaluated, batched copies.
source = bpy.data.collections.new("Editable components")
scene.collection.children.link(source)
for ob, key in parts:
    source.objects.link(ob)
    scene.collection.objects.unlink(ob)
    ob.rotation_euler.z = pi
    ob.scale = (S,) * 3
    ob.location.z = H * S
bpy.context.view_layer.update()
deps = bpy.context.evaluated_depsgraph_get()
batches = {}
points = []
for ob, key in parts:
    current = ob.evaluated_get(deps)
    mesh = current.data
    mat = ob.data.materials[0]
    verts, faces, norms = batches.setdefault((key, mat), ([], [], []))
    idx = len(verts)
    verts.extend(tuple(current.matrix_world @ v.co) for v in mesh.vertices)
    faces.extend(tuple(idx + i for i in f.vertices) for f in mesh.polygons)
    norms.extend((-n.vector.x, -n.vector.y, n.vector.z) for n in mesh.corner_normals)
source.hide_viewport = True
source.hide_render = True
bpy.ops.object.select_all(action="DESELECT")
root = bpy.data.objects.new("Payload", None)
scene.collection.objects.link(root)
root.select_set(True)
counts = {}
for (key, m), (vertices, faces, normals) in batches.items():
    name = key + "_" + m.name
    data = bpy.data.meshes.new(name)
    data.from_pydata(vertices, [], faces)
    data.materials.append(m)
    data.polygons.foreach_set("use_smooth", [True] * len(faces))
    data.normals_split_custom_set(normals)
    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)
    obj.parent = root
    obj.select_set(True)
    counts[name] = len(data.loop_triangles)
    points.extend((x, z, -y) for x, y, z in vertices)
if max(counts.values()) > 19000:
    raise ValueError("split oversized material batch")
lo, hi = ([f(v) for v in zip(*points)] for f in (min, max))
size = [b - a for a, b in zip(lo, hi)]
info = dict(
    design=cfg,
    min=lo,
    max=hi,
    size=size,
    triangles=sum(counts.values()),
    batches=counts,
    pivot="ground center",
    forward="-Z",
    units="stud",
    collider=dict(center=[(a + b) / 2 for a, b in zip(lo, hi)], size=size),
)
(out / "payload.json").write_text(json.dumps(info, indent=2))
bpy.ops.export_scene.gltf(
    filepath=str(out / "Payload.glb"),
    export_format="GLB",
    use_selection=True,
    export_yup=True,
    export_animations=False,
    export_materials="EXPORT",
    export_normals=True,
)
print("PAYLOAD", size, info["triangles"])
# Studio rig is separate from the exported mesh.
stage = bpy.data.collections.new("Preview only")
scene.collection.children.link(stage)


def stageobj(ob):
    for coll in list(ob.users_collection):
        coll.objects.unlink(ob)
    stage.objects.link(ob)


bpy.ops.object.select_all(action="DESELECT")
bpy.ops.mesh.primitive_plane_add(size=500 * S, location=(0, 0, -0.008 * S))
ground = bpy.context.object
ground.data.materials.append(material("Stage", "1D2036", 0.24, 0.4))
stageobj(ground)


def vec(a):
    return Vector((-a[0], -a[1], a[2])) * S


def aim(ob, target):
    ob.rotation_euler = (vec(target) - ob.location).to_track_quat("-Z", "Y").to_euler()


for pos, power, color, rad in [
    ((5, -6, 12), 2600, (1, 0.84, 0.65), 7),
    ((-6, -6, 6), 1450, (0.58, 0.74, 1), 5),
    ((4, 8, 8), 3100, (0.38, 0.56, 1), 5),
    ((-6, 4, 8), 2600, (1, 0.53, 0.22), 4),
    ((0, -10, 3), 690, (1, 0.83, 0.67), 6),
]:
    bpy.ops.object.light_add(type="AREA", location=vec(pos))
    ob = bpy.context.object
    stageobj(ob)
    ob.data.energy = power * S * S * 0.58
    ob.data.color = color
    ob.data.shape = "DISK"
    ob.data.size = rad * S
    aim(ob, (0, 0, 2))
if not wheels:
    for t in (-1, 1):
        for s in (-1, 1):
            bpy.ops.object.light_add(
                type="POINT", location=vec((s * 3.04, t * (L / 2 - 1.68), H * 0.68))
            )
            ob = bpy.context.object
            stageobj(ob)
            ob.data.energy = 21 * S * S
            ob.data.color = rgb(cfg["accent"])
            ob.data.shadow_soft_size = 0.39 * S
scene.render.engine = "CYCLES"
scene.cycles.samples = args.samples
scene.cycles.use_denoising = True
scene.world.color = (0.052, 0.057, 0.105)
scene.view_settings.exposure = -0.45
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"
scene.render.resolution_x = args.width
scene.render.resolution_y = round(args.width * 0.68)
scene.render.resolution_percentage = 100
cameras = []
for key, pos, frame in [
    ("Front", (0, -42, 7.5), 10.2),
    ("Side", (55, 0, 6.83), L + 2),
    ("Rear", (14, 21, 9), L + 3),
    ("Hero", (17, -21, 8.1), L + 3.3),
]:
    bpy.ops.object.camera_add(location=vec(pos))
    ob = scene.camera = bpy.context.object
    ob.name = key
    stageobj(ob)
    aim(ob, (0, 0, 2.43))
    if key in ("Front", "Side"):
        ob.data.type = "ORTHO"
        ob.data.ortho_scale = frame * S
    else:
        ob.data.lens = 36 * math.dist(pos, (0, 0, 2.43)) / frame
    ob.data.clip_end = 1000
    scene.render.filepath = str(out / (key + ".png"))
    if args.render:
        bpy.ops.render.render(write_still=True)
stage.hide_viewport = True
bpy.ops.object.select_all(action="DESELECT")
root.select_set(True)
bpy.context.view_layer.objects.active = root
for area in bpy.context.screen.areas:
    if area.type == "VIEW_3D":
        area.spaces.active.region_3d.view_distance = 17 * S
        area.spaces.active.region_3d.view_location = (0, 0, 2.4 * S)
        area.spaces.active.shading.color_type = "MATERIAL"
bpy.ops.wm.save_as_mainfile(filepath=str(out / "Payload.blend"))
