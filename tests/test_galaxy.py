import sys, unittest, tempfile, json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import galaxy as g, galaxy_sky as sky, galaxy_geo as geo, visual_quality as q, assemble, playtest, zone_course
import numpy as np


class GalaxyTests(unittest.TestCase):
    def test_prefix_and_scope(self):
        for mode in q.MODES:
            b = g.prepare(
                q.resolve_brief(
                    {"concept": "/Galaxy /" + mode + " cosmic fantasy castle"}
                )
            )
            self.assertEqual(b["quality"], mode)
            self.assertEqual(b["galaxy"]["style"], "fantasy")
            self.assertTrue(b["galaxy"]["void"])
        for text in ("no galaxy", "mountain meadow", "temple"):
            self.assertNotIn("galaxy", g.prepare(dict(concept=text)))
        b = g.prepare(dict(concept="/high replace the sky with a blue galaxy"))
        self.assertEqual(b["galaxy"]["scope"], "sky")
        self.assertFalse(g.dress(b))
        self.assertFalse(g.prepare(dict(concept="galaxy", galaxy=False))["galaxy"])
        self.assertEqual(
            g.prepare(dict(galaxy=True, quality="high", profile="low_mobile"))[
                "galaxy"
            ]["faceSize"],
            256,
        )

    def test_all_twelve_cube_edges(self):
        c = dict(seed=43, style="spiral")
        im = sky.panorama(c, 256)
        self.assertTrue(np.array_equal(im, sky.panorama(c, 256)))
        self.assertFalse(np.array_equal(im, sky.panorama(dict(c, seed=16), 256)))
        f, b, l, r, u, d = [sky.cube(im, k, 64) for k in sky.FACES]
        for a, v in [
            (f[:, 0], l[:, -1]),
            (f[:, -1], r[:, 0]),
            (b[:, 0], r[:, -1]),
            (b[:, -1], l[:, 0]),
            (u[-1], f[0]),
            (d[0], f[-1]),
            (u[0], b[0, ::-1]),
            (d[-1], b[-1, ::-1]),
            (l[0], u[:, 0]),
            (r[0], u[::-1, -1]),
            (l[-1], d[::-1, 0]),
            (r[-1], d[:, -1]),
        ]:
            np.testing.assert_allclose(a, v, atol=1)

    def test_ramp_and_void(self):
        c = dict(
            faceSize=64,
            void=True,
            dress=False,
            islands=[[0, 0, 20, 10], [0, 4, -20, 10]],
        )
        with tempfile.TemporaryDirectory() as root:
            d = Path(root) / "map"
            brief = g.prepare(dict(quality="low", galaxy=c))
            scene, report, land = assemble.build(brief, d)
            plan = json.loads((d / "plan.json").read_bytes())
            self.assertAlmostEqual(land.floor(0, 0), 2)
            self.assertFalse(land.region.contains(g.sh.Point(12, 0)))
            playtest.navigation(report, plan, land, brief)
            self.assertFalse(report["issues"], report["issues"])
            self.assertEqual(len(plan["routes"][0]["points"]), 4)
            self.assertEqual(len(list((d / "Galaxy").glob("*.png"))), 7)
            for n, patch in enumerate(
                [
                    dict(links=[]),
                    dict(spawn=[90, 0, 0]),
                    dict(bridgeWidth=1),
                    dict(fallY=7),
                    dict(links=[[0, 12]]),
                ]
            ):
                with self.assertRaises(ValueError):
                    assemble.build(
                        dict(quality="low", galaxy={**c, **patch}), Path(root) / str(n)
                    )

    def test_effect_limits(self):
        for key in sky.STYLES:
            with tempfile.TemporaryDirectory() as d:
                b = g.prepare(
                    dict(
                        galaxy=dict(style=key, faceSize=64, effects=list(g.FX)),
                        profile="low_mobile",
                    )
                )
                look = {}
                metrics = g.export(b, look, Path(d))
                self.assertLess(metrics["clipped"], 0.1)
                self.assertEqual(len(look["galaxy"]["effects"]), 1)
                self.assertFalse(metrics["skyIdsReady"])

    def test_course(self):
        b = zone_course.prepare(
            g.prepare(q.resolve_brief(dict(concept="/zone studhigh 10 galaxy zones")))
        )
        self.assertEqual([e["theme"] for e in b["course"]["biomes"]], list(g.BIOMES))
        self.assertEqual(len(g.dress(b)), 10)

    def test_planets(self):
        for design in geo.PLANETS:
            k = geo.mesh(dict(design=design), 1)
            name = "Orb" + design.title()
            self.assertEqual(len(k.groups[name]) * 3, len(k.uv[name]))
            self.assertTrue(geo.mesh(dict(design=design), 1, True).blocks)
