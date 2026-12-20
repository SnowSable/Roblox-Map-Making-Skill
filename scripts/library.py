"""Search a generated scene for reusable, hash-checked local assets."""

import argparse
import hashlib
import json
from pathlib import Path

from clearance import load


def search(folder, text="", budget=None):
    for name, row in load(folder / "manifest.json")["catalog"].items():
        path = folder / "library" / (name + ".glb")
        tags = json.dumps([row["kind"], list(row["parts"]), row["recipe"]]).casefold()
        if (budget is None or row["triangles"] <= budget) and all(
            t in tags for t in text.casefold().split()
        ):
            if path.resolve().parent != (folder / "library").resolve():
                raise ValueError("invalid asset key")
            yield dict(
                path=str(path),
                verified=hashlib.sha256(path.read_bytes()).hexdigest() == row["sha256"],
                **row,
            )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("terms", nargs="?", default="")
    p.add_argument("--max-triangles", type=int)
    a = p.parse_args()
    print(json.dumps(list(search(a.folder, a.terms, a.max_triangles)), indent=2))
