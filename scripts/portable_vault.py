"""Create a fresh distribution from allowlisted, locally generated collections.
Original vault files stay in place. Run with a new destination outside the vault.
"""

from pathlib import Path
import shutil, subprocess, json, zipfile, re, argparse
import map_vault, visual_catalog

LIBRARIES = {
    "Galaxy",
    "Galaxy Studies",
    "Stud worlds",
    "Rigged animals",
    "Toolkit",
    "Studio",
    "Finishes",
    "Skies",
    "Windows",
    "Bushes",
    "Doors",
    "Gates",
    "Prison Architecture",
    "Lighting Fixtures",
    "Furnishings",
    "Botanicals",
    "Models",
    "World studies",
    "Entrance Studies",
    "Depth Studies",
}


def include(rel):
    parts = Path(rel).parts
    name = parts[0]
    if Path(rel).suffix.lower() == ".rbxm":
        return False  # User-supplied binary packs stay private.
    if parts[-1] in ("Night street.png", "Blind detail.png", "Curtain detail.png"):
        return False
    if name not in LIBRARIES or any(
        p.startswith(".") or p.lower() in ("references", "__pycache__", "private")
        for p in parts[1:]
        if name != "Toolkit"
    ):
        return False
    if "__pycache__" in parts or Path(rel).suffix.lower() not in (
        ".png",
        ".blend",
        ".json",
        ".glb",
        ".rbxmx",
        ".md",
        ".txt",
        ".luau",
        ".py",
        ".yaml",
        ".wav",
    ):
        return False
    if name in ("Depth Studies", "Entrance Studies"):
        return len(parts) == 2 and rel.endswith(".png")
    if name == "World studies" and (
        "library" in parts or "materials" in parts or "Finishes" in parts
    ):
        return False
    return True


def stage(src, root):
    if root.exists() or root.is_relative_to(src):
        raise ValueError("use a fresh external destination")
    root.mkdir(parents=True)
    (root / ".distribution-stage").touch()
    allowed = map_vault.read_index(src / "Index.json")
    for rel, row in allowed.items():
        if not include(rel):
            continue
        f = map_vault.safe(src / "Assets", rel)
        if map_vault.sha(f) != row["sha256"]:
            raise ValueError("stale index " + rel)
        to = map_vault.safe(root / "Assets", rel)
        to.parent.mkdir(parents=True, exist_ok=True)
        if f.suffix == ".md" and not rel.startswith("Toolkit/"):
            s = f.read_text("utf-8-sig").split("## Source reference")[0]
            s = "\n".join(line for line in s.splitlines() if "/References/" not in line)
            to.write_text(s.rstrip() + "\n", "utf8")
        else:
            shutil.copy2(f, to)
    for name in [
        "Galaxy environments.md",
        "Getting started.md",
        "Stud modes.md",
        "Rigged animals.md",
        "World studies.md",
        "Install.py",
    ]:
        if name == "Rigged animals.md":
            info = (src / name).read_text("utf-8-sig")
            info = info.replace(
                "[Original pack](Assets/Rigged%20animals/Animal%20Pack%20Rigged.rbxm) · ",
                "",
            )
            guide = "The original RBXM is an optional local dependency. To use wildlife, place your own licensed copy at `Assets/Rigged animals/Animal Pack Rigged.rbxm` and run `python -B Assets/Toolkit/scripts/map_vault.py refresh` from Map Vault. Keep that file out of public commits."
            if guide not in info:
                info = info.replace(
                    "# Rigged animals", "# Rigged animals\n\n" + guide, 1
                )
            (root / name).write_text(info, "utf8")
        elif name == "World studies.md":
            (root / name).write_text(
                (src / name)
                .read_text("utf-8-sig")
                .split("## Working reference pair")[0],
                "utf8",
            )
        else:
            shutil.copy2(src / name, root / name)
    for name, keys in {
        "Doors and lighting": [
            "Doors",
            "Prison Architecture",
            "Gates",
            "Lighting Fixtures",
            "Entrance Studies",
        ],
        "Vegetation and window depth": ["Bushes", "Windows", "Depth Studies"],
    }.items():
        s = (
            "# "
            + name
            + "\n\n[[Map Vault]]\n\n"
            + "\n".join("- [[Catalog/" + k + "]]" for k in keys)
            + "\n"
        )
        for img in sorted((root / "Assets" / keys[-1]).glob("*.png")):
            s += "\n![[Assets/" + keys[-1] + "/" + img.name + "]]\n"
        (root / (name + ".md")).write_text(s, "utf8")
    (root / "Map guide.md").write_text(
        "# KyronixStudiosMaps\n\n[[Getting started]] · [[Galaxy environments]] · [[Stud modes]] · [[Rigged animals]] · [[Visual library]] · [[World studies]] · [[Doors and lighting]] · [[Vegetation and window depth]]\n\n[[Assets/Toolkit/README|Toolkit manual]]\n",
        "utf8",
    )
    # Only copy the previews used by actual included GLBs.
    cached = json.loads((src / "Visual library/search.json").read_bytes())
    selected = {
        k: v for k, v in cached.items() if include(k) and (root / "Assets" / k).exists()
    }
    folder = root / "Visual library"
    folder.mkdir()
    for filename in {r["thumbnail"] for r in selected.values()}:
        if not re.fullmatch("[a-f0-9]{24}[.]png", filename):
            raise ValueError(filename)
        shutil.copy2(src / "Visual library" / filename, folder / filename)
    (folder / "search.json").write_text(json.dumps(selected), "utf8")


