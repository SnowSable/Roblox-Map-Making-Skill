"""Offline checks for reference families, interactive leaves and light emitters."""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import assemble
import doors
import entrance_library
import entrances
import lighting_fixtures as lamps


class EntranceTests(unittest.TestCase):
    def test_families_export(self):
        for design in doors.TYPES:
            with self.subTest(design=design):
                k = doors.make(dict(kind="door", design=design))
                self.assertEqual(k.glb()[:4], b"glTF")
                for leaf in k.entries:
                    self.assertTrue(any(g.startswith(leaf["prefix"]) for g in k.groups))
        for style in lamps.STYLES:
            with self.subTest(fixture=style):
                k = lamps.make(dict(kind=style))
                self.assertEqual(k.glb()[:4], b"glTF")
                self.assertTrue(k.lights)

    def test_arch_and_motion(self):
        o = dict(
            kind="entrance",
            id="Oak",
            x=4,
            y=2,
            z=6,
            scale=1,
            yaw=90,
            locked=True,
            team="Visitors",
        )
        k = doors.make(o)
        rows = entrances.collect(o, k, [])
        self.assertEqual([m["side"] for m in rows], [1, -1])
        self.assertIn("EntryGlass", k.groups)
        self.assertTrue(all(m["locked"] and m["team"] == "Visitors" for m in rows))
        self.assertEqual(entrances.check(rows, dict(objects=[]), (4, 8)), [])
        self.assertTrue(entrances.check(rows, dict(objects=[]), (4, 10)))
        self.assertFalse(doors.make(dict(o, motion="open")).entries)
        self.assertFalse(entrances.collect(o, doors.make(dict(o, motion="sealed")), []))

    def test_mechanisms(self):
        for mode, n in dict(swing=1, slide=1, lift=1, pivot=1, roll=12, fold=2).items():
            o = dict(
                kind="door",
                design="steel",
                id="Gate",
                x=2,
                y=0,
                z=-2,
                scale=1,
                yaw=33,
                motion=mode,
            )
            k = doors.make(o)
            collision = assemble.proxy(o, k, 0, (3, 6))
            rows = entrances.collect(o, k, collision)
            self.assertEqual(len(rows), n)
            self.assertTrue(
                all(m["proxy"] in {p["id"] for p in collision} for m in rows)
            )
            self.assertEqual(entrances.check(rows, dict(objects=collision), (3, 6)), [])

    def test_paper(self):
        self.assertEqual(lamps.choose(dict(kind="lantern"), "Kyoto"), "chochin")
        row = dict(kind="paperRow", count=4, spacing=3, art="blossom", nightOnly=True)
        k = lamps.make(row)
        self.assertEqual([p["at"][0] for p in k.lights], [-4.5, -1.5, 1.5, 4.5])
        self.assertTrue(all(p["nightOnly"] for p in k.lights))
        self.assertTrue(k.textures["Paper"].startswith(b"\x89PNG"))
        self.assertFalse(lamps.make(dict(row, lit=False)).lights)
        self.assertLess(len(lamps.make(row, "low").glb()), len(k.glb()))
        with self.assertRaises(ValueError):
            lamps.make(dict(row, count=31))

    def test_sliding_cell_clearance(self):
        brief = dict(entrance_library.scenes("high"))["Cells"]
        with tempfile.TemporaryDirectory() as d:
            scene, report, _ = assemble.build(brief, Path(d) / "clear")
            self.assertFalse(report["issues"])
            self.assertEqual(len(scene["fixtures"]), 2)
            brief["instances"][-1]["x"] = -16
            _, report, _ = assemble.build(brief, Path(d) / "blocked")
            self.assertTrue(
                any(issue[1] == "travel obstruction" for issue in report["doorTravel"])
            )

    def test_embedded_leaf(self):
        o = dict(
            kind="wall",
            door="open",
            entry=dict(design="vented", motion="swing"),
            width=16,
            height=11,
            id="Service",
            x=0,
            y=0,
            z=0,
            scale=1,
            yaw=90,
        )
        import masonry

        k = masonry.wall(o, False, (4, 7))
        self.assertEqual(len(k.entries), 1)
        self.assertIn("EntryLeaf0_Steel", k.groups)
        boxes = assemble.proxy(o, k, 0, (4, 7))
        self.assertEqual(sum(p["id"].endswith("_leaf0") for p in boxes), 1)
