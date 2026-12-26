from pathlib import Path
import json
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from kit_geometry import Kit
import materials
import performance
import studio_mesh as sm


def area(tris):
    return np.linalg.norm(np.cross(tris[:,1]-tris[:,0],tris[:,2]-tris[:,0]),axis=1).sum()*.5


class StudioMesh(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.src = Path(directory.name)/"native.glb"
        self.dst = self.src.with_name("Studio.glb")

    def test_barycentric_cutting(self):
        rng = np.random.default_rng(491)
        source = rng.uniform(-3,3,(400,3,10))
        source[:,:,:3] = np.eye(3)
        source[:10,:,3:5] = np.array([[-1,-2],[3,2],[-2,-2]])
        source[10:20,:,3:5] = .5
        source[20:30,:,3:5] = [[0,0],[0,1],[1,1]]
        source[30:40,:,3:5] = [[-2,0],[2,0],[0,0]]
        source[:,:,5:] = source[:,:,:3] @ rng.random((3,5))
        pieces = np.concatenate(list(sm.tile_faces(source,slice(3,5))))
        self.assertAlmostEqual(area(pieces[:,:,:3]),area(source[:,:,:3]),8)
        self.assertTrue(np.all((pieces[:,:,3:5]>=0)&(pieces[:,:,3:5]<=1)))
        self.assertTrue(np.allclose(pieces[:,:,5:],pieces[:,:,:3]@source[0,:,5:]))
        self.assertTrue(np.all(np.linalg.det(pieces[:,:,:3])>0))

    def test_closed_across_material_boundaries(self):
        k = Kit()
        k.box("Plank",(129,91,30),(0,2,-1),(2,2,2))
        k.groups["Other"] = k.groups["Plank"][6:]
        del k.groups["Plank"][6:]
        for group,faces in k.groups.items():
            k.textures[group] = materials.encode(np.full((4,4,3),127))
            for tri,_,_ in faces:
                k.uv[group].extend([(x,y) for x,y,z in tri])
        self.src.write_bytes(k.glb())
        # The two material sections belong to one physical assembly.
        blob = materials.combine(self.src.parent,[dict(id="Crate",asset="native",base=[1,2,3],scale=.85,yaw=31)])
        self.src.write_bytes(blob)
        info = sm.convert(self.src,self.dst)
        self.assertEqual(self.src.read_bytes(),blob)
        self.assertTrue(info["geometryReady"],info)
        self.assertFalse(info["ready"] or info["studioVerified"])
        self.assertEqual(info["topology"]["Crate"]["boundaryEdges"],0)
        self.assertGreater(info["triangles"],12)
        self.assertEqual(info["nodes"]["Crate__Other"],["Crate__Other"])
        self.assertEqual(json.loads(self.dst.with_suffix(".json").read_text("utf8")),info)

    def test_indices_negative_uv_and_tangent(self):
        k = Kit()
        k.face("Cloth",(255,255,255),(-2,0,0),(1,0,0),(0,3,0))
        k.uv["Cloth"] = [(-2,0),(1,0),(0,3)]
        k.textures["Cloth"] = materials.encode(np.full((4,4,3),200))
        doc,raw = materials.read_glb(k.glb())
        p = doc["meshes"][0]["primitives"][0]
        p["indices"] = len(doc["accessors"])
        doc["accessors"].append(dict(bufferView=sm.append_view(doc,raw,np.array([1,2,0],"<u2").tobytes()),
                                     type="SCALAR",count=3,componentType=5123))
        p["attributes"]["TANGENT"] = len(doc["accessors"])
        frame = np.array([[1,0,0,-1],[.5,.5,0,-1],[.8,-.1,0,-1]],"<f4")
        doc["accessors"].append(dict(bufferView=sm.append_view(doc,raw,frame.tobytes()),
                                     type="VEC4",count=3,componentType=5126))
        self.src.write_bytes(materials.pack(doc,raw))
        report = sm.convert(self.src,self.dst)
        self.assertFalse(report["geometryReady"])
        self.assertGreater(report["boundaryEdges"],0)
        out,raw = performance.read(self.dst)
        attrs = out["meshes"][0]["primitives"][0]["attributes"]
        uv = sm.attribute(out,raw,attrs["TEXCOORD_0"])
        xyz = sm.attribute(out,raw,attrs["POSITION"])
        shifts = (xyz[:,:2]-uv).reshape(-1,3,2)
        self.assertTrue(np.allclose(shifts,np.rint(shifts[:,:1]),atol=2e-6))
        self.assertTrue(np.all(uv.reshape(-1,3,2).min(axis=1)>=0))
        self.assertAlmostEqual(area(xyz.reshape(-1,3,3)),4.5,5)
        tangent = sm.attribute(out,raw,attrs["TANGENT"])
        self.assertTrue(np.allclose(np.linalg.norm(tangent[:,:3],axis=1),1))
        self.assertTrue(np.all(tangent[:,3]==-1))

    def test_large_split_and_winding(self):
        k = Kit()
        k.box("Closed",(80,90,30),(0,0,0),(1,2,1))
        tris = np.asarray([p for p,_,_ in k.groups["Closed"]])
        self.assertEqual(sm.topology(tris)["boundaryEdges"],0)
        self.assertEqual(sm.topology(tris[:,::-1])["invertedSolid"],1)
        tris[0] = tris[0,::-1]
        self.assertEqual(sm.topology(tris)["windingErrors"],3)
        k.groups["Closed"] *= 1590
        self.src.write_bytes(k.glb())
        proof = sm.convert(self.src,self.dst)
        self.assertEqual(proof["meshes"],2)
        self.assertEqual(proof["triangles"],12*1590)
        self.assertEqual(proof["maxTriangles"],19000)
        self.assertEqual(len(proof["nodes"]["Closed"]),2)
        self.assertGreater(proof["nonManifoldEdges"],0)
        with self.assertRaises(ValueError):
            sm.convert(self.src,self.src)


if __name__=="__main__":
    unittest.main()
