import unittest,sys
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import surface_install as inst,ground_field as gf,botanical,sections,surface_trials as st,field_review,binding_proof

class SurfaceField(unittest.TestCase):
    def test_mounts(self):
        for q in ('high','medium','low','slop','studhigh'):
            data=inst.sample(37,True,quality=q)
            built=sections.Section(q,604).build(data['operations'])
            self.assertFalse(field_review.contacts(built.parts,data['bearings']))
    def test_palm_winding(self):
        for far in (True,False):
            faces=botanical.natural('palm',2,14,1,far).groups['Foliage']
            self.assertGreater(len(faces),1000)
            det=np.linalg.det([v for v,_,_ in faces]).reshape(-1,8)
            self.assertGreater(float(det.sum(axis=1).min()),0)
    def test_portal(self):
        keep=gf.reservations([dict(type='tunnel',yaw=90,params=dict(length=40,width=22))])
        self.assertFalse(gf.clear(keep,19,10,1))
        self.assertTrue(gf.clear(keep,0,14,1))
    def test_support(self):
        built=sections.Section('high',1).build([dict(type='box',id='Soil',params=dict(role='Soil',p=[0,2,0],sz=[24,2,24],color=[145,104,80]))])
        pts=[dict(point=[i,50,0],species='oak',height=4) for i in range(-18,19)]
        accepted=st.populate(built,pts)
        self.assertTrue(accepted)
        self.assertTrue(all(abs(o['at'][0])<=12 and abs(o['at'][1]-2.96)<.001 for o in accepted))
        self.assertEqual(st.populate(built,[dict(p,water=4) for p in pts]),[])
    def test_conflicting_owners(self):
        with self.assertRaises(ValueError):binding_proof.override(dict(finishLocks=dict(Wall='oak')),dict(materials=dict(Wall='cast_iron')))
    def test_timing(self):
        report={'textureMiB_RGBA8Mips':4,'regions':[dict(tile='oak'),dict(tile='sand')],'views':{n:{str(i):dict(pixels=50,below1080p=1)} for i,n in enumerate(['A','B'])}}
        self.assertEqual(st.rank(report,'desktop',durations=dict(A=1,B=4))['priority'][0],'sand')
        with self.assertRaises(ValueError):st.rank(report,'desktop',durations=dict(A=float('nan')))

