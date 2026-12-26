import sys,unittest,json,tempfile
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import sections,workshop,site_trials,field_lab,field_matrix,field_review,transfer_recovery,field_probe,route_review

class SiteChecks(unittest.TestCase):
    def test_wet_and_dry(self):
        wet,dry=[sections.Section('high',3).build([dict(type='valley',params=dict(wet=w))]) for w in (True,False)]
        self.assertEqual(wet.collision,dry.collision)
        self.assertIn('Rush',wet.k.groups)
        self.assertNotIn('Rush',dry.k.groups)
        self.assertNotIn('EarthFlow',dry.k.groups)
        for role in ['EarthFlow','EarthCut']:
            g=wet.k.groups[role]
            self.assertEqual(len(wet.k.uv[role]),len(g)*3)
            stats=transfer_recovery.sm.topology(np.array([r[0] for r in g]))
            self.assertFalse(any(stats[k] for k in transfer_recovery.sr.PROBLEMS))
    def test_bearings(self):
        data=field_lab.quay()
        s=sections.Section('low',1).build(data['operations'])
        self.assertFalse(field_review.contacts(s.parts,data['bearings']))
        parts=[p for p in s.parts if p['role']!='Post']
        missing=field_review.contacts(parts,data['bearings'])
        self.assertEqual(len(missing),24)
        self.assertEqual(sum(r[0].startswith('Seat') for r in missing),8)
    def test_level_forks(self):
        data=field_matrix.cases()['Market']
        s=sections.Section('high',1).build(data['operations'])
        self.assertEqual(len(s.alignments),3)
        np.testing.assert_allclose(s.alignments[1]['rows'][0][2],(4.,0.,24.),rtol=0,atol=1e-6)
        self.assertFalse(workshop.sweep(s,data['rig']))
    def test_reject_invalid_forks(self):
        for branches in [[[10,1,6,8]],[[10,1,6,8],[11,1,5,10]]]:
            with self.assertRaises(ValueError):
                sections.Section('low',3).route([[0,0,0],[20,2,0]],branches=branches)
        with self.assertRaises(ValueError):
            sections.Section('low',3).route([[0,0,0],[20,0,0]],branches=branches)
    def test_profile(self):
        for profile in [[[0,7,0],[1,9,0]],[[0,5,0],[1,8,.5]],[[.1,6,0],[1,7,0]],[[0,6,0],[.03,8,0],[1,8,0]]]:
            with self.assertRaises(ValueError):sections.Section('high',1).route([[0,0,0],[25,0,0]],sections=profile)
    def test_inside_retaining_wall(self):
        data=field_lab.ridge()
        data['operations']=data['operations'][1:2]
        data['views'][1]['eye']=[-8,5,-43]
        with tempfile.TemporaryDirectory() as d:
            r=workshop.build(data,Path(d)/'bad','low')
            self.assertIn(['Trail','Retaining wall','Reverse','camera inside solid'],r['geometryFindings'])
    def test_camber_coverage(self):
        data=field_lab.ridge()
        data['operations']=data['operations'][1:2]
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'case'
            self.assertFalse(field_lab.issues(workshop.build(data,root,'low',True)))
            self.assertIn('Raycast',field_probe.probe(root))
            workshop.save(root/'collision.json',[])
            self.assertIn('unsupported proxy',route_review.check(root)[0]['findings'])
    def test_obstruction(self):
        triangle=np.array([[[0,0,2],[1,0,2],[0,1,2]]],float)
        a=np.array([.2,.2,0])
        self.assertEqual(field_review.hit(a,a+[0,0,4],triangle),.5)
        self.assertEqual(field_review.hit(a,a+[0,0,1],triangle),1.)
    def test_repair_guards(self):
        base=dict(blocked={'a':'A','b':'B'},failures=[],cost=100,warnings=[],views=True)
        new=dict(base,blocked={'b':'B'})
        self.assertTrue(field_review.choose(base,new,1.05))
        for change in [dict(failures=['gap']),dict(cost=106),dict(blocked={'c':'A'}),dict(warnings=['black']),dict(views=False)]:
            self.assertFalse(field_review.choose(base,dict(new,**change),1.05))
    def test_foundation(self):
        x=np.array([[[0,0,0],[0,0,1],[1,0,1]],[[0,0,0],[1,0,1],[1,0,0]]],float)
        self.assertIsNotNone(transfer_recovery.foundation(x))
        self.assertIsNone(transfer_recovery.foundation(x[:1]))
    def test_winding(self):
        x=np.array([[[0,0,0],[0,0,1],[1,0,1]],[[0,0,0],[.1,0,0],[1,0,1]]],float)
        self.assertEqual(transfer_recovery.fix_orientation(x),[1])

