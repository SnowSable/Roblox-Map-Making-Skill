"""Design regressions with original subjects outside the example collection."""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import shapely as sh

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import art_direction
import design
import fabricate
import landforms
import playtest
import vault_link
import world


def study(name, parts):
    return dict(quality='medium', style=name, concept=name, textureSize=128,
        roster=dict(complete=True, characters=[]),
        artDirection=dict(basis='stylized', structure=name, materials='shell and inlaid trim',
                          light='cold daylight', features=dict(materials='paint', light='soft')),
        design=dict(request=name, loop='Approach from the east and inspect the apparatus',
            hero='Focus', reviewViews=['East'], referenceException='Geometry unit test',
            requirements=[dict(name='Mechanism', method='create', targets=['Focus'],
                proof=name, kinds=['form'], ops=[p['op'] for p in parts])]),
        terrain=dict(size=[80,80], segments=32, relief=0, erosion=0),
        instances=[dict(id='Focus', kind='form', parts=parts, x=0, z=0)],
        views=[dict(id='East', eye=[24,6,-19], target=[0,5,0], fov=65)],
        routes=[dict(id='Approach',kind='walk',points=[[32,-12],[10,-12]],width=5)])


def run_scene(src, rounds=0):
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)
        design.save(p/'Input.json',src)
        out=p/'Test'
        with contextlib.redirect_stdout(io.StringIO()):
            world.run(SimpleNamespace(brief=p/'Input.json',out=out,offline=True,roster=None,
                rounds=rounds, render=False, review=None, strict=False))
        result=design.read(out/'result.json')
        chosen=out/result['best']
        assert (chosen/'World.glb').read_bytes()[:4]==b'glTF'
        return result,design.read(chosen/'report.json'),design.read(chosen/'quality.json')


