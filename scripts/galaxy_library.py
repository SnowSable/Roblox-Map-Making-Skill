"""Generate original reusable galaxy assets into a fresh staging folder."""

import argparse, json
from pathlib import Path
from io import BytesIO
import numpy as np
from PIL import Image
import galaxy, galaxy_geo as geo, galaxy_sky as sky, materials


def save(p, data):
    p.parent.mkdir(exist_ok=True, parents=True)
    p.write_text(json.dumps(data, indent=2, allow_nan=False), "utf8")


def examples():
    def prop(i, name, x, y, z, r, **kw):
        return dict(
            id="Feature" + str(i),
            kind="cosmic",
            design=name,
            x=x,
            y=y,
            z=z,
            radius=r,
            seed=i,
            **kw,
        )

    for i, (name, style, planet, landmark) in enumerate(
        [
            ("Eclipse Kingdom", "fantasy", "moon", "citadel"),
            ("Celestial Gardens", "paradise", "ringed", "observatory"),
            ("Shattered Expanse", "horizon", False, "ruin"),
            ("Aurora Station", "astral", "earth", "station"),
        ]
    ):
        c = dict(
            style=style,
            planet=planet,
            landmark=landmark,
            void=True,
            faceSize=512,
            tilt=[32, 19, 16, -20][i],
            yaw=[-20, 23, -9, 4][i],
            elevation=[21, 18, 7, 18][i],
            intensity=[1.05, 0.81, 0.94, 1.14][i],
            falls=i < 2,
            grass=i == 1,
            seed=[25, 52, 39, 46][i],
            effects=[
                "dust",
                "shootingStar",
                ["waterfall", "firefly", "meteor", "vortex"][i],
            ],
        )
        c["islands"] = [[0, 0, 44, 16], [0, 0, 0, 23], [0, 0, -63, 27]]
        c["links"] = [[0, 1], [1, 2]]
        if i == 0:
            c.update(
                planetAt=[-102, 44, -219, 42],
                colors=["0a0b29", "2a3082", "bf56f8", "ffd4f8"],
            )
        if i == 1:
            c.update(planetAt=[-104, 29, -212, 38])
        if i == 3:
            c.update(planetAt=[94, 37, -190, 30])
        instances = [prop(1, "gateway", 0, 0, -42, 5)]
        if i == 0:
            instances.extend(
                [
                    prop(2, "citadel", -13, 0, -65, 5, solid=True),
                    prop(3, "spire", 13, 0, 1, 4, solid=True),
                ]
            )
        if i == 3:
            c["landmarkIsland"] = 2
            c["islands"] = [
                [0, 0, 44, 15],
                [0, 0, 0, 23],
                [0, 0, -63, 27],
                [-48, 0, -8, 13],
                [49, 0, 2, 14],
            ]
            c["links"] = [[0, 1], [1, 2], [1, 3], [1, 4]]
            instances.extend(
                [
                    prop(2, "observatory", -13, 0, -63, 5, solid=True),
                    prop(3, "station", 10, 0, 12, 4, solid=True),
                ]
            )
        if i == 2:
            c["islands"] = [[0, 0, 44, 15], [14, 2, 0, 20], [-12, 6, -58, 22]]
            instances = [prop(1, "shattered", 78, 29, -146, 19, mounted=True)]
        yield (
            name,
            dict(
                concept="/galaxy high " + name,
                galaxy=c,
                instances=instances,
                textureSize=256,
                views=[
                    dict(
                        id="Vista",
                        eye=[17, 16, 69],
                        target=[0, 9, -18],
                        fov=75,
                        aspect=1.78,
                    ),
                    dict(
                        id="Path",
                        eye=[0, 5, 39],
                        target=[0, 7, -38],
                        fov=77,
                        aspect=1.78,
                    ),
                ],
            ),
        )
    yield (
        "Starfall Simulator",
        dict(
            concept="/zone studmedium galaxy race",
            galaxy=dict(style="spiral", faceSize=512),
            zone=dict(width=80, length=80, growth=0, biomes=list(galaxy.BIOMES)),
            textureSize=256,
        ),
    )


