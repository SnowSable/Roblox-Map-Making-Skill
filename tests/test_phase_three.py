"""Phase 3 offline checks. Never count synthetic data as a live session."""
from pathlib import Path
import sys, unittest, tempfile, copy
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import surface_controls, quality_matrix, walk_evidence, evidence_browser
import repair_review, scene_proof, blind_review, transfer_checks
from unittest.mock import patch

class PhaseThree(unittest.TestCase):
    def test_controls(self):
        tests=surface_controls.run()
        self.assertEqual(len(tests),36)
        self.assertEqual([x for x in tests if not x['matched']],[])

    def test_tiers(self):
        for mode in quality_matrix.MODES:
            plan=quality_matrix.schedule(mode,['Lift'],['Cloud','Bird','Wind'])
            self.assertIn('Lift',plan['active'])
            self.assertEqual(plan['features']['quality'],mode)
            if mode.endswith('slop'):self.assertEqual(plan['active'],['Lift'])

    def test_eligibility(self):
        def score(n,cost=100):
            return {'Sections.glb':dict(error=n,cost=cost,ids=np.array(['x','y']),signature=dict(x=n,y=2))}
        base=score(1)
        self.assertFalse(repair_review.compare(base,score(.1,105),'x'))
        for trial in (score(1),score(2),score(0,106)):
            self.assertTrue(repair_review.compare(base,trial,'x'))
        bad=score(.2)
        bad['Sections.glb']['signature']['y']=3
        self.assertTrue(repair_review.compare(base,bad,'x'))

    def test_stop(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'locked'
            data=dict(operations=[dict(id='Rock',locked=True)])
            self.assertEqual(repair_review.run(data,'Rock','at',[],path)['stop'],'locked')
            self.assertTrue((path/'Decision.json').is_file())
            with self.assertRaises(FileExistsError):repair_review.run(data,'Rock','at',[],path)

    def test_savings(self):
        safe=dict.fromkeys('route grass silhouette bearings closed underside locks'.split(),True)
        def evaluate(n,**kw):
            return scene_proof.admit_saving({'bytes':8},{'bytes':n},'bytes',dict(safe,**kw))['eligible']
        self.assertTrue(evaluate(6))
        self.assertFalse(evaluate(8))
        self.assertFalse(evaluate(6,hidden=True))
        for key in safe:self.assertFalse(evaluate(6,**{key:False}))

    def test_walk(self):
        job=dict(owners=['Road'],rigs=['R15'],routes=['Turn'],buildHash='sample',bindings=['oak'],
                 streaming=True,cameraClearance=.6,speeds={'walk':16})
        samples=[dict(owner='Road',time=i,proxy=.11,surface=.045,snag=False,blocked=False,buried=False,missingDeck=False) for i in range(2)]
        record=dict(studioBuild='synthetic',buildHash='sample',verifiedBindings=['oak'],streaming=True,
                    cameraClearance=.6,isolated=dict(tests=1,misses=0,high=0,worst=.01),
                    runs=[dict(rig='R15',route='Turn',direction=k,pace='walk',speed=16,reachedEnd=True,
                               samples=copy.deepcopy(samples)) for k in ('forward','reverse')])
        self.assertTrue(walk_evidence.review(job,record)['passed'])
        record['runs'][0]['samples'][1]['surface']=.046
        self.assertEqual(walk_evidence.review(job,record)['failures'][0]['time'],1)
        record['runs'].pop()
        with self.assertRaises(ValueError):walk_evidence.review(job,record)

    def test_review(self):
        with tempfile.TemporaryDirectory() as td:
            (Path(td)/'Reviewer1.csv').write_text('Brief,Panel,Reason')
            with self.assertRaises(ValueError):blind_review.evaluate(Path(td))

    def test_lookup(self):
        for k in ['reserved','withheld','evaluatorOnly']:
            self.assertFalse(evidence_browser.public({k:True}))
        rows=[dict(id='MODE-HIGH',subject='Gate',family='course',terms='path')]
        self.assertEqual(evidence_browser.find(rows,'mode-high'),rows)
        self.assertFalse(evidence_browser.find(rows,'gate without path'))

    def test_double_relief(self):
        with patch.object(scene_proof,'load',return_value=[dict(name='Wall',tile='square_stud')]),patch.object(scene_proof,'streams',return_value=[
            ('A','StudRelief_Wall','Stud',[],[0],{},{}),
            ('A','Wall','Face',[True],np.array([[[0.,0.,0.],[0.,1.,0.],[1.,0.,0.]]]),
             {'TEXCOORD_0':np.array([[[0.,0.],[0.,1.],[1.,0.]]])},{'name':'Wall'})]):
            with self.assertRaisesRegex(ValueError,'Double relief'):transfer_checks.pitch(Path('.'),'World.glb',['Wall'])

