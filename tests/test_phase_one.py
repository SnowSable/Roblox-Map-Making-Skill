import unittest,tempfile,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import field_capture as fc,surface_lab,photo_review,field_matrix,surface_review
import numpy as np
from PIL import Image

class CaptureTests(unittest.TestCase):
    def test_replay(self):
        a=dict(name='A',time=0,eye=[0,1,3],target=[0,1,1],fov=70)
        b=dict(a,name='B',time=1,eye=[1,1,3])
        self.assertEqual(list(fc.replay([a,b],2))[1]['eye'],[.5,1,3])
        with self.assertRaises(ValueError):list(fc.replay([b,a]))
        self.assertIn('track',fc.record({})['unspecified'])
        with self.assertRaises(ValueError):fc.record(dict(target=dict(frameMs=-1)))
    def test_hidden(self):
        issues=[]
        plan=dict(priorityViews={'A':['Floor/EarthCut','Trail/SweepTrail0']})
        fc.check_view(plan,'A',{'Floor/EarthCut':50},issues)
        self.assertEqual(issues[0][-1],'Trail/SweepTrail0')
        fc.check_view(plan,'B',{},issues)
        self.assertEqual(len(issues),2)
    def test_mips(self):
        x=np.tile(np.arange(32,dtype=float)[:,None,None],(1,32,3))
        m=surface_lab.inspect_mips(x,'color')
        self.assertEqual(len(m),4)
        self.assertTrue(all(a[1]==0 for a in m))
        hits=surface_lab.flags(dict(seams=dict(normal=[[1,1],[1,2.2]]),decoded={}))
        self.assertEqual((hits[0]['mip'],hits[0]['axis']),(1,'U'))
    def test_roles(self):
        for k,recipe in field_matrix.cases().items():
            plan=recipe['texturePlan']
            self.assertIsInstance(plan['priority'],list)
            for v in recipe['views']:
                self.assertTrue(plan['priorityViews'].get(v['name'],plan['priorityViews'].get('*')))
    def test_crop(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            im=Image.fromarray(np.random.default_rng(42).integers(0,255,(96,96),dtype=np.uint8))
            im.save(root/'one.png')
            im.crop((12,12,84,84)).save(root/'two.png')
            self.assertTrue(photo_review.collisions([('a',root/'one.png'),('b',root/'two.png')]))
            self.assertEqual(photo_review.collisions([('a',root/'one.png'),('b',root/'one.png')])[0][-1],'same decoded pixels')

