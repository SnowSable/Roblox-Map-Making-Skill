"""Opt-in, Studio-only scenery. Keep original joints and animation data in the RBXM."""

from pathlib import Path
from math import isfinite
import json
import re

from visual_quality import STUD_MODES

ALLOWED = ("low", "slop", *STUD_MODES)
FOLDER = "Rigged animals/"
PACK = FOLDER + "Animal Pack Rigged.rbxm"
CATALOG = FOLDER + "Catalog.json"


def placements(brief, land):
    rows = brief.get("animals", [])
    if not isinstance(rows, list):
        raise ValueError("animals must be a list")
    if not rows:
        return []
    if brief.get("quality") not in ALLOWED:
        raise ValueError("Rigged animals require /low, /slop or an explicit stud mode")
    import map_vault

    catalog = json.loads(Path(map_vault.resolve("vault:" + CATALOG)).read_bytes())
    try:
        map_vault.resolve("vault:" + PACK)
    except FileNotFoundError as exc:
        raise FileNotFoundError("Optional rig pack missing. Follow Rigged animals.md to add your licensed copy.") from exc
    names = {name.casefold(): name for name in catalog}
    seen = set()
    result = []

    def number(value):
        if type(value) not in (float, int) or not isfinite(value):
            raise ValueError("Animal coordinates, yaw and scale must be finite numbers")
        return value

    for row in rows:
        if not isinstance(row, dict) or set(row) - {
            "id",
            "species",
            "x",
            "y",
            "z",
            "yaw",
            "scale",
        }:
            raise ValueError("Use species, x, z and optionally id, y, yaw and scale")
        species = names.get(str(row.get("species")).casefold())
        if not species:
            raise ValueError("Unknown animal. See Rigged animals/Catalog.json")
        entry = catalog[species]
        identifier = row.get("id", species + str(len(result) + 1))
        if (
            not isinstance(identifier, str)
            or not re.fullmatch(r"[A-Za-z0-9_-]+", identifier)
            or identifier in seen
        ):
            raise ValueError("Use unique alphanumeric animal IDs")
        seen.add(identifier)
        x, z = number(row.get("x")), number(row.get("z"))
        y = number(row["y"] if "y" in row else land.floor(x, z))
        scale = number(row.get("scale", 1))
        if scale <= 0:
            raise ValueError("Use positive animal scale")
        result.append(
            dict(
                id=identifier,
                species=species,
                path=entry["path"],
                clips=entry["clips"],
                base=[x, y, z],
                yaw=number(row.get("yaw", 0)),
                scale=scale,
                meshes=entry["meshes"],
                joints=entry["joints"],
            )
        )
    return result
