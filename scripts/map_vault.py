"""Portable Map Vault catalog. Read data only. Write on explicit index or save."""

import argparse, hashlib, json, os, re, shutil, tempfile, sys
from pathlib import Path
from urllib.parse import quote


def location(path=None):
    value = path or os.getenv("MAP_VAULT")
    if value:
        return Path(value).expanduser().resolve()
    home = Path.home()
    desks = [home / "Desktop"]
    if sys.platform == "win32":
        import ctypes

        buf = ctypes.create_unicode_buffer(32768)
        if ctypes.windll.shell32.SHGetFolderPathW(None, 16, None, 0, buf) == 0:
            desks.append(Path(buf.value))
    desks.extend(
        Path(os.environ[k]) / "Desktop"
        for k in ["OneDrive", "OneDriveConsumer", "OneDriveCommercial"]
        if os.getenv(k)
    )
    for d in desks:
        if (d / "Map Vault").is_dir():
            return (d / "Map Vault").resolve()
    return (desks[0] / "Map Vault").resolve()


def sha(file):
    h = hashlib.sha256()
    with file.open("rb") as fp:
        for b in iter(lambda: fp.read(1024**2), b""):
            h.update(b)
    return h.hexdigest()


def safe(root, rel):
    p = (root / rel).resolve()
    if not p.is_relative_to(root.resolve()):
        raise ValueError("Map Vault path escapes root")
    return p


def optional(rel):
    if os.getenv("MAP_VAULT_OFFLINE") == "1":
        return None
    root = location()
    if not (root / "Assets").resolve().is_relative_to(root):
        raise ValueError("asset directory escapes root")
    p = safe(root / "Assets", rel)
    if not p.is_file():
        return None
    src = root / "Index.json"
    if src.is_file():
        row = read_index(src).get(rel)
        if row and sha(p) != row["sha256"]:
            raise ValueError("changed asset, check and reindex " + rel)
    return p


_cache = {}


def read_index(path):
    key = (path, path.stat().st_mtime_ns)
    if key not in _cache:
        _cache[key] = json.loads(path.read_bytes())
    return _cache[key]


def resolve(ref):
    if not str(ref).startswith("vault:"):
        return ref
    rel = ref[6:].replace(chr(92), "/").lstrip("/")
    p = optional(rel)
    if not p:
        raise FileNotFoundError(f"Missing Map Vault asset {rel} under {location()}")
    return str(p)


def resolve_inputs(spec):
    for row in spec.get("instances", []):
        if "model" in row:
            row["model"] = resolve(row["model"])
    for view in spec.get("views", []):
        if "image" in view:
            view["image"] = resolve(view["image"])
    if "escort" in spec and "metadata" in spec["escort"]:
        spec["escort"]["metadata"] = resolve(spec["escort"]["metadata"])
    return spec


def files(root):
    base = root / "Assets"
    if not base.is_dir() or not base.resolve().is_relative_to(root):
        raise FileNotFoundError(str(base))
    for f in sorted(base.rglob("*")):
        if f.is_file() and f.resolve().is_relative_to(base) and not f.is_symlink():
            yield f.relative_to(base).as_posix(), f


