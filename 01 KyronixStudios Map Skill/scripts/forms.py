"""Design coordinates are right handed, Y up. Sections are explicit rings or constructive primitives."""

import math
import re
from math import cos, pi, radians, sin, tau

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector


def xyz(v):
    return Vector((v[0], -v[2], v[1]))


def valid(s):
    if not re.fullmatch("[a-zA-Z][a-zA-Z0-9_-]{0,44}", s):
        raise ValueError("use unique short IDs")
    return s


def shape(p, quality):
    k = p["shape"]
    n = max(3, int(p.get("segments", 24) * quality)) if not p.get("faceted") else p["segments"]
    if n > 256:
        raise ValueError("too many segments")
    vs = []
    faces = []

    def rings(rows, loop=False, caps=True):
        size = len(rows[0])
        end = (len(rows) - 1) * size
        if size < 3 or end <= 0 or any(len(row) != size for row in rows):
            raise ValueError("invalid sections")
        for row in rows:
            vs.extend(row)
        if caps and not loop:
            faces.extend((list(range(size)), [end + i for i in range(size)]))
        for j in range(len(rows) if loop else len(rows) - 1):
            for i in range(size):
                a = j * size
                b = (j + 1) % len(rows) * size
                d = (i + 1) % size
                faces.append([a + i, a + d, b + d, b + i])

    if k == "mesh":
        vs = p["vertices"]
        faces = p["faces"]
    elif k == "loft":
        rings(p["sections"], p.get("closed", False), p.get("caps", True))
    elif k in ("box", "extrude"):
        w, h, d = p.get("size", [1, 1, 1])
        w /= 2
        d /= 2
        loop = p.get("outline", [[-w, -d], [w, -d], [w, d], [-w, d]])
        rings([[(x, y, z) for x, z in loop] for y in [-h / 2, h / 2]])
    elif k in ("sphere", "lathe", "cylinder", "tube", "torus", "gear"):
        r = p.get("radius", 1)
        h = p.get("height", 1) / 2
        if k == "lathe":
            prof = p["profile"]
        elif k == "torus":
            m = p.get("minor", 0.12)
            prof = [(r + m * cos(tau * i / 12), m * sin(tau * i / 12)) for i in range(12)]
        elif k == "sphere":
            rows = max(4, n // 2)
            prof = [
                (r * cos(t), r * sin(t))
                for t in [(i / rows - 0.5) * pi * 0.995 for i in range(rows + 1)]
            ]
        else:
            prof = [(r, -h), (p.get("topRadius", r), h)]
            if k == "tube":
                if not 0 < p["inner"] < r:
                    raise ValueError("invalid bore")
                prof.extend([(p["inner"], h), (p["inner"], -h)])
            if k == "gear":
                n = p.get("teeth", 12) * 4
        rings(
            [
                [
                    (
                        radius * cos(a) * (1.16 if k == "gear" and j % 4 in (1, 2) else 1),
                        y,
                        radius * sin(a) * (1.16 if k == "gear" and j % 4 in (1, 2) else 1),
                    )
                    for j, a in enumerate([tau * t / n for t in range(n)])
                ]
                for radius, y in prof
            ],
            k in ("tube", "torus") or p.get("closed", False),
        )
    elif k == "sweep":
        path = [Vector(q) for q in p["path"]]
        radii = p.get("radii", [p.get("radius", 0.09)] * len(path))
        if len(path) < 2 or len(radii) != len(path):
            raise ValueError("one radius per path point")
        tangent = Vector((1, 0, 0))
        rows = []
        for i, point in enumerate(path):
            axis = (path[min(i + 1, len(path) - 1)] - path[max(0, i - 1)]).normalized()
            if axis.length == 0:
                raise ValueError("degenerate path")
            if abs(tangent.dot(axis)) > 0.999:
                tangent = axis.orthogonal()
            side = axis.cross(tangent).normalized()
            tangent = side.cross(axis)
            rows.append(
                [
                    point + radii[i] * (tangent * cos(tau * u / n) + side * sin(tau * u / n))
                    for u in range(n)
                ]
            )
        rings(rows)
    elif k == "cloth":
        x, h, z = p["size"]
        m = max(6, n // 2)
        for j in range(m + 1):
            for i in range(n + 1):
                u = i / n
                v = j / m
                vs.append(
                    (
                        (u - 0.5) * x,
                        h * (0.5 - v) - p.get("sag", 0.1) * sin(pi * u),
                        z * (0.21 + 0.79 * v) * sin(u * tau * p.get("folds", 4) + 0.6 * v),
                    )
                )
                a = j * (n + 1) + i
                if j * i:
                    faces.append((a - n - 2, a - n - 1, a, a - 1))
    else:
        raise ValueError("unknown form " + k)
    if (
        not vs
        or not faces
        or any(len(f) < 3 or len(set(f)) != len(f) or min(f) < 0 or max(f) >= len(vs) for f in faces)
    ):
        raise ValueError("invalid mesh indices")
    scale = p.get("scale", [1, 1, 1])
    if len(scale) != 3 or any(not math.isfinite(x) or x == 0 for x in scale):
        raise ValueError("scale")
    transform = (
        Matrix.Translation(Vector(p.get("at", [0, 0, 0])))
        @ Euler([radians(a) for a in p.get("rotate", [0, 0, 0])], "XYZ").to_matrix().to_4x4()
        @ Matrix.Diagonal(Vector([*scale, 1]))
    )
    pts = [xyz(transform @ Vector(v)) for v in vs]
    if not all(math.isfinite(n) for v in pts for n in v):
        raise ValueError("invalid vertex")
    return pts, faces


def expand(parts):
    used = set()
    for p in parts:
        rep = p.get("repeat", {})
        count = rep.get("count", 1)
        if not 1 <= count <= 512:
            raise ValueError("repeat count")
        for j in range(count):
            q = dict(p)
            key = valid(q["id"]) + (f"_{j}" if count > 1 else "")
            if key in used:
                raise ValueError("duplicate " + key)
            used.add(key)
            q["id"] = key
            for field, delta in [("at", "step"), ("rotate", "turn")]:
                q[field] = [x + j * y for x, y in zip(p.get(field, [0] * 3), rep.get(delta, [0] * 3))]
            if "around" in rep:
                a = radians(rep.get("arc", 360)) * j / count
                q["at"] = list(
                    Vector(q["at"]) + Vector((rep["around"] * cos(a), 0, rep["around"] * sin(a)))
                )
                q["rotate"][1] -= math.degrees(a)
            yield q


def clean(mesh):
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=1e-6)
    bmesh.ops.dissolve_degenerate(bm, edges=list(bm.edges), dist=1e-7)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    if not bm.faces:
        raise ValueError("empty mesh after cleanup")
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()


def piece(p, collection, mat, high=False, quality=1.0):
    verts, faces = shape(
        p,
        1.35
        if high
        and p["shape"] in ("lathe", "sphere", "cylinder", "tube", "sweep", "torus")
        and not p.get("faceted")
        else quality,
    )
    data = bpy.data.meshes.new(p["id"])
    data.from_pydata(verts, [], faces)
    clean(data)
    ob = bpy.data.objects.new(p["id"] + ("_Master" if high else ""), data)
    collection.objects.link(ob)
    data.materials.append(mat)
    if p.get("smooth", p["shape"] in ("sphere", "torus", "cloth", "sweep", "lathe")) and not p.get(
        "faceted"
    ):
        for face in data.polygons:
            face.use_smooth = True
    if p["shape"] == "cloth":
        thick = ob.modifiers.new("Hem", "SOLIDIFY")
        thick.thickness = p.get("thickness", 0.023)
    for j, cut in enumerate(p.get("cuts", [])):
        operand = piece(dict(cut, id="Tool" + str(j)), collection, mat, False, 1)
        operand.hide_render = True
        operand.display_type = "WIRE"
        mod = ob.modifiers.new("Carve", "BOOLEAN")
        mod.object = operand
        mod.operation = cut.get("operation", "DIFFERENCE")
        mod.solver = "EXACT"
    levels = p.get("subdivide", 0)
    if levels:
        sub = ob.modifiers.new("Organic", "SUBSURF")
        sub.levels = sub.render_levels = min(4, levels if high else max(0, levels - 1))
    if p.get("bevel", 0) > 0:
        mod = ob.modifiers.new("Edge", "BEVEL")
        mod.width = p["bevel"]
        mod.segments = 4 if high else 1
        mod.limit_method = "ANGLE"
        mod.harden_normals = True
        ob.modifiers.new("Panel shading", "WEIGHTED_NORMAL").keep_sharp = True
    if "nodeArray" in p:
        config = p["nodeArray"]
        count = config["count"]
        if not 1 <= count <= 128:
            raise ValueError("array count")
        graph = bpy.data.node_groups.new("Repeat_" + p["id"], "GeometryNodeTree")
        graph.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
        graph.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
        source = graph.nodes.new("NodeGroupInput")
        dest = graph.nodes.new("NodeGroupOutput")
        line = graph.nodes.new("GeometryNodeMeshLine")
        line.inputs["Count"].default_value = count
        line.inputs["Offset"].default_value = xyz(config["step"])
        inst = graph.nodes.new("GeometryNodeInstanceOnPoints")
        realize = graph.nodes.new("GeometryNodeRealizeInstances")
        graph.links.new(source.outputs[0], inst.inputs["Instance"])
        graph.links.new(line.outputs[0], inst.inputs["Points"])
        graph.links.new(inst.outputs["Instances"], realize.inputs[0])
        graph.links.new(realize.outputs[0], dest.inputs[0])
        ob.modifiers.new("Procedural repeat", "NODES").node_group = graph
    if high and p.get("relief"):
        d = ob.modifiers.new("Carved surface", "DISPLACE")
        tex = bpy.data.textures.new("Chisel", "CLOUDS")
        tex.noise_scale = 0.36
        d.texture = tex
        d.strength = p["relief"]
    if not high and p.get("decimate", 1) < 1:
        d = ob.modifiers.new("Retopology", "DECIMATE")
        d.ratio = p["decimate"]
    return ob


def evaluate(ob, deps):
    mesh = bpy.data.meshes.new_from_object(ob.evaluated_get(deps), depsgraph=deps)
    clean(mesh)
    return mesh


def topology(mesh):
    bm = bmesh.new()
    bm.from_mesh(mesh)
    result = dict(
        boundary=sum(e.is_boundary for e in bm.edges),
        nonmanifold=sum(not e.is_manifold for e in bm.edges),
        inconsistent=sum(e.is_manifold and not e.is_contiguous for e in bm.edges),
        degenerate=sum(f.calc_area() <= 1e-10 for f in bm.faces),
        triangles=len(mesh.loop_triangles),
    )
    bm.free()
    return result
