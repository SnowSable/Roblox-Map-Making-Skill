"""Geometry, design and export regressions. Run from a clean toolkit without a vault."""
import sys,unittest,tempfile,contextlib,io,json
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from kit_geometry import Kit
import environment,environment_sites as sites,environment_review as review,design,world
import surface_depth as depth,performance,materials,vault_link

class EnvironmentTests(unittest.TestCase):
    def test_layouts(self):
        data=sites.market()
        d=data['design']
        d.update(districts=list('abcdef'),patterns=['court','branch','braid','spine','loop','hub'])
        layouts=design.layouts(data)
        self.assertEqual(len(layouts),6)
        m={r['name']:r['metrics'] for r in layouts}
        self.assertEqual(m['braid']['loops'],2)
        self.assertIn('b',m['branch']['decisions'])
        d.update(lockedCenters={'a':[2,4]},travelBounds=[['a','b',0,1]])
        for row in design.layouts(data):
            self.assertEqual(row['nodes']['a'],[2,4])
            self.assertGreater(row['metrics']['conflicts'],0)

    def test_scale_conflict(self):
        doc=sites.market()
        obs=dict(source='plan',target='Books',axis='x',studs=30)
        doc['design']['scaleAnchors']=[obs,dict(obs,source='side',studs=18)]
        with self.assertRaisesRegex(ValueError,'Contradictory'):design.check_design(doc)
        doc['design']['scaleAnchors'][1]['inferred']=True
        design.check_design(doc)

    def test_envelope(self):
        o=dict(kind='building',roof='hip',label='poured concrete with a metal roof')
        depth.resolve(o,{},'high')
        self.assertEqual(o['covering'],'metal')
        self.assertIsNone(o['masonry'])
        k=Kit()
        environment.tiles(k,(108,108,108),(0,0,0),(0,3,5),(12,3,5),(12,0,0),'metal',None)
        self.assertGreater(len(k.groups['Ridge']),50)
        self.assertEqual(depth.style_map('building',o,{})['Ridge'],'metal')

    def test_route_priority(self):
        o=dict(kind='building',yaw=0,x=0,z=0,masonry='brick')
        self.assertFalse(depth.select(o,{},[(0,-6)],'high',True))
        self.assertEqual(o['_depth'],'built')
        self.assertNotIn('_bakedSides',o)
        depth.select(o,{'surfaceDetail':{'routeBound':True}},[(0,-6)],'high',False)
        self.assertEqual(o['_bakedSides'],['back','left','right'])
        self.assertTrue(depth.select(o,{},[(0,-160)],'high',False))
        depth.select(o,{'surfaceDetail':False},[],'high',False)
        self.assertFalse(o['covering'])

    def test_geometry_and_merges(self):
        k=Kit()
        for role in ('Floor','Latch','Seal','Ridge','Shingle'):
            k.box(role,(70,70,70),(0,0,0),(10,1,8))
        depth.floors(k,dict(_depth='built'))
        self.assertGreater(len(k.groups['Plank']),36)
        performance.batch(k,depth.style_map('building',{},{}),materials.ROLES)
        for key in ('Shingle','Ridge','Plank'):self.assertIn(key,k.groups)

    def test_scoring(self):
        r=dict(issues=[],supportWarnings=[],clearance=dict(verifiedAll=True,floorCoverage=dict(checked=True)),
               reviewWeights=dict(architecture=100))
        evidence=dict(studio='test',architecture=dict(score=98,evidence='opening'))
        self.assertEqual(world.quality(r,dict(conflicts=[]),0,evidence)['score'],98)
        r['issues']=['failed clearance']
        self.assertFalse(world.quality(r,dict(conflicts=[]),0,evidence)['passed'])
        r['reviewWeights']={'architecture':99}
        with self.assertRaises(ValueError):world.quality(r,dict(conflicts=[]),0,evidence)

    def test_six_distinct_sites(self):
        self.assertEqual(len({fn()['design']['loop'] for fn in sites.SITES.values()}),6)
        for make in sites.SITES.values():
            src=make()
            design.check_design(src)
            self.assertGreaterEqual(len(src['routes']),2)

    def test_finish_integrity(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            doc=sites.observatory()
            design.save(root/'src.json',doc)
            args=SimpleNamespace(brief=root/'src.json',out=root/'run',offline=True,roster=None,rounds=0,render=False,review=None,strict=False)
            with contextlib.redirect_stdout(io.StringIO()):world.run(args)
            p=args.out/'pass_00'
            s=design.read(p/'manifest.json')
            result=design.read(p/'surface-review.json')
            self.assertFalse(result['errors'])
            self.assertGreater(result['routeCost']['Ephemeris']['pixels'],0)
            self.assertTrue(any(k.endswith('/reverse') for k in result['visiblePixels']))
            obj=next(a for a in s['catalog'].values() if 'Form_frame' in a['sourceTriangles'])
            obj['expected']['Form_frame']='unavailable'
            self.assertTrue(review.inspect(p,s)['errors'])

    def test_filtered_search(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            rows={'Part.glb':dict(tags='crane',sha256='data',catalogInfo=dict(triangles=100,connection='floor',dimensions=[4,3,2]))}
            self.assertFalse(vault_link.find(root,rows,'crane',max_width=2))
            self.assertFalse(vault_link.find(root,rows,'crane',max_triangles=70))
            self.assertTrue(vault_link.find(root,rows,'crane',max_width=6,connection='floor'))