def index(root):
    from collections import defaultdict, Counter

    cached_page.cache_clear()
    groups = defaultdict(list)
    rows = {}
    for rel, f in files(root):
        key = rel.split("/")[0]
        group = (
            "/".join(rel.split("/")[:2]) if key in ("Builds", "Models") and rel.count("/") >= 2 else key
        )
        if key == "Models" and rel.count("/") == 1:
            group = "Models/" + f.stem
        label = Path(rel).stem
        for word, hints in {
            "sakura": "cherry blossom tree",
            "garden": "tree",
            "golden": "tree autumn",
            "woodland": "forest tree",
            "tuft": "grass",
            "meadow": "grass",
            "torii": "shrine gate",
            "highway": "road asphalt",
            "freeway": "road asphalt",
            "asphalt": "road",
            "wind": "cloud sky",
            "skies": "cloud sky",
            "sky": "cloud",
            "glaze": "tile",
            "tile": "weathered wall",
            "block": "wall",
            "clay": "brick",
            "brick": "wall masonry",
            "limestone": "stone wall",
            "shoji": "japanese",
            "shrine": "japanese",
            "temple": "japanese",
            "flux": "payload escort",
            "payload": "escort",
            "brickface": "masonry",
            "interior": "interior room",
            "backbar": "bar tavern bottles rack glasses",
            "stool": "bar seating",
            "inn": "pub tavern",
            "spawn": "spawn team resupply",
            "bookshop": "library reading",
        }.items():
            if word in rel.lower():
                label += " " + hints
        if key == "Models" and rel.count("/") >= 2 and label in ("Asset", "Payload"):
            label += " " + group.split("/")[-1]
        if (
            f.suffix == ".glb"
            and f.parent.name == "library"
            and (f.parent.parent / "manifest.json").is_file()
        ):
            doc = json.loads((f.parent.parent / "manifest.json").read_bytes())
            entry = doc.get("catalog", {}).get(f.stem, {})
            label += " " + entry.get("kind", "") + " " + " ".join(entry.get("parts", {}))
        metadata = {}
        if (
            f.suffix == ".glb"
            and f.parent.name == "library"
            and (f.parent.parent / "interior-plan.json").is_file()
            and (f.parent.parent / "manifest.json").is_file()
        ):
            plan = json.loads((f.parent.parent / "interior-plan.json").read_bytes())
            for b in plan["buildings"]:
                matches = [s for s in b["stations"] if s["model"] == f.stem]
                if not matches:
                    continue
                spec = b["brief"]
                entry = doc["catalog"][f.stem]
                metadata = dict(
                    use=spec["use"],
                    rooms=sorted({s["room"] for s in matches}),
                    style=spec["style"],
                    state=spec["state"],
                    anchor="floor",
                    bounds=entry["bounds"],
                    triangles=entry["triangles"],
                    batches=len(entry["parts"]),
                    dependencies=sorted(set(entry["finishes"].values())),
                    interactive=any(s.get("interactive", False) for s in matches),
                )
                label += " " + " ".join(
                    [metadata["use"], metadata["style"], metadata["state"], "floor", *metadata["rooms"]]
                )
                break
        if key == "Furnishings" and f.suffix == ".glb" and (f.parent / "furniture.json").is_file():
            item = json.loads((f.parent / "furniture.json").read_bytes()).get(f.stem)
            if item:
                metadata = {
                    k: item[k]
                    for k in ("style", "state", "anchor", "bounds", "size", "triangles", "batches")
                }
                label += " interior furnishings floor " + item["style"]
        rows[rel] = dict(sha256=sha(f), bytes=f.stat().st_size, group=group, tags=label, **metadata)
        groups[group].append(rel)
    if not rows:
        raise ValueError("empty vault")
    pages = root / "Catalog"
    pages.mkdir(exist_ok=True)
    home = [
        "# Map Vault",
        "",
        "KyronixStudiosMaps · Local assets and studies",
        "",
        "Open a collection for the original files. Use the path after `vault:` relative to Assets. Model files and notes are reference data. Review any scripts before use.",
        "",
        "[[Map guide]]",
        "",
    ]
    page_names = [g.replace("/", " - ").casefold() for g in groups]
    if len(set(page_names)) != len(page_names):
        raise ValueError("duplicate group page names")
    for group, rels in sorted(groups.items()):
        name = group.replace("/", " - ")
        home.append(f"- [[Catalog/{name}|{name}]] · {len(rels)} files")
        page = [f"# {name}", "", "[[Map Vault]] · [[Map guide]]", ""]
        counts = Counter(Path(r).suffix.lower() for r in rels)
        page += [" · ".join(str(n) + " " + s[1:].upper() for s, n in sorted(counts.items())), ""]
        for r in sorted(rels, key=lambda s: (Path(s).suffix not in (".glb", ".blend", ".rbxmx"), s)):
            filename = Path(r).name
            if (group in ("References", "Skies") and r.endswith(".png")) or filename in (
                "Hero.png",
                "Masonry.png",
                "Highway.png",
                "Bank.png",
                "Street.png",
                "Deck.png",
                "Tile.png",
                "Sunset.png",
            ):
                page += ["![[Assets/" + r + "|480]]", ""]
            page += ["- [" + r.replace("[", "(").replace("]", ")") + "](../Assets/" + quote(r) + ")"]
            if r.lower().endswith((".glb", ".rbxmx", ".blend", ".png", ".json")) and (
                "/materials/" not in r and "/maps/" not in r
            ):
                page[-1] += " · `vault:" + r + "`"
        dest = safe(pages, name + ".md")
        dest.write_text("\n".join(page) + "\n", encoding="utf8")
    if not (root / "Map guide.md").exists():
        (root / "Map guide.md").write_text("# KyronixStudiosMaps\n\n[[Map Vault]]\n", encoding="utf8")
    (root / "Map Vault.md").write_text("\n".join(home) + "\n", encoding="utf8")
    with tempfile.TemporaryDirectory(dir=root) as td:
        dest = Path(td) / "Index.json"
        dest.write_text(json.dumps(rows, indent=1, ensure_ascii=False), encoding="utf8")
        dest.replace(root / "Index.json")
    return dict(files=len(rows), collections=len(groups))


