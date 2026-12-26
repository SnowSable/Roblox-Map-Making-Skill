"""Build an editable environment study and audit the serialized asset offline."""
import argparse,json,sys,hashlib,math,collections
from pathlib import Path
import numpy as np
import sections,materials,visual_quality,stud_world,studio_mesh as sm,performance
def save(path,data):
    path.write_text(json.dumps(data,ensure_ascii=False,allow_nan=False,indent=1),'utf8')
def fingerprint(obj):return hashlib.sha256(json.dumps(obj,sort_keys=True).encode()).hexdigest()
def inspect_grass(path,patches,q):
    if q not in ('high','studhigh'):return []
    doc,raw=performance.read(path)
    pos=[sm.attribute(doc,raw,p['attributes']['POSITION']) for m in doc['meshes'] if m['name'].startswith('GrassBlade') for p in m['primitives']]
    pts=np.concatenate(pos).reshape(-1,36,3) if pos else []
    low=np.array([p[np.argsort(p[:,1])[:18]].mean(axis=0) for p in pts])
    problems=[]
    for patch in patches:
        for x,y,z in patch['coverage']:
            if not len(low) or not np.any((np.hypot(low[:,0]-x,low[:,2]-z)<.66)&(abs(low[:,1]-y)<.12)):
                problems.append([patch['owner'],'missing or ungrounded blades',[x,y,z]])
    return problems
def sweep(unit,rig):
    errors=[]
    blockers=[p for p in unit.collision if p['role'] not in ('Road','WetRoad','Landing')]
    for line in unit.links:
        if line['rail']:continue
        if line['width']<rig['width']+1:errors.append([line['owner'],'width'])
        if abs(line['grade'])>rig['grade']:errors.append([line['owner'],'grade'])
        a,b=np.array(line['a']),np.array(line['b'])
        samples=np.linspace(a,b,math.ceil(np.linalg.norm(a-b)*2)+1)
        center=samples+[0,rig['height']/2+.26,0]
        for part in blockers:
            axes=np.array(part['axes'])
            delta=np.abs((center-part['center'])@axes.T)
            radius=np.abs(axes)@np.array([rig['width']/2,rig['height']/2,rig['width']/2])
            hit=np.all(delta < np.array(part['size'])/2+radius-.01,axis=1)
            if hit.any() and part['role'] not in ('Road','WetRoad','Landing') and np.any(hit & (part['center'][1]+part['size'][1]/2>samples[:,1]+.28)):
                errors.append([line['owner'],'clearance',part['owner'],part['role']])
    return errors
def trapped_cameras(views,parts):
    issues=[]
    for v in views:
        if np.linalg.norm(np.subtract(v['eye'],v['target']))<.01 or not 1<v['fov']<179:
            raise ValueError('Invalid camera '+v['name'])
        for b in parts:
            offset=np.array(b['axes'])@(np.array(v['eye'])-b['center'])
            if np.all(abs(offset)<np.array(b['size'])/2+.04):
                issues.append([b['owner'],b['role'],v['name'],'camera inside solid'])
    return issues
