import unittest,sys,json,tempfile,math
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'scripts'))
from alignment import Alignment
import swept_route,route_review,site_trials,sections,acceptance,workshop,assemble,layout_check

class Routes(unittest.TestCase):
    def test_seam(self):
        a=Alignment([[0,0,0],[21,3,0],[21,5,24]],7,radius=9,landings=[(1,5)])
        lo,hi,h=a.landings[0]
        self.assertAlmostEqual(a.at(lo).y,h)
        self.assertAlmostEqual(a.at(hi).y,h)
        for end in a.stops:
            u,v=a.at(end-.00001),a.at(end+.00001)
            self.assertLess(math.dist(u.point(),v.point()),.00004)
            self.assertAlmostEqual(math.cos(v.heading-u.heading),1,places=6)
        self.assertTrue(all(abs(math.dist(row.point(-3.5),row.point(3.5))-7)<1e-7 for row in a.rows))
    def test_reject(self):
        for points in ([[0,0,0],[0,1,0]],[[0,0,0],[1,3,0]],[[0,0,0],[10,0,0],[10,0,5],[0,0,5]],[[0,0,0],[5,0,0],[0,0,0]]):
            with self.assertRaises(ValueError):Alignment(points,7)
        with self.assertRaises(ValueError):Alignment([[0,0,0],[10,0,0],[20,0,0]],6,landings=[(1,24)])
    def test_open_sheet(self):
        self.assertFalse(acceptance.check(dict(openSheet=True,perimeter=4,intendedPerimeter=4,twoSided=True)))
        self.assertTrue(acceptance.check(dict(object='leaf',view='side',perimeter=4)))
    def test_gate(self):
        points=[[0,0,0],[0,0,40]]
        self.assertFalse(site_trials.access(points,10,[5,4],gate=[-5,12,10,.5],angle=90))
        self.assertTrue(site_trials.access(points,10,[5,4],gate=[-5,12,10,.5]))
        self.assertTrue(site_trials.access(points,10,[5,11]))
    def test_world(self):
        s=sections.Section('medium',55).build([dict(type='route',yaw=31,params=dict(points=[[0,0,0],[25,4,0]]))])
        s.k.sections=s
        items=assemble.proxy(dict(kind='section',id='bridge',scale=1,yaw=90,x=2,y=3,z=-4),s.k,0,None)
        self.assertEqual(len(items),len(s.links))
        self.assertTrue(any(x['slope']>5 for x in items))
        for x in items:
            self.assertAlmostEqual(x['yaw'],121)
            layout_check.Box.read(x)
    def test_T(self):
        data=site_trials.canyon(False)
        data['operations']=[dict(id='Plaza',type='route',params=dict(points=[[-20,0,0],[20,0,0]],width=8,curbBreaks=[[1,16,24]])),
        dict(id='Branch',type='route',params=dict(points=[[0,0,4],[0,0,20]],width=8))]
        with tempfile.TemporaryDirectory() as path:
            folder=Path(path)/'build'
            report=workshop.build(data,folder,'low',True)
            self.assertFalse(report['sectionTransfer']['issues'])
            self.assertFalse(report['routeFindings'])
            (folder/'collision.json').write_text('[]')
            self.assertTrue(route_review.check(folder)[0]['findings'])
    def test_control(self):
        for r in [False,True]:
            s=sections.Section('low',1)
            s.span(length=48,bend=6,bays=4 if r else 3)
            if r:self.assertEqual(anchor,s.alignments)
            else:anchor=s.alignments
    def test_curve(self):
        data=site_trials.canyon(False)
        data['operations']=[dict(id='Ramp',type='route',params=dict(points=[[-18,0,0],[0,2,0],[0,5,22]],width=7,retain=-1,landings=[[1,4]]))]
        with tempfile.TemporaryDirectory() as folder:
            for q in ['high','studhigh']:
                r=workshop.build(data,Path(folder)/q,q,True)
                self.assertFalse(r['routeFindings'])
                self.assertFalse(r['sectionTransfer']['issues'])
                self.assertFalse(r['clearanceFindings'])

