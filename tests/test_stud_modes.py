import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import visual_quality as q
import stud_world as sw
import zone_course
import rigged_animals as rigs
import vault_link


class StudTests(unittest.TestCase):
    def test_export(self):
        counts = []
        with tempfile.TemporaryDirectory() as folder:
            for mode in q.STUD_MODES:
                info = sw.export({"kind": "palm", "quality": "/" + mode}, folder)
                counts.append(info["blocks"])
                root = Path(folder) / ("palm_" + mode)
                xml = ET.parse(root.with_suffix(".rbxmx"))
                self.assertEqual(
                    {o.get("class") for o in xml.iter("Item")}, {"Model", "Part"}
                )
                self.assertEqual(len(xml.findall("./Item/Item")), info["blocks"])
                self.assertEqual(info["triangles"], 12 * info["blocks"])
                for obj in xml.findall("./Item/Item"):
                    faces = [
                        n
                        for n in obj.iter("token")
                        if n.get("name").endswith("Surface")
                    ]
                    self.assertEqual([n.text for n in faces], ["3"] * 6)
                raw = root.with_suffix(".glb").read_bytes()
                doc = json.loads(raw[20 : 20 + struct.unpack_from("<I", raw, 12)[0]])
                for m in doc["materials"]:
                    self.assertIn("normalTexture", m)
                    self.assertIn("baseColorTexture", m["pbrMetallicRoughness"])
                for m in doc["meshes"]:
                    for p in m["primitives"]:
                        self.assertIn("TEXCOORD_0", p["attributes"])
            self.assertGreater(counts[0], counts[1])
            self.assertGreater(counts[1], counts[2])
            self.assertEqual(counts[2], counts[3])
            for invalid in (0, 9, float("nan")):
                with self.assertRaises(ValueError):
                    sw.export({"kind": "garden"}, folder, spacing=invalid)

    def test_course_prefixes(self):
        for tier in (*q.STUD_MODES, "high", "medium", "low", "slop"):
            for cmd in ("/zone " + tier, "/zone /" + tier, "/zone" + tier):
                b = q.resolve_brief(
                    {"concept": "$kyronixstudiosmaps " + cmd + " Desert and cherry"}
                )
                self.assertEqual(b["quality"], tier)
                course = zone_course.prepare(b)["course"]
                self.assertEqual(
                    [e["theme"] for e in course["biomes"]], ["desert", "cherry"]
                )
                self.assertEqual(course["biomes"][0]["z1"], course["biomes"][1]["z0"])
        for cmd in ("/zone", "/zone stud", "/zonestud"):
            self.assertEqual(q.resolve_brief({"concept": cmd})["quality"], "studmedium")
        self.assertNotIn("zone", q.resolve_brief({"concept": "a /zone file"}))
        with self.assertRaises(ValueError):
            zone_course.prepare({"zone": {"biomes": []}})

    def test_course_lane(self):
        for mode in ("low", "studhigh", "studslop", "high"):
            b = zone_course.prepare(
                dict(
                    quality=mode,
                    zone=dict(
                        width=48, biomes=list(zone_course.THEMES), length=48, growth=0
                    ),
                )
            )
            plan = {"objects": []}
            chunks = list(zone_course.chunks(b, plan))
            self.assertEqual(len(chunks), len(zone_course.THEMES))
            for name, z, k in chunks:
                self.assertIn("Ground", k.groups)
                self.assertTrue(all(len(group) <= 8500 for group in k.groups.values()))
                for group in k.groups.values():
                    for tri, _, _ in group:
                        if max(y for x, y, z in tri) > 0.05:
                            self.assertGreaterEqual(
                                min(abs(x) for x, y, z in tri),
                                b["course"]["clearWidth"] / 2,
                            )

    def test_geology(self):
        import rock_forms
        for kind in rock_forms.KINDS:
            sample = dict(kind=kind, height=30, seed=17)
            hero = rock_forms.mesh(sample, "high", False, False)
            distant = rock_forms.mesh(sample, "low", False, True)
            blocks = rock_forms.mesh(sample, "medium", True, False)
            self.assertGreater(len(hero.groups["Outcrop"]), len(distant.groups["Outcrop"]))
            self.assertTrue(blocks.blocks)
            self.assertTrue(hero.shelves)
            self.assertAlmostEqual(sum(row[4] for row in hero.shelves), 30)
            self.assertEqual(hero.groups, rock_forms.mesh(sample, "high", False, False).groups)

    def test_rigs(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "animals.json"
            path.write_text(
                json.dumps(
                    dict(Fox=dict(path=["Fox"], clips=["Eat"], meshes=2, joints=2))
                )
            )
            rows = {rigs.PACK: dict(modes=rigs.ALLOWED, tags="fox")}
            with patch("map_vault.resolve", return_value=path):
                for mode in q.MODES:
                    b = dict(quality=mode, animals=[dict(species="fox", x=2, y=3, z=4)])
                    hits = vault_link.find(Path(folder), rows, "fox", "model", mode)
                    if mode in ("low", "slop", *q.STUD_MODES):
                        self.assertEqual(len(hits), 1)
                        self.assertEqual(rigs.placements(b, None)[0]["base"], [2, 3, 4])
                    else:
                        self.assertFalse(hits)
                        with self.assertRaises(ValueError):
                            rigs.placements(b, None)
                with self.assertRaises(ValueError):
                    rigs.placements(
                        dict(quality="low", animals=[dict(species="missing")]), None
                    )