def finish(root, output):
    (root / ".distribution-stage").unlink(missing_ok=True)
    (root / ".gitattributes").write_text("* -text\n", "utf8")
    (root / ".gitignore").write_text(
        "__pycache__/\n*.py[cod]\n*.blend[0-9]*\n.venv/\n.obsidian/\n.ruff_cache/\n.DS_Store\nThumbs.db\n*.rbxm\n",
        "utf8",
    )
    for path in root.rglob("*"):
        if path.is_file() and path.stat().st_size >= 100 * 1024**2:
            raise ValueError("split oversized distribution file " + path.name)
        if path.is_file() and path.suffix.lower() in (
            ".py",
            ".json",
            ".md",
            ".yaml",
            ".txt",
            ".luau",
            ".html",
        ):
            text = path.read_text("utf-8-sig").replace(chr(92), "/").lower()
            if re.search("([a-z]:/+users/+|file:/{3}|/(?:home|users)/[^/ ]+/)", text):
                raise ValueError("nonportable path " + str(path.relative_to(root)))
    for brief in (root / "Assets/Toolkit/references").glob("*.json"):
        for rel in re.findall(r'"vault:([^"]+)"', brief.read_text("utf-8-sig")):
            if not map_vault.safe(root / "Assets", rel).is_file():
                raise ValueError(f"missing packaged reference {brief.name} -> {rel}")
    map_vault.index(root)
    visual_catalog.index(root)
    report = map_vault.doctor(root)
    if report["errors"]:
        raise ValueError(report["errors"][:5])
    if output.is_relative_to(root):
        raise ValueError("write ZIP outside the vault")
    with zipfile.ZipFile(output, "x", zipfile.ZIP_DEFLATED, compresslevel=5) as arc:
        for p in sorted(root.rglob("*")):
            if not p.is_file() or "__pycache__" in p.parts:
                continue
            arc.write(p, "Map Vault/" + p.relative_to(root).as_posix())
    with zipfile.ZipFile(output) as z:
        if z.testzip():
            raise ValueError("ZIP integrity error")
    print(report, output.stat().st_size)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("dest", type=Path)
    p.add_argument("--blender", required=True)
    p.add_argument("--vault", type=Path)
    a = p.parse_args()
    v = map_vault.location(a.vault)
    root = a.dest.resolve()
    stage(v, root)
    subprocess.run(
        [
            a.blender,
            "--background",
            "--factory-startup",
            "--disable-autoexec",
            "--python-exit-code",
            "1",
            "--python",
            str(Path(__file__).with_name("pack_blends.py")),
            "--",
            str(root),
        ],
        check=True,
    )
    finish(root, root.with_suffix(".zip"))
