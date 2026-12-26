"""Shared vault checks, ranked model search and portable world recipe expansion."""

from contextlib import contextmanager
from contextvars import ContextVar
import hashlib
import json
from pathlib import Path
import re

_session = ContextVar("map_build", default=None)
SUFFIXES = {".py", ".luau", ".json", ".yaml", ".txt", ".md"}
FAMILIES = {
    "Environment trials",
    "Construction",
    "Galaxy",
    "Stud worlds",
    "Doors",
    "Windows",
    "Bushes",
    "Lighting Fixtures",
    "Gates",
    "Prison Architecture",
}
TYPES = {"recipe", "model", "image", "source", "brief", "sound", "material"}
FIELDS = {
    "facings", "roots",
    "kind",
    "design",
    "finish",
    "handle",
    "motion",
    "lettering",
    "gaps",
    "length",
    "path",
    "radius",
    "seed",
    "species",
    "facadeOnly",
    "window",
    "use",
    "height",
    "quality",
    "colors","parts","colliders","pad","materials","solid","label","finishFamily","wallFinish","floorFinish","covering","hiddenSides",
}


def current():
    return _session.get()


@contextmanager
def session(root, offline):
    state = dict(
        root=root, offline=offline, assets={}, missing=set(), recipes=[], checked={}
    )
    token = _session.set(state)
    try:
        yield state
    finally:
        _session.reset(token)


def signature(rows):
    lines = sorted(
        k + "=" + r["sha256"] for k, r in rows.items() if k.startswith("Toolkit/")
    )
    return hashlib.sha256("\n".join(lines).encode()).hexdigest() if lines else None


def status(root, active=None):
    import map_vault as vault

    active = active or Path(__file__).resolve().parents[1]
    db = root / "Index.json"
    errors = []
    rows = vault.read_index(db) if db.is_file() else {}
    if not rows:
        errors.append("Missing or empty Index.json. Check the vault location.")
    kit = root / "Assets/Toolkit"
    indexed = {k[8:]: r["sha256"] for k, r in rows.items() if k.startswith("Toolkit/")}
    if not indexed or not (kit / "SKILL.md").is_file():
        errors.append("The paired Toolkit is missing. Extract the full vault.")
    if indexed:
        for folder in dict.fromkeys([active.resolve(), kit.resolve()]):
            # User-owned briefs and outputs alongside the skill are not shipped code.
            actual = {}
            for name in indexed:
                file = vault.safe(folder, name)
                if file.is_file():
                    actual[name] = vault.sha(file)
            for sub, suffix in [("scripts", ".py"), ("studio", ".luau")]:
                for file in (folder / sub).glob("*" + suffix):
                    key = file.relative_to(folder).as_posix()
                    if key not in actual:
                        actual[key] = vault.sha(file)
            diff = sorted(
                k
                for k in actual.keys() | indexed.keys()
                if actual.get(k) != indexed.get(k)
            )
            if diff:
                errors.append(
                    f"Toolkit mismatch in {folder} ({len(diff)} files): "
                    + ", ".join(diff[:6])
                )
        for rel, digest in indexed.items():
            if rel.startswith("studio/"):
                other = root / "Assets/Studio" / rel[7:]
                if not other.is_file() or vault.sha(other) != digest:
                    errors.append("Studio copy mismatch " + rel)
    visuals = root / "Visual library/search.json"
    sheets = json.loads(visuals.read_bytes()) if visuals.is_file() else {}
    models = {k for k in rows if k.lower().endswith(".glb")}
    stale = [k for k in models if sheets.get(k, {}).get("sha") != rows[k]["sha256"]]
    if stale or sheets.keys() - models:
        errors.append("Visual index out of date. Run map_vault.py refresh.")
    if indexed and not any("recipe" in r for r in rows.values()):
        errors.append("No indexed recipes. Refresh the vault after upgrading.")
    return dict(
        root=str(root),
        active=str(active),
        toolkit=signature(rows),
        files=len(rows),
        models=len(models),
        recipes=sum("recipe" in r for r in rows.values()),
        errors=errors,
    )


def audit(root, rows):
    import map_vault as vault

    errors = (
        status(root)["errors"] if any(k.startswith("Toolkit/") for k in rows) else []
    )
    db = root / "Visual library/search.json"
    if db.is_file():
        for rel, item in json.loads(db.read_bytes()).items():
            name = item.get("thumbnail", "")
            if (
                not re.fullmatch("[a-f0-9]{24}[.]png", name)
                or not (db.parent / name).is_file()
            ):
                errors.append("Missing preview " + rel)
    for key, row in rows.items():
        if "recipe" in row and row["recipe"] not in rows:
            errors.append("Missing recipe " + key)
        if key.startswith("Toolkit/references/") and key.endswith(".json"):
            p = vault.safe(root / "Assets", key)
            if p.is_file():
                for rel in re.findall(r'"vault:([^"]+)"', p.read_text("utf-8-sig")):
                    if rel not in rows:
                        errors.append("Missing dependency " + key + " -> " + rel)
    return errors


