"""Check the brief, site comparison and vault notes without a user installation."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import brief_parts, design, discovery, layout_board, note_audit, visual_quality, vault_link

class RouteDesign(unittest.TestCase):
    def site(self):
        return dict(terrain=dict(size=[80,60]),design=dict(layouts=[dict(name="Loop",nodes=dict(Start=[0,0],Gate=[0,18],Pier=[24,18]),links=[['Start','Gate'],['Gate','Pier']])]))
    def test_negative_list(self):
        x=discovery.interpret('lighthouse without shops, grass or golden light')
        self.assertEqual(x['exclude'],['shop','grass','golden light'])
        self.assertNotIn('clock',x['positive'])
        self.assertFalse(discovery.interpret('no lighthouse')['functions'])
    def test_focus(self):
        x=brief_parts.terms('weather observatory and rescue station for mobile with an accessible ramp')
        for word in ('weather observatory','rescue station','accessible ramp'):self.assertIn(word,x)
        self.assertNotIn('mobile',x)
        self.assertNotIn('transparent span',discovery.related('curved ramp'))
    def test_margin(self):
        q=self.site()
        q['design'].update(reserved=[[4,2,7,10]])
        self.assertEqual(design.layouts(q)[0]['metrics']['conflicts'],0)
        q['design']['routeMargin']=2
        self.assertIn('reserved',design.layouts(q)[0]['metrics']['reasons'][0])
    def test_bounds(self):
        q=self.site()
        q['design']['layouts'][0]['nodes']['Pier']=[39,18]
        self.assertTrue(design.layouts(q)[0]['metrics']['conflicts'])
    def test_controls(self):
        q=self.site()
        q['design'].update(minLoops=1,maxDeadEnds=0,starts=['Gate','Start'],maxImbalance=.2)
        self.assertEqual(design.layouts(q)[0]['metrics']['conflicts'],3)
    def test_overlay(self):
        q=self.site()
        q['design']['layouts'][0]['nodes']['Pier']=[0,12]
        self.assertIn('Overlapping',design.layouts(q)[0]['metrics']['reasons'][0])
    def test_board(self):
        q=self.site()
        q['design']['layouts'][0]['name']='<unsafe>'
        with tempfile.TemporaryDirectory() as temp:
            out=Path(temp)
            layout_board.write(q,design.layouts(q),out)
            self.assertIn('&lt;unsafe&gt;', (out/'Layouts.html').read_text(encoding='utf8'))
            with self.assertRaises(FileExistsError):layout_board.write(q,design.layouts(q),out)
    def test_budget(self):
        wall=dict(kind='building',relief=True)
        visual_quality.surface(wall,'high','low_mobile')
        self.assertTrue(wall['relief'])
        visual_quality.surface(wall,'medium','desktop')
        self.assertFalse(wall['relief'])
    def test_notes(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            (root/'Note.md').write_text('[Asset](File.json)')
            (root/'file.json').write_text('{}')
            self.assertTrue(note_audit.check(root)['errors'])
            (root/'Note.md').write_text('[Asset](file.json)')
            self.assertFalse(note_audit.check(root)['errors'])
    def test_invalid_starts(self):
        q=self.site()
        q['design']['starts']=['Unknown']
        with self.assertRaisesRegex(ValueError,'Unknown travel'):design.layouts(q)


    def test_landmark_revisions(self):
        import production_sites as sites
        for name,added in [('market',{'Side','Rear'}),('alpine',{'Pass'})]:
            current=sites.build(name)
            original=sites.build(name,original=True)
            self.assertEqual(set(current['design']['reviewViews'])-set(original['design']['reviewViews']),added)
            self.assertEqual(current,sites.build(name))
