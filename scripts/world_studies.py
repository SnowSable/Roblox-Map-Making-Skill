"""Build portable studies with no dependencies on a private reference or project."""

from pathlib import Path
import json, sys
import environment, activity, living, materials, assemble, performance


def sources():
    for kind in sorted(environment.KINDS - {"dressing"}):
        yield kind, dict(kind=kind)
    for use in activity.USES:
        yield use, dict(kind="dressing", use=use)


def build(root):
    folder = root / "Parts"
    folder.mkdir(parents=True)
    bank = {}
    for name, spec in sources():
        kit = environment.mesh(spec, "high")
        dest = folder / (name + ".glb")
        dest.write_bytes(materials.export(kit, root / "Finishes", bank, {}, resolution=256))
        cost = performance.glb(dest)
        info = dict(spec, scale=1, yaw=0, x=0, y=0, z=0, id="Study")
        boxes = assemble.proxy(info, kit, 0, (4.5, 8))
        doc = dict(
            recipe=spec,
            bounds=assemble.bounds(kit),
            triangles=cost["placedTriangles"],
            proxies=boxes,
            finish=kit.finish_keys,
        )
        dest.with_suffix(".json").write_text(json.dumps(doc, indent=2))
        dest.with_suffix(".md").write_text(
            f"# {name}\n\n[[World studies]] · [GLB]({name}.glb) · [Blender]({name}.blend) · [Recipe, scale and collision]({name}.json)\n\n{doc['triangles']} triangles in High. Rebuild from the recipe for other modes. Inspect placement at player height and adapt to the concept.\n\n```json\n{json.dumps(spec)}\n```\n",
            "utf8",
        )
    living.sounds(root / "Audio")


if __name__ == "__main__":
    root = Path(sys.argv[1])
    (root / "Finishes").mkdir(parents=True, exist_ok=True)
    build(root)
