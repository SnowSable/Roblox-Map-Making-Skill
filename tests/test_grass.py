import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np
import shapely as sh

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import assemble
import grass
import materials
import performance
from grass_domains import contacts
from environment_review import array
from kit_geometry import Kit


class Grass(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)/"map"

    def world(self, **kw):
        b = dict(concept="meadow",quality="high",textureSize=256,clouds=False,seed=13,
                 terrain=dict(size=[12,12],segments=8,relief=.4),
                 views=[dict(id="ankle",eye=[3,2,0],target=[0,0,0],fov=70)])
        b.update(kw)
        scene,report,_ = assemble.build(b,self.out)
        g = report["grass"]
        self.assertFalse(g["issues"])
        if g["eligibleFragments"]:
            self.assertEqual(g["coverage"],1)
            self.assertTrue(g["verifiedWorld"])
        return scene,g

    def test_real_fans_and_subcell_remnants(self):
        scene,g = self.world(grass=dict(regions=[
            dict(id="turf",kind="turf",bounds=[-4,0,4,2]),
            dict(id="remnant",polygon=[[0,-3],[.04,-3],[.015,-2.86]]),
            dict(id="far",bounds=[-4,-3,-2,-2],tier="far"),
            dict(id="mid",bounds=[1,-3,3,-1],tier="mid")]))
        self.assertEqual(g["regions"][0]["eligibleFragments"],64)
        self.assertEqual(g["regions"][1]["slivers"],1)
        self.assertGreater(min(g["tiers"].values()),0)
        for item in scene["instances"]:
            if scene["catalog"][item["asset"]]["kind"]=="grass":
                self.assertFalse(item["canCollide"] or item["canQuery"] or item["canTouch"])
                self.assertLessEqual(scene["catalog"][item["asset"]]["triangles"],19000)

    def test_curved_path_water_and_walking_track(self):
        _,g = self.world(roads=[dict(points=[[-6,-4],[0,-2],[6,-4]],width=2,pavement=.3)],
                        routes=[dict(id="walk",kind="walk",points=[[-4,1],[4,1]])],
                        water=[dict(center=[2,3],radius=1,level=-.4)])
        target = json.loads((self.out/"grass-domains.json").read_text("utf8"))
        masks = target["regions"][0]["exclusions"]
        self.assertTrue({"water","paving"}.issubset(v["reason"] for v in masks))
        self.assertTrue(sh.from_geojson(target["regions"][0]["eligible"]).contains(sh.Point(-3,1)))
        self.assertLess(g["eligibleArea"],144)

    def test_zone_studhigh(self):
        _,g = self.world(quality="studhigh",zone=dict(width=48,length=48,growth=0,biomes=["meadow","desert"]))
        self.assertTrue(any(r["id"].endswith("_24") for r in g["regions"]))
        self.assertTrue(all(r["id"].startswith("Zone01_") for r in g["regions"]))
        self.assertGreater(g["triangles"],0)

    def test_bare_and_legacy_controls(self):
        for term in ("dry desert","industrial shipyard","stone courtyard","no grass","green warehouse"):
            self.assertFalse(grass.natural_ground({"concept":term,"palette":{"grass":[0,255,0]}},[]))
        for term in ("a wet meadow","forested grassland","botanical archive","park"):
            self.assertTrue(grass.natural_ground({"concept":term},[]))
        _,g = self.world(concept="bare desert",instances=[dict(kind="rock",id="rock",x=3,z=3)])
        self.assertIsNone(g["coverage"])
        self.assertEqual(g["triangles"],0)
        for mode in ("auto","low","slop","medium","studmedium","studslop","studlow"):
            self.assertFalse(grass.build({},None,[],[],{},None,None,{"quality":mode},set(),None,{})["active"])

    def test_exact_foot_and_canopy(self):
        k = Kit()
        k.box("Tree",(50,90,30),(0,4,0),(2,10,2))
        k.box("Tree",(60,150,80),(0,10,0),(24,5,24))
        cut = contacts(np.asarray([t for t,_,_ in k.groups["Tree"]]),0)
        self.assertAlmostEqual(cut.area,4)

    def test_elevated_sod_and_rotated_roof(self):
        _,g = self.world(quality="studhigh",concept="floating island",instances=[
            dict(kind="studIsland",id="Floating",x=0,z=0,width=6,height=4,depth=4,yaw=17)])
        self.assertEqual(len(g["regions"]),1)
        mask = g["regions"][0]
        self.assertEqual(mask["support"]["role"],"Sod")
        self.assertAlmostEqual(mask["eligibleArea"],6*.9*4*.94,4)

    def test_island_top_excludes_bridge(self):
        _,g = self.world(concept="suspended garden",galaxy=dict(
            style="paradise",faceSize=64,void=True,grass=True,dress=False,falls=False,
            islands=[[0,0,20,10],[0,4,-20,10]]))
        self.assertEqual([r["support"]["role"] for r in g["regions"]],["GroundIsland0","GroundIsland1"])

    def test_negative_exports(self):
        _,good = self.world(grass=dict(regions=[
            dict(id="verge",kind="verge",bounds=[-2,-2,2,2],tier="near"),
            dict(id="bank",kind="bank",bounds=[2,-4,5,4],tier="far")],
            exclusions=[dict(id="rock",bounds=[2,-2,3,-1],reason="rock")]))
        path = self.out/"World.glb"
        world = path.read_bytes()
        target_path = self.out/"grass-domains.json"
        plan = json.loads(target_path.read_text("utf8"))
        for fault in ("delete seam tuft","flatten","float","delete verge","quad","rock"):
            with self.subTest(fault=fault):
                path.write_bytes(world)
                target = copy.deepcopy(plan)
                doc,raw = performance.read(path)
                buf = bytearray(raw)
                key = "verge" if fault in ("delete seam tuft","float","delete verge") else "bank"
                tile = next(t for t in target["tiles"] if t["region"]==key)
                root = next(i for i,n in enumerate(doc["nodes"]) if n["name"]==tile["id"])
                child = doc["nodes"][doc["nodes"][root]["children"][0]]
                p = doc["meshes"][child["mesh"]]["primitives"][0]
                idx = p["attributes"]["POSITION"]
                data = array(doc,buf,idx)
                if fault=="delete seam tuft":
                    doc["accessors"][idx]["count"] -= tile["roots"][-1][9]*3
                elif fault=="flatten":
                    data[:,1] = 0
                elif fault=="float":
                    data[:3,1] += .55
                elif fault=="delete verge":
                    doc["scenes"][0]["nodes"].remove(root)
                elif fault=="quad":
                    doc["accessors"][idx]["count"] = 6
                    data[:6] = [[0,0,0],[1,0,0],[1,0,1],[1,0,1],[0,0,1],[0,0,0]]
                else:
                    ex = target["regions"][1]["exclusions"][0]
                    ex["geometry"] = sh.to_geojson(sh.box(2,-2,4,-1))
                path.write_bytes(materials.pack(doc,buf))
                grass.save(target_path,target)
                result = grass.verify_world(self.out,copy.deepcopy(good))
                self.assertFalse(result["verifiedWorld"])
                self.assertTrue({"region","at","camera","action"}<=set(result["issues"][0]))

    def test_resident_until_verified(self):
        self.assertEqual(grass.level(8.7,"mid"),"mid")
        self.assertEqual(grass.level(7.3,"near"),"near")
        self.assertEqual(grass.level(7.3,None,True),"near")
        for px in (0,2,4,18,40,1,.5,14):
            requested = grass.level(px)
            ready = {"far",requested}
            self.assertEqual(grass.resident("far",requested,ready,{"far"}),"far")
            self.assertEqual(grass.resident("far",requested,ready,ready),requested)

    def test_stream_variants_keep_real_parent_until_verified(self):
        import grass_stream
        self.world(grass=dict(regions=[dict(id="Seam",kind="meadow",bounds=[-4,-4,4,4])]))
        out = self.out.parent/"stream"
        data = grass_stream.compile_variants(self.out,out,"Seam")
        self.assertTrue(data["allTiersVerified"],data["tiers"])
        self.assertEqual(data["stress"]["missingCellFrames"],0)
        self.assertGreater(data["stress"]["swaps"],0)
        self.assertGreater(data["stress"]["retainedCellFrames"],0)
        self.assertEqual({f["action"] for f in data["stress"]["frames"]},
                         {"walk","sprint","turn","teleport","elevation"})
        for cell in data["cells"].values():
            self.assertEqual(set(cell["levels"]),{"near","mid","far"})
            for parts in cell["levels"].values():
                self.assertTrue(all((out/item["asset"]).is_file() for item in parts))


if __name__=="__main__":
    unittest.main()
