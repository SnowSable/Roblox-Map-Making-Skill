"""Optional read-only lookup. The map runtime works without an external VFX library."""

from pathlib import Path
import argparse, json, os


def find(query, root=None):
    value = root or os.getenv("VFX_VAULT")
    desk = Path.home() / "Desktop"
    folders = [Path(value)] if value else [desk / "VFX Vault", desk / "02 - VFX" / "02 - VFX"]
    matches = []
    for folder in folders:
        if not folder.is_dir():
            continue
        for p in folder.rglob("*"):
            if p.suffix.lower() not in (".md", ".png", ".rbxm", ".blend", ".glb", ".rbxmx"):
                continue
            if not p.resolve().is_relative_to(folder.resolve()) or p.is_symlink():
                continue
            words = set(query.casefold().split())
            score = sum(w in p.stem.casefold() for w in words)
            if score:
                matches.append((score, str(p)))
    return [p for _, p in sorted(matches, reverse=True)[:12]]


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("query")
    p.add_argument("--vault")
    a = p.parse_args()
    print(json.dumps(find(a.query, a.vault), ensure_ascii=False, indent=2))