def build(data,d,q,convert=False):
    d.mkdir(parents=True,exist_ok=False)
    mode=visual_quality.mode(q)
    if mode=='auto':mode='low' if data.get('profile') in ('mobile','low_mobile') else 'medium'
    unit=sections.Section(mode,data['seed'],data.get('surfaces')).build(data['operations'])
    if data.get('pockets') and mode=='high':
        from field_runtime import placement
        from surface_physics import triangles
        save(d/'Pockets.json',placement(triangles(unit),**data['pockets']))
    k=unit.k
    visual_quality.palette(k,mode)
    styles={r:None for r in k.groups}
    if unit.level>=2 and not unit.stud:
        for name,keys in [('oak','Post Sash Beam DoorFrame Post Shelf Counter Brace Bark Girder'),('ashlar','Retaining Tower Pier Wall Stratum Spandrel Ashlar'),('slate_face','Roof'),('canvas','Canvas'),('wet_rock','WetRoad'),('raw_steel','Steel Cable Lead'),('cobble','Paver Road'),('wet_sand','WetBank'),('loam','Soil'),('flow','Water')]:
            for role in keys.split():
                if role in styles:styles[role]=name
        from swept_route import finishes
        styles.update(finishes(styles))
    import exposure
    rules=exposure.bind(unit,styles,data)
    dest=d/'Maps'
    dest.mkdir()
    bank={}
    if unit.stud:
        stud_world.attach(k,dest,bank,1)
        stud_world.oriented_boxes(unit,data['operations'],bank)
    import binding_proof as registry
    decisions=registry.plan(k,styles,rules,data,data,mode,data['name'],unit)
    blob=materials.export(k,dest,bank,styles,cavity=data.get('cavity') if mode=='high' else None,**exposure.budget(data,unit))
    bindings=registry.verify(k,decisions,blob,{},mode,bank)
    path=d/'World.glb'
    path.write_bytes(blob)
    doc,raw=performance.read(path)
    costs={m['name']:sum(doc['accessors'][p['attributes']['POSITION']]['count']//3 for p in m['primitives']) for m in doc['meshes']}
    issues=inspect_grass(path,unit.grass,mode)
    if not all(np.isfinite(sm.attribute(doc,raw,i)).all() for i in range(len(doc['accessors']))):issues.append('nonfinite attributes')
    issues.extend(trapped_cameras(data['views'],unit.parts))
    for run in unit.alignments:
        if run.get('retain') is None:continue
        for v in data['views']:
            eye=np.array(v['eye'])
            for a,b in zip(run['rows'],run['rows'][1:]):
                A,B=np.array(a[2]),np.array(b[2])
                along=(B-A)[::2]
                u=(eye-A)[::2]@along/(along@along)
                if not 0<=u<=1:continue
                c=A+(B-A)*u
                span=np.array(a[3])-a[1]
                span=span+(np.array(b[3])-b[1]-span)*u
                side=(eye-c)[::2]@span[::2]/(span[::2]@span[::2])
                if abs(side)<.5-.24/np.linalg.norm(span[::2]) and run['foundationY']<eye[1]<c[1]+side*span[1]:
                    issues.append([run['owner'],'Retaining wall',v['name'],'camera inside solid'])
                    break
    assets=[dict(name=m['name'],tile=k.finish_keys.get(m['name']),pbr=m.get('pbrMetallicRoughness',{}),normal=m.get('normalTexture')) for m in doc['materials']]
    required={k for k in styles if styles[k]} if not unit.stud else set()
    issues.extend([r,'missing PBR'] for r in required if not k.finish_keys.get(r))
    grass={'patches':unit.grass,'failures':issues[:30]}
    save(d/'grass.json',grass)
    save(d/'Design.json',dict(data,quality=mode))
    save(d/'collision.json',unit.collision)
    save(d/'materials.json',assets)
    save(d/'surfaces.json',dict(bindings=bindings,states=unit.states,owners=unit.owners))
    save(d/'alignment.json',unit.alignments)
    save(d/'Landforms.json',dict(masses=unit.landforms,fractures=unit.breaks,hydrology=unit.hydro,snow=unit.drift,habitat=unit.crops))
    save(d/'routes.json',unit.links)
    paths=[[*r['a'],*r['b']] for r in unit.links if not r['rail']]
    paths+=data.get('walkProbes',[])
    boxes=[[p['owner']+'/'+p['role'],*p['center'],*p['size'],*sum([list(row) for row in zip(*p['axes'])],[])] for p in unit.collision]
    save(d/'probe.json',[boxes,paths])
    save(d/'parts.json',unit.parts)
    navigation=sweep(unit,data['rig'])
    views={}
    for view in data['views']:
        start=np.array(view['eye'])
        direction=np.subtract(view['target'],start)
        direction=direction/np.linalg.norm(direction)
        counts=collections.Counter()
        for row in unit.parts:
            delta=np.subtract(row['center'],start)
            if delta@direction>=math.cos(math.radians(view['fov']/2))*np.linalg.norm(delta)-np.linalg.norm(row['size'])*.5:counts[row['owner']]+=12
        views[view['name']]=dict(counts)
    report=dict(name=data['name'],quality=mode,profile=data['profile'],seed=data['seed'],source=fingerprint(data),
        glb=hashlib.sha256(blob).hexdigest(),triangles=sum(costs.values()),byRole=costs,viewEstimates=views,
        collision=fingerprint(unit.collision),navigation=fingerprint(unit.links),cameras=fingerprint(data['views']),
        geometryFindings=issues,clearanceFindings=navigation,images='pending',studio='unverified',device='unverified',approved=False)
    save(d/'Result.json',report)
    if convert:
        checked=sm.convert(path,d/'Sections.glb')
        # Keep both command-line entry points byte-identical. One validated transfer.
        import shutil
        shutil.copyfile(d/'Sections.glb',d/'Import.glb')
        save(d/'Import.json',dict(checked,output='Import.glb'))
        report['conversion']={k:v for k,v in checked.items() if k not in ('topology','nodes','owners')}
        report['conversion']['output']='Import.glb' 
        report['sectionTransfer']={k:v for k,v in checked.items() if k not in ('nodes','topology','owners')}
        from route_review import check
        records=check(d)
        save(d/'RouteReview.json',records)
        report['routeFindings']=[[a['owner'],x] for a in records for x in a['findings']]
        save(d/'Result.json',report)
    registry.evidence(d,data,mode,bindings,[path,*d.glob('*.json'),*d.glob('Maps/*.png'),*d.glob('Sections.glb')])
    return report
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('design',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('--mode',choices=visual_quality.MODES)
    p.add_argument('--convert',action='store_true')
    args=p.parse_args()
    data=json.loads(args.design.read_bytes())
    r=build(data,args.out,args.mode or data['quality'],args.convert)
    print(r['triangles'],r['geometryFindings'][:3],r['clearanceFindings'][:3])
    if r['geometryFindings'] or r['clearanceFindings'] or r.get('routeFindings') or r.get('sectionTransfer',{}).get('issues'):sys.exit(1)


