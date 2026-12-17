"""Build all editable furniture prototypes as individually importable GLBs."""

import argparse
import json
from pathlib import Path
import hashlib
import assemble
import furnish
import materials


def export(folder, style, seed, simple):
    folder.mkdir(exist_ok=False, parents=True)
    bank = {}
    rows = {}
    maps = folder / "materials"
    maps.mkdir()
    for name, size in furnish.SIZE.items():
        kit = furnish.make(name, style, seed, simple)
        blob = materials.export(kit, maps, bank, materials.ARCH, resolution=256)
        (folder / (name + ".glb")).write_bytes(blob)
        rows[name] = dict(
            asset=name,
            model=name + ".glb",
            anchor="floor",
            style=style,
            seed=seed,
            simple=simple,
            state="kept",
            size=size,
            bounds=assemble.bounds(kit),
            triangles=sum(map(len, kit.groups.values())),
            batches=len(kit.groups),
            finishes=kit.finish_keys,
            sha256=hashlib.sha256(blob).hexdigest(),
        )
    (folder / "furniture.json").write_text(json.dumps(rows, indent=2), encoding="utf8")
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--style", choices=furnish.PALETTE, default="timber")
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--simple", action="store_true")
    args = parser.parse_args()
    print(len(export(args.out, args.style, args.seed, args.simple)), "GLBs")
