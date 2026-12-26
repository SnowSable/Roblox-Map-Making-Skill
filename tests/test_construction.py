"""Proofs on actual geometry and source cuts, independent of photometric review."""
from collections import Counter
import math
from pathlib import Path
import sys
import unittest

import shapely as sh

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))

import art_direction
import environment
import fabric_build
import furnish
import interior_build
import interior_plan
import landscape
import masonry
import pavement
import pieces
import surface_depth
from kit_geometry import Kit


def projected(tris):
    return sh.union_all([sh.Polygon([p[::2] for p in tri]) for tri,n,_ in tris if n[1]>.05])


def closed(group):
    # A superimposed pair of caps is not sufficient. Directed boundaries must cancel.
    edges=Counter()
    for pts,_,_ in group:
        for p,q in zip(pts,pts[1:]+pts[:1]):
            edges[p,q]+=1
    return bool(edges) and all(edges[q,p]==count for (p,q),count in edges.items())


class Construction(unittest.TestCase):
    def roof(self,**kw):
        spec = dict(roof="gable",rise=5,bays=3,depth=16,floors=1,style="town",_tier="high",
                    covering="slate",roofDetails=["chimney","gutter"],window=dict(treatment="none"))
        spec.update(kw)
        return pieces.building(spec,(4.5,8))

    def test_headlap_and_stack(self):
        k=self.roof()
        meta=k.construction["roof"]
        self.assertEqual(len(meta["stacks"]),1)
        self.assertEqual(len([b for b in k.blocks if b[0]=="Chimney"]),1)
        cut=sh.box(*meta["stacks"][0]["bounds"])
        for role in ("Shingle","Roof"):
            self.assertLess(projected(k.groups[role]).intersection(cut).area,1e-6)
            self.assertTrue(closed(k.groups[role]))
        self.assertEqual(meta["stacks"][0]["flashedSides"],4)
        self.assertTrue(k.groups["LeadSheet"])
        units=k.groups["Shingle"]
        def unit(j):
            return projected(units[j:j+12])
        # The first shingle and the next course overlap in plan and have different butt joints.
        a=unit(0)
        neighbors=[unit(j) for j in range(12,min(600,len(units)),12)]
        overlap=[u for u in neighbors if u.intersection(a).area>.01]
        self.assertTrue(overlap)
        self.assertTrue(any(abs(u.bounds[1]-a.bounds[1])>.1 or abs(u.bounds[3]-a.bounds[3])>.1
                            for u in overlap))
        self.assertEqual(len(meta["troughs"]),2)
        for item in meta["troughs"]:
            self.assertGreater(item["outlet"][1],item["shoe"][1])
            self.assertEqual(item["shoe"][1],item["receiverY"])

    def test_owned_hips_valleys_and_pan_rolls(self):
        k=self.roof(roof="hip",covering="clay")
        meta=k.construction["roof"]
        self.assertEqual(meta["hips"],4)
        self.assertTrue(all(row["rolls"]>0 for row in meta["planes"]))
        self.assertEqual(len(meta["troughs"]),4)
        roof=self.roof(crossGable=dict(width=8,rise=3,center=7))
        data=roof.construction["roof"]
        self.assertEqual(data["valleys"],2)
        self.assertEqual(len(data["planes"]),4)
        domain=projected(roof.groups["Roof"])
        self.assertAlmostEqual(sum(p["area"] for p in data["planes"]),domain.area,places=4)
        with self.assertRaises(ValueError):
            self.roof(crossGable=dict(width=9,center=0))

    def test_opening_schedule(self):
        spec=dict(kind="building",interior=dict(use="bookshop",rear=[["delivery",15]],
             west=[["store",16]],windows=dict(L0front=[[11,5,3,6]],L0east=[[12,5,3,6]])),
             _tier="high",_depth="built",window=dict(shape="arch",treatment="none"),
             masonry="limestone",bondRepairs=[dict(side="front",bounds=[2,2,5,5])])
        interior_plan.prepare(spec,{})
        k=interior_build.build(spec,(4.5,8),False)
        p=k.indoor
        openings=k.construction["openings"]
        self.assertEqual({o["side"] for o in openings},{"front","back","left","right"})
        self.assertEqual({o["id"] for o in openings},{o["id"] for o in p["portals"]+p["windows"]})
        self.assertGreater(k.construction["masonry"]["radialUnits"],15)
        self.assertGreater(k.construction["masonry"]["repairs"],0)
        self.assertEqual(len(k.construction["masonry"]["faces"]),4)
        for hole in openings:
            x,y,z=hole["at"]
            axis=0 if hole["axis"]=="x" else 2
            perp=2-axis
            check_height=y+.5
            for role,_,at,size,_ in k.blocks:
                if role!="Wall":continue
                self.assertFalse(all(abs(p-q)<d*.5 for p,q,d in zip((x,check_height,z),at,size)))
            for tri,n,_ in k.groups["LimestoneFace"]:
                for pt in tri:
                    if abs(pt[perp]-hole["at"][perp])>.8:continue
                    if abs(pt[axis]-hole["at"][axis])>hole["clearWidth"]*.36:continue
                    self.assertFalse(y+.1<pt[1]<y+hole["clearHeight"]*.75)
        surface_depth.floors(k,spec)
        self.assertAlmostEqual(k.construction["floors"][0]["top"],0)
        self.assertTrue(k.groups["SashWood"])
        self.assertTrue(k.groups["Jamb"])

    def test_regular_back_and_side(self):
        k=self.roof(serviceDoor=True,masonry=None)
        self.assertIn("service",[r["id"] for r in k.construction["openings"]])
        self.assertEqual(len(k.construction["elevations"]),4)
        self.assertEqual(len(k.groups["Glass"]),10)
        p=masonry.wall(dict(door="open",returns=True,masonry="brick",height=12),False)
        for tri,n,c in p.groups["BrickFace"]:
            self.assertFalse(any(abs(x)<2.49 and y<8.3 for x,y,z in tri))

    def test_bounded_floors_finish_the_last_row(self):
        k=Kit()
        for x in (-32,32):
            k.box("Floor",(130,100,77),(x,-.25,0),(64,.5,171))
        surface_depth.floors(k,dict(_depth="built"))
        self.assertTrue(all(m["units"]>1000 for m in k.construction["floors"]))
        self.assertTrue(all(abs(m["area"]-m["completedArea"])<.00001 for m in k.construction["floors"]))
        self.assertEqual(len(k.uv["Plank"]),3*len(k.groups["Plank"]))
        self.assertGreater(max(p[2] for tri,_,_ in k.groups["Plank"] for p in tri),85.4)
        self.assertEqual(k.construction["floors"][0]["origin"],k.construction["floors"][1]["origin"])

    def test_canopy_warp_and_weight(self):
        cfg=dict(at=[0,5,-2],size=[6,.5],span=4,rise=1,panels=6,fabric="tarp",supports=True)
        a,b=Kit(),Kit()
        fabric_build.canopy(a,cfg)
        fabric_build.canopy(b,dict(cfg,tension=.012))
        self.assertTrue(closed(a.groups["Canvas"]))
        self.assertEqual(len(a.uv["Canvas"]),len(a.groups["Canvas"])*3)
        self.assertEqual(a.uv,b.uv)
        self.assertNotEqual(a.groups["Canvas"],b.groups["Canvas"])
        self.assertEqual(len(a.construction["canopy"][0]["pins"]),4)
        self.assertEqual(a.construction["canopy"][0]["sideArms"],4)
        self.assertIn("Rope",a.groups)
        self.assertIn("Canvas",environment.mesh(dict(kind="awning"),"high").groups)
        for use in ("books","bakery","produce"):
            k=pieces.prop("stall",3,False,dict(use=use))
            self.assertEqual(k.construction["merchandise"],use)
            self.assertEqual("BookPages" in k.groups,use=="books")
        self.assertTrue(closed(furnish.make("sofa","timber",2).groups["Fabric"]))

    def road(self,**kw):
        r = dict(points=[[-15,-14],[-8,-1],[0,6],[16,11]],width=7,pavement=3,
                 finish="cobble",crossings=[19],drainStations=[7,32])
        r.update(kw)
        b = dict(quality="high",terrain=dict(size=[54,54],relief=0,segments=15),roads=[r])
        pavement.configure([r],b,art_direction.infer(b))
        return landscape.Ground(b,[]),b

    def test_graded_paving_and_real_drains(self):
        land,b=self.road()
        k=land.generate()
        surface_depth.streets(k,land,b,"high")
        self.assertTrue(k.construction["drains"])
        self.assertTrue(closed(k.groups["CastIron"]))
        self.assertTrue(all(m["depth"]>.3 and m["bars"]>5 for m in k.construction["drains"]))
        mask=pavement.drain_beds(land).buffer(-.005)
        for role in ("Road","Setts","Ground"):
            self.assertLess(projected(k.groups[role]).intersection(mask).area,.00001)
        self.assertEqual({m["role"] for m in k.construction["paving"]},{"Kerbstone","Paver","Setts"})
        for m in k.construction["paving"]:
            self.assertAlmostEqual(m["area"],m["completedArea"],places=4)
            self.assertGreater(m["units"],0)
            self.assertTrue(closed(k.groups[m["role"]]),m["role"])
        cx,cz,tx,tz,_,_,radius=land.crossfalls[0]
        def curb(u):
            return land.floor(cx+tx*u-tz*(radius+.15),cz+tz*u+tx*(radius+.15))
        self.assertLess(curb(0),curb(6))
        self.assertLess(curb(0),.15)
        with self.assertRaisesRegex(ValueError,"turning radius"):
            self.road(minTurnRadius=1000)

    def test_short_budget_preserves_course_extent(self):
        land,b=self.road(finish="asphalt",paint=False)
        b["surfaceDetail"]=dict(pavingTriangles=200)
        k=land.generate()
        surface_depth.streets(k,land,b,"high")
        self.assertTrue(k.construction["pavingBudget"]["complete"])
        self.assertGreater(k.construction["pavingBudget"]["excess"],0)
        for entry in k.construction["paving"]:
            self.assertAlmostEqual(entry["completedArea"],entry["area"],places=4)

if __name__=="__main__":
    unittest.main()

