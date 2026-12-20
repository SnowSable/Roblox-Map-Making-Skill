"""Reference-driven asset construction. Run with blender -b --factory-startup --python-exit-code 1."""

import argparse
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

if not bpy.app.background or "--factory-startup" not in sys.argv:
    raise RuntimeError("Requires an isolated factory background Blender")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import forms as F
import surface_bake as surf
from performance import PROFILES, glb, profile

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("design", type=Path)
p.add_argument("out", type=Path)
p.add_argument("--profile", choices=PROFILES)
p.add_argument("--lod", choices=("near", "mid", "far"), default="near")
p.add_argument("--bake", action="store_true")
p.add_argument("--render", action="store_true")
p.add_argument("--width", type=int, default=760)
p.add_argument("--samples", type=int, default=6)
p.add_argument("--strict", action="store_true")
args = p.parse_args(sys.argv[sys.argv.index("--") + 1 :])
import map_vault

args.design = Path(map_vault.resolve(str(args.design).replace(chr(92), "/")))
spec = json.loads(args.design.read_text(encoding="utf-8-sig"))
target = args.profile or spec.get("profile", "desktop")
limits = profile(target)
root = args.out.resolve()
root.mkdir(exist_ok=False, parents=True)
maps = root / "maps"
maps.mkdir()
size = min(spec.get("textureSize", 1024), limits["texture"])
if size not in (128, 256, 512, 1024, 2048):
    raise ValueError("choose a power of two from 128 to 2048")


def save(name, data):
    (root / name).write_text(json.dumps(data, indent=2, allow_nan=False), encoding="utf8")


def collection(name):
    c = bpy.data.collections.new(name)
    scene.collection.children.link(c)
    return c


def world(v):
    return [v.x, v.z, -v.y]


scene = bpy.context.scene
for ob in list(scene.objects):
    bpy.data.objects.remove(ob, do_unlink=True)
masters = collection("Editable masters")
temp = collection("Construction")
output = collection("Game meshes")
colors = spec["materials"]
names = list(colors)
mats = []
for name, d in colors.items():
    m = bpy.data.materials.new(F.valid(name))
    m.diffuse_color = tuple((int(d["color"][j : j + 2], 16) / 255) ** 2.2 for j in (0, 2, 4)) + (
        d.get("alpha", 1),
    )
    mats.append(m)
parts = list(F.expand(spec["parts"]))
if not parts:
    raise ValueError("empty design")
moving = spec.get("motions", {})
if "Static" in moving:
    raise ValueError("Static is reserved for rigid parts")
highs = {}
lows = {}
groups = {}
for item in parts:
    key = item["id"]
    mat = mats[names.index(item["material"])]
    highs[key] = F.piece(item, masters, mat, True)
    if not item.get("bakeOnly"):
        lod = {"near": 1, "mid": 0.74, "far": 0.47}[args.lod]
        if (
            item["shape"] in ("sweep", "lathe", "torus", "sphere", "tube", "cylinder", "cloth")
            and not item.get("faceted")
            and not item.get("critical")
        ):
            lod *= dict(low_mobile=0.68, mobile=0.84).get(target, 1)
        else:
            lod = 1
        lows[key] = F.piece(item, temp, mat, False, lod)
    group = F.valid(item.get("group", "Static"))
    if group != "Static" and group not in moving and not item.get("independent"):
        raise ValueError("mark independent or declare motion " + group)
    if item.get("independent") and group == "Static":
        group = key
    d = colors[item["material"]]
    surface = "glass" if d.get("alpha", 1) < 1 else "glow" if d.get("glow") else "solid"
    groups.setdefault((group, surface), []).append(item)
