import unittest,sys,json,copy,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'scripts'))
import acceptance as a,sections,workshop,fieldbook,brief_parts,discovery,vault_link,studio_mesh,botanical,ground_section
import numpy as np
class Review(unittest.TestCase):
    def test_faults(self):
        broken=[dict(eye=[0,4,0],targets=[[0,4,-10]],occluders=[dict(axes=np.eye(3),center=[0,4,-5],size=[4,4,1])]),
            dict(camera=[5],lockedCamera=[4]),dict(alpha=0),dict(dialBasis=np.diag([1,1,-1])),
            dict(opening=[1,9],rig=[3,7]),dict(curb=-1),dict(root=.3,grade=0),dict(damage=[7]*5),
            dict(grass=[1],blades=[]),dict(grass=[1],blades=[1],exclude=[1]),dict(water=[3,2,1]),
            dict(water=[1,2],outlet=True),dict(region=[0]*9),dict(region=[255]*10),dict(region=[210]*9,snow=True),
            dict(lightLeak=True),dict(depth=0,depthRequired=True)]
        for part in ['gable','gutter','stair landing','pier','bank return','cave back','zone seam']:
            broken.append(dict(joints={part:[[0,0,0],[1,0,0]]}))
        for part in ['lintel','roof']:broken.append(dict(support={part:.05}))
        for row in broken:
            with self.subTest(row=row):
                report=a.check(dict(row,object='Test',view='Reverse'))
                self.assertEqual(len(report),1)
                self.assertEqual(report[0]['view'],'Reverse')
        self.assertFalse(a.check(dict(water=[1,1],intentionalPool=True,grass=[],blades=[],eye=[1],hiddenReveal=True)))
    def test_qa(self):
        self.assertEqual(a.release({})['import'],'unverified')
        b=dict(seed=9,operations=[dict(id='door'),dict(id='wall')],views=[])
        c=copy.deepcopy(b);c['operations'][1]['moved']=True
        self.assertEqual(a.delta(b,c,['door']),['wall'])
    def test_contract(self):
        self.assertIn('monastery',brief_parts.terms('a very long site description that starts here and only ends with a monastery'))
        self.assertEqual(discovery.interpret('no bell, lit clock')['exclude'],['bell'])
        self.assertEqual(discovery.interpret('no grass')['exclude'],['grass'])
        self.assertEqual(brief_parts.parse('snow on summit only')['scope'],[('snow','summit')])
        self.assertEqual(brief_parts.parse('no interior except the station lobby')['exceptions'],[('interior','station lobby')])
        self.assertNotIn('M',discovery.interpret('repair a roof ridge')['families'])
        with vault_link.session(Path('.'),True):
            self.assertEqual(fieldbook.search('P0045')[0]['id'],'P0045')
            self.assertFalse(fieldbook.search('P9999'))
            self.assertTrue(all('bell' not in r['subject'].lower() for r in fieldbook.search('clock no bell')))
    def test_habit(self):
        for age in ('young','adult','old'):
            for exposure in (-.7,.6):
                tree=botanical.make('pine',far=True)
                botanical.habit(tree,24,age,exposure)
                r=studio_mesh.topology(np.array([t for t,_,_ in tree.groups['Foliage']]))
                self.assertEqual([r[k] for k in ['invertedSolid','boundaryEdges','windingErrors']],[0]*3)
    def test_sections(self):
        for system in ['arch','truss','suspension','beam']:
            s=sections.Section('high',8)
            s.span(system=system,banks=(-3,1),bend=4 if system=='arch' else 0)
            self.assertTrue(s.links)
            self.assertTrue(s.collision)
        for mode in ['high','studhigh']:
            d=json.loads((root/'references/sections/01.json').read_bytes())
            d['operations']=[dict(type='meadow',params=dict(w=4,d=4))]
            with tempfile.TemporaryDirectory() as folder:
                p=Path(folder)/'test'
                r=workshop.build(d,p,mode,True)
                self.assertFalse(r['geometryFindings'])
                self.assertTrue(r['sectionTransfer']['geometryReady'])
                self.assertTrue(workshop.inspect_grass(p/'World.glb',[dict(owner='ground',coverage=[[44,0,0]])],mode))
    def test_solid(self):
        k=sections.Kit()
        k.face('Ground',(90,70,60),(0,0,0),(0,0,1),(1,0,1),(1,0,0))
        ground_section.support(k,'Ground',.1)
        r=studio_mesh.topology(np.array([t for faces in k.groups.values() for t,_,_ in faces]))
        self.assertEqual(r['boundaryEdges'],0)
        self.assertAlmostEqual(r['signedVolume'],.1)
