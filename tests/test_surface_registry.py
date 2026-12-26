"""Deliberate regressions for evidence, construction, scale and material rules."""
import sys, unittest, os
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import surface_registry as reg, materials, field_materials, production_sites
from PIL import Image
from io import BytesIO
import numpy as np

class Contract(unittest.TestCase):
    def setUp(self):
        self.brief={'quality':'high','design':{'hero':'Clock','heroViews':['Front']},
            'requiredAssembly':{'Clock':['ring','block']},'requiredSurfaces':{'Clock':{'Rim':'raw_steel'}}}
        self.obj=dict(recipe=dict(parts=[dict(op='ring'),dict(op='block')]),triangles=44,sourceTriangles={'Rim':12},expected={'Rim':'raw_steel'})
        self.scene=dict(instances=[dict(id='Clock',asset='c')],catalog={'c':self.obj})
        self.review=dict(visiblePixels={'Front':{'Clock__Rim':24}})
    def errors(self,grass=None):return reg.check(self.brief,self.scene,self.review,grass or {})
    def test_ok(self):
        self.assertFalse(self.errors(dict(active=True,eligibleFragments=0)))
    def test_one_pixel_is_not_a_pass(self):
        self.review['visiblePixels']['Front']['Clock__Rim']=1
        self.assertTrue(self.errors())
    def test_wrong_optical_layer(self):
        self.obj['expected']['Rim']='flow'
        self.assertTrue(self.errors())
    def test_missing_body(self):
        self.obj['recipe']['parts'].pop()
        self.assertTrue(self.errors())
    def test_unverified_grass(self):
        self.assertTrue(self.errors(dict(eligibleFragments=1,coverage=1,verifiedWorld=False)))
    def test_absent_grass(self):
        self.brief['grass']={'whole':True}
        self.assertTrue(self.errors())
    def test_unknown_reference(self):
        with patch.dict(os.environ,MAP_VAULT_OFFLINE='1'):
            e=reg.prepare(dict(evidence=dict(Landscape=dict(photos=['R9999']))))
            self.assertTrue(e['errors'])
    def test_screen_density(self):
        near=dict(distance=3,priority=['oak'])
        self.assertGreater(materials.texture_budget('oak',1024,near),materials.texture_budget('oak',1024,dict(near,distance=60)))
        self.assertEqual(materials.texture_budget('oak',256,near),256)
    def test_dielectric(self):
        for tile in ('flow','glazing','canvas','sheer'):
            orm=np.asarray(Image.open(BytesIO(materials.bake(tile,128)[2])))
            self.assertFalse(orm[:,:,2].any())
    def test_distinct_briefs(self):
        ids=set()
        for n in production_sites.NAMES:
            data=production_sites.build(n)
            self.assertTrue(data['production'])
            ids.add(data['design']['hero'])
        self.assertEqual(len(ids),9) # dry and wet versions share a landmark

