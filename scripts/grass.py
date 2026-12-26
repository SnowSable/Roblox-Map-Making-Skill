"""Domain-first grass for High worlds. The independent verifier reads the combined GLB."""
from __future__ import annotations

import json
import re
from pathlib import Path

from grass_mesh import TIERS, level, resident


def configuration(brief):
    value = brief.get("grass", brief.get("terrain", {}).get("grass"))
    if isinstance(value, list):
        return dict(regions=value)
    if isinstance(value, str):
        return dict(kind=value, whole=True)
    if isinstance(value, dict):
        return value
    if value is not None and not isinstance(value, bool):
        raise ValueError("grass expects true, false, a habitat, or a list of regions")
    return dict(enabled=value is not False, whole=value)


def natural_ground(brief, specs):
    """Infer only from land-use signals. A green palette alone proves nothing."""
    cfg = configuration(brief)
    if cfg.get("enabled") is False or brief.get("indoorOnly"):
        return False
    if cfg.get("whole") is not None:
        return bool(cfg["whole"])
    if "regions" in cfg or any(o["kind"] in ("meadow", "tuft") for o in specs):
        return False
    t = brief.get("terrain", {})
    cover = str(t.get("cover", t.get("surface", t.get("biome","")))).casefold()
    if cover in ("grass","meadow","pasture","turf","grassland","lawn","woodland","forest"):
        return True
    if cover in ("sand","bare","soil","concrete","paving","asphalt","ice","rock","snow","desert"):
        return False
    text = " ".join(str(brief.get(k,"")) for k in ("concept","style","biome")).lower()
    if re.search(r"\b(?:no|without|remove|omit)\s+(?:any\s+)?(?:grass|lawn|vegetation)\b|\bgrassless\b", text):
        return False
    if re.search(r"\b(?:grass|grassy|meadows?|pastures?|grasslands?|lawns?|turf|prairie|savanna)\b", text):
        return True
    if brief.get("finishFamily") in ("mineral","industrial") or t.get("canyonFloor"):
        return False
    if re.search(r"\b(?:desert|sand|snow|tundra|arctic|ice|quarry|bare|concrete|paved|industrial|canyon|docks?|shipyard|factory|station|terminal|warehouse|courtyard|volcanic|cave)\b", text):
        return False
    return bool(re.search(r"\b(?:botanical|park|woodland|orchard|gardens?|forest|grove|countryside|farmland|rolling hills)\b", text))


def substrate(brief, land, specs):
    if natural_ground(brief, specs) and "grass" not in brief.get("palette", {}):
        land.palette = dict(land.palette, grass=(126, 113, 75))


def save(path, data):
    path.write_text(json.dumps(data, allow_nan=False, separators=(",",":")), encoding="utf8")


def build(brief, land, specs, records, catalog, assets, register, features, used, out, bank):
    mode = features.get("quality", "auto")
    active = mode in ("high", "studhigh")
    result = dict(active=active, quality=mode, eligibleFragments=0, coveredFragments=0,
                  coverage=None, triangles=0, tiers={t:0 for t in TIERS}, regions=[], issues=[])
    if not active:
        return result
    from grass_domains import plan
    from grass_plant import emit
    domains = plan(brief,land,specs,records,catalog,assets,configuration(brief),natural_ground(brief,specs))
    target = emit(domains,brief,land,records,register,features,used,out,bank,result)
    save(out/"grass-domains.json", target)
    save(out/"grass-review.json", result)
    return result


def verify_world(out, report=None):
    from grass_audit import audit
    out = Path(out)
    if report is None:
        report = json.loads((out/"grass-review.json").read_text("utf8"))
    target = json.loads((out/"grass-domains.json").read_text("utf8"))
    audit(out, target, report)
    save(out/"grass-review.json", report)
    return report


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Recheck the final World.glb against the unplanted growing-area plan.")
    ap.add_argument("folder", type=Path)
    result = verify_world(ap.parse_args().folder)
    print(json.dumps({k:result[k] for k in ("coverage","triangles","issues")}, indent=2))
    raise SystemExit(bool(result["issues"]))
