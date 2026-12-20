"""Verify the exported frame against the roof surface on both ends of a building."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import pieces


class GableTests(unittest.TestCase):
    def test_gable_joints(self):
        for bays, rise, tier, minimum in [(1, 7, "medium", (3, 7)), (3, 5.44, "high", (3, 7)),
                                          (5, 3, "high", (6, 10))]:
            with self.subTest(bays=bays, rise=rise):
                k = pieces.building(dict(roof="gable", style="town", bays=bays, floors=1,
                                         depth=16, rise=rise, _tier=tier), minimum)
                def points(role):
                    return {p for face, _, _ in k.groups[role] for p in face}
                wall = points("Gable")
                low, high = min(p[1] for p in wall), max(p[1] for p in wall)
                eave = max(abs(p[0]) for p in wall)
                cap = max(abs(p[0]) for p in wall if p[1] == high)
                def slope(x):
                    return high - (high - low) * max(0, abs(x) - cap) / (eave - cap)

                for z in (min(p[2] for p in wall), max(p[2] for p in wall)):
                    # Check both edges of every cut, including the centre post.
                    posts = {(x, y) for x, y, depth in points("Pillar")
                             if abs(depth - z) < 0.11 and y > low}
                    self.assertEqual(len(posts), 18)
                    for x, y in posts:
                        self.assertAlmostEqual(y, slope(x))
                    ends = {(x, y) for x, y, depth in points("Beam")
                            if abs(depth - z) < 0.15 and y > low}
                    self.assertEqual(len(ends), 8)
                    for x, y in ends:
                        self.assertAlmostEqual(y, slope(x))

    def test_distant_and_other_roofs_skip_frame(self):
        for kind, far in (("gable", True), ("hip", False), ("flat", False)):
            k = pieces.building(dict(roof=kind, floors=1, bays=1), (3, 7), far)
            self.assertFalse(k.groups.get("Barge"))
            for role in ("Beam", "Pillar"):
                self.assertFalse(any(p[1] > 11.37 and abs(p[2]+1.6) < 0.15
                                     for face, _, _ in k.groups[role] for p in face))