bpy.context.view_layer.update()
deps = bpy.context.evaluated_depsgraph_get()
obs = []
bind = {}
info = {}
sourceMap = {}
problems = []
points = []
animated = {}
highCost = 0
bounds_by_part = {}
tri_set = {}
duplicate_faces = []
for (group, surface), items in groups.items():
    chunks = [[]]
    cost = 0
    extras = []
    for item in items:
        key = item["id"]
        highCost += len(highs[key].evaluated_get(deps).data.loop_triangles)
        if key not in lows:
            extras.append(highs[key])
            continue
        mesh = F.evaluate(lows[key], deps)
        triangles = len(mesh.loop_triangles)
        if triangles > 19000:
            raise ValueError("split complex source " + key)
        if cost + triangles > 19000:
            chunks.append([])
            cost = 0
        chunks[-1].append((key, mesh, names.index(item["material"])))
        cost += triangles
    for j, chunk in enumerate(chunks):
        if not chunk:
            raise ValueError("bakeOnly requires a game surface in its group")
        name = group + "_" + surface + "_" + str(j)
        vertices = []
        polygons = []
        material_ids = []
        smooth = []
        members = []
        for key, mesh, idx in chunk:
            coords = [v.co[:] for v in mesh.vertices]
            bounds_by_part[key] = [[f(axis) for axis in zip(*coords)] for f in (min, max)]
            for tri in mesh.loop_triangles:
                stamp = tuple(sorted(tuple(round(q, 5) for q in coords[i]) for i in tri.vertices))
                if stamp in tri_set:
                    duplicate_faces.append([tri_set[stamp], key])
                tri_set[stamp] = key
            start = len(vertices)
            vertices.extend([v.co[:] for v in mesh.vertices])
            for f in mesh.polygons:
                polygons.append(tuple(i + start for i in f.vertices))
                material_ids.append(idx)
                smooth.append(f.use_smooth)
            members.append(key)
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(vertices, [], polygons)
        for mat in mats:
            mesh.materials.append(mat)
        mesh.polygons.foreach_set("material_index", material_ids)
        mesh.polygons.foreach_set("use_smooth", smooth)
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.triangulate(bm, faces=list(bm.faces))
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()
        ob = bpy.data.objects.new(name, mesh)
        output.objects.link(ob)
        obs.append(ob)
        bind[ob.name] = [highs[k] for k in members] + extras
        sourceMap[ob.name] = members
        check = F.topology(mesh)
        if check["degenerate"] or check["inconsistent"] or check["nonmanifold"]:
            problems.append([name, check])
        info[ob.name] = dict(**check, group=group, surface=surface)
        points.extend(world(Vector(v)) for v in vertices)
        animated.setdefault(group, []).append(ob)
if moving.keys() - animated.keys():
    raise ValueError("motion has no matching geometry")


def contact(a, b, tol):
    return all(a[0][i] <= b[1][i] + tol and b[0][i] <= a[1][i] + tol for i in range(3))


isolated = (
    [
        key
        for key, a in bounds_by_part.items()
        if not any(
            other != key and contact(a, b, spec.get("joinTolerance", 0.04))
            for other, b in bounds_by_part.items()
        )
    ]
    if len(bounds_by_part) > 1
    else []
)
save(
    "construction.json",
    dict(
        duplicateTriangles=len(duplicate_faces),
        coincidentPairs=sorted(set(tuple(v) for v in duplicate_faces)),
        inspectDetached=isolated,
        sourceBoundsBlender=bounds_by_part,
    ),
)
if duplicate_faces:
    problems.append(["coincident_triangles", len(duplicate_faces)])
temp.hide_viewport = True
temp.hide_render = True
for obj in temp.objects:
    obj.hide_set(True)
