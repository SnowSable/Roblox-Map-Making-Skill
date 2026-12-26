"""Catalog lookup works with both the verified vault and portable metadata."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import fieldbook
import vault_link


class FieldbookTests(unittest.TestCase):
    def test_offline(self):
        with vault_link.session(Path("."),True):
            rows=fieldbook.search(["R318","R096","E002","r318"])
            self.assertEqual([p['id'] for p in rows],["R318","R096","E002"])
            self.assertEqual(rows[2]['file'],"Equipment/E002.jpg")
            self.assertEqual(rows[1]['scope'],"group")
            self.assertEqual(rows[2]['scope'],"photo")
            self.assertEqual(rows[0]['catalog'],"offline")
            self.assertTrue(all(r['source'].startswith('https://') and r['observation'] for r in rows))
            self.assertFalse(fieldbook.search("R99999 storm drain"))
            self.assertFalse(fieldbook.search("R015",0))
            self.assertFalse(fieldbook.search("xyzzyunmatched"))
            self.assertRaises(ValueError,fieldbook.search,"tower",-1)

    def test_ranked(self):
        with vault_link.session(Path("."),True):
            for phrase,want in (("storm drain","R110"),("clay roof tiles","R517"),
                                ("cast iron drain","R110"),("R15 storm drain","R110"),
                                ("marine railway","E002"),("tea withering","E003"),
                                ("alpine return bullwheel","E001")):
                with self.subTest(query=phrase):
                    self.assertEqual(fieldbook.search(phrase,1)[0]['id'],want)
            self.assertTrue(fieldbook.search('shoji')[0]['subject'].startswith('Sh'))
            self.assertEqual(fieldbook.search("kerb"),fieldbook.search('curb'))
            self.assertIn('grated',fieldbook.search("grated platform")[0]["observation"])
            self.assertTrue(all(r['group']==36 for r in fieldbook.search("grass boundaries",3)))

    def test_precedence_and_integrity(self):
        with tempfile.TemporaryDirectory() as name,vault_link.session(Path(name).resolve(),False) as usage:
            root=Path(name)
            book=root/'Assets'/fieldbook.CATALOG
            book.parent.mkdir(parents=True)
            doc=dict(groups=[dict(n=1,title="Bridges",observe="Joint footprint")],
                     photos=[dict(id="R001",file="Photos/object.jpg",subject="Object",
                                  group=1,name="Test object",source="https://example.com/photo")])
            book.write_text(json.dumps(doc),encoding="utf8")
            image=fieldbook.search("R001")[0]
            self.assertEqual(image["title"],"Test object")
            self.assertEqual(image["catalog"],"vault")
            self.assertIn(fieldbook.CATALOG,usage["assets"])
            self.assertEqual(fieldbook.search("E002")[0]["catalog"],"offline")
            doc["photos"][0]["file"]="../outside.jpg"
            book.write_text(json.dumps(doc),encoding="utf8")
            with self.assertRaises(ValueError):
                fieldbook.search("R001")


if __name__=="__main__":
    unittest.main()