def recipe_file(p):
    if not p.is_file():
        return None
    data = json.loads(p.read_text("utf-8-sig"))
    recipe = data.get("recipe") if isinstance(data, dict) else None
    if not isinstance(recipe, dict) or not isinstance(recipe.get("kind"), str):
        return None
    if recipe.keys() - FIELDS or not isinstance(recipe.get("window", {}), dict):
        return None
    return recipe


def describe(rel, file):
    if file.suffix.lower() != ".glb" or not (
        rel.split("/")[0] in FAMILIES or rel.startswith("World studies/Parts/")
    ):
        return {}
    recipe = recipe_file(file.with_suffix(".json"))
    if not recipe:
        return {}
    words = [
        v
        for v in [*recipe.values(), *recipe.get("window", {}).values()]
        if isinstance(v, str)
    ]
    meta=json.loads(file.with_suffix('.json').read_bytes()).get('catalog',{})
    props={k:meta[k] for k in ('shape','connection','function','style','dimensions','finishes','triangles','origin','verification') if k in meta}
    return dict(
        catalogInfo=props,
        recipe=rel[:-4] + ".json",
        kind=recipe["kind"],
        terms=" ".join(words+[str(x) for x in props.values()]+[part["op"] for part in recipe.get("parts",[]) if isinstance(part,dict) and "op" in part]),
        sampleMode=recipe.get("quality"),
    )


def expand(obj):
    import map_vault as vault

    ref = obj.get("vaultRecipe")
    if (
        not isinstance(ref, str)
        or not ref.startswith("vault:")
        or not ref.endswith(".json")
    ):
        raise ValueError("vaultRecipe requires an indexed vault: JSON recipe")
    root = vault.location()
    rel = ref[6:]
    rows = vault.read_index(root / "Index.json")
    model = rows.get(rel[:-5] + ".glb", {})
    if rel not in rows or model.get("recipe") != rel:
        raise ValueError(
            "Unknown recipe. Run map_vault.py find with --type recipe: " + ref
        )
    recipe = recipe_file(Path(vault.resolve(ref)))
    if (
        not recipe
        or recipe["kind"] != model.get("kind")
        or obj.get("kind", recipe["kind"]) != recipe["kind"]
    ):
        raise ValueError("Recipe kind mismatch " + ref)
    # The scene decides the visual tier. Keep the instance's own transform and overrides.
    recipe.pop("quality", None)
    result = {**recipe, **obj}
    result.pop("vaultRecipe")
    if "window" in recipe:
        result["window"] = {**recipe["window"], **obj.get("window", {})}
    if current() is not None:
        current()["recipes"].append(
            dict(id=obj.get("id"), source=ref, kind=recipe["kind"])
        )
    return result


def tokens(text):
    text = re.sub(r"([a-z])([A-Z])", r"\1 \2", text).casefold()
    return {w for w in re.findall(r"\w+", text.replace("_", " "))}


def category(k):
    ext = Path(k).suffix.lower()
    if k.startswith(("Finishes/","Galaxy/Materials/")):
        return "material"
    if ext in (".glb", ".rbxm"):
        return "model"
    if ext in (".png", ".jpg", ".webp", ".jpeg"):
        return "image"
    if ext == ".blend":
        return "source"
    if ext in (".wav", ".ogg"):
        return "sound"
    if k.startswith('Environment trials/') and k.endswith('/Design.json'):return 'brief'
    if k.startswith("Galaxy Studies/") and k.endswith("/Brief.json"):return "brief"
    if k.startswith("Toolkit/references/") and ext == ".json":
        return "brief"
    return "other"


def rank(rel, row, query, mode=None):
    name = tokens(Path(rel).stem)
    terms = tokens(row.get("terms", ""))
    full = tokens(rel + " " + row["tags"]) | terms
    words = tokens(query)
    if not all(
        w in full or w.removesuffix("s") in full or w + "s" in full for w in words
    ):
        return None
    mode_match = (
        row.get("sampleMode") == mode if mode else row.get("sampleMode") == "high"
    )
    # Lead with a usable material, not a packed channel map.
    material = 0
    if category(rel) == "material":
        requested = {"high": "1024", "medium": "512", "low": "256", "slop": "256", "studhigh":"1024", "studmedium":"512", "studlow":"256", "studslop":"256"}.get(
            mode, "512"
        )
        material = 8 * int("color" in name) + 3 * int(requested in full)
    return (
        material
        + 30*int(words==name)
        - 35*int(words in ({"wall"},{"walls"}) and bool(name & {"lantern","light","lamp","sconce"}))
        + int(bool(row.get("recipe"))) * 15
        + len(words & name) * 6
        + len(words & terms) * 3
        + int(mode_match) * 5
        + int(category(rel) == "model") * 6
        - int(Path(rel).stem == "Massing") * 30
        - int("/library/" in rel) * 8
        - int("/materials/" in rel) * 12
        - int(rel.startswith("Toolkit/")) * 12
    )


