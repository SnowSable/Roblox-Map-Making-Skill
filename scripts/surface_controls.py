"""Twelve detector triplets. The altered input is the only difference within each test."""
from pathlib import Path
import json,sys,math
import numpy as np
import sections,surface_review as sr,field_review,surface_trials,route_review,workshop,exposure,materials
from scene_proof import stamp

CASES={
 'weather':('Bed',['freezing','dry','freezing'],'snow climate'),
 'density':('Tile',[1,.1,1.75],'pixels per stud'),
 'normal':('Tile',[1,-1,.65],'normal Y agreement'),
 'copies':('Ridge',['varied','copied','engineered'],'operation repeats'),
 'toe':('Talus',[1,2,.98],'bearing gap'),
 'deck':('Walk',[0,1,-.02],'height at crossing'),
 'gable':('Home',[1,.02,1.02],'peak bearing'),
 'grain':('Joist',[[1,0],[0,1],[-1,0]],'local U along beam'),
 'grass':('Meadow',[0,100,.01],'blade occupancy'),
 'camera':('Retaining',[3,1,-9],'camera burial'),
 'lane':('Freight',[8,0,-8],'rig sweep'),
 'budget':('Tile',[512,2048,256],'profile ceiling')}

def detect(k,value):
    if k=='weather':
        try:exposure.resolve(dict(season='snow',climate=value),{},'Bed')
        except ValueError:return True
        return False
    if k=='density':
        tri=np.array([[[0.,0,0],[1,0,0],[0,1,0]]])
        return sr.measure(tri,tri[:,:,:2]*128*value)[1][0]<96
    if k=='normal':
        import field_materials
        proof={}
        _,normal,_=field_materials.tile('geo_granite',64,lambda v:v,proof)
        y=proof['height']
        return ((normal[:,:,1]-127.5)*value*(np.roll(y,-1,0)-np.roll(y,1,0))).mean()<=0
    if k=='copies':
        return bool(surface_trials.repeats(dict(operations=[dict(id='Ridge'+str(i),type='bank',
            params=dict(h=i+1 if value=='varied' else 9),repeatIntent=value=='engineered') for i in range(8)])))
    if k=='deck':
        deck=np.array([[[0.,0,0],[0,0,2],[2,0,2]],[[0.,0,0],[2,0,2],[2,0,0]]])
        h=route_review.heights(np.array([[1.8,0,.3]]),deck[:1] if value==1 else deck+[0,value,0])[0]
        return not np.isfinite(h) or abs(h)>.045
    if k=='grain':return abs(value[0])/max(math.hypot(*value),1e-12)<.99
    if k=='budget':return value>materials.texture_budget('geo_slate',1024,dict(priority=['geo_slate']))
    unit=sections.Section('high',3)
    if k=='toe':
        unit.box('Talus',(80,70,60),(0,value,0),(1,2,1))
        return bool(field_review.contacts(unit.parts,[dict(at=[0,0,0],id='Toe',members=[['Section','Talus']])]))
    if k=='gable':
        unit.build([dict(type='room',id='Home')])
        for p in unit.parts:
            if p['role']=='GableBeam':p['size']=tuple(np.array(p['size'])*value)
        return bool(field_review.contacts(unit.parts,[dict(at=[0,14.1,7],id='Peak',members=[['Home','GableBeam']])]))
    if k=='camera':
        unit.box('Retaining',(60,80,40),(1,1,0),(2,2,2))
        return bool(workshop.trapped_cameras([dict(name='Lens',eye=[value,1,0],target=[0,0,2],fov=64)],unit.parts))
    if k=='grass':
        import tempfile
        unit.build([dict(type='meadow',id='Meadow')])
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'Grass.glb'
            path.write_bytes(unit.k.glb())
            patches=json.loads(json.dumps(unit.grass))
            for p in patches:
                for xyz in p['coverage']:xyz[0]+=value
            return bool(workshop.inspect_grass(path,patches,'high'))
    if k=='lane':
        import field_lab
        design=field_lab.quay()
        unit.build(design['operations'])
        unit.origin=(0,0,0);unit.name='Freight'
        unit.box('Cargo',(20,30,40),(value,2,0),(4,4,4),solid=True)
        return bool(workshop.sweep(unit,design['rig']))
    raise KeyError(k)

def run():
    rows=[]
    for k,(owner,values,evidence) in CASES.items():
        for kind,value in zip(('clean','injected','unusual'),values):
            actual=bool(detect(k,value))
            rows.append(dict(detector=k,owner=owner,station={'deck':[1.8,0,.3],'gable':[0,14.1,7],'camera':[value,1,0]}.get(k,[0,0,0]),
                case=kind,input=value,evidence=evidence,severity='advisory' if k=='copies' else 'block',
                expected=kind=='injected',fired=actual,matched=actual==(kind=='injected')))
    return rows
if __name__=='__main__':
    rows=run()
    Path(sys.argv[1]).write_text(json.dumps(rows,indent=1))
    print([x for x in rows if not x['matched']])
    sys.exit(int(not all(x['matched'] for x in rows)))

