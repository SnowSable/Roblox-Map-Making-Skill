import math

# ruff: noqa: E402
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import shapely as sh
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import art_direction
import assemble
import clearance
import escort
import layout_check
import library
import materials
import pieces
import reference_fit
import shrine
import windows
import world


class WorldTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name)
        self.roster = {
            "complete": True,
            "characters": [
                dict(id="Giant", height=8, width=3, maxScale=1.5),
                dict(id="Crab", height=4, width=7),
            ],
        }
        self.route = dict(id="Pass", kind="walk", points=[[0, 0, 5], [0, 0, -5]])
        self.view = dict(id="door", eye=[0, 5, 20], target=[0, 4, 0], aspect=1.5, fov=66)

    def test_limits(self):
        person = clearance.profiles(self.roster)
        self.assertEqual(
            (person["tallest"], person["widest"], person["minHeight"], person["minWidth"]),
            ("Giant", "Crab", 12.5, 7.5),
        )
        wall = layout_check.Box.read(dict(id="limbo", base=[0, 9, 0], size=[20, 1, 1]))
        r = clearance.sweeps([wall], [self.route], self.roster)
        self.assertEqual([t["character"] for t in r["tests"] if t["blockers"]], ["Giant"])
        self.assertFalse(clearance.sweeps([], [self.route], None)["verifiedAll"])

    def test_fit(self):
        pt = [1, 0, -2]
        views = [self.view, dict(self.view, id="b", eye=[10, 3, 12])]
        for v in views:
            v["pins"] = {"gate": reference_fit.project(v, pt).tolist()}
        data, diag = reference_fit.fit(
            dict(views=views, instances=[dict(anchor="gate", id="p")]), self.folder
        )
        self.assertFalse(diag["conflicts"])
        self.assertLess(math.dist(pt, data["anchors"]["gate"]), 0.0001)
        self.assertAlmostEqual(data["instances"][0]["z"], -2)

    def test_synthetic_match(self):
        for name, value in (("a", 12), ("b", 200)):
            Image.new("RGB", (100, 80), (value, 120, 97)).save(self.folder / (name + ".png"))
        a = self.folder / "a.png"
        b = self.folder / "b.png"
        self.assertEqual(reference_fit.compare(a, a)["loss"], 0)
        self.assertGreater(reference_fit.compare(a, b)["loss"], 0.07)
        self.assertEqual(
            art_direction.infer(dict(views=[dict(self.view, image=a)]))["features"]["trees"], "rounded"
        )

    def test_visual_grammar(self):
        f = art_direction.infer(dict(concept="low-poly town with detailed trees"))["features"]
        self.assertEqual((f["architecture"], f["trees"]), ("low", "leafy"))
        for roof in ("flat", "gable", "hip", "pagoda", "spire", "dome"):
            k = pieces.building(dict(roof=roof), (7.5, 12.5))
            self.assertTrue(k.groups["Roof"])
            self.assertTrue(k.groups["Coping"])
        self.assertIn("Horn", shrine.make(dict(kind="oniGate"), (7.5, 12.5)).groups)
        for name in ("arcade", "dormer", "gable"):
            k = windows.bay(name)
            self.assertIn("Glass", k.groups)

    def test_explicit_xml(self):
        def model(name):
            return f'<Item class="Model"><Properties><string name="Name">{name}</string></Properties><Item class="Part"><Properties><Vector3 name="size"><X>3</X><Y>12</Y><Z>2</Z></Vector3></Properties></Item></Item>'

        f = self.folder / "sample.rbxmx"
        f.write_text("<roblox>" + model("StarterCharacter") + model("Giant") + "</roblox>")
        result = clearance.measure_xml(f, ["Giant"])
        self.assertEqual([v["height"] for v in result], [12])

    def test_rounded_trunk(self):
        k = art_direction.simple_tree("rounded", "garden", 20, 1, False)
        o = dict(id="maple", kind="garden", x=0, y=0, z=0, scale=1, yaw=0, height=20)
        proxy = assemble.proxy(o, k, 0, (4.5, 8))[0]
        self.assertGreaterEqual(proxy["size"][0], 20 * 0.068 * 2)

    def test_swept_turn(self):
        meta = dict(size=[4, 5, 10], collider=dict(center=[0, 2.5, 0]), min=[-2, 0, -5], max=[2, 5, 5])
        ground = SimpleNamespace(region=sh.box(-50, -50, 50, 50))
        route = dict(self.route, points=[[0, 0, 12], [0, 0, 0], [10, 0, 0]])
        post = dict(id="corner", base=[3.3, 0, -3.3], size=[0.16, 6, 0.16])
        report = dict(issues=[], clearance=clearance.profiles())
        plan = dict(objects=[post], routes=[route])
        out = escort.audit(dict(route="Pass", margin=0), meta, plan, report, ground)
        self.assertTrue(out["blockers"])
        self.assertEqual(out["checkpoints"][1]["point"], [0, 0, 1])
        post["base"] = [-8, 0, -8]
        self.assertFalse(escort.audit(dict(route="Pass"), meta, plan, report, ground)["blockers"])

    def test_rejection(self):
        with self.assertRaises(ValueError):
            world.check_views([dict(self.view, id="../x")])
        with self.assertRaises(ValueError):
            world.candidate(
                dict(
                    instances=[dict(id="a", protected=True)], refinements=[dict(objects={"a": {"x": 7}})]
                ),
                1,
                0,
            )

    def test_real_build(self):
        src = dict(
            views=[self.view],
            instances=[dict(id="Portal", kind="arch", x=0, z=0)],
            terrain=dict(segments=12, relief=0),
            roster=self.roster,
            routes=[self.route],
            style="lowpoly",
        )
        file = self.folder / "test.json"
        assemble.write(file, src)
        world.run(
            SimpleNamespace(
                brief=file,
                out=self.folder / "build",
                rounds=0,
                render=False,
                strict=False,
                roster=None,
                review=None,
            )
        )
        folder = self.folder / "build/pass_00"
        report = clearance.load(folder / "report.json")
        self.assertEqual(report["issues"], [])
        self.assertTrue(report["clearance"]["verifiedAll"])
        self.assertFalse(clearance.load(folder / "quality.json")["passed"])
        self.assertTrue(list(library.search(folder, "arch"))[0]["verified"])

    def test_pbr(self):
        kit = pieces.arch(8, 10)
        doc, data = materials.read_glb(materials.export(kit, self.folder, {}, materials.ARCH))
        for mesh in doc["meshes"]:
            attrs = mesh["primitives"][0]["attributes"]
            if "TEXCOORD_0" not in attrs:
                continue
            a = doc["accessors"][attrs["TANGENT"]]
            v = doc["bufferViews"][a["bufferView"]]
            ts = np.frombuffer(data, dtype="<f4", count=a["count"] * 4, offset=v["byteOffset"]).reshape(
                (-1, 4)
            )
            self.assertTrue(np.allclose(np.linalg.norm(ts[:, :3], axis=1), 1))


if __name__ == "__main__":
    unittest.main()
