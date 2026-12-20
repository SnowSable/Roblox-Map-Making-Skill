"""Create a fresh, offline vault collection, three small validation scenes and motion metadata."""

from pathlib import Path
import json, sys
import doors, lighting_fixtures as lamps, materials, assemble, performance, world, visual_quality


def scenes(q):
    def job(items, eye, focus, theme):
        return dict(
            quality=q,
            concept=theme,
            views=[dict(id="view", eye=eye, target=focus, aspect=1.65, fov=49)],
            instances=items,
            terrain=dict(segments=10, relief=0),
            clouds=False,
            textureSize=256,
            roster=dict(complete=True, characters=[dict(id="TestRig", height=7.5, width=3.2)]),
        )

    yield (
        "Residence",
        job(
            [
                dict(
                    kind="entrance",
                    id="Oak",
                    x=0,
                    z=0,
                    design="arched",
                    surround=True,
                    finish="walnut",
                    handle="ring",
                ),
                *[
                    dict(
                        kind="wall",
                        id="Stone" + str(i),
                        x=s * 9.96,
                        z=0.06,
                        width=10,
                        height=15,
                        masonry="block",
                    )
                    for i, s in enumerate([-1, 1])
                ],
                *[
                    dict(kind="wallLantern", id="Lamp" + str(i), x=6.6 * s, y=5.45, z=-1.29, mounted=True)
                    for i, s in enumerate([-1, 1])
                ],
                *[
                    dict(kind="topiary", id="Box" + str(i), x=s * 7, z=-3.4, height=2.05)
                    for i, s in enumerate([-1, 1])
                ],
            ],
            (3, 6, -26),
            (0, 6, 0),
            "Stone entry",
        ),
    )
    yield (
        "Cells",
        job(
            [
                dict(kind="prisonCorridor", id="Row", cells=2, x=0, z=0, paired=False, locked=False),
                dict(kind="cellDoor", design="service", id="Service", x=18, z=6, number="C09"),
                dict(kind="prisonGate", id="Gate", x=-21, z=6),
            ],
            (0, 5, -32),
            (0, 4.4, 5),
            "Prison block",
        ),
    )
    yield (
        "Lights",
        job(
            [
                dict(kind=t, id="Light" + str(i), x=x, z=0, y=y, mounted=y > 0)
                for i, (t, x, y) in enumerate(
                    [
                        ("oil", -10, 0),
                        ("tripleLamp", -6, 0),
                        ("pagodaLamp", 0, 0),
                        ("sakuraPaper", 4, 2),
                        ("redPaper", 7, 2),
                        ("andon", 10, 0),
                    ]
                )
            ],
            (4, 6, -27),
            (0, 4, 0),
            "Tea garden lighting",
        ),
    )


def catalogue():
    for family, names in doors.FAMILIES.items():
        for name in names:
            group = {"Gates": "Gates", "Prison": "Prison Architecture"}.get(family, "Doors")
            yield group + "/" + family + "/" + name, dict(kind="door", design=name)
    for family, names in lamps.FAMILIES.items():
        for name in names:
            yield "Lighting Fixtures/" + family + "/" + name, dict(kind=name)
    for name in ["oak", "mahogany", "pine", "weathered", "ebony", "paint"]:
        yield "Doors/Finishes/" + name, dict(kind="door", design="fourPanel", finish=name, handle="knob")
    for name in ["blue", "white", "galvanized", "iron", "bronze"]:
        yield "Doors/Finishes/" + name, dict(kind="door", design="vented", finish=name)
    for name in ["knob", "lever", "bar", "reader", "ring", "pull"]:
        yield "Doors/Hardware/" + name, dict(kind="door", design="panel", handle=name)
    for name, letter in [
        ("festivalRed", "祭"),
        ("welcome", "営業中"),
        ("ramen", "ラーメン"),
        ("sake", "酒"),
    ]:
        yield (
            "Lighting Fixtures/Japanese/" + name,
            dict(kind="redPaper" if name in ("festivalRed", "sake") else "chochin", lettering=letter),
        )
    for motion in ["pivot", "fold", "lift"]:
        yield "Doors/Mechanisms/" + motion, dict(kind="door", design="steel", motion=motion)


def build(root):
    base = root / "Entrance Studies"
    maps = base / "Materials"
    maps.mkdir(parents=True)
    records = []
    bank = {}
    for name, o in catalogue():
        path = root / (name + ".glb")
        path.parent.mkdir(parents=True, exist_ok=True)
        door = o["kind"] == "door"
        k = doors.make(o) if door else lamps.make(o)
        lo, hi = assemble.bounds(k)
        obj = dict(o, x=0, y=0, z=0, id="Study", scale=1, yaw=0)
        rows = assemble.proxy(obj, k, 0, (4.5, 8))
        if k.textures:
            for role, data in k.textures.items():
                (path.parent / (path.stem + "_" + role + ".png")).write_bytes(data)
        path.write_bytes(materials.export(k, maps, bank, {}, resolution=256))
        stats = performance.glb(path)
        spec = dict(
            recipe=o,
            min=lo,
            max=hi,
            triangles=stats["placedTriangles"],
            batches={g: len(v) for g, v in k.groups.items()},
            colliders=[{key: r[key] for key in ["base", "size", "yaw", "solid"]} for r in rows],
            doors=getattr(k, "entries", []),
            lights=getattr(k, "lights", []),
            finishes=k.finish_keys,
            cost=stats,
        )
        path.with_suffix(".json").write_text(json.dumps(spec, indent=2), "utf8")
        path.with_suffix(".md").write_text(
            f"""# {path.stem}

[[Doors and lighting]] · [Import GLB]({path.name}) · [Blender source]({path.stem}.blend) · [Recipe, bounds and costs]({path.stem}.json)

{stats["placedTriangles"]:,} triangles · {stats["placedPrimitives"]} surface groups · {len(spec["doors"])} leaves · {len(spec["lights"])} local lights

{"Keep the frame static. Rebuild from the recipe through world.py to export pivots and collision proxies." if door else "Check bracket or foot contact. Compare the lit housing and light spill at player height. Light offsets are in the JSON."}

```json
{json.dumps(o, ensure_ascii=False)}
```
""",
            "utf8",
        )
        records.append(name)
    paper = root / "Lighting Fixtures/Paper"
    paper.mkdir(parents=True)
    for art in ["red", "ivory", "amber", "blossom"]:
        (paper / (art + ".png")).write_bytes(lamps.paper(art))
    (base / "catalogue.json").write_text(json.dumps(records, indent=2))
    print("models", len(records), flush=True)
    for q in visual_quality.MODES:
        for name, brief in scenes(q):
            out = base / name / q
            scene, r, _ = assemble.build(brief, out)
            plan = json.loads((out / "plan.json").read_bytes())
            world.module(
                out / "MapData.luau",
                dict(
                    {
                        a: scene[a]
                        for a in (
                            "doors",
                            "fixtures",
                            "profiles",
                            "lighting",
                            "surfaces",
                            "water",
                            "limits",
                            "weather",
                        )
                    },
                    plan=plan,
                    features=scene["art"]["features"],
                    interiors=[],
                    zones=[],
                ),
            )
            cost = performance.glb(out / "World.glb", scene=True)
            assemble.write(out / "cost.json", cost)
            print(q, name, r["placedTriangles"], r["issues"], cost["warnings"], flush=True)


if __name__ == "__main__":
    root = Path(sys.argv[1])
    root.mkdir(exist_ok=False, parents=True)
    build(root)
