import os
import pathlib
import sys
import tempfile
import unittest
from unittest.mock import patch
from PIL import Image
import numpy as np

Path = pathlib.Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import art_direction, assemble, landscape, map_vault, masonry, pavement, sky, materials


class SurfaceChecks(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)

    def test_silhouette(self):
        k = masonry.wall({"masonry": "brick", "height": 5, "width": 8, "returns": False}, False)
        front = k.groups["BrickFace"]
        self.assertGreater(len(front), 120)
        self.assertLess(min(p[2] for t, n, c in front for p in t), -0.06)
        self.assertTrue(all(n[2] <= 0.01 for _, n, _ in front))
        self.assertEqual(len(k.blocks), 1)
        far = masonry.wall({"masonry": "brick"}, True)
        self.assertEqual(len(far.groups["DistantBrick"]), 12)
        self.assertNotIn("BrickFace", far.groups)

    def test_wall_door(self):
        spec = dict(
            kind="wall",
            masonry="block",
            door="open",
            width=18,
            height=15,
            scale=1,
            x=0,
            y=0,
            z=0,
            id="test",
            yaw=0,
        )
        k = masonry.wall(spec, False, (7, 11))
        for tri, _, _ in k.groups["BlockFace"]:
            self.assertFalse(any(abs(x) < 3.5 and y < 11 for x, y, z in tri))
        boxes = assemble.proxy(spec, k, 200, (7, 11))
        self.assertEqual(len(boxes), 3)
        self.assertTrue(
            all(abs(b["base"][0]) - b["size"][0] / 2 >= 3.5 or b["base"][1] >= 11 for b in boxes)
        )
        with self.assertRaises(ValueError):
            masonry.wall(dict(spec, width=5), False, (7, 11))

    def test_profiles(self):
        for choice in ("brick", "block", "tile", "limestone"):
            spec = {"masonry": choice, "width": 5, "height": 5}
            k = masonry.wall(spec, False)
            doc, data = materials.read_glb(
                materials.export(k, self.folder, {}, {}, limit=600, resolution=128)
            )
            for mesh in doc["meshes"]:
                attrs = mesh["primitives"][0]["attributes"]
                self.assertIn("TANGENT", attrs)
                self.assertLessEqual(doc["accessors"][attrs["POSITION"]]["count"], 1800)
                acc = doc["accessors"][attrs["TANGENT"]]
                a = np.frombuffer(
                    data,
                    dtype="<f4",
                    offset=doc["bufferViews"][acc["bufferView"]]["byteOffset"],
                    count=4 * acc["count"],
                ).reshape((-1, 4))
                self.assertTrue(np.allclose(np.linalg.norm(a[:, :3], axis=1), 1))

    def test_style(self):
        simple = {"concept": "simple buildings with brick", "style": "stylized"}
        self.assertIsNone(masonry.infer(simple, art_direction.infer(simple)))
        real = {"concept": "realistic stone alley"}
        self.assertEqual(masonry.infer(real, art_direction.infer(real)), "limestone")
        r = [dict(points=[[0, 0], [5, 8]], width=10, type="path")]
        pavement.configure(r, real, art_direction.infer(real))
        self.assertNotIn("finish", r[0])

    def test_highway(self):
        roads = [
            dict(
                points=[[0, -23], [0, 0], [5, 24]],
                width=14,
                finish="asphalt",
                lanes=2,
                studs=True,
                repairs=True,
            ),
            dict(points=[[-20, 0], [18, 0]], width=10, finish="asphalt"),
        ]
        b = {"style": "realistic", "terrain": {"relief": 0, "segments": 10}, "roads": roads}
        pavement.configure(roads, b, art_direction.infer(b))
        land = landscape.Ground(b, [])
        self.assertAlmostEqual(land.floor(0, 0), 0.17)
        k = land.generate()
        self.assertIn("RoadAsphalt", k.groups)
        self.assertIn("LanePaint", k.groups)
        self.assertNotIn("Road", k.groups)
        for t, n, c in k.groups["LanePaint"]:
            self.assertTrue(all(not (abs(x) < 5.9 and abs(z) < 4.8) for x, y, z in t))

    def test_sky(self):
        for name in sky.PRESETS:
            sky.settings({"clouds": name}, {}, look := {})
            self.assertEqual(look["clouds"]["preset"], name)
        with self.assertRaises(ValueError):
            sky.settings({"clouds": {"cover": 2}}, {}, {})
        sky.settings({"clouds": False}, {}, look := {})
        self.assertNotIn("clouds", look)
        sky.bank_sprite(self.folder / "m.png")
        a = np.asarray(Image.open(self.folder / "m.png"))
        self.assertEqual(a[0, :, 3].max(), 0)
        self.assertGreater(a[:, :, 3].max(), 200)

    def test_vault(self):
        root = self.folder / "Map Vault"
        source = self.folder / "source"
        source.mkdir()
        (source / "Door.rbxmx").write_text("<roblox/>")
        with patch.dict(os.environ, {"MAP_VAULT": str(root)}):
            map_vault.save(root, source, "Entry")
            self.assertEqual(map_vault.doctor(root)["errors"], [])
            with self.assertRaises(ValueError):
                map_vault.save(root, source, "Entry")
            p = Path(map_vault.resolve("vault:Builds/Entry/Door.rbxmx"))
            with self.assertRaises(ValueError):
                map_vault.resolve("vault:../escaped")
            p.write_text("changed")
            with self.assertRaises(ValueError):
                map_vault.resolve("vault:Builds/Entry/Door.rbxmx")
            self.assertTrue(map_vault.doctor(root)["errors"])