class Universal(unittest.TestCase):
    def test_unseen_subjects(self):
        examples={
            'Tidal turbine':[
                dict(op='block',at=[0,3,0],size=[2,6,2]),
                dict(op='ring',at=[0,7,-1],radius=5,thickness=.45),
                *[dict(op='block',at=[0,7,-1],size=[.6,10,.5],rotate=[0,0,t]) for t in (0,60,120)]],
            'Origami theatre':[
                dict(op='profile',depth=4, outline=[[-7,0],[-7,9],[0,5],[7,11],[7,0]],
                     holes=[[[-2,1],[2,1],[2,4],[-2,4]]])],
            'Root aqueduct':[
                dict(op='sweep',path=[[-6,0,0],[-4,6,0],[4,6,0],[6,0,0]],radii=[1,.6,.6,1]),
                dict(op='truss',size=[14,1,1],at=[0,7,0],cells=5)]}
        for name,parts in examples.items():
            with self.subTest(brief=name):
                _,report,quality=run_scene(study(name,parts))
                self.assertFalse(report['issues'])
                self.assertFalse(report['supportWarnings'])
                self.assertFalse(quality['passed'])
                self.assertIn('Inspect design evidence for East',quality['blockers'])

    def test_structural_repair(self):
        src=study('Vine trellis',[dict(op='truss',size=[10,3,1],at=[0,1.75,0])])
        obj=src['instances'][0]
        src['refinements']=[dict(objects=dict(Focus=dict(parts=obj['parts'])))]
        obj['parts']=[dict(op='block',size=[10,3,1],at=[0,1.5,0])]
        result,report,_=run_scene(src,1)
        self.assertTrue(result['passes'][0]['issues'])
        self.assertEqual(result['best'],'pass_01')
        self.assertFalse(report['issues'])
        obj['protected']=True
        with self.assertRaises(ValueError):
            world.candidate(src,1,0)

    def test_districts_and_dependencies(self):
        src=study('Wind farm',[dict(op='block',size=[1,1,1])])
        src['instances'][0].update(district='Generator',x=2)
        d=src['design']
        d.update(districts=['Generator','Lock','Jetty'],loops=1,
            sections=[dict(id='Hub',members=['Focus']),dict(id='Jetty',members=[],after=['Hub'])])
        brief,opts=design.compile_plan(src,'Jetty')
        self.assertEqual(len(opts),3)
        self.assertEqual(brief['instances'][0]['x'],opts[0]['nodes']['Generator'][0]+2)
        self.assertEqual(src['instances'][0]['x'],2)
        d['sections'][0]['after']=['Jetty']
        with self.assertRaisesRegex(ValueError,'Circular'):
            design.compile_plan(src,'Hub')
        d['reserved']=[[-39,-39,39,39]]
        with self.assertRaisesRegex(ValueError,'constraints'):
            design.compile_plan(src)

    def test_unequal_decks(self):
        ground=SimpleNamespace(region=sh.box(-20,-20,20,20),wet=sh.GeometryCollection(),floor=lambda x,z:0)
        plan=dict(objects=[dict(id='Platform',base=[0,9,0],size=[14,1,14],yaw=0,walkable=True)],
            routes=[dict(id=str(y),kind='walk',points=[[-5,y,0],[5,y,0]]) for y in (0,10,6)])
        report=dict(clearance=dict(characters=[],minWidth=4,minHeight=7),issues=[])
        playtest.navigation(report,plan,ground,{})
        self.assertEqual([row[1] for row in report['issues']],['6'])

    def test_authored_ground(self):
        y=np.zeros((1,3))
        marks=landforms.apply(dict(formations=[dict(path=[[0,0]],width=10,rise=-3,
            color=[1,2,3],terraces=2)]),y,np.array([[0,2,7]]),np.zeros_like(y))
        self.assertEqual(y[0,0],-3)
        self.assertEqual(y[0,-1],0)
        self.assertEqual(landforms.shade(marks,0,0,[0,0,0]),(1,2,3))

    def test_custom_style_and_camera(self):
        src=study('Glacial prism',[])
        opts=art_direction.language(src,dict(quality='high'))
        self.assertEqual(opts['materials'],'paint')
        hero=dict(base=[0,0,0],yaw=0,scale=1)
        cam=dict(id='Test',eye=[0,4,-14],target=[0,4,0],fov=20,locked=True,frameHero=True)
        bounds=[[-7,0,-1],[7,8,1]]
        self.assertTrue(design.framing(cam,hero,bounds)['clipped'])
        self.assertEqual(cam['fov'],20)
        cam.pop('locked')
        self.assertFalse(design.framing(cam,hero,bounds)['clipped'])

    def test_component_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/'Assets').mkdir()
            for name in ['Bridge.glb','Dock.glb']:
                (root/'Assets'/name).touch()
            rows={'Bridge.glb':{'tags':''},'Dock.glb':{'tags':'','modes':['low']}}
            hits=vault_link.find(root,rows,'unbuilt orbital megalith','model','high')
            self.assertEqual([x['asset'] for x in hits],['vault:Bridge.glb'])
            self.assertEqual(hits[0]['match'],'component only')

    def test_repeatability_and_limits(self):
        spec=dict(parts=[dict(op='loft',rings=[[0,3,4],[6,2,2,1,1,35]]),
                         dict(op='scatter',count=5,size=[1,2,1],spread=[8,8])])
        def make(tier):
            return fabricate.mesh(spec,dict(props=tier)).glb()
        self.assertEqual(make('medium'),make('medium'))
        self.assertGreater(len(make('high')),len(make('low')))
        spec['parts'][1]['count']=999
        with self.assertRaises(ValueError):
            make('low')


    def test_true_opening_and_solid_envelope(self):
        # Keep the portal in the field guide executable.
        root=Path(__file__).resolve().parents[1]
        text=(root/'references/universal.md').read_text(encoding='utf8')
        portal=json.loads(text.split('~~~json',1)[1].split('~~~',1)[0])
        src=study('Sluice sanctuary',portal['parts'])
        src['instances']=[dict(portal,id='Focus')]
        src['routes'][0].update(points=[[0,-20],[0,0],[0,20]],width=6)
        _,report,_=run_scene(src)
        self.assertFalse(report['issues'])
        del src['instances'][0]['colliders']
        _,blocked,_=run_scene(src)
        self.assertTrue(blocked['issues'])

    def test_reject_duplicate_network_edges(self):
        src=study('Veranda',[])
        src['design']['layouts']=[dict(name='A',nodes=dict(East=[8,0],West=[-8,0]),
            links=[['East','West'],['West','East']])]
        with self.assertRaisesRegex(ValueError,'distinct district links'):
            design.layouts(src)
        src['style']='auto'
        src['artDirection']['basis']='realistic'
        self.assertEqual(art_direction.infer(src)['basis'],'realistic')

