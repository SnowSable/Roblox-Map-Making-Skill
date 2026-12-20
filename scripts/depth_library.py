"""Build a fresh window and shrub study collection for Map Vault/Assets."""

import sys, json
from pathlib import Path
from PIL import Image
from io import BytesIO
import assemble, shrubs, windows, window_glass, window_dressing, materials, performance


def street(q):
    objs = [
        dict(
            id="Town",
            kind="building",
            style="town",
            x=-13,
            z=0,
            floors=1,
            facadeOnly=True,
            seed=19,
            window=dict(treatment="linen", open=0.5, lit=True),
            windowsByIndex={"1": dict(treatment="venetian", use="office", open=0.34)},
        ),
        dict(
            id="Cafe",
            kind="building",
            style="shop",
            x=17,
            z=0,
            floors=1,
            facadeOnly=True,
            window=dict(use="bakery", treatment="cafe", shape="arch", lit=True, open=0.68),
        ),
        dict(
            id="Arc",
            kind="dormer",
            x=-34,
            z=0,
            facadeOnly=True,
            window=dict(treatment="velvet", planter=True),
        ),
        dict(
            id="Border",
            kind="hedge",
            x=-13,
            z=-5,
            path=[[-11, 0], [-4, 0], [4, 0], [11, 0]],
            gaps=[[7, 15]],
            height=1.76,
            width=1.33,
        ),
    ]
    for j, n in enumerate(["boxwood", "broadleaf", "juniper", "azalea", "conifer", "woodland", "wild"]):
        objs.append(
            dict(
                id=n,
                kind="bush",
                species=n,
                x=[-29, 2, 9, 16, 22, 28, -36][j],
                z=-6,
                seed=13 + j,
                height=2.6,
            )
        )
    return dict(
        concept="Small European shopping street",
        quality=q,
        instances=objs,
        views=[dict(id="street", eye=[-5, 6, -42], target=[-5, 5, 0], aspect=2, fov=62)],
        terrain=dict(segments=12, relief=0),
        clouds=False,
        textureSize=256,
        roster=dict(complete=True, characters=[dict(id="TestRig", width=3, height=7)]),
        routes=[dict(id="Lane", kind="walk", points=[[-36, 0, -12], [26, 0, -12]])],
    )


