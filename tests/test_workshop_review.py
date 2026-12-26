import unittest,sys,json,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'scripts'))
import workshop,section_probe,photo_review,brief_parts,fieldbook,vault_link
class Workshop(unittest.TestCase):
    def test_obstructed_camera(self):
        b=dict(owner='bank',role='plinth',center=[0,0,0],size=[4,4,4],axes=[[1,0,0],[0,1,0],[0,0,1]])
        c=dict(name='low',eye=[0,1,0],target=[0,0,8],fov=70)
        self.assertTrue(workshop.trapped_cameras([c],[b]))
        self.assertFalse(workshop.trapped_cameras([dict(c,eye=[0,3,1])],[b]))
    def test_missing_photo(self):
        d=json.loads((root/'references/pilot.json').read_bytes())['photos']
        with tempfile.TemporaryDirectory() as t:
            with self.assertRaises(ValueError):photo_review.audit(d[0],Path(t))
            f=Path(t)/'q.jpg'
            f.write_bytes(b'test')
            for change in [dict(license=''),dict(id='nonid'),dict(source='')]:
                with self.assertRaises(ValueError):photo_review.audit(dict(d[0],file=f.name,**change),Path(t))
    def test_probe(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'probe.json'
            p.write_text('[[],[]]')
            with self.assertRaises(ValueError):section_probe.script(p)
            p.write_text('[[],[[0,0,0,1,0,1]]]')
            self.assertIn('WorldModel',section_probe.script(p))
    def test_variants(self):
        with vault_link.session(Path('.'),True):
            a=brief_parts.ledger('Railway viaduct, no trains',fieldbook.search)
            self.assertIn('train',a['excluded'])
            self.assertTrue(a['subjects']['viaduct'])
            self.assertTrue(brief_parts.ledger('fish hatchery',fieldbook.search)['subjects'])
    def test_auto(self):
        d=json.loads((root/'references/sections/01.json').read_bytes())
        d['operations']=[dict(type='route',params=dict(points=[[0,0,8],[0,0,0]]))]
        with tempfile.TemporaryDirectory() as t:
            for k,v in [('mobile','low'),('desktop','medium')]:
                r=workshop.build(dict(d,profile=k),Path(t)/k,'auto')
                self.assertEqual(r['quality'],v)

