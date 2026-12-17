"""Regression coverage for floor separation, service groups and physical access."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import assemble
import clearance
import furnish
import interior_plan as ip
import materials
import playtest
import world


def build(use="inn", need=(5, 8.5), **opts):
    o = dict(interior=dict(use=use, **opts))
    ip.prepare(o, {})
    return ip.plan(o, need)


def spec(name):
    return json.loads((ROOT / "references" / ("interior-" + name + ".json")).read_bytes())


class Interiors(unittest.TestCase):
    def test_all(self):
        for n in [*ip.VENUES, "inn", "bar", "house", "spawn", "objective"]:
            with self.subTest(use=n):
                p = build(n)
                self.assertTrue(p["routes"])
                self.assertTrue(p["stations"])

    def test_footprints(self):
        for n, (w, h, d) in furnish.SIZE.items():
            for mobile in (True, False):
                k = furnish.make(n, "timber", 7, mobile)
                lo, hi = assemble.bounds(k)
                for i in range(3):
                    self.assertGreaterEqual(lo[i], [-w / 2, 0, -d / 2][i] - 0.004, n)
                    self.assertLessEqual(hi[i], [w / 2, h, d / 2][i] + 0.004, n)
                self.assertLess(abs(lo[1]), 0.05, n)

    def test_stairs(self):
        inn = build()
        self.assertTrue(any(r["via"] for r in inn["routes"]))
        with self.assertRaisesRegex(ValueError, "unreachable"):
            build(disabled=["stair0"])
        with self.assertRaisesRegex(ValueError, "unreachable"):
            build("house", closed=["bedDoor"])
        self.assertTrue(build("objective", disabled=["stair0"])["routes"])
        with self.assertRaisesRegex(ValueError, "unreachable"):
            build("objective", disabled=["stair0", "stair1"])

    def test_spawn(self):
        p = build("spawn")
        self.assertEqual(len(p["sightTests"]), 48)
        self.assertEqual(len([r for r in p["routes"] if "_pad" in r["id"]]), 8)
        with self.assertRaises(ValueError):
            build("spawn", occupancy=32)
        with self.assertRaises(ValueError):
            build("spawn", closed=["left"])
        with self.assertRaises(ValueError):
            build("spawn", windows={"L0front": [19]})

    def test_protection(self):
        with self.assertRaises(ValueError):
            build("house", windows={"L0front": [31]})
        with self.assertRaises(ValueError):
            build("house", requiredRooms=["ballroom"])
        with self.assertRaises(ValueError):
            build("house", storey=12, need=(5, 13))
        with self.assertRaises(ValueError):
            build("house", lockedShell=True)
        with self.assertRaises(ValueError):
            build("house", edit={"sofa": {"x": 24, "z": 2}})
        with self.assertRaises(ValueError):
            build("inn", need=(9, 9))

    def test_venue(self):
        custom = dict(id="b", asset="bench", x=28, z=1.5, alternatives=[[21, 25, 90]])
        p = build("observatory", stations=[custom])
        self.assertEqual(p["stations"][0]["x"], 21)
        with self.assertRaises(ValueError):
            build("observatory", stations=[dict(custom, locked=True)])
        old, new = build("inn"), build("inn", edit={"seat1": {"seed": 7}})
        self.assertEqual(
            [s for s in old["stations"] if s["id"] != "seat1"],
            [s for s in new["stations"] if s["id"] != "seat1"],
        )

    def test_roles_and_catalog(self):
        inn = build()
        self.assertEqual(len([s for s in inn["stations"] if s["asset"] == "stool"]), 5)
        self.assertIn("staff", [p["permission"] for p in inn["connections"] if "portal" in p])
        self.assertEqual(len([r for r in inn["rooms"] if r["access"] == "private"]), 3)
        self.assertEqual(len(build("objective")["stairs"]), 2)

    def test_roster(self):
        r = clearance.profiles(
            dict(
                complete=True,
                characters=[dict(id="A", height=10, width=3), dict(id="B", height=6, width=4.5)],
            )
        )
        self.assertEqual((r["tallest"], r["widest"]), ("A", "B"))
        self.assertTrue(build("house", (r["minWidth"], r["minHeight"]))["routes"])

    def test_assembly(self):
        brief = spec("inn")
        brief["instances"][0].update(x=4, yaw=27, z=-22)
        brief["profile"] = "low_mobile"
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d) / "stage"
            scene, report, land = assemble.build(brief, folder)
            plan = json.loads((folder / "plan.json").read_bytes())
            playtest.navigation(report, plan, land, brief)
            playtest.indoor(report, scene, plan)
            self.assertFalse(report["issues"])
            self.assertFalse(report["clearance"]["verifiedAll"])
            self.assertIn("layout", world.quality(report, {"conflicts": []}, None, {})["weights"])
            self.assertEqual(len(scene["lighting"]["localLights"]), 3)
            self.assertTrue((folder / "interior-plan.json").is_file())
            self.assertEqual(len([r for r in scene["catalog"] if r.startswith("stool_")]), 1)
            doc, _ = materials.read_glb((folder / "World.glb").read_bytes())
            self.assertTrue(scene["surfaces"].keys() <= {n["name"] for n in doc["nodes"]})
            pt = scene["interiors"][0]["routes"][0]["points"][0]
            plan["objects"].append(dict(id="lateObstacle", base=pt, size=[3, 6, 3]))
            playtest.indoor(report, scene, plan)
            self.assertTrue(any(r[0] == "interiorSweep" for r in report["issues"]))
