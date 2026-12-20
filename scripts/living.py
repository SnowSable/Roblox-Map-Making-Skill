"""Package optional runtime assets separately from the authoritative collision scene."""

import math, wave
import numpy as np
import assemble, materials, shrubs


def runtime(brief, scene, land, folder):
    f = scene["art"]["features"]
    flat = f["effects"] == "low"
    high = f["effects"] == "high"
    budget = scene["limits"]
    q = brief.get("life", {})
    limits = 1 if flat or scene["profile"] == "low_mobile" else 3 if not high else 6
    result = dict(
        audio=q.get("audio", []),
        ambient=q.get("emitters", []),
        wind=q.get("wind", [4, 0, 1]),
        motion=q.get("motion", []),
        audioCap=limits,
        fxCap=0 if flat else limits * 2,
        interval=0.25 if flat else 0.12 if not high else 0.07,
        steps=q.get("steps", {}),
        lod=[],
        zones=q.get("interiors", []),
    )
    for row in result["audio"]:
        if len(row["at"]) != 3 or row.get("radius", 40) <= 0:
            raise ValueError("audio emitter radius/position")
    for row in result["ambient"]:
        if row["kind"] not in (
            "fall",
            "pollen",
            "firefly",
            "steam",
            "smoke",
            "petal",
            "leaf",
            "spray",
            "snow",
            "rain",
            "dust",
        ):
            raise ValueError("unknown ambience emitter")
    if not q:
        return result
    variants = []
    library = folder / "library"
    made = {}
    for obj in scene["instances"]:
        rec = scene["catalog"][obj["asset"]]
        kind = rec["kind"]
        if kind == "waterfall" and not flat:
            x, y, z = obj["base"]
            t = math.radians(obj["yaw"])
            r = obj["scale"]
            result["ambient"].append(
                dict(kind="spray", at=[x - 4.5 * r * math.sin(t), y + 0.24, z - 4.5 * r * math.cos(t)])
            )
        if (
            kind in ("chochin", "redPaper", "sakuraPaper", "festival", "paperRow")
            and not flat
            and q.get("breeze")
        ):
            result["motion"].append(
                dict(
                    id=obj["id"],
                    pivot=[obj["base"][0], obj["base"][1] + 3.44 * obj["scale"], obj["base"][2]],
                    degrees=3,
                )
            )
        if kind in assemble.TREES and not flat and q.get("breeze"):
            result["motion"].append(dict(id=obj["id"], pivot=obj["base"], degrees=0.78))
        if (
            not q.get("lod")
            or obj.get("far")
            or flat
            or kind not in (assemble.TREES | shrubs.KINDS | {"dressing", "meadow"})
        ):
            continue
        key = obj["asset"]
        far = "far_" + key
        spec = dict(
            rec["recipe"],
            kind=kind,
            x=obj["base"][0],
            y=obj["base"][1],
            z=obj["base"][2],
            yaw=obj["yaw"],
            scale=obj["scale"],
            _tier="far",
        )
        if kind == "meadow":
            result["lod"].append(
                dict(id=obj["id"], at=obj["base"], distance=budget["lod"], hideOnly=True)
            )
            continue
        if far not in made:
            feat = dict(spec["features"], trees="faceted", props="low", materials="flat")
            kit = assemble.make_piece(spec, feat, (4.5, 8), land, True)
            size = sum(len(v) for v in kit.groups.values())
            made[far] = size
            if size < rec["triangles"]:
                (library / (far + ".glb")).write_bytes(kit.glb())
        if made[far] >= rec["triangles"]:
            continue
        variants.append(dict(obj, asset=far, id="LOD_" + obj["id"]))
        result["lod"].append(
            dict(
                id=obj["id"],
                at=obj["base"],
                distance=budget["lod"],
                farTriangles=made[far],
                nearTriangles=rec["triangles"],
            )
        )
    if variants:
        (folder / "Far.glb").write_bytes(materials.combine(library, variants))
    return result


def sounds(folder):
    # Original seamless synth beds, local WAV sources. Never fabricate platform asset IDs.
    folder.mkdir(parents=True, exist_ok=True)
    sr = 22050
    n = sr * 6
    t = np.arange(n) / sr
    rng = np.random.default_rng(57)
    freq = np.fft.rfftfreq(n, 1 / sr)
    noise = np.fft.rfft(rng.standard_normal(n))

    def band(f, w):
        y = np.fft.irfft(noise * np.exp(-(((freq - f) / w) ** 2)))
        return y / max(abs(y))

    def tone(f):
        return np.sin(t * (math.tau * f))

    def decay(rate):
        return (1 - np.exp(-t * 80)) * np.exp(-t * rate) * np.minimum(1, (6 - t) * 8)

    for name, data in dict(
        wind=band(196, 161) * (0.54 + 0.23 * tone(0.5) + 0.2 * tone(1 / 3)),
        river=band(1600, 1280) * (0.83 + 0.1 * tone(1.5)) + 0.28 * band(210, 145),
        machinery=tone(60) + 0.41 * tone(120) + band(520, 230) * 0.39,
        chime=(tone(880) + 0.46 * tone(1320) + 0.12 * tone(2347)) * decay(1.32),
        stoneStep=(tone(104) + band(1320, 1240)) * decay(33),
        woodStep=(tone(153) + 0.51 * tone(207) + band(366, 199)) * decay(31),
        grassStep=band(2020, 1490) * decay(21),
    ).items():
        if name.endswith("Step"):
            data = data[: int(sr * 0.46)]
        with wave.open(str(folder / (name + ".wav")), "wb") as out:
            out.setparams((1, 2, sr, 0, "NONE", "NONE"))
            out.writeframes(np.asarray(data * 21000 / max(abs(data)), dtype="<i2").tobytes())