def build(root):
    b = root / "Bushes"
    w = root / "Windows" / "Depth"
    maps = b / "Textures"
    wm = w / "Materials"
    for folder in [maps, wm, w / "Glass"]:
        folder.mkdir(parents=True, exist_ok=True)
    bank = {}
    shots = []

    def save(k, path, recipe, folder, styles):
        path.parent.mkdir(parents=True, exist_ok=True)
        data = materials.export(k, folder, bank, styles, resolution=256)
        path.write_bytes(data)
        lo, hi = assemble.bounds(k)
        stats = performance.glb(path)
        stats.update(
            recipe=recipe,
            min=lo,
            max=hi,
            triangles=stats["placedTriangles"],
            batches={g: len(v) for g, v in k.groups.items()},
            windows=getattr(k, "dressings", []),
            colliders=[
                dict(
                    base=[(lo[0] + hi[0]) / 2, lo[1], (lo[2] + hi[2]) / 2],
                    size=[v - u for u, v in zip(lo, hi)],
                    solid=False,
                )
            ]
            if recipe["kind"] in shrubs.KINDS
            else None,
        )
        path.with_suffix(".json").write_text(json.dumps(stats, indent=2), "utf8")
        path.with_suffix(".md").write_text(
            f"""# {path.stem.replace("_", " ").title()}

[[Map Vault]] · [[Vegetation and window depth]]

[Import mesh]({path.name}) · [Recipe and measured costs]({path.stem}.json)

{stats["placedTriangles"]:,} triangles across {stats["placedPrimitives"]} mesh groups. Rebuild with the recipe for terrain fit, opening alignment and collision planning. Preview both sides in Studio.

```json
{json.dumps(recipe, indent=2)}
```
""",
            "utf8",
        )
        shots.append(str(path.relative_to(root).as_posix()))

    for name in [*shrubs.TYPES, "hedge"]:
        for tier in (
            ["high", "medium", "far", "low", "slop"]
            if name in ["woodland", "boxwood", "juniper", "hedge", "conifer", "wild", "broadleaf"]
            else ["high"]
        ):
            recipe = dict(
                kind="hedge" if name == "hedge" else "bush",
                species="boxwood" if name == "hedge" else name,
                seed=13,
            )
            k = shrubs.make(recipe, tier)
            if tier == "high" and "Foliage" in k.textures:
                raw = k.textures["Foliage"]
                (maps / (recipe["species"] + "_color.png")).write_bytes(raw)
                Image.open(BytesIO(raw)).getchannel("A").save(maps / (recipe["species"] + "_alpha.png"))
            save(k, b / "Models" / f"{name}_{tier}.glb", dict(recipe, quality=tier), maps, {})
    for name, spec in [
        ("courtyard", dict(path=[[-5, 0], [0, 0], [3, 1], [5, 4]], gaps=[[3, 6]])),
        ("ring", dict(radius=3, gaps=[[1, 4]])),
        ("wild_border", dict(length=4, species="overgrown")),
    ]:
        recipe = dict(kind="hedge", **spec)
        save(shrubs.make(recipe), b / "Hedges" / f"{name}.glb", recipe, maps, {})
    for name in window_glass.PRESETS:
        if name not in ("clear", "reflective", "tinted"):
            (w / "Glass" / (name + ".png")).write_bytes(window_glass.pattern(name))
    (w / "Glass" / "presets.json").write_text(json.dumps(window_glass.PRESETS, indent=2))
    bank = {}
    for i, t in enumerate(window_dressing.CLOTH + window_dressing.BLINDS + ("none",)):
        use = ["house", "bedroom", "bar", "hotel", "office", "shop", "bakery", "restaurant", "lab"][i % 9]
        style = "dormer" if i % 3 else "gable"
        cfg = dict(
            treatment=t,
            open=0.41,
            lit=i % 2 == 0,
            use=use,
            finish=["clear", "rain", "antique", "clear", "clear"][i % 5],
        )
        recipe = dict(kind=style, window=cfg, seed=7, facadeOnly=True)
        k = windows.bay(style, options=recipe)
        group = "Curtains" if t in window_dressing.CLOTH else "Blinds" if t != "none" else "Displays"
        save(k, w / group / f"{t}_{use}.glb", recipe, wm, materials.ARCH)
    for pattern in ["sunburst", "grid", "plain", "fan"]:
        recipe = dict(
            kind="dormer", facadeOnly=True, window=dict(fanlight=pattern, treatment="linen", open=0.54)
        )
        save(
            windows.bay("dormer", options=recipe),
            w / "Architectural Frames" / f"fanlight_{pattern}.glb",
            recipe,
            wm,
            materials.ARCH,
        )
    for name in ["arcade", "gable", "dormer"]:
        cfg = dict(
            treatment="velvet" if name == "arcade" else "wooden",
            use="hotel",
            open=0.77,
            finish="clear",
            lit=True,
        )
        recipe = dict(kind=name, window=cfg, facadeOnly=True)
        save(
            windows.bay(name, options=recipe),
            w / "Architectural Frames" / f"{name}_dressed.glb",
            recipe,
            wm,
            materials.ARCH,
        )
    for q in ["high", "medium", "low", "slop", "auto"]:
        scene, report, _ = assemble.build(street(q), root / "Depth Studies" / q)
        print(q, report["issues"], report["placedTriangles"], flush=True)
        (root / "Depth Studies" / q / "cost.json").write_text(
            json.dumps(performance.glb(root / "Depth Studies" / q / "World.glb", scene=True), indent=2)
        )
    (root / "Depth Studies" / "studies.json").write_text(json.dumps(shots, indent=2))


if __name__ == "__main__":
    dest = Path(sys.argv[1])
    dest.mkdir(parents=True, exist_ok=False)
    build(dest)
