"""Window fit, shrub cost, vault recipe compatibility and route regression checks."""

import sys, unittest, tempfile, math
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import assemble, depth_library, fanlight, interior_build, interior_plan, materials, shrubs, window_dressing, window_glass, windows
from kit_geometry import Kit


class Depth(unittest.TestCase):
    def test_shrubs(self):
        spec = dict(kind="bush", species="boxwood", seed=3)
        k = shrubs.make(spec)
        self.assertEqual(k.glb(), shrubs.make(spec).glb())
        self.assertNotEqual(k.glb(), shrubs.make(dict(spec, seed=6)).glb())
        self.assertTrue(k.groups["Wood"])
        self.assertEqual(len(k.groups["Foliage"]) * 3, len(k.uv["Foliage"]))
        costs = [
            sum(map(len, shrubs.make(spec, t).groups.values()))
            for t in ["hero", "high", "medium", "far", "low"]
        ]
        self.assertEqual(costs, sorted(set(costs), reverse=True))
        self.assertFalse(shrubs.make(spec, "slop").textures)
        self.assertEqual(shrubs.choose(dict(kind="bush", biome="Japanese garden")), "azalea")
        self.assertNotIn("Foliage", shrubs.make(dict(spec, species="dead")).groups)

    def test_hedge(self):
        o = dict(
            kind="hedge",
            id="H",
            path=[[0, 0], [10, 0], [10, 6]],
            gaps=[[2, 8]],
            x=0,
            y=0,
            z=0,
            yaw=0,
            scale=1,
            solid=True,
        )
        k = shrubs.make(o, "medium", lambda x, z: x * 0.1)
        boxes = assemble.proxy(o, k, 123, (4.5, 8))
        self.assertEqual(sum(b["size"][0] for b in boxes), 10)
        self.assertTrue(all(b["solid"] for b in boxes))
        self.assertFalse(any(2.1 < x < 7.9 for tri, _, _ in k.groups["Foliage"] for x, y, z in tri))
        self.assertEqual(boxes[-1]["yaw"], -90)
        self.assertEqual(boxes[-1]["base"][1], 1)
        with self.assertRaises(ValueError):
            shrubs.make(dict(o, gaps=[[0, 17]]))

    def test_fanlight(self):
        for mode in ["fan", "sunburst", "grid", "plain"]:
            k = Kit()
            fanlight.tracery(k, 0, 4, 2, 0, (255, 255, 255), mode)
            if mode == "plain":
                self.assertFalse(k.groups)
                continue
            pts = [(x, y) for tri, _, _ in k.groups["Lead"] for x, y, z in tri]
            self.assertLess(max(math.hypot(x, y - 4) for x, y in pts), 2.05)
            for a in [math.pi / 3, 2 * math.pi / 3] if mode == "fan" else [math.pi / 2]:
                self.assertLess(
                    min(math.hypot(x - 2 * math.cos(a), y - 4 - 2 * math.sin(a)) for x, y in pts), 0.05
                )

    def test_arch_head(self):
        for style in ("arcade", "dormer", "gable"):
            k = windows.bay(style, options=dict(facadeOnly=True, window=dict(treatment="linen")))
            lo, hi = assemble.bounds(k, "Glass")
            self.assertGreater(assemble.bounds(k, "RoomBack")[1][1], hi[1])
            self.assertLess(assemble.bounds(k, "Fabric")[1][1], 15.4 if style == "arcade" else 6.72)
            self.assertGreater(assemble.bounds(k, "Fabric")[0][2], hi[2])
            self.assertNotIn("RoomBack", windows.bay(style).groups)
            self.assertNotIn("Glass", windows.bay(style, glass="open").groups)

    def test_playable(self):
        o = dict(
            kind="building",
            interior=dict(use="house"),
            window=dict(shape="arch", treatment="linen", room="shallow"),
        )
        interior_plan.prepare(o, {})
        k = interior_build.build(o, (4.5, 8), False)
        self.assertIn("Fabric", k.groups)
        self.assertIn("Lead", k.groups)
        self.assertNotIn("RoomBack", k.groups)
        self.assertFalse(any(b[0] == "Fabric" for b in k.indoor["collision"]))

    def test_glass(self):
        for name in window_glass.PRESETS:
            k = Kit()
            k.face("Glass", (255, 255, 255), (0, 0, 0), (0, 1, 0), (1, 1, 0))
            window_glass.apply(k, name)
            doc, _ = materials.read_glb(materials.export(k, None, {}, {}))
            self.assertEqual(doc["materials"][0]["alphaMode"], "BLEND")

    def test_states(self):
        for t in window_dressing.BLINDS + window_dressing.CLOTH:
            for opening in (0, 1):
                k = Kit()
                window_dressing.dress(
                    k, dict(window=dict(treatment=t, open=opening)), 0, 0, 0, 0, 4, 5, "high"
                )
                self.assertIn("Rail", k.groups)
                self.assertNotIn("RoomBack", k.groups)
        with self.assertRaises(ValueError):
            windows.bay(options=dict(window=dict(open=1.2)))

    def test_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            for q in ("low", "medium", "high", "slop", "auto"):
                b = depth_library.street(q)
                b["instances"] = [
                    dict(
                        kind="building",
                        id="Arch",
                        style="town",
                        floors=1,
                        x=0,
                        z=0,
                        facadeOnly=True,
                        masonry=None,
                    ),
                    dict(id="Plant", kind="bush", x=1, z=-4),
                ]
                b["concept"] = "Arched windows above a garden"
                out = Path(tmp) / q
                scene, report, _ = assemble.build(b, out)
                self.assertFalse(report["issues"])
                for row in scene["catalog"].values():
                    if row["kind"] == "building":
                        self.assertEqual("Glass" in row["parts"], q not in ("low", "slop"))
                for files in (
                    __import__("json").loads((out / "surfaces.json").read_text())["maps"].values()
                ):
                    for path in files.values():
                        self.assertTrue((out / path).is_file(), path)