def sprites(folder):
    # Local alpha masks for Studio uploads. Keep emission colour editable.
    folder.mkdir(exist_ok=True, parents=True)
    y, x = np.mgrid[-1:1:128j, -1:1:128j]
    r = np.hypot(x, y)
    for i, name in enumerate(galaxy.FX):
        if name in ("shootingStar", "meteor", "waterfall"):
            a = (
                np.exp(-abs(x) * (42 if name == "shootingStar" else 19))
                * (1 - y * y) ** 2
            )
        elif name == "lightning":
            a = np.exp(-abs(x - 0.11 * np.sin(17 * y) - 0.07 * np.sin(43 * y)) * 44) * (
                1 - y * y
            )
        elif name in ("mist", "aurora"):
            a = np.exp(-r * r * 5) * (
                0.7 + 0.22 * np.sin(y * 9 + x * 7 + np.cos(x * 11))
            )
        elif name == "fragment":
            a = np.clip(35 * (0.67 - abs(x) - abs(y) * 0.74), 0, 1)
        elif name == "portal":
            a = np.exp(-abs(r - 0.56) * 23)
        else:
            a = (
                np.exp(-r * r * (14 + i * 2))
                + 0.27 * np.exp(-r * r * 6)
                + 0.34 * np.exp(-np.minimum(abs(x), abs(y)) * 40 - r * r * 5)
            )
        im = Image.new("RGBA", (128, 128), "white")
        im.putalpha(Image.fromarray(np.clip(a * 255, 0, 255).astype(np.uint8)))
        im.save(folder / (name + ".png"))


def make(root):
    root.mkdir(exist_ok=False, parents=True)
    assets = root / "Galaxy"
    for i, k in enumerate(sky.STYLES):
        d = assets / "Skyboxes" / k
        c = dict(style=k, faceSize=256, seed=203 + i)
        sky.export(c, d)
        save(d / "Sky.json", c)
    for k, v in galaxy.LIGHTS.items():
        save(
            assets / "Lighting" / (k + ".json"),
            dict(light=k, sunColor=v[0], ambient=v[1], sun=v[2]),
        )
    sprites(assets / "Particles")
    for name, v in galaxy.FX.items():
        save(
            assets / "Particles" / (name + ".json"),
            dict(
                name=name,
                color=v[0],
                rate=v[1],
                life=v[2],
                size=v[3],
                speed=v[4],
                gravity=v[5],
                spread=v[6],
            ),
        )
    for tile in geo.TILES:
        channels = materials.bake(tile, 256)
        folder = assets / "Materials" / tile
        folder.mkdir(parents=True)
        for suffix, raw in zip(("color", "normal", "orm"), channels):
            (folder / (tile + "_" + suffix + ".png")).write_bytes(raw)
        for j, ch in [(1, "roughness"), (2, "metalness")]:
            Image.open(BytesIO(channels[-1])).getchannel(j).save(
                folder / (tile + "_" + ch + ".png")
            )
    groups = {
        "Planets": geo.PLANETS,
        "Moons": ["moon"] * 8,
        "Asteroids": ["asteroid"] * 20,
        "Islands": ["island"] * 12,
        "Formations": ["spire"] * 15,
        "Crystals": ["shards"] * 12,
        "Vegetation": geo.PLANTS * 2,
        "Architecture": geo.BUILDINGS,
    }
    for category, names in groups.items():
        for i, name in enumerate(names):
            spec = dict(
                kind="cosmic",
                design=name,
                seed=15 + i,
                radius=(
                    12
                    if name in geo.PLANETS or name == "island"
                    else 2
                    if name in geo.PLANTS
                    else 4
                )
                + i % 4 * 0.4,
                finish=["79eefd", "f5a5ff", "8cffa3", "ffa06d", "cc88ff"][i % 5],
            )
            kit = geo.mesh(spec, 3)
            path = assets / category / (name + "-%02d" % (i + 1))
            save(
                path.with_suffix(".json"),
                dict(
                    recipe=spec,
                    triangles=sum(map(len, kit.groups.values())),
                    anchor="centre"
                    if name in geo.PLANETS or name == "asteroid"
                    else "surface",
                    collision="decorative unless explicitly solid",
                ),
            )
            path.with_suffix(".glb").write_bytes(
                materials.export(kit, folder, {}, {}, resolution=256)
            )
    for name, b in examples():
        save(root / "Galaxy Studies" / name / "Brief.json", b)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("dest", type=Path)
    make(p.parse_args().dest)
