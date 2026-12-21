import sys
import tempfile
import unittest
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import canyon_floor
import landscape
import materials
import vault_link


def build(mode="high", options=True, **extra):
    settings = dict(
        terrain=dict(canyonFloor=options, segments=24, size=[70, 80]),
        seed=81,
        routes=[dict(kind="walk", id="Main", points=[[0, -40], [0, 40]], width=8)],
        **extra,
    )
    canyon_floor.configure(settings, [], mode)
    return landscape.Ground(settings, [])


class CanyonTests(unittest.TestCase):
    def test_opt_in(self):
        self.assertIsNone(build(options=False, concept="a canyon").canyon)
        self.assertIsNone(build(options=None, concept="garden").canyon)
        self.assertIsNotNone(build(options=None, concept="a canyon").canyon)
        self.assertIsNone(build(zone={}).canyon)
        with self.assertRaises(ValueError):
            build(options={"width": -1})
        with self.assertRaises(ValueError):
            build(options={"scrub": "false"})
        with self.assertRaises(ValueError):
            build(options={"density": float("nan")})

    def test_edges_route_and_seed(self):
        a = build()
        k = a.generate()
        self.assertLess(a.height(0, 0), a.height(10, 0))
        self.assertEqual(
            k.groups, build(views=[{"eye": [15, 10, -20]}]).generate().groups
        )
        corners = {}
        for tri, _, colors in k.groups["Ground"]:
            for p, c in zip(tri, colors):
                self.assertEqual(corners.setdefault(p, c), c)
                self.assertAlmostEqual(a.height(p[0], p[2]), p[1])
                self.assertAlmostEqual(np.linalg.norm(k.ground_normals[p]), 1)
        self.assertEqual(len(corners), 25 * 25)
        self.assertIn("Shale", k.groups)
        for role in ("Shale", "Sage"):
            for tri, _, _ in k.groups.get(role, []):
                self.assertGreater(min(abs(p[0]) for p in tri), 4)
        self.assertNotIn("Shale", build("low").generate().groups)
        self.assertNotIn("Sage", build(options={"scrub": False}).generate().groups)

    def test_frames(self):
        with tempfile.TemporaryDirectory() as name, vault_link.session(Path("."), True):
            k = build(options={"density": 0}).generate()
            raw = materials.export(
                k, Path(name), {}, {"Ground": "wash_sand"}, limit=300, resolution=128
            )
            doc, buf = materials.read_glb(raw)
            self.assertEqual(len(doc["meshes"]), 4)

            def values(idx, count):
                a = doc["accessors"][idx]
                view = doc["bufferViews"][a["bufferView"]]
                start = view.get("byteOffset", 0) + a.get("byteOffset", 0)
                return np.ndarray(
                    (a["count"], count),
                    dtype="<f4",
                    buffer=buf,
                    offset=start,
                    strides=(view.get("byteStride", count * 4), 4),
                )

            for m in doc["meshes"]:
                attrs = m["primitives"][0]["attributes"]
                n = values(attrs["NORMAL"], 3)
                t = values(attrs["TANGENT"], 4)[:, :3]
                self.assertTrue(np.allclose((n * t).sum(axis=1), 0, atol=1e-5))
                self.assertTrue(np.allclose(np.linalg.norm(t, axis=1), 1))
                self.assertEqual(k.finish_keys[m["name"]], "wash_sand")

    def test_pads_and_banks(self):
        wet = build(water=[dict(center=[8, 6], level=1, depth=2, radius=7)])
        self.assertLess(wet.height(8, 6), 1)
        self.assertEqual(wet.canyon.colors[14, 15].tolist(), [187, 166, 116])
        light = build("high", profile="low_mobile")
        self.assertEqual(light.canyon.level, 2)
        self.assertFalse(hasattr(build("studhigh").generate(), "ground_normals"))
