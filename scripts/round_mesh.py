"""Blender CLI for dimensioned circular solids, planar discs and open rings. Units are studs."""

import argparse
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy


def build(kind, radius, height, inner, error, segments=None):
    if not all(math.isfinite(x) for x in (radius, height, inner, error)) or min(radius, error) <= 0:
        raise ValueError("radius and error must be positive finite numbers")
    if kind in ("circle", "ring"):
        height = 0
    elif height <= 0:
        raise ValueError("solid length must be positive")
    if kind in ("ring", "tube"):
        if not 0 < inner < radius:
            raise ValueError("inner radius must lie inside outer radius")
    elif inner != 0:
        raise ValueError("use ring or tube for a hole")
    # Stable form of R * (1 - cos(pi/n)), even for small requested error.
    if error < radius * 1e-7:
        raise ValueError("error is below useful single-precision mesh resolution")
    minimum = math.ceil(math.pi / (2 * math.asin(math.sqrt(min(error / radius, 1) / 2))))
    n = segments if segments is not None else max(64, 4 * math.ceil(minimum / 4))
    if n % 4 or n < minimum or n < 8:
        raise ValueError(f"use a multiple of four, at least {max(8, minimum)}, for this error")
    if n * (8 if height and inner else 4 if height else 2 if inner else 1) > 19500:
        raise ValueError("mesh exceeds 19,500 triangles. Increase chord tolerance or split the design")
    mesh = bpy.data.meshes.new("GEO-" + kind.title())
    bm = bmesh.new()

    def loop(r, z):
        return [
            bm.verts.new((r * math.cos(math.tau * i / n), r * math.sin(math.tau * i / n), z))
            for i in range(n)
        ]

    def bridge(a, b, curved=False):
        for i in range(n):
            f = bm.faces.new((a[i - 1], a[i], b[i], b[i - 1]))
            f.smooth = curved

    def lid(points, z, reverse=False):
        center = bm.verts.new((0, 0, z))
        for j in range(n):
            vs = (center, points[j - 1], points[j])
            bm.faces.new(vs[::-1] if reverse else vs)

    top = loop(radius, height)
    if inner:
        hole = loop(inner, height)
        bridge(top, hole)
    else:
        lid(top, height)
    if height:
        bottom = loop(radius, 0)
        bridge(bottom, top, True)
        if inner:
            base = loop(inner, 0)
            bridge(hole, base, True)
            bridge(base, bottom)
        else:
            lid(bottom, 0, True)
    bm.normal_update()
    if height and (any(not e.is_manifold for e in bm.edges) or bm.calc_volume(signed=True) <= 0):
        raise ValueError("solid failed watertightness or winding check")
    if any(f.calc_area() <= 0 for f in bm.faces):
        raise ValueError("degenerate face")
    for edge in bm.edges:
        if height and len(edge.link_faces) == 2:
            edge.smooth = edge.link_faces[0].smooth == edge.link_faces[1].smooth
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    ob = bpy.data.objects.new(mesh.name, mesh)
    bpy.context.collection.objects.link(ob)
    bpy.context.view_layer.update()
    dims = tuple(ob.dimensions)
    if any(
        not math.isclose(x, y, rel_tol=1e-6, abs_tol=1e-7)
        for x, y in zip(dims, (2 * radius, 2 * radius, height))
    ):
        raise ValueError(f"unexpected dimensions {dims}")
    dev = max(abs(math.hypot(v.co.x, v.co.y) - radius) for v in mesh.vertices[:n])
    sag = radius * 2 * math.sin(math.pi / (2 * n)) ** 2
    if dev > max(radius * 1e-6, 1e-7) or sag > error + 1e-10:
        raise ValueError("radius tolerance exceeded")
    mat = bpy.data.materials.new("Ceramic")
    mat.diffuse_color = (0.22, 0.53, 0.64, 1)
    mat.use_backface_culling = bool(height)
    ob.data.materials.append(mat)
    info = {
        "name": ob.name,
        "segments": n,
        "radius": radius,
        "inner": inner,
        "height": height,
        "max_vertex_error": dev,
        "chord_error": sag,
        "triangles": sum(len(f.vertices) - 2 for f in mesh.polygons),
    }
    for k, v in info.items():
        ob[k] = v
    return ob, info


def main():
    if not bpy.app.background or "--factory-startup" not in sys.argv:
        raise SystemExit("Use a separate factory startup background Blender process")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("kind", choices=("circle", "ring", "cylinder", "tube"))
    p.add_argument("output", type=Path, help="new output stem without extension")
    p.add_argument("--radius", type=float, required=True)
    p.add_argument("--inner", type=float, default=0)
    p.add_argument("--height", type=float, default=1)
    p.add_argument("--error", type=float, default=0.002, help="maximum chord deviation in studs")
    p.add_argument("--segments", type=int)
    a = p.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    if a.output.suffix:
        p.error("output must be an extension-free stem")
    blend = a.output.resolve().with_suffix(".blend")
    glb = blend.with_suffix(".glb")
    if blend.exists() or glb.exists():
        raise FileExistsError("choose a fresh output stem")
    for obj in list(bpy.context.scene.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    ob, info = build(a.kind, a.radius, a.height, a.inner, a.error, a.segments)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    blend.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(blend))
    bpy.ops.export_scene.gltf(
        filepath=str(glb), export_format="GLB", use_selection=True, export_yup=True
    )
    if not blend.is_file() or not glb.is_file():
        raise RuntimeError("missing Blender or GLB output")
    print("ROUND_MESH", json.dumps(info))


if __name__ == "__main__":
    main()
