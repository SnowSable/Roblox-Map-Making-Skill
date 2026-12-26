"""Offline route proofs on synthetic geometry, independent of production sites."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import access


def route(name,a,b):
    return dict(id=name,kind="walk",points=[a,b])


def slab(name,z,h,d,base=0):
    return dict(id=name,base=[0,base,z],size=[8,h,d],walkable=True)


class AccessTests(unittest.TestCase):
    def setUp(self):
        self.brief=dict(terrain=dict(relief=0,segments=8))
        self.plan=dict(routes=[route("Gate",[-4,0,-4],[4,0,-4]),
                               route("Loft",[0,1.5,4],[0,1.5,10])],
                       objects=[slab("One",0,.5,1),slab("Two",1,1,1),slab("Loft",7,1.5,11)])

    def proof(self):
        return access.audit({},self.plan,self.brief)

    def test_treads_join_two_routes(self):
        p=self.proof()
        self.assertEqual(p["errors"],[])
        self.assertEqual(p["components"],[["Gate","Loft"]])
        self.assertEqual(p["stairs"][0]["treads"],["One","Two"])
        self.assertEqual(p["stairs"][0]["ascent"][-2],(0,1,1))

    def test_missing_middle_step_or_gap(self):
        self.plan["objects"][1]["solid"]=False
        self.assertIn("no continuous rise",str(self.proof()["errors"]))
        self.plan["objects"][1]["solid"]=True
        self.plan["objects"][1]["base"][2]=1.1
        self.assertIn("no continuous rise",str(self.proof()["errors"]))

    def test_physical_step_limit(self):
        self.brief["navigation"]=dict(step=.4)
        self.assertIn("Unreachable treads",str(self.proof()["errors"]))

    def test_headroom_over_stair(self):
        self.plan["objects"].append(dict(id="Lintel",base=[0,6.8,0],size=[4,1,.2]))
        self.assertIn("stair blocked by Lintel",str(self.proof()["errors"]))

    def test_horizontal_approach(self):
        self.plan["routes"][0]=route("Gate",[-14,0,-8],[-14,0,5])
        self.assertIn("no lower approach",str(self.proof()["errors"]))
        self.brief["navigation"]=dict(connectors=[dict(route="Gate",points=[[-14,-4],[0,-4]])])
        self.assertEqual(self.proof()["errors"],[])
        self.plan["objects"].append(dict(id="Cart",base=[-7,0,-4],size=[1,2,1]))
        self.assertIn("approach blocked by Cart",str(self.proof()["errors"]))

    def test_crossing_not_a_lift(self):
        self.plan["routes"]=[route("Under",[-7,0,0],[7,0,0]),route("Over",[0,8,-3],[0,8,3])]
        self.plan["objects"]=[slab("Deck",0,.5,14,base=7.5)]
        p=self.proof()
        self.assertEqual(p["intersections"],[])
        self.assertIn("Disconnected",str(p["errors"]))
        self.plan["routes"][1]=route("Cross",[0,0,-3],[0,0,3])
        self.plan["objects"]=[]
        self.assertEqual(len(self.proof()["intersections"]),1)

    def test_collinear_partial_overlap(self):
        p=access._intersections([(-5,0,0),(5,10,0)],[(-3,5,0),(3,5,0)],.1)
        self.assertEqual(p,(0,5,0))

    def test_low_overpass_is_also_an_obstacle(self):
        self.plan["routes"]=[route("Under",[-7,0,0],[7,0,0]),route("Over",[0,6,-3],[0,6,3])]
        self.plan["objects"]=[slab("Deck",0,.5,14,base=5.5)]
        self.assertIn("Under intersects Deck",str(self.proof()["errors"]))

    def test_absent_deck(self):
        self.plan["objects"]=[]
        self.assertIn("lacks floor support",str(self.proof()["errors"]))


if __name__=="__main__":
    unittest.main()
