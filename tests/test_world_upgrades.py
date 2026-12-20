import json, sys, unittest, tempfile
from pathlib import Path
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import environment, world_studies, world_review, visual_catalog, daylight, living, map_vault, botanical, assemble


class Upgrades(unittest.TestCase):
    def test_complete_collection(self):
        rows = list(world_studies.sources())
        self.assertEqual(len(rows), 38)
        for name, spec in rows:
            for mode in ["high", "medium", "low", "slop", "far"]:
                with self.subTest(name=name, tier=mode):
                    k = environment.mesh(spec, mode)
                    self.assertTrue(k.glb().startswith(b"glTF"))
                    lo, hi = assemble.bounds(k)
                    self.assertTrue(all(np.isfinite(lo + hi)))

    def test_optional_sun(self):
        day = {"views": [dict(eye=[0, 5, 24], target=[0, 6, 0])]}
        for mode in ["low", "medium", "high"]:
            art = {"features": {"effects": mode}}
            look = {"ambient": 0.65}
            daylight.apply(day, art, look)
            self.assertEqual(look, {"ambient": 0.65})
            for name in ["sunlitValley", "goldenStreet"]:
                daylight.apply(dict(day, lighting=dict(preset=name, sun=4.2)), art, look)
                self.assertEqual(look["sun"], 4.2)
                self.assertEqual(look["solar"]["volume"] > 0, mode == "high")
                self.assertAlmostEqual(look["altitude"], 8 if name == "goldenStreet" else 14)

    def test_terrain(self):
        with tempfile.TemporaryDirectory() as f:
            p = Path(f) / "height.png"
            Image.fromarray(np.arange(81, dtype=np.uint8).reshape(9, 9)).save(p)
            z, x = np.mgrid[:9, :9]
            y = np.zeros((9, 9))
            environment.field(dict(heightmap=str(p), amplitude=9), y, x, z)
            self.assertEqual(y.max(), 9)
            environment.field(dict(ridges=[[4, 4, 5, 2, 6, 20]], gullies=[[0, 0, 2, 4]]), y, x, z)
            self.assertLess(y[0, 0], 0)
            self.assertGreater(y[4, 4], 7)

    def test_capture(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "review.json"
            p.write_text(
                json.dumps(dict(buildId="one", device="A", frames=120, p95ms=21, traversalPassed=True))
            )
            cfg = dict(studioCapture=str(p))
            self.assertTrue(world_review.evidence(t, cfg, {}, "one")["measured"])
            self.assertFalse(world_review.evidence(t, cfg, {}, "two")["measured"])
            self.assertFalse(world_review.evidence(t, dict(cfg, targetMs=16), {}, "one")["measured"])

    def test_reference_errors(self):
        with tempfile.TemporaryDirectory() as t:
            f = Path(t)
            a = f / "a.png"
            b = f / "b.png"
            Image.new("RGB", (32, 24), "white").save(a)
            Image.new("RGB", (32, 24), "black").save(b)
            diag = world_review.comparison(
                f, dict(image=str(a), id="Eye", regions={"Temple": [0, 0.3, 1, 0.92]}), b
            )
            self.assertGreater(diag["regions"]["Temple"]["error"], 0.9)
            self.assertTrue((f / "Match-Eye.html").is_file())

    def test_visual_search(self):
        with tempfile.TemporaryDirectory() as f:
            root = Path(f)
            models = root / "Assets" / "Examples"
            models.mkdir(parents=True)
            p = models / "tree.glb"
            p.write_bytes(botanical.natural("garden", 2, 18, 1, False).glb())
            self.assertNotIn("collapsedUV", visual_catalog.geometry(p)["review"])
            map_vault.index(root)
            visual_catalog.index(root)
            file = next((root / "Visual library").glob("*.png"))
            self.assertEqual(visual_catalog.find(root, file)[0]["asset"], "vault:Examples/tree.glb")

    def test_living(self):
        for mode in ["high", "medium", "low"]:
            scene = dict(
                art=dict(features=dict(effects=mode)),
                limits=dict(lod=50),
                instances=[],
                profile="desktop",
            )
            life = living.runtime(
                dict(life=dict(emitters=[dict(kind="spray", at=[0, 0, 0])])), scene, None, Path('.')
            )
            self.assertEqual(life["fxCap"] == 0, mode == "low")

    def test_access_budget(self):
        plan = dict(
            objects=[],
            routes=[
                dict(id="A", kind="walk", points=[[0, 0, 0], [0, 0, 16]]),
                dict(id="B", kind="walk", points=[[2, 0, 0], [2, 0, 48]]),
            ],
        )
        with tempfile.TemporaryDirectory() as t:
            result = world_review.routes(
                Path(t),
                plan,
                dict(balance=dict(compare=[["A", "B"]], timeTolerance=1)),
                dict(profiles=dict(characters=[dict(id="Tall")])),
            )
            self.assertEqual(len(result["flags"]), 1)
            self.assertEqual(result["routes"][1]["seconds"], 3)
            self.assertTrue((Path(t) / "RouteHeat.png").exists())