pad = max(2, size // 256)
surf.unwrap(obs, spec.get("unwrap", "smart"), pad / size)
uv = surf.atlas(obs, list(colors.values()), size, maps, pad)
attempts = [uv]
if uv["overlapPixels"] or uv["uvDegenerate"] or uv["p95Stretch"] > 4:
    for threshold in (35, 16):
        surf.unwrap(obs, "smart", pad / size, threshold)
        uv = surf.atlas(obs, list(colors.values()), size, maps, pad)
        attempts.append(uv)
        if not (uv["overlapPixels"] or uv["uvDegenerate"] or uv["p95Stretch"] > 4):
            break
save("uv-audit.json", attempts)
if uv["uvDegenerate"] or uv["outOfRange"] or uv["overlapPixels"] or uv["p95Stretch"] > 4:
    problems.append(["review_uv", uv])
if args.bake:
    surf.bake(obs, bind, size, maps, pad, spec.get("cage", 0.08))
masters.hide_render = True
masters.hide_viewport = True
palette = {}
for ob in obs:
    kind = info[ob.name]["surface"]
    if kind not in palette:
        palette[kind] = surf.material(
            maps, kind, max([d.get("glow", 0) for d in colors.values()]) if kind == "glow" else 0
        )
    ob.data.materials.clear()
    ob.data.materials.append(palette[kind])
    for face in ob.data.polygons:
        face.material_index = 0
    ob.data.update()
rootName = "Payload" if spec.get("payload", False) else "Asset"
base = bpy.data.objects.new(rootName, None)
output.objects.link(base)


def limits3(pts):
    return [[fn(x) for x in zip(*pts)] for fn in (min, max)]


lo, hi = limits3(points)
extent = [b - a for a, b in zip(lo, hi)]
center = [(a + b) * 0.5 for a, b in zip(lo, hi)]
pivots = []
envelope = [lo[:], hi[:]]
for group, objects in animated.items():
    parent = base
    if group in moving:
        cfg = moving[group]
        pivot = F.xyz(cfg["pivot"])
        axis = F.xyz(cfg["axis"]).normalized()
        if not axis.length:
            raise ValueError("zero motion axis")
        parent = bpy.data.objects.new(group + "_Pivot", None)
        output.objects.link(parent)
        pivots.append(parent)
        parent.parent = base
        parent.location = pivot
        if cfg["type"] not in ("spin", "swing", "slide", "bob"):
            raise ValueError("invalid motion")
        for ob in objects:
            for v in ob.data.vertices:
                point = v.co.copy()
                v.co -= pivot
                if cfg["type"] in ("slide", "bob"):
                    limits = [point + axis * cfg["amplitude"], point - axis * cfg["amplitude"]]
                elif cfg["type"] == "swing":
                    from mathutils import Matrix

                    amp = math.radians(abs(cfg.get("angle", 35)))
                    bounds = [
                        pivot + Matrix.Rotation(amp * (j / 12 - 1), 3, axis) @ (point - pivot)
                        for j in range(25)
                    ]
                    error = (point - pivot).length * (1 - math.cos(amp / 24))
                    limits = [
                        Vector(tuple(fn(v) for v in zip(*bounds))) + Vector((error,) * 3) * sign
                        for fn, sign in ((min, -1), (max, 1))
                    ]
                else:
                    foot = pivot + axis * (point - pivot).dot(axis)
                    r = (point - foot).length
                    spread = Vector([r * math.sqrt(max(0, 1 - a * a)) for a in axis])
                    limits = [foot - spread, foot + spread]
                for pt in limits:
                    for i, n in enumerate(world(pt)):
                        envelope[0][i] = min(envelope[0][i], n)
                        envelope[1][i] = max(envelope[1][i], n)
            ob.data.update()
    for ob in objects:
        ob.parent = parent
bpy.context.view_layer.update()
surf.select([base, *pivots, *obs])
path = root / (rootName + ".glb")
bpy.ops.export_scene.gltf(
    filepath=str(path),
    export_format="GLB",
    use_selection=True,
    export_animations=False,
    export_yup=True,
    export_tangents=True,
    export_normals=True,
    export_materials="EXPORT",
    export_image_format="AUTO",
)
perf = glb(path, target)
save("performance.json", perf)
if perf["warnings"]:
    problems.extend(perf["warnings"])
actual = {k: v["triangles"] for k, v in info.items()}
if sum(actual.values()) != perf["placedTriangles"]:
    problems.append(["export_triangle_delta", sum(actual.values()), perf["placedTriangles"]])
meta = dict(
    lod=args.lod,
    size=extent,
    colliders=spec.get("colliders"),
    min=lo,
    max=hi,
    collider=dict(center=center, size=extent),
    motionBounds=envelope,
    motions=moving,
    pivot="design origin",
    forward="-Z",
    units="stud",
    triangles=perf["placedTriangles"],
    batches=actual,
    sourceParts=len(parts),
    masters=highCost,
    assemblies=info,
    members=sourceMap,
    uv=uv,
    issues=problems,
    profile=target,
    baked=args.bake,
)
save(rootName.lower() + ".json", meta)
save("recipe.json", spec)
# A clip is kept on the editable file. Runtime movement is driven separately in Studio.
for group, cfg in moving.items():
    ob = animated[group][0].parent
    axis = F.xyz(cfg["axis"]).normalized()
    origin = ob.location.copy()
    ob.rotation_mode = "AXIS_ANGLE"
    for frame in range(1, 122, 3):
        phase = (frame - 1) / 24 * math.tau * cfg.get("hz", 0.5) + cfg.get("phase", 0)
        if cfg["type"] in ("slide", "bob"):
            ob.location = origin + axis * cfg["amplitude"] * math.sin(phase)
            ob.keyframe_insert(data_path="location", frame=frame)
        else:
            angle = (
                phase if cfg["type"] == "spin" else math.radians(cfg.get("angle", 35)) * math.sin(phase)
            )
            ob.rotation_axis_angle = (angle, *axis)
            ob.keyframe_insert(data_path="rotation_axis_angle", frame=frame)
scene.frame_end = 120
scene.frame_set(1)
scene.render.engine = "CYCLES"
scene.cycles.samples = args.samples
scene.cycles.use_denoising = True
scene.render.resolution_percentage = 100
scene.render.resolution_x = args.width
scene.render.resolution_y = round(args.width * 0.8)
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"
scene.world.color = (0.17, 0.2, 0.26)
radius = max(extent)
targetPoint = F.xyz(center)


def aim(ob):
    ob.rotation_euler = (targetPoint - ob.location).to_track_quat("-Z", "Y").to_euler()


for offset, energy, col in [
    ((-0.6, -0.7, 1), 17, (1, 0.76, 0.53)),
    ((0.5, 0.9, 0.52), 25, (0.37, 0.65, 1)),
    ((0.9, -0.6, 0.32), 8, (1, 0.94, 0.87)),
]:
    bpy.ops.object.light_add(type="AREA", location=targetPoint + Vector(offset) * radius)
    light = bpy.context.object
    light.data.energy = energy * radius**2
    light.data.size = radius * 0.68
    light.data.color = col
    aim(light)
bpy.ops.mesh.primitive_plane_add(size=radius * 90, location=(0, 0, min(0, lo[1]) - 0.01))
floor = bpy.context.object
floor.name = "Preview ground"
ground = bpy.data.materials.new("Studio")
ground.diffuse_color = (0.024, 0.037, 0.057, 1)
floor.data.materials.append(ground)
for name, eye in [
    ("Front", (0, 1, 0)),
    ("Side", (-1, 0, 0)),
    ("Rear", (0.74, -1, 0.36)),
    ("Hero", (-0.92, 1, 0.48)),
]:
    bpy.ops.object.camera_add(location=targetPoint + Vector(eye).normalized() * radius * 2.7)
    cam = scene.camera = bpy.context.object
    cam.name = name
    aim(cam)
    cam.data.clip_end = radius * 200
    cam.data.clip_start = radius * 0.001
    if name in ("Front", "Side"):
        cam.data.type = "ORTHO"
        cam.data.ortho_scale = max(extent[0 if name == "Front" else 2], extent[1] * 1.25) * 1.2
    else:
        cam.data.lens = 49
    if args.render:
        scene.render.filepath = str(root / (name + ".png"))
        bpy.ops.render.render(write_still=True)
if args.render:
    checker = bpy.data.materials.new("UV grid")
    checker.use_nodes = True
    tree = checker.node_tree
    node = tree.nodes.new("ShaderNodeTexImage")
    node.image = bpy.data.images.load(str(maps / "checker.png"))
    tree.links.new(node.outputs[0], tree.nodes.get("Principled BSDF").inputs["Base Color"])
    for ob in obs:
        ob.data.materials[0] = checker
    scene.render.filepath = str(root / "Checker.png")
    bpy.ops.render.render(write_still=True)
    for ob in obs:
        ob.data.materials[0] = palette[info[ob.name]["surface"]]
for obj in scene.objects:
    if obj.type in ("CAMERA", "LIGHT") or obj == floor:
        obj.hide_set(True)
surf.select([base])
for area in bpy.context.screen.areas:
    if area.type == "VIEW_3D":
        area.spaces.active.region_3d.view_distance = radius * 2
        area.spaces.active.region_3d.view_location = targetPoint
        area.spaces.active.shading.color_type = "TEXTURE"
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(root / (rootName + ".blend")))
print("MODEL", meta["triangles"], len(obs), uv, problems[:3])
if args.strict and problems:
    raise RuntimeError("Inspect exported model report")