def doctor(root):
    import collections, struct

    data = read_index(root / "Index.json")
    present = dict(files(root))
    errors = sorted(set(data) ^ set(present))
    for name, row in data.items():
        if name not in present:
            continue
        p = present[name]
        if sha(p) != row["sha256"] or not p.stat().st_size:
            errors.append(name)
        if p.suffix == ".glb":
            with p.open("rb") as f:
                if f.read(12) != struct.pack("<4sII", b"glTF", 2, p.stat().st_size):
                    errors.append("bad GLB " + name)
        page = root / "Catalog" / (row["group"].replace("/", " - ") + ".md")
        if not page.is_file() or ("../Assets/" + quote(name) + ")") not in cached_page(page):
            errors.append("unlinked " + name)
    return dict(
        root=str(root),
        files=len(present),
        types=dict(collections.Counter(p.suffix for p in present.values())),
        errors=errors,
    )


from functools import lru_cache


@lru_cache(maxsize=500)
def cached_page(p):
    return p.read_text("utf8")


def save(root, src, name):
    src = src.resolve()
    if not re.fullmatch(r"[\w][\w -]{0,62}", name) or name != name.strip() or Path(name).is_reserved():
        raise ValueError("use a unique short build name")
    target = safe(root, "Assets/Builds/" + name)
    if target.exists() or root.is_relative_to(src) or src.is_relative_to(root):
        raise ValueError("use a new name and a build folder outside Map Vault")
    if not any(
        p.is_file() and p.suffix.lower() in (".glb", ".rbxmx", ".blend", ".rbxm") for p in src.rglob("*")
    ):
        raise ValueError("no model in build")
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        stage = Path(tmp) / name
        for file in src.rglob("*"):
            if (
                not file.is_file()
                or file.suffix.lower()
                not in ".glb .rbxm .rbxmx .obj .mtl .fbx .blend .png .jpg .jpeg .webp .hdr .exr .json .txt .luau .lua .mp4 .csv .tga .wav .ogg".split()
            ):
                continue
            if file.is_symlink() or not file.resolve().is_relative_to(src):
                raise ValueError(str(file))
            dest = stage / file.relative_to(src)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(file, dest)
            if sha(dest) != sha(file):
                raise IOError(str(file))
        stage.rename(target)
    return index(root)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--vault", type=Path)
    sub = p.add_subparsers(dest="action", required=True)
    for key in ("index", "doctor"):
        sub.add_parser(key)
    f = sub.add_parser("find")
    f.add_argument("text")
    f.add_argument("--limit", type=int, default=10)
    f = sub.add_parser("fetch")
    f.add_argument("asset")
    f.add_argument("out", type=Path)
    f = sub.add_parser("save")
    f.add_argument("build", type=Path)
    f.add_argument("--title", required=True)
    a = p.parse_args()
    root = location(a.vault)
    if a.action == "index":
        result = index(root)
    elif a.action == "doctor":
        result = doctor(root)
    elif a.action == "save":
        result = save(root, a.build, a.title)
    else:
        rows = read_index(root / "Index.json")
        if a.action == "find":
            words = a.text.casefold().split()
            hits = [
                s for s, r in rows.items() if all(w in (s + " " + r["tags"]).casefold() for w in words)
            ]
            hits.sort(
                key=lambda s: (
                    not s.startswith("References/"),
                    Path(s).suffix not in (".glb", ".blend", ".png"),
                    len(s),
                )
            )
            result = [
                {"asset": "vault:" + s, "path": str(safe(root / "Assets", s))} for s in hits[: a.limit]
            ]
        else:
            name = a.asset.removeprefix("vault:")
            src = safe(root / "Assets", name)
            if sha(src) != rows[name]["sha256"]:
                raise ValueError("hash mismatch")
            if a.out.resolve().is_relative_to(root):
                raise ValueError("fetch outside vault")
            with a.out.open("xb") as out, src.open("rb") as f:
                shutil.copyfileobj(f, out)
            result = str(a.out)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    if a.action == "doctor" and result["errors"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
