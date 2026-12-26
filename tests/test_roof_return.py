import unittest,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import roof_return as rr, sections,field_review,workshop,field_lab,visual_quality

class RoofReturn(unittest.TestCase):
    def test_seats(self):
        for mode in visual_quality.MODES[1:]:
            for pitch in (.32,.54,.94):
                design=rr.design(pitch=pitch)
                house=sections.Section(mode,9).build(design['operations'])
                self.assertEqual(field_review.contacts(house.parts,design['bearings']),[])
                posts=[p for p in house.parts if p['role']=='Post']
                self.assertEqual(len(posts),14)
                p=posts[3]
                p['size']=tuple(v-.68 if i==0 else v for i,v in enumerate(p['size']))
                p['center']=(p['center'][0],p['center'][1]-.34,p['center'][2])
                fail=field_review.contacts(house.parts,design['bearings'])
                self.assertEqual([q[:4] for q in fail],[['Gable0_0','unsupported','House','Post']])
    def test_transfer(self):
        with tempfile.TemporaryDirectory() as tmp:
            for mode in ('high','studhigh'):
                for opened in (False,True):
                    folder=Path(tmp)/(mode+str(opened))
                    result=workshop.build(rr.design(opened),folder,mode,True)
                    self.assertEqual(field_lab.issues(result),[])
                    self.assertEqual(field_review.inspect(folder)['bearings'],[])
    def test_valley(self):
        for pitch in (.31,.54,.94):
            house=sections.Section('high',9).build(rr.design(pitch=pitch)['operations'])
            def vertices(key):return {p for tri,_,_ in house.k.groups[key] for p in tri}
            edge=vertices('ReturnRoof0B') & vertices('ReturnRoof1B')
            self.assertEqual(len(edge),4)
            self.assertTrue({(0,10+6*pitch,0),(6,10,6)}<=edge)
            self.assertEqual(sum(p['role']=='DoorFrame' for p in house.collision),2)
    def test_invalid(self):
        for pitch in (0,-.5,2):
            with self.assertRaises(ValueError):
                sections.Section('high',9).build(rr.design(pitch=pitch)['operations'])

