import math,sys,unittest,tempfile,json
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import tower,ranges,vault_link,fieldbook,discovery,production_sites,ridge_review,check_landmarks,fabricate
from kit_geometry import Kit

class Landmarks(unittest.TestCase):
    def test_offline(self):
        with vault_link.session(Path('.'),True):
            ids=[k+str(i).zfill(3) for i in range(1,151) for k in 'TM']
            self.assertEqual([r['id'] for r in fieldbook.search(ids,300)],ids)
            self.assertFalse(fieldbook.search('T999 nonexistent'))
            d=fieldbook.evidence('volcanic harbour beacon, no bell or snow')
            self.assertEqual(len(set(r['id'] for r in d['views'])),6)
            self.assertEqual(len(d['missing']),6)
            self.assertEqual(d['excluded'],['bell','snow'])
            self.assertNotIn('snow',' '.join(r['observation'] for r in d['views']).lower())
    def test_relocated(self):
        with tempfile.TemporaryDirectory() as name,vault_link.session(Path(name).resolve(),False):
            book=Path(name)/'Assets'/fieldbook.LANDMARKS
            book.parent.mkdir(parents=True)
            book.write_bytes(fieldbook.STUDIES.read_bytes())
            views=fieldbook.evidence('mountain pass')['views']
            self.assertEqual(views[0]['status'],'missing JPEG')
            path=Path(name)/'Assets'/views[0]['file']
            path.parent.mkdir(parents=True)
            path.write_bytes(b'lookup only')
            self.assertEqual(fieldbook.evidence('mountain pass')['views'][0]['status'],'available')
    def test_synonyms(self):
        for phrase in ('clocktower','clock tower','belfry','campanile','turret clock'):
            self.assertIn('T',discovery.interpret(phrase)['families'])
        for phrase in ('arête','cirque','crag','scree','plateau','foothills','massif','ridge'):
            self.assertIn('M',discovery.interpret(phrase)['families'])
        self.assertNotIn('M',discovery.interpret('roof ridge')['families'])
    def test_clock_frames(self):
        for time,angles in [('12:00',(0,0)),('06:30',(195,180)),('03:15',(97.5,90)),('10:10',(305,60))]:
            self.assertEqual(tower.angles(time),angles)
            s=tower.build('Dial',0,0,dict(time=time))
            for face,yaw in tower.FACES.items():
                for label,deg in zip(('hour','minute'),angles):
                    piece=next(p for p in s['parts'] if p['part']==face+'.'+label)
                    k=fabricate.mesh(dict(s,parts=[piece]),dict(props='high'))
                    pts=np.asarray([q for tri,_,_ in k.groups['Form_ink'] for q in tri])
                    t=math.radians(yaw)
                    right=pts@np.array([-math.cos(t),0,math.sin(t)])
                    up=pts[:,1]-s['section']['center']
                    theta=math.radians(deg)
                    self.assertAlmostEqual(np.mean(right)*math.cos(theta)-up.mean()*math.sin(theta),0)
                    self.assertGreater(np.mean(right)*math.sin(theta)+up.mean()*math.cos(theta),0)
                    self.assertLess(np.ptp(right*math.cos(theta)-up*math.sin(theta)),.51)
    def test_sections(self):
        for kind in tower.TYPES:
            s=tower.build('Hero',0,0,dict(type=kind))
            self.assertTrue(s['colliders'])
        for opt in [dict(faces=['front','front']),dict(type='gateway',shaft=8),dict(time='25:61'),dict(diameter=19)]:
            self.assertRaises(ValueError,tower.build,'Bad',0,0,opt)
    def test_negatives(self):
        b=dict(concept='Volcanic beacon without bells, no snow, no dial',boundary=dict(scene='mountain'),
               instances=[dict(id='Signal',x=1,z=2,tower=dict(type='beacon',bell=True,clock=True))])
        tower.expand(b)
        self.assertFalse(b['boundary']['snow'])
        parts=[p['part'] for p in b['instances'][0]['parts']]
        self.assertTrue('signal' in parts and 'bell' not in parts and not any('.dial' in p for p in parts))
    def test_shared_seam(self):
        for mode in check_landmarks.MODES:
            b=production_sites.build('alpine')
            b['quality']=mode
            def crop(x):
                X,Z=np.meshgrid(np.arange(x,x+49),np.arange(65,99))
                h=np.zeros(X.shape,float)
                ranges.apron(b,h,X,Z)
                return h
            np.testing.assert_array_equal(crop(-23)[:,-1],crop(25)[:,0])
            self.assertEqual(crop(0)[:,0].max(),0.)
            self.assertGreater(crop(0)[:,-1].max(),1.)
    def test_drainage(self):
        h=np.array([[2,2,2],[2,0,2],[2,2,2]],float)
        self.assertEqual(ridge_review.drainage(h)['maxSpill'],2)
        h[0,1]=0
        self.assertEqual(ridge_review.drainage(h)['maxSpill'],0)
    def test_horizon(self):
        for land in ranges.FAMILIES:
            k=ranges.make(Kit(),dict(landform=land,snow=False),'low')
            audit=check_landmarks.inspect(k)
            self.assertTrue(all(audit[key]==0 for key in ('degenerateTriangles','boundaryEdges','nonManifoldEdges','windingErrors','invertedSolid')))
            self.assertFalse(k.groups.get('Snow'))

