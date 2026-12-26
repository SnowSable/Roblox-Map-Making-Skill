"""Fixed geometry constraints across ordinary and studded styles."""
from pathlib import Path
import json
import visual_quality as quality
import phase_two

MODES=[prefix+t for prefix in ('','stud') for t in ('high','medium','low','slop')]

def schedule(mode,required=(),optional=()):
    if mode not in MODES:raise ValueError('Explicit quality required')
    level=('slop','low','medium','high').index(quality.base(mode))
    groups=list(dict.fromkeys([*required,*list(optional)[:level]]))
    return dict(features=quality.features(mode),finishVariants=[1,1,2,4][level],
        ornamentLayers=[0,0,1,2][level],remoteDetail=level>=2,active=groups,
        updatesPerSecond=len(groups)*30,required=list(required),estimate=True)

def lane(mode):
    plan=schedule(mode,['Entry'],['Flag','Foliage','Eaves'])
    ops=[dict(id='Street',type='route',params=dict(points=[[-8,0,35],[0,0,22],[0,0,7.1]],width=6)),
        dict(id='Hall',type='room',params=dict(use='empty')),
        dict(id='Tree',type='grove',at=[11,0,14],params=dict(h=10,species='oak'))]
    for i in range(plan['ornamentLayers']):
        for s in (-1,1):
            ops.append(dict(id='Trim'+str(i)+str(s),type='box',params=dict(role='Beam',p=[s*(5+i),8,7.08],sz=[.24,2,.22],color=[109,79,54])))
    return phase_two.inspect(dict(name='Court',quality=mode,profile='desktop',seed=742,operations=ops,schedule=plan),
        [phase_two.camera('Gate',[11,7,30],[0,5,6]),phase_two.camera('Return',[-8,4,13],[0,2,20])])

def garden():
    ops=[]
    for i,(x,z) in enumerate(((0,0),(-16,-6),(13,11))):
        ops.extend([dict(type='bank',id='Mass'+str(i),at=[x,-8,z],params=dict(w=14,d=14,h=8,kind='granite')),
            dict(type='box',id='Crystal'+str(i),params=dict(role='Inlay',p=[x,1,z],sz=[2,4,2],color=[75,234,255]),locked=True)])
    return phase_two.inspect(dict(name='OrbitGarden',quality='high',profile='desktop',seed=447,
        operations=ops,surfaces=dict(protected=['Crystal'+str(i) for i in range(3)])),
        [phase_two.camera('Approach',[18,9,34],[0,-2,0]),phase_two.camera('Reverse',[-22,8,-31],[0,-2,0]),
         phase_two.camera('Under',[18,-17,30],[0,-4,0])])

def zone(mode,folder):
    import zone_course,stud_world,materials,kit_geometry,workshop
    spec=zone_course.prepare(dict(quality=mode,seed=42,zone=dict(width=48,biomes=['meadow','desert'],length=48,growth=0)))
    plan={'objects':[]}
    k=kit_geometry.Kit()
    for name,z,kit in zone_course.chunks(spec,plan):
        for role,faces in kit.groups.items():
            for tri,n,color in faces:k.face(role,color,*[(x,y,a+z) for x,y,a in tri])
    folder.mkdir(parents=True)
    bank={};maps=folder/'Maps';maps.mkdir()
    if mode.startswith('stud'):stud_world.attach(k,maps,bank,1)
    (folder/'World.glb').write_bytes(materials.export(k,maps,bank,{r:None for r in k.groups}))
    a,z=[spec['course']['biomes'][i][key] for i,key in [(0,'z0'),(-1,'z1')]]
    spec=phase_two.inspect(spec,[phase_two.camera('Approach',[0,7,a+4],[0,4,z]),phase_two.camera('Reverse',[0,7,z-4],[0,4,a])])
    workshop.save(folder/'Design.json',spec)
    workshop.save(folder/'Bounds.json',plan)

def run(out):
    import workshop,field_lab
    for m in MODES+['Garden','Zone','StudZone']:
        folder=out/m
        if (folder/'Design.json').exists() and ((folder/'Sections.glb').exists() or m.endswith('Zone')):continue
        if m.endswith('Zone'):
            zone('high' if m=='Zone' else 'studhigh',folder)
            continue
        spec=garden() if m=='Garden' else lane(m)
        res=workshop.build(spec,folder,spec['quality'],True)
        print(m,res['triangles'],field_lab.issues(res)[:3],flush=True)
if __name__=='__main__':
    import sys
    run(Path(sys.argv[1]))

