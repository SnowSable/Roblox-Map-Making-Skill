import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import art_direction
import assemble
import visual_quality as v


class QualityModes(unittest.TestCase):
    def test_prompt_shortcuts(self):
        for name in v.MODES:
            source = {"concept": "  /" + name.upper() + "\nBuild a village", "quality": "low"}
            for prefix in ("", "$kyronixstudiosmaps "):
                result = v.resolve_brief(dict(source, concept=prefix + source["concept"]))
                self.assertEqual(result, {"quality": name, "concept": "Build a village"})
            self.assertEqual(v.mode("/" + name), name)
            self.assertEqual(v.resolve_brief({"concept": "/" + name})["quality"], name)
            self.assertEqual(art_direction.infer(source), art_direction.infer(result))
            self.assertEqual(source["quality"], "low")

    def test_shortcut_scope(self):
        for s in ("Use /low for the sign", "/highway", "/high/assets", "/unknown", ""):
            self.assertEqual(v.resolve_brief({"concept": s}), {"concept": s})
        self.assertEqual(v.resolve_brief({"concept": "/slop Shop"}, "high"),
                         {"concept": "Shop", "quality": "high"})
        with self.assertRaisesRegex(ValueError, "one map quality"):
            v.resolve_brief({"concept": "/high /low Shop"})

    def test_selection(self):
        self.assertEqual(v.mode("High Quality"), "high")
        with self.assertRaises(ValueError):
            v.mode("wrong")
        source = dict(style="classic", features={"trees": "faceted"})
        self.assertEqual(art_direction.infer(source), art_direction.infer(dict(source, quality="auto")))
        self.assertEqual(art_direction.infer(source)["features"]["trees"], "faceted")
        for q in v.MODES[1:]:
            a = art_direction.infer(dict(source, quality=q))
            f = art_direction.directions(a, dict(features={"trees": "stud"}), source)
            self.assertEqual(f["trees"], v.features(q)["trees"])
            self.assertEqual(f["quality"], q)

    def test_surfaces(self):
        for q in v.MODES[1:]:
            o = dict(kind="wall", masonry="brick", width=4, height=3, scale=1)
            v.surface(o, q, "desktop")
            k = assemble.make_piece(o, v.features(q), (4.5, 8), None, False)
            self.assertIn({"high": "BrickFace", "medium": "DistantBrick"}.get(v.base(q), "Wall"), k.groups)
            if q in v.FLAT:
                k = v.flat_window("dormer", 1, "clear", None)
                self.assertEqual(set(k.groups), {"Wall", "Pane"})
                self.assertTrue(all(row[2][2] - row[3][2] / 2 == 0 for row in k.blocks))
                self.assertFalse(
                    v.sky_options({"clouds": "storm"}, {"features": v.features(q)}, {})["clouds"]
                )

    def test_road_and_palette(self):
        for q in v.MODES[1:]:
            settings = dict(roads=[dict(type="street", width=8)])
            v.roads(settings, q)
            road = settings["roads"][0]
            self.assertEqual(road["repairs"], v.base(q) == "high")
            self.assertEqual(road["finish"], "plain" if q in v.FLAT else "asphalt")
        c = (120, 180, 130)
        self.assertGreater(max(v.bright(c)) - min(v.bright(c)), max(c) - min(c))
        self.assertEqual(v.bright([c, c, c]), (v.bright(c),) * 3)
