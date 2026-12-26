"""Regression proofs for the sampled ground, fitted shores and directed drainage."""
import math
import sys
import unittest
from pathlib import Path

import numpy as np
import shapely as sh

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))

import canyon_floor
import environment_sites
import hydrology
import landforms
import landscape
import rock_forms


def field(mode="high", canyon=True, route=-19, **changes):
    river = dict(points=[[-2,-34],[0,-15],[4,4],[-1,20],[0,34]],level=-.2,
                 endLevel=-1.2,width=12,depth=2)
    river.update(changes)
    brief = dict(seed=7,quality=mode,terrain=dict(size=[60,60],segments=40,
                 canyonFloor=canyon,relief=.11),water=[river],
                 routes=[dict(id='bank',kind='walk',points=[[route,-24],[route,24]],width=5)])
    canyon_floor.configure(brief,[],mode)
    return landscape.Ground(brief,[])


class DrainageTests(unittest.TestCase):
    def test_walk_is_not_wash(self):
        g = field()
        self.assertEqual(g.canyon.report['source'],'water')
        self.assertTrue(g.canyon.path.equals(field(route=20).canyon.path))
        self.assertTrue(g.canyon.path.equals(g.reaches[0].line))
        self.assertGreater(g.canyon.path.distance(g.canyon.walk),8)
        self.assertFalse(g.wet.intersects(g.canyon.walk))
        reverse = field(flow=[0,-1])
        self.assertGreater(reverse.canyon.report["inlet"][1],reverse.canyon.report["outlet"][1])
        for invalid in [dict(endLevel=5),dict(depth=0),dict(width=-3),dict(flow=[0,0])]:
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                field(**invalid)

    def test_shore_and_floor(self):
        g = field()
        reach = g.reaches[0]
        kit = g.generate()
        self.assertFalse('Foam' in kit.groups)
        self.assertTrue({'WetBank','RiverBed','Water','BarGravel'}.issubset(kit.groups))
        self.assertEqual(reach.report['dryCenterSamples'],0)
        self.assertGreater(reach.report['shoreVertices'],40)
        self.assertEqual(reach.report['channels'],1)
        self.assertGreater(np.ptp(reach.report["widthRange"]),1)
        self.assertEqual(len(kit.uv['Water']),3*len(kit.groups['Water']))
        self.assertTrue(all(n[1]>.99 for _,n,_ in kit.groups['Water']))
        self.assertTrue(all(reach.height(g,x,z) >= g.height(x,z)-1e-7
                        for tri,_,_ in kit.groups['Water'] for x,y,z in tri))
        for x,z in g.wet.exterior.coords:
            if abs(x)<29.99999 and abs(z)<29.99999:
                self.assertAlmostEqual(g.height(x,z),reach.height(g,x,z),places=6)
        for role in ('Ground','WetBank','RiverBed'):
            for tri,_,_ in kit.groups[role]:
                for x,y,z in tri:
                    self.assertAlmostEqual(g.height(x,z),y,places=6)
        area = sum(sh.Polygon([(x,z) for x,_,z in t]).area
                   for role in ('Ground','WetBank','RiverBed') for t,_,_ in kit.groups[role])
        self.assertAlmostEqual(area,g.region.area,places=5)
        line = reach.line
        heights = [reach.height(g, p.x, p.y) for p in (line.interpolate(i) for i in range(1,int(line.length)))]
        self.assertLessEqual(max(np.diff(heights)),1e-8)

    def test_foam_requires_disturbance(self):
        g=field(obstacles=[[4,4,.75]],falls=[[0,-14,3,4]])
        k=g.generate()
        sources=g.reaches[0].report['foamSources']
        self.assertEqual([x['kind'] for x in sources],['obstacle','plunge'])
        self.assertEqual(sum(x['triangles'] for x in sources),len(k.groups['Foam']))
        self.assertGreater(len(k.groups['WetRock']),0)
        for t,_,_ in k.groups['Foam']:
            for x,y,z in t:
                self.assertTrue(g.wet.covers(sh.Point(x,z)))
                self.assertLess(min(math.dist((x,z),s['at']) for s in sources),4)
        with self.assertRaises(ValueError):
            field(obstacles=[[25,0,.5]]).generate()

    def test_pool_and_engineered_channel(self):
        g = landscape.Ground(dict(quality="high",terrain=dict(size=[52,52],segments=30),
                                  water=[dict(center=[0,0],radius=11,level=0,flow=[1,0])]),[])
        self.assertNotIn('Foam',g.generate().groups)
        for mode in ("high","medium","low","slop","studhigh","studmedium","studlow","studslop"):
            with self.subTest(mode=mode):
                g=field(mode,canyon=False,substrate="concrete")
                k=g.generate()
                self.assertIn("Water",k.groups)
                self.assertNotIn("BarGravel",k.groups)
                self.assertNotIn("Foam",k.groups)

    def test_dry_and_wet_study(self):
        for dry in (True,False):
            brief = landforms.canyon(environment_sites.canyon(),dry)
            canyon_floor.configure(brief,brief['instances'],'high')
            g=landscape.Ground(brief,[])
            k=g.generate()
            self.assertEqual('Water' in k.groups,not dry)
            wash=g.hydrology['wash']
            self.assertEqual(wash['source'],'declared' if dry else 'water')
            self.assertEqual(len(wash['rockSources']),11)
            self.assertTrue(all(wash['toeDeposits']))
            self.assertEqual(wash['clumps']['requested'],wash['clumps']['placed'])
            self.assertFalse(g.wet.intersects(g.canyon.walk))
            for s in (-1,1):
                self.assertAlmostEqual(g.height(s*22,0),2.38)
                self.assertLess(max(abs(g.floor(s*u,0)-g.floor(s*(u-1),0)) for u in range(23,29)),.5)

    def test_legacy_stack_and_fitted_toe(self):
        b=environment_sites.canyon()
        canyon_floor.configure(b,b["instances"],"high")
        g=landscape.Ground(b,[])
        self.assertIn("Sentinel",g.canyon.report["rockSources"])
        self.assertTrue(g.blocked.contains(sh.Point(44,44)))
        self.assertAlmostEqual(rock_forms.source(b["instances"][0])[0],16)
        obj=dict(kind="butte",x=-42,z=1,y=2,scale=1.3,yaw=23,height=34)
        k=rock_forms.mesh(obj,"high",False,False)
        rock_forms.fit(k,obj,g)
        self.assertEqual(len(k.uv["Outcrop"]),3*len(k.groups["Outcrop"]))
        for tri,_,_ in k.groups["Outcrop"][:40]:
            for u,h,v in tri:
                a=math.radians(obj['yaw'])
                x=obj['x']+obj['scale']*(u*math.cos(a)+v*math.sin(a))
                z=obj['z']+obj['scale']*(v*math.cos(a)-u*math.sin(a))
                self.assertLessEqual(obj['y']+h*obj['scale'],g.height(x,z))


if __name__=='__main__':
    unittest.main()
