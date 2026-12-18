import json
import struct
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from types import SimpleNamespace

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import concept
import direction
import performance


class AssetChecks(unittest.TestCase):
    def mesh(self, extra="", y=0.5):
        return ET.fromstring(f"""<roblox><Item class="MeshPart" referent="item">
        <Properties><string name="Name">Arch</string><bool name="Anchored">true</bool>
        <bool name="CanCollide">false</bool><bool name="CanQuery">false</bool>
        <bool name="CanTouch">false</bool><token name="RenderFidelity">1</token>
        <token name="CollisionFidelity">3</token>
        <Vector3 name="size"><X>.1</X><Y>{y}</Y><Z>.1</Z></Vector3></Properties>{extra}</Item></roblox>""")

    def test_dry_apply_repeat(self):
        tree = self.mesh()
        original = ET.tostring(tree)
        result = performance.inspect_xml(tree)
        self.assertEqual(ET.tostring(tree), original)
        self.assertEqual(
            {c[1]: c[3] for c in result["changes"]},
            {"CollisionFidelity": "2", "RenderFidelity": "0", "CastShadow": "false"},
        )
        performance.inspect_xml(tree, True)
        self.assertFalse(performance.inspect_xml(tree)["changes"])

    def test_protected_arch(self):
        for kind in ["Script", "TouchTransmitter", "ProximityPrompt", "ClickDetector"]:
            tree = self.mesh(f'<Item class="Attachment"><Item class="{kind}"/></Item>', 10)
            result = performance.inspect_xml(tree, True, decor=["item"])
            self.assertEqual(result["reviewContact"], ["Arch"])
            self.assertEqual([row[1] for row in result["changes"]], ["RenderFidelity"])
        result = performance.inspect_xml(self.mesh(), decor=["item"], protect=["Arch"])
        self.assertEqual(result["reviewContact"], ["Arch"])

    def test_invisible_trigger_and_rig(self):
        tree = self.mesh(y=7)
        p = tree.find("Item/Properties")
        ET.SubElement(p, "float", name="Transparency").text = "1"
        p.find("*[@name='CanTouch']").text = "true"
        result = performance.inspect_xml(tree, True)
        self.assertEqual(result["reviewContact"], ["Arch"])
        self.assertEqual(p.find("*[@name='CastShadow']").text, "false")
        self.assertEqual(p.find("*[@name='CanTouch']").text, "true")
        self.assertEqual(p.find("*[@name='CollisionFidelity']").text, "3")
        self.assertFalse(performance.inspect_xml(self.mesh('<Item class="Humanoid"/>'))["changes"])

    def test_batch(self):
        roles = ["Wall", "Lintel", "Grass1", "Door", "Glass", "Glow", "Roof", "Molding", "Custom"]
        kit = SimpleNamespace(groups={n: [i] for i, n in enumerate(roles)}, textures={"Custom": 1})
        result = performance.batch(kit, {}, dict.fromkeys(roles, "stone"))
        self.assertEqual(result, {"Wall": ["Wall", "Lintel"]})
        self.assertEqual(sorted(sum(kit.groups.values(), [])), list(range(len(roles))))

    def test_instancing_and_profile(self):
        doc = dict(
            scenes=[dict(nodes=[0, 1])],
            nodes=[dict(mesh=0)] * 2,
            meshes=[dict(primitives=[dict(attributes=dict(POSITION=0))])],
            accessors=[dict(count=18000)],
        )
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "cost.glb"
            data = json.dumps(doc).encode()
            data += b" " * (-len(data) % 4)
            path.write_bytes(
                struct.pack("<4sIII4s", b"glTF", 2, len(data) + 20, len(data), b"JSON") + data
            )
            result = performance.glb(path, "low_mobile")
            self.assertEqual((result["placedTriangles"], result["uniqueTriangles"]), (12000, 6000))
            self.assertTrue(result["warnings"])
            self.assertFalse(performance.glb(path, "desktop")["warnings"])

    def test_contours(self):
        root = ROOT / "references"
        spec = json.loads((root / "contour.json").read_text())
        result, stats = concept.resolve(spec, root)
        self.assertEqual(result["parts"][0]["shape"], "loft")
        self.assertFalse(stats[0]["needsReview"])
        self.assertLess(stats[0]["finalMaxError"], stats[0]["initialMaxError"])
        self.assertEqual(spec["parts"][0]["shape"], "contour")

    def test_mask_and_missing_depth(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            mask = Image.new("RGBA", (24, 24))
            mask.paste((200, 80, 60, 255), (7, 2, 17, 22))
            mask.save(root / "shape.png")
            part = dict(front=dict(image="shape.png"), height=6, id="Hull")
            with self.assertRaises(ValueError):
                concept.fit_part(part, root)
            part["depth"] = 4
            _, stats = concept.fit_part(part, root)
            self.assertEqual(stats["size"], [3, 6, 4])
            self.assertTrue(stats["depthInferred"])

    def test_reference_controls(self):
        o = dict(id="Hall", measure={"rise": ["a", "b"]}, scale=2)
        brief = dict(
            instances=[o],
            anchors={"a": [1, 3, 3], "b": [1, 13, 3]},
            optimize=[dict(id="Hall", field="rise", range=[3, 7])],
        )
        diag = dict(landmarks={"a": {"accepted": False}}, conflicts=[], views={})
        direction.measured(brief, diag)
        self.assertNotIn("rise", o)
        self.assertTrue(diag["conflicts"])
        diag["landmarks"]["a"]["accepted"] = True
        direction.measured(brief, diag)
        self.assertEqual(o["rise"], 5)
        self.assertTrue(direction.tuning(brief, 0))
        self.assertEqual(o["rise"], 6)
        o["protected"] = True
        with self.assertRaises(ValueError):
            direction.tuning(brief, 1)
