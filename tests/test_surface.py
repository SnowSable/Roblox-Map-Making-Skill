import unittest,sys,tempfile,json
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import sections,exposure,materials,field_materials,mineral,field_lab,field_review,workshop,surface_review as sr,surface_trials as st,route_review,surface_lab,swept_route,rock_forms

class Surfaces(unittest.TestCase):
    def test_state(self):
        spec=surface_lab.plate('sandstone')
        u=sections.Section('high',3).build(spec['operations'])
        self.assertFalse(u.states)
        choices=swept_route.finishes(u.k.groups)
        self.assertEqual(choices['CragSandstone'],'geo_sandstone')
        v=sections.Section('high',3,{'waterline':1,'protected':['Block']}).build(spec['operations'])
        self.assertTrue(v.states)
        self.assertNotIn('Block',{r['owner'] for r in v.states})
        self.assertEqual(u.collision,v.collision)
        with self.assertRaises(ValueError):exposure.resolve(dict(season='snow',climate='dry'),{},'ice')
    def test_density(self):
        x=np.array([[[0.,0,0],[1,0,0],[0,1,0]]])
        for scale in (.5,1,2):
            a,d,r,n,m=sr.measure(x*scale,x[:,:,:2]*128)
            self.assertAlmostEqual(d[0],128/scale)
            self.assertAlmostEqual(r[0],1)
        self.assertGreater(sr.measure(x,x[:,:,:2]*[10,1])[2][0],4)
    def test_normals(self):
        for k in mineral.SPAN:
            proof={}
            c,n,o=field_materials.tile(k,128,lambda v:v,proof)
            self.assertTrue(np.isfinite(c).all())
            self.assertLess(abs(np.linalg.norm(n/127.5-1,axis=2)-1).max(),1e-5)
            h=proof['height']
            dy=np.roll(h,-1,0)-np.roll(h,1,0)
            self.assertGreater(float(((n[:,:,1]-127.5)*dy).mean()),0)
            self.assertLess(float(((127.5-n[:,:,1])*dy).mean()),0)
    def test_repetition(self):
        d=dict(operations=[dict(id=str(i),type='bank') for i in range(8)])
        self.assertEqual(len(st.repeats(d)[0]),8)
        for op in d['operations']:op.update(repeatIntent=True)
        self.assertEqual(st.repeats(d),[])
    def test_contacts(self):
        unit=sections.Section('high',3)
        unit.box('Talus',(20,30,40),(0,1,0),(1,2,1))
        t=[dict(at=[0,0,0],id='toe',members=[['Section','Talus']])]
        self.assertEqual(field_review.contacts(unit.parts,t),[])
        unit.parts[0]['center']=(0,2,0)
        self.assertEqual(field_review.contacts(unit.parts,t)[0][2],'Section')
    def test_deck(self):
        t=np.array([[[0.,0,0],[0,0,2],[2,0,2]],[[0,0,0],[2,0,2],[2,0,0]]])
        p=np.array([[1.8,0,.3]])
        self.assertEqual(route_review.heights(p,t)[0],0)
        self.assertFalse(np.isfinite(route_review.heights(p,t[:1])[0]))
    def test_gable(self):
        unit=sections.Section('high',3).build([dict(type='room',id='home')])
        test=[dict(id='peak',at=[0,14.1,7],members=[['home','GableBeam'],['home','Roof']])]
        self.assertEqual(field_review.contacts(unit.parts,test),[])
        for b in unit.parts:
            if b['role']=='GableBeam':b['size']=(.21,.12,.21)
        self.assertEqual(field_review.contacts(unit.parts,test)[0][3],'GableBeam')
    def test_timber(self):
        roles=swept_route.finishes(['OakEnd','Cord','TideMark','Talus'])
        self.assertEqual(list(roles.values()),['oak_end','rope','salt_oak','river_gravel'])
        for yaw in (0,38,90):
            u=sections.Section('high',2).build([dict(type='beam',yaw=yaw,params=dict(role='Beam',col=(90,60,40),a=(0,0,0),b=(12,1,0),w=.7))])
            self.assertGreater(np.ptp(np.array(u.k.uv['Beam'])[:,0]),1.99)
    def test_grass(self):
        u=sections.Section('high',1).build([dict(type='meadow',id='patch')])
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'meadow.glb'
            f.write_bytes(u.k.glb())
            self.assertFalse(workshop.inspect_grass(f,u.grass,'high'))
            self.assertTrue(workshop.inspect_grass(f,[dict(owner='edge',coverage=[[100,0,100]])],'high'))
    def test_camera(self):
        u=sections.Section('high',1)
        u.box('Retaining',(1,1,1),(1,1,0),(2,2,2))
        for x,ok in [(1,False),(3,True),(-9,True)]:
            self.assertEqual(not workshop.trapped_cameras([dict(name='Lens',eye=[x,1,0],target=[0,0,2],fov=64)],u.parts),ok)
    def test_lane(self):
        d=field_lab.quay()
        u=sections.Section('high',3).build(d['operations'])
        self.assertFalse(workshop.sweep(u,d['rig']))
        u.origin=(0,0,0);u.name='freight'
        u.box('Cargo',(20,30,40),(0,2,0),(4,4,4),solid=True)
        self.assertTrue(workshop.sweep(u,d['rig']))
    def test_budget(self):
        plan=dict(priority=['geo_slate'])
        self.assertEqual(materials.texture_budget('geo_slate',1024,plan),1024)
        self.assertEqual(materials.texture_budget('geo_slate',256,plan),256)
        with tempfile.TemporaryDirectory() as d:
            u=sections.Section('high',3).build(surface_lab.plate('marble')['operations'])
            lib=Path(d)
            f=lib/'World.glb'
            f.write_bytes(materials.export(u.k,lib,{},swept_route.finishes(u.k.groups),resolution=128))
            doc,_=sr.performance.read(f)
            self.assertEqual(len([im for im in doc['images'] if im['name'].startswith('Crag')]),1)
    def test_owners(self):
        d=surface_lab.plate('granite')
        self.assertEqual(len(list(st.versions(d,'Mass','kind',['slate','slate']))),2)
        d.update(locked=['Mass'])
        with self.assertRaises(ValueError):list(st.versions(d,'Mass','kind',['slate']))
    def test_production(self):
        for k in mineral.FAMILIES:
            spec=dict(kind='mesa',geology=k,scale=1.23,yaw=32)
            kit=rock_forms.mesh(spec,'high',False,False)
            styles={}
            field_materials.assign(kit,styles,'mesa',spec,{})
            self.assertEqual(styles['Outcrop'],'geo_'+k)
            self.assertEqual(len(kit.uv['Outcrop']),len(kit.groups['Outcrop'])*3)
    def test_habitat(self):
        points=[dict(point=(x,0,0),height=10,species='oak',material='soil') for x in range(60)]
        stand=st.habitat(3,points,[(0,10,-5,5)])
        self.assertTrue(stand)
        self.assertTrue(all(a['at'][0]>=13 for a in stand))
        self.assertTrue(all(b['at'][0]-a['at'][0]>6 for a,b in zip(stand,stand[1:])))

