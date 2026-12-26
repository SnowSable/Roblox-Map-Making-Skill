"""Construction decisions in studs. Detail meshes never become walking collision."""
import math,random,re
import shapely as sh
from kit_geometry import tint
import visual_quality

FINISHES={
    'BookPages':'sheer',
    'Shingle':'slate','Ridge':'slate','Plank':'cedar','Paver':'limestone',
    'Setts':'granite','Kerbstone':'concrete','Reinforcement':'metal','Fieldstone':'granite',
    'Cladding':'cedar','Fold':'fabric','Vent':'metal','Expansion':'concrete',
    'Junction':'bronze','RootFlare':'cedar','BankRock':'granite','EdgeTrim':'cedar',
    'Form_shell':'concrete','Form_frame':'metal','Form_trim':'bronze','Form_accent':'glaze'
}
FAMILIES={
 'industrial':['concrete','metal','bronze','paint'],
 'masonry':['limestone','granite','bronze','glaze'],
 'woodland':['cedar','timber','lacquer','glaze'],
 'mineral':['granite','limestone','bronze','glaze'],
 'plaster':['stucco','cedar','lacquer','glaze']
}

def style_map(kind,spec,brief):
    styles=dict(FINISHES)
    if kind=='form':
        family=spec.get('finishFamily',brief.get('finishFamily','industrial'))
        if family=='plain':
            styles.update({'Form_'+r:None for r in ('shell','frame','trim','accent')})
        else:
            styles.update(zip(('Form_shell','Form_frame','Form_trim','Form_accent'),FAMILIES[family]))
    if spec.get('covering')=='metal':styles['Ridge']=styles['Roof']='metal'
    if spec.get('covering')=='clay':styles['Shingle']=styles['Ridge']=styles['Roof']='clay'
    if spec.get('wallFinish'):styles['Wall']=spec['wallFinish']
    return styles

def resolve(obj,brief,mode):
    """Respect explicit finishes and the architecture before applying tier defaults."""
    if mode not in ('high','medium'):return
    text=' '.join([obj.get('label',''),obj.get('use',''),brief.get('concept','')]).lower()
    for cue,key in [('plaster|stucco|limewash','stucco'),('poured concrete|brutalist','concrete'),
                    ('log cabin|timber clad|wooden wall','cedar'),('metal wall|steel wall','metal')]:
        if re.search(cue,text):
            obj.setdefault('wallFinish',key)
            break
    if obj.get('wallFinish') or obj.get('style')=='shoji':
        obj.setdefault('masonry',None)
    if obj.get('kind')=='building' and mode=='high' and obj.get('roof','hip') in ('hip','gable','pagoda'):
        if obj.get('interior') and 'roof' not in obj:return
        key='metal' if re.search('metal roof|industrial|factory',text) else 'clay' if re.search('terracotta|clay roof',text) else 'slate'
        obj.setdefault('covering',key)

def observers(brief,plan):
    pts=[tuple(c['eye'][::2]) for c in brief.get('views',[]) if c.get('player',True)]
    for route in plan['routes']:
        if route['kind']!='walk':continue
        for a,b in zip(route['points'],route['points'][1:]):
            n=max(1,min(256,math.ceil(math.dist(a,b)/7)))
            pts.extend((a[0]+(b[0]-a[0])*i/n,a[2]+(b[2]-a[2])*i/n) for i in range(n+1))
    return pts

def select(o,brief,eyes,mode,far):
    if mode not in ('high','medium','studhigh') or o['kind'] not in ('building','wall','form'):return far
    options=brief.get('surfaceDetail',{})
    if options is False:
        o['covering']=False
        o['_depth']='bake'
        o['relief']=False
        return far
    if not isinstance(options,dict):raise ValueError('surfaceDetail expects a settings object or false')
    angle=math.radians(o['yaw'])
    c,s=math.cos(angle),math.sin(angle)
    scale=o.get('scale',1)
    coords=[(((x-o['x'])*c-(z-o['z'])*s)/scale,((x-o['x'])*s+(z-o['z'])*c)/scale) for x,z in eyes]
    w=o.get('width',8*o.get('bays',3))/2
    d=o.get('depth',20 if o['kind']=='building' else 1)
    dist=min((math.hypot(max(0,abs(x)-w),max(-z,z-d,0))*scale for x,z in coords),default=0)
    if dist<brief.get('lodDistance',85) and 'far' not in o:far=False
    limited=brief.get('profile')=='low_mobile'
    pixels=options.get('heightPx',900)*o.get('separation',.12)/(2*max(dist,1)*math.tan(math.radians(options.get('fov',65))/2))
    locked=o.get('hero') or o.get('protected') or o.get('relief') is True
    if not locked and eyes and 'far' not in o and pixels<options.get('bakeBelow',1):far=True
    if far or limited or mode=='medium' or (not locked and pixels<options.get('fullAbove',2)):
        if not locked:o.setdefault('relief',False)
        o['_depth']='bake' if far else 'edges'
    else:
        o['_depth']='built'
    if o.get('relief') is False and o['kind']=='wall':o['_depth']='bake'
    if o['kind']=='building' and mode=='high' and o.get('masonry') and 'returns' not in o and coords and not far:
        # Keep all faces by default in free-roam worlds. Simplify only when the author
        # explicitly declares route-bound access or identifies hidden surfaces.
        hidden=set(o.get('hiddenSides',[]))
        if options.get('routeBound') and not o.get('hero') and not o.get('protected'):
            for side,visible in [('back',any(z>d for x,z in coords)),('left',any(x< -w for x,z in coords)),
                                 ('right',any(x>w for x,z in coords))]:
                if not visible:hidden.add(side)
        if hidden:o['_bakedSides']=sorted(hidden)
    return far