def details(root, rows, sheets, rel):
    import map_vault as vault

    row = rows[rel]
    out = dict(
        asset="vault:" + rel,
        path=str(vault.safe(root / "Assets", rel)),
        type=category(rel),
    )
    if "modes" in row:
        out["modes"] = row["modes"]
        out["catalog"] = "vault:Rigged animals/Catalog.json"
    if category(rel) == "material" and rel.endswith("_color.png"):
        paths = [
            rel[:-10] + "_" + channel + ".png"
            for channel in ("normal", "orm", "roughness", "metalness")
        ]
        out["maps"] = ["vault:" + key for key in paths if key in rows]
    if "recipe" in row:
        out["instance"] = dict(vaultRecipe="vault:" + row["recipe"])
        out["kind"] = row["kind"]
        if row.get("sampleMode"):
            out["sampleMode"] = row["sampleMode"]
    if row.get('catalogInfo'):out['info']=row['catalogInfo']
    if rel in sheets and sheets[rel]["sha"] == row["sha256"]:
        meta = sheets[rel]
        sheet = vault.safe(root / "Visual library", meta["thumbnail"])
        if sheet.is_file():
            out.update(
                preview=str(sheet), triangles=meta["triangles"], size=meta["size"]
            )
    for ext, key in [(".blend", "blender"), (".rbxmx", "roblox"), (".md", "note")]:
        sibling = Path(rel).with_suffix(ext).as_posix()
        if sibling in rows and sibling != rel:
            out[key] = "vault:" + sibling
    return out


def find(root, rows, query, kind=None, mode=None, limit=10, *, max_triangles=None, max_width=None, connection=None, broaden=False, sheets=None):
    from discovery import interpret
    if limit<=0:return []
    constraints=interpret(query)
    if constraints['exclude']:
        import re
        forbidden=re.compile(r'\b(?:'+'|'.join(map(re.escape,constraints['exclude']))+r')s?\b',re.I)
        rows={k:v for k,v in rows.items() if not forbidden.search(k.replace('_',' ')+' '+v.get('terms',''))}
        query=constraints['positive']
        if not query:return []
    db = root / "Visual library/search.json"
    if sheets is None:sheets = json.loads(db.read_bytes()) if db.is_file() else {}

    if max_triangles is not None or max_width is not None or connection:
        def compatible(k):
            meta=rows[k].get('catalogInfo',{})
            preview=sheets.get(k,{})
            if preview.get('sha')!=rows[k]['sha256']:preview={}
            size=meta.get('dimensions',preview.get('size'))
            if max_width is not None and (not size or size[0]>max_width):return False
            if max_triangles is not None and meta.get('triangles',preview.get('triangles',float('inf')))>max_triangles:return False
            if connection and meta.get('connection',rows[k].get('anchor'))!=connection:return False
            return True
        rows={k:v for k,v in rows.items() if compatible(k)}

    def score(k):
        if "modes" in rows[k] and mode not in rows[k]["modes"]:
            return None
        if kind and not (
            "recipe" in rows[k] if kind == "recipe" else category(k) == kind
        ):
            return None
        return rank(k, rows[k], query, mode)

    hits = [(n, k) for k in rows if (n := score(k)) is not None]
    hits.sort(key=lambda item: (-item[0], len(item[1]), item[1]))
    if not hits:
        from discovery import alternatives
        return alternatives(root,rows,query,mode,kind,limit,sheets)
    matches=[details(root, rows, sheets, k) for _, k in hits[:max(0,limit)]]
    if (broaden or (len(tokens(query))>=3 and len(matches)==1)) and len(matches)<limit:
        from discovery import alternatives
        used={k for _,k in hits}
        matches+=alternatives(root,{k:v for k,v in rows.items() if k not in used},query,mode,kind,limit-len(matches),sheets)
    return matches


def verify(root, path):
    """Compare just the inputs used by a build, even on a different installation."""
    import map_vault as vault

    log = json.loads(path.read_text("utf-8-sig"))
    rows = vault.read_index(root / "Index.json")
    errors = []
    if log.get("toolkit") and signature(rows) != log["toolkit"]:
        errors.append("Toolkit differs from the recorded build")
    for uri, digest in log["verifiedInputs"].items():
        if not uri.startswith("vault:"):
            raise ValueError("Invalid asset reference")
        key = uri[6:]
        f = vault.safe(root / "Assets", key)
        if (
            rows.get(key, {}).get("sha256") != digest
            or not f.is_file()
            or vault.sha(f) != digest
        ):
            errors.append(uri)
    return dict(inputs=len(log["verifiedInputs"]), mode=log["mode"], errors=errors)
