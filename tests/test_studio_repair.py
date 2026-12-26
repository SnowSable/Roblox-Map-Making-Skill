from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from kit_geometry import Kit
import studio_repair as sr


class ConservativeFixes(unittest.TestCase):
    def repair(self,kit):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d)/"Studio.glb"
            original = kit.glb()
            src.write_bytes(original)
            report = sr.repair(src,Path(d)/"Closed.glb")
            self.assertEqual(src.read_bytes(),original)
            self.assertFalse(report["ready"])
            self.assertFalse(report["studioVerified"])
            return report

    def test_flat_sheet(self):
        k = Kit()
        k.face("Sheet",(155,109,50),(0,0,0),(0,0,1),(1,0,1),(1,0,0))
        r = self.repair(k)
        self.assertTrue(r["geometryReady"],r)
        self.assertEqual(r["triangles"],12)
        self.assertEqual(r["topology"]["Sheet"]["signedVolume"],.004)

    def test_folded_botanical_spray(self):
        k = Kit()
        for sign in (1,-1):
            k.face("Foliage",(75,104,55),(0,0,0),(sign,0,.14),(sign,1,.14),(0,1,0))
        r = self.repair(k)
        self.assertEqual(r["triangles"],8)
        self.assertEqual(r["before"]["windingErrors"],1)
        self.assertTrue(r["geometryReady"],r)

    def test_unknown_form_stays_unapproved(self):
        k = Kit()
        k.face("ExposedPlate",(99,109,108),(0,0,0),(0,0,1),(1,0,1))
        r = self.repair(k)
        self.assertFalse(r["repairs"])
        self.assertFalse(r["geometryReady"])
        self.assertTrue(r["skipped"])
        self.assertEqual(r["boundaryEdges"],3)


if __name__=="__main__":
    unittest.main()