def floors(k,spec):
    """Maintain a common running stagger across slab seams. The support owns collision."""
    if spec.get('_depth')!='built' or spec.get('floorFinish') in (False,'plain'):
        return
    from construction import divisions,report
    tiled=spec.get('floorFinish') in ('tile','stone')
    role='Paver' if tiled else 'Plank'
    pitch,lane=spec.get('floorUnit',(2.6,2.6) if tiled else (8.,1.21))
    gap=float(spec.get('floorJoint',.031))
    if not (.001<gap<.2*min(pitch,lane) and min(pitch,lane)>.1):
        raise ValueError("invalid floor module or joint")
    rng=random.Random(spec.get('seed',7))
    panels=[(col,x,y+h/2,z,w,d) for role0,col,(x,y,z),(w,h,d),tilt in k.blocks
            if role0=='Floor' and not tilt and min(w,d)>.08]
    if not panels:
        return
    ox=min(x-w/2 for col,x,y,z,w,d in panels)
    oz=min(z-d/2 for col,x,y,z,w,d in panels)
    for col,x,y,z,w,d in panels:
        rows=divisions(z-d/2,z+d/2,lane,minimum=lane*.22,origin=oz)
        gross=filled=units=0
        # Keep finished indoor floors at the collision datum. Ordinary facades
        # already sit on grade, so give the visible planks a small proud lip.
        lift=getattr(k,"floorRecess",0.) or .041
        for lo,hi in rows:
            j=math.floor(((lo+hi)*.5-oz)/lane)
            shift=0 if tiled else (j*.5)%1
            cuts=divisions(x-w/2,x+w/2,pitch,shift,minimum=pitch*.18,origin=ox)
            for a,b in cuts:
                if min(b-a,hi-lo)<=gap:
                    raise ValueError("floor unit narrower than kerf")
                # Cap each plank. UV origin varies by board, grain stays longitudinal.
                base=(a+b)/2,y+lift/2-.006,(lo+hi)/2
                size=(b-a-gap,lift+.012,hi-lo-gap)
                tone=tint(col,rng.uniform(.91,1.09))
                k.box(role,tone,base,size)
                if not tiled:
                    phase=rng.random()
                    for tri,n,_ in k.groups[role][-12:]:
                        for u,v,t in tri:
                            tex=((t if abs(n[0])>.5 else u)/6+phase,
                                 (-t if abs(n[1])>.5 else -v)/6+phase)
                            k.uv[role].append(tex)
                gross+=(b-a)*(hi-lo)
                filled+=size[0]*size[2]
                units+=1
        if not math.isclose(gross,w*d,abs_tol=.0001):
            raise ValueError("unfinished floor courses")
        report(k).setdefault("floors",[]).append(dict(extent=[x-w/2,z-d/2,x+w/2,z+d/2],
            area=w*d,completedArea=gross,jointArea=gross-filled,rows=len(rows),units=units,
            finish=role,module=[pitch,lane],top=y+lift,contact=y,origin=[ox,oz]))


def fitted_roof(k,spec,w,d,h):
    """Use the ordinary pitched assembly above the indoor ceiling."""
    if spec.get('roof') not in ('gable','hip') or spec.get('_depth') not in ('built','edges'):
        return
    from roof_build import pitched
    pitched(k,spec,w,d,h,spec.get('roofColor',(74,77,92)),1.1)


def streets(k,land,brief,mode):
    cfg=brief.get('surfaceDetail',{})
    if mode not in ('high','studhigh','medium') or cfg is False or brief.get('profile')=='low_mobile':return
    budget=int(cfg.get('pavingTriangles',min(44000,brief.get('triangleBudget',450000)*.12)))
    if budget<=0:
        from construction import report
        report(k)["pavingBudget"]=dict(target=budget,triangles=0,complete=land.paved.is_empty)
        return
    from path_courses import build
    build(k,land,brief,mode,budget)


