"""High surface review fixtures. These tests never claim Studio results."""
from pathlib import Path
import sys
import unittest
import tempfile
import numpy as np
from PIL import Image

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import field_runtime as fr, phase_two, surface_checks as sc, surface_physics as phys

class PhaseTwo(unittest.TestCase):
    def test_gust(self):
        for x in (-1,1):
            moved=[]
            for role in ('root','tie','trunk','branch','cloth','tip'):
                point=fr.gust((x,0,0),.5,[0,0,0],[0,3,0],role)
                moved.append(point[0]*x)
                self.assertAlmostEqual(np.linalg.norm(point),3)
            self.assertEqual(moved[:2],[0,0])
            self.assertEqual(sorted(moved),moved)
            self.assertGreater(moved[-1],0)
        self.assertEqual(fr.gust([0,0,0],0,[0,0,0],[0,2,0]),[0,2,0])

    def test_water(self):
        ops=[dict(type='box',at=[4,3,1],params=dict(p=[0,0,0],sz=[10,2,10],role='Water'))]
        self.assertEqual(phys.water(ops,7)[0]['params']['p'][1],3)
        self.assertEqual(ops[0]['params']['p'][1],0)
        with self.assertRaises(ValueError):phys.water(ops,float('nan'))

    def test_gaps(self):
        cells=[dict(id='c',at=[0,0,0],aperture=True)]
        empty=np.zeros((0,3,3))
        self.assertEqual(len(fr.placement(empty,cells,[0,1,0])['effects']),1)
        for wall,keep in [(np.array([[[-3,4,-2],[0,4,3],[3,4,-2]]]),[]),(empty,[[0,0,2]])]:
            self.assertFalse(fr.placement(wall,cells,[0,1,0],keep)['effects'])
        with self.assertRaises(ValueError):fr.placement(empty,cells,[0,-1,0])

    def test_designed_rhythm(self):
        ids=list(range(8))
        image=np.zeros((28,160,3),np.uint8)
        masks={x:np.zeros(image.shape[:2],bool) for x in ids}
        for x,m in masks.items():m[4:16,20*x:20*x+12]=True
        views=[(image,masks),(image,{i:np.roll(m,i,axis=0) for i,m in masks.items()})]
        self.assertEqual(len(sc.repetition(views,ids)['confirmed']),7)
        self.assertFalse(sc.repetition(views,ids,ids)['confirmed'])
        with self.assertRaises(ValueError):sc.repetition(views[:1],ids)

    def test_coverage(self):
        levels={k:[dict(verified=True,triangles=40)] for k in ('near','mid','far')}
        cells={'A':dict(center=[0,1,0],rise=.67,levels=levels)}
        result=fr.transitions(cells)
        self.assertEqual(result['missing'],0)
        self.assertGreater(result['retries'],0)
        levels['near'][0]['verified']=False
        self.assertEqual(fr.transitions(cells)['missing'],0)
        levels['far'].clear()
        with self.assertRaises(ValueError):fr.transitions(cells)

    def test_cards_and_double(self):
        with tempfile.TemporaryDirectory() as root:
            x=Path(root)/'x.png'
            y=Path(root)/'y.png'
            Image.new('RGB',(10,10),'white').save(x)
            Image.new('RGB',(10,10),'black').save(y)
            boxes={'patch':(0,0,10,10)}
            self.assertNotIn('regions',sc.parity(x,y,boxes))
            self.assertTrue(sc.parity(x,y,boxes,True)['regions']['patch']['review'])
            self.assertFalse(sc.parity(x,x,boxes,True)['regions']['patch']['review'])
            self.assertFalse(sc.cavity(x,x)['inspect'])
            self.assertTrue(sc.cavity(x,x,passes=2)['inspect'])
            self.assertTrue(sc.cavity(x,y)['inspect'])

    def test_recipes(self):
        rocks=dict(phase_two.recognition())
        self.assertEqual(len({r['name'] for r in rocks.values()}),12)
        self.assertEqual(len(dict(phase_two.plants())),12)
        street=list(dict(phase_two.weather()).values())
        for item in street[1:]:
            for key in ('views','seed','operations'):
                self.assertEqual(street[0][key],item[key])
        self.assertTrue(all(x['quality']=='high' for x in street))