def habitat(k,land,brief,plan,mode):
    """Seed colonies only on usable soil. Keep water, paths, pads and all solid footprints clear."""
    cfg=brief.get('habitat',{})
    if not cfg or 'zone' in brief or mode in ('slop','studslop'):return
    rng=random.Random(brief.get('seed',7)+413)
    masks=[land.blocked]
    for r in plan['routes']:
        if r['kind']=='walk':masks.append(sh.LineString([p[::2] for p in r['points']]).buffer(r.get('width',5)/2+1))
    for o in brief.get('instances',[]):
        if 'x' not in o or 'z' not in o:continue
        r=o.get('rootClearance',4 if o['kind']=='form' else 2)
        masks.append(sh.Point(o['x'],o['z']).buffer(r))
    mask=sh.union_all(masks)
    sh.prepare(mask)
    level=visual_quality.base(mode)
    stud=mode in visual_quality.STUD_MODES
    density={'low':.26,'medium':.62}.get(level,1)
    if brief.get('profile')=='low_mobile':density*=.5
    limit=min(800,int(cfg.get('clusters',125)*density))
    sites=0
    for i in range(limit*6):
        if sites>=limit:break
        x=rng.uniform(-land.width*.48,land.width*.48)
        z=rng.uniform(-land.depth*.48,land.depth*.48)
        p=sh.Point(x,z)
        if mask.intersects(p):continue
        y=land.height(x,z)
        slope=math.hypot(land.height(x+.8,z)-y,land.height(x,z+.8)-y)
        wet=not land.wet.is_empty and land.wet.distance(p)<4
        shade=.5+.5*math.cos(x*.13+z*.17)
        rock=wet or slope>.32 or rng.random()<cfg.get('stone',.27)
        if slope>1.4 or (not rock and (y>cfg.get('treeLine',19) or rng.random()>shade+.12)):continue
        count=rng.randint(2,5)
        for j in range(count):
            a=x+rng.uniform(-1.3,1.3)
            b=z+rng.uniform(-1.3,1.3)
            if mask.intersects(sh.Point(a,b)):continue
            ground=land.height(a,b)
            size=rng.uniform(.3,1.15)*(1-j*.09)
            if rock:
                col=cfg.get('rock',[119,111,92])
                k.box('BankRock' if wet else 'Fieldstone',tint(col,rng.uniform(.7,1.12)),
                      (a,ground,b),(size*1.48,size*.86,size),0 if stud else rng.uniform(-.4,.4))
            else:
                col=tint(cfg.get('leaf',[82,134,66]),.74+shade*.4)
                if stud:
                    k.box('Sprig',col,(a,ground+size*.38,b),(.35,size,.36))
                else:
                    for t in (0,2,4):
                        u,v=math.cos(t)*.19,math.sin(t)*.19
                        k.face('Sprig',col,(a-u,ground-.09,b-v),(a+u,ground-.09,b+v),(a-v*2,ground+size,b+u*2))
        sites+=1

def accents(k,o,mode):
    """Add contact flares, plank ends, industrial folds, sign mounts and louvers on declared surfaces."""
    if o.get('_depth')!='built' and not (mode=='high' and o['kind'] in ('tree','garden','pine','sakura')):return
    if o['kind'] in ('garden','pine','sakura','tree') and o.get('roots',True):
        from pieces import tube
        r=o.get('height',o.get('size',12))*.095
        for j in range(5):
            t=math.tau*j/5
            tube(k,'RootFlare',(100,67,43),(0,r*1.46,0),(math.cos(t)*r*1.91,.04,math.sin(t)*r*1.91),r*.24,n=5)
    for patch in o.get('facings',[]):
        x,y,z=patch['at']
        w,h=patch['size']
        if min(w,h)<=.15:raise ValueError('Check facing size')
        col=patch.get('color',(118,118,117))
        kind=patch['type']
        n=min(48,max(2,math.ceil(w/.62)))
        if kind=='canvas' and mode=='high':
            from fabric_build import canopy
            canopy(k,patch)
        elif kind in ('sheet','boards','canvas'):
            for j in range(n):
                k.box({'sheet':'Reinforcement','canvas':'Fold','boards':'Cladding'}[kind],
                      tint(col,1-j%2*.1),(x-w/2+(j+.5)*w/n,y,z-(.08*math.cos(j*1.3) if kind=='canvas' else 0)),
                      (w/n*(.17 if kind=='sheet' else .96),h,.14 if kind!='canvas' else .23))
        elif kind=='vent':
            k.box('Vent',tint(col,.35),(x,y,z),(w,h,.1))
            n=min(32,max(2,int(h/.32)))
            for j in range(n):
                k.box('Reinforcement',col,(x,y-h/2+(j+.5)*h/n,z-.14),(w,.09,.31),.46)
        elif kind=='joint':
            for j in (-1,1):
                k.box('Expansion',col,(x+j*w/2,y,z),(.12,h,.11))
        else:raise ValueError('Unknown facing '+kind)

