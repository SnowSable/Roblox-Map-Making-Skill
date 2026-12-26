"""Plan a map around a user brief, compare massing options, approve a slice and expand."""
import argparse
import copy
import hashlib
import json
import math
import re
from pathlib import Path
from collections import Counter
import shapely as sh
import visual_quality

METHODS=('reuse','adapt','combine','create','sculpt')
SHEETS={
    'Atlas':'Aerial establishing shot, overhead site plan, opposing aerial view, and reverse player view. Keep the same landmarks, connections, compass and scale.',
    'Detail':'Eye-level route, focal structure, structural section, interior if applicable, material swatches and practical lighting. Match the accepted atlas.',
}

def read(p):
    return json.loads(Path(p).read_text(encoding='utf-8-sig'))

def digest(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def save(file,value):
    with file.open('x',encoding='utf8') as out:
        json.dump(value,out,indent=2,allow_nan=False)

def start(folder,concept,subjects):
    import map_vault,vault_link
    from discovery import related
    root=map_vault.location()
    rows=map_vault.read_index(root/'Index.json')
    brief=visual_quality.resolve_brief(dict(concept=concept))
    folder.mkdir(parents=True,exist_ok=False)
    from discovery import interpret
    import brief_parts,fieldbook
    info=interpret(brief['concept'])
    exclusions=''.join(' no '+w for w in info['exclude'])
    forbidden=re.compile(r'\b(?:'+'|'.join(map(re.escape,info['exclude']))+r')s?\b') if info['exclude'] else None
    terms=list(dict.fromkeys(subjects or brief_parts.terms(info['literal'])))
    terms=[term for term in terms if not forbidden or not forbidden.search(term.lower())]
    # Load once per plan. Keep asset verification scoped to this call.
    import contextlib
    models={k:v for k,v in rows.items() if vault_link.category(k)=='model'}
    path=root/'Visual library/search.json'
    sheets=read(path) if path.is_file() else {}
    if forbidden:
        def permitted(k,r):
            tags=(k.replace('_',' ')+' '+r.get('terms','')).lower()
            if forbidden.search(tags):return False
            if 'grass' in info['exclude'] and k.startswith('Stud worlds/') and r.get('recipe'):
                source=map_vault.optional(r['recipe'])
                if source and any(a.lower() in ('grass','sod','turf') for a in read(source).get('materials',{})):return False
            return True
        models={k:r for k,r in models.items() if permitted(k,r)}
    profile=[]
    for key,pattern in [('low_mobile',r'\blow[-_ ](?:end[- ]?)?mobile\b'),('mobile',r'\b(?:mobile|phones?|tablets?)\b'),('desktop',r'\b(?:desktop|pc)\b')]:
        if re.search(pattern,info['literal']):profile.append(key)
    if 'low_mobile' in profile and 'mobile' in profile:profile.remove('mobile')
    if len(profile)==1:brief['profile']=profile[0]
    discovery=[]
    with (contextlib.nullcontext() if vault_link.current() is not None else vault_link.session(root,False)):
        ledger=brief_parts.ledger(brief['concept'],fieldbook.search)
        ledger.update(request=concept,profileCandidates=profile)
        save(folder/'Evidence ledger.json',ledger)
        for term in terms:
            hits=vault_link.find(root,models,term,'model',brief.get('quality'),4,broaden=True,sheets=sheets)
            choices=[{k:v for k,v in item.items() if k not in ('path','preview')} for item in hits]
            route=bool(re.search(r'\b(ramps?|switchbacks?|hairpins?)\b',term,re.I))
            if route:
                for choice in choices:
                    if choice['asset'].startswith('vault:Continuous routes/'):
                        choice['alignment']=choice['asset'].rsplit('/',1)[0]+'/Design.json'
            if term.lower() in ('rescue station','lifeboat station'):
                choices=[q for q in choices if any(x in q['asset'].lower() for x in ('rescue','lifeboat','boathouse'))]
            if term.lower()=='lighthouse':
                choices=[q for q in choices if 'lighthouse' in q['asset'].lower()]
            discovery.append(dict(subject=term,functions=list(related(term)),choices=choices,
                authoring='Use references/continuous-routes.md. Fix both landings, sweep the full width and test both edges.' if route else 'Create original geometry if scale, fit or silhouette fails',
                needsAuthoring=route or not choices or all('match' in x for x in choices)))
        save(folder/'Discovery.json',discovery)
        save(folder/'Photo candidates.json',{term:fieldbook.search(term+exclusions,6) for term in terms})
        save(folder/'Landmark evidence.json',fieldbook.evidence(brief['concept']))
    if brief.get('quality') in ('high','studhigh'):
        brief.update(production=True,measureSurfaces=True,texturePlan=dict(targetPixelsPerStud=128,priority=[]))
    brief.update(style='auto',artDirection=dict(basis='stylized',features={},structure='',materials='',light=''),
        design=dict(request=concept,excluded=info['exclude'],lockNotes=info['locked'],loop='',hero='',requirements=[],sections=[],references=[],reviewViews=[]),
        terrain=dict(size=[160,160],segments=48),instances=[],views=[])
    save(folder/'Design.json',brief)
    prompts=['# Inspect the physical evidence before detail construction','',concept,'',
             'Open Photo candidates.json. Inspect real images of the setting, a connection and a finish. Record decisions in evidence. Use these optional concept prompts only for a requested visualization.','']
    for name,text in SHEETS.items():
        prompts.extend(['## '+name,text+' Use the original references and shared blockout. Preserve scale, materials and route order. No UI or labels.',''])
    (folder/'Concepts.md').write_text('\n'.join(prompts),encoding='utf8')

def layouts(brief):
    """Compare user-authored networks, or generate alternatives from ordered district names."""
    d=brief['design']
    candidates=copy.deepcopy(d.get('layouts',[]))
    if d.get('districts') and not candidates:
        labels=d['districts']
        if len(labels)<3 or len(set(labels))!=len(labels):
            raise ValueError('Supply three or more different district IDs or explicit layouts')
        w,h=brief['terrain']['size']
        patterns=d.get('patterns',['spine','loop','hub'])
        if not patterns or set(patterns)-{'spine','loop','hub','court','braid','branch'}:
            raise ValueError('Choose spine, loop, hub, court, braid or branch')
        for style in patterns:
            nodes={}
            for j,k in enumerate(labels):
                t=math.tau*j/len(labels)
                if style=='spine':
                    x,z=.21*(-1)**j,.66*(j/(len(labels)-1)-.5)
                elif style=='court':
                    f=.31/max(abs(math.cos(t)),abs(math.sin(t)))
                    x,z=math.cos(t)*f,math.sin(t)*f
                elif style=='branch':
                    level=(j+1).bit_length()-1
                    slot=j+1-2**level
                    x=.76*((slot+.5)/2**level-.5)
                    z=.65*(level/(len(labels).bit_length()-1)-.5)
                elif style=='braid':
                    x,z=.23*(-1)**j,.66*((j//2)/((len(labels)-1)//2)-.5)
                elif style=='hub':
                    t=math.tau*(j-1)/(len(labels)-1)
                    x,z=(0,0) if j==0 else (.32*math.cos(t),.32*math.sin(t))
                else:
                    x,z=.32*math.cos(t),.32*math.sin(t)
                nodes[k]=[round(x*w,3),round(z*h,3)]
            edges=[[labels[0 if style=='hub' else j-1],k] for j,k in enumerate(labels) if j]
            if style in ('loop','court'):edges.append([labels[-1],labels[0]])
            if style=='branch':edges=[[labels[(i-1)//2],labels[i]] for i in range(1,len(labels))]
            if style=='braid':
                edges=[[labels[i-2],labels[i]] for i in range(2,len(labels))]
                edges+=[[labels[i-1],labels[i]] for i in range(1,len(labels),2)]
                if len(labels)%2:edges.append([labels[-2],labels[-1]])
            if d.get('lockedCenters'):nodes.update({k:d['lockedCenters'][k] for k in labels if k in d['lockedCenters']})
            candidates.append(dict(name=style,nodes=nodes,links=edges))
    if len({r['name'] for r in candidates})!=len(candidates):
        raise ValueError('Give each candidate layout a distinct name')
    for row in candidates:
        nodes=row['nodes']
        edges=row['links']
        if len(nodes)<2 or not edges or any(len(v)!=2 for v in nodes.values()):
            raise ValueError('Use XZ district centers. Specify stacked paths with XYZ routes separately')
        if len(set(map(tuple,nodes.values())))!=len(nodes):
            raise ValueError('Duplicate district center')
        if any(a==b or a not in nodes or b not in nodes for a,b in edges) or len(set(frozenset(e) for e in edges))!=len(edges):
            raise ValueError('Use distinct district links between known nodes')
        if any(not all(math.isfinite(x) for x in xy) for xy in nodes.values()):raise ValueError('Non-finite district position')
        for rect in d.get('reserved',[]):
            if len(rect)!=4 or not all(math.isfinite(x) for x in rect) or rect[0]>=rect[2] or rect[1]>=rect[3]:
                raise ValueError('Use ordered reserved rectangles with positive area')
        if d.get('routeWidth',6)<=0 or d.get('speed',16)<=0 or d.get('starts')==[]:
            raise ValueError('Check route width, movement speed and start locations')
        cost={a:{b:0 if a==b else math.inf for b in nodes} for a in nodes}
        degree=Counter()
        for a,b in edges:
            cost[a][b]=cost[b][a]=math.dist(nodes[a],nodes[b])
            degree.update((a,b))
        for via in nodes:
            for a in nodes:
                for b in nodes:
                    cost[a][b]=min(cost[a][b],cost[a][via]+cost[via][b])
        if not all(math.isfinite(x) for xs in cost.values() for x in xs.values()):
            raise ValueError('Disconnected districts in '+row['name'])
        obj=d.get('objective',list(nodes)[-1])
        spawns=d.get('starts',[next(iter(nodes))])
        unknown=({obj,*spawns}|{k for e in d.get('travelBounds',[]) for k in e[:2]})-nodes.keys()
        if unknown:raise ValueError('Unknown travel district '+str(sorted(unknown)))
        if any(not math.isfinite(n) for n in (d.get('routeWidth',6),d.get('speed',16),*brief['terrain']['size'])) or min(brief['terrain']['size'])<=0:
            raise ValueError('Check finite positive travel settings and site dimensions')
        times=[cost[a][obj]/d.get('speed',16) for a in spawns]
        lines=[sh.LineString([nodes[a],nodes[b]]) for a,b in edges]
        def blocks(line):
            return sum(line.intersects(sh.box(*area)) for area in d.get('reserved',[]))
        w,h=brief['terrain']['size']
        margin=d.get('routeMargin',0)
        if not math.isfinite(margin) or margin<0:raise ValueError('Invalid extra route margin')
        site=sh.box(-w/2,-h/2,w/2,h/2)
        clearance=d.get('routeWidth',6)/2+margin
        # Reuse the exact path envelope for reservations, site limits and the diagram.
        envelopes=[line.buffer(clearance) for line in lines]
        reasons=[]
        for (a,b),path in zip(edges,envelopes):
            if not site.covers(path):reasons.append(f'{a} to {b} leaves the site')
            if blocks(path):reasons.append(f'{a} to {b} crosses reserved space')
        sight=sum(not blocks(sh.LineString([nodes[a],nodes[obj]])) for a in spawns)
        length=sum(l.length for l in lines)
        distance=min(math.dist(a,b) for a in nodes.values() for b in nodes.values() if a!=b)
        loops=len(edges)-len(nodes)+1
        gaps=max(times)-min(times)
        for a,b in d.get('requiredLinks',[]):
            if [a,b] not in edges and [b,a] not in edges:reasons.append(f'Missing required link {a} to {b}')
        penalty=abs(sum(times)/len(times)-d.get('travelSeconds',6))+gaps*2+abs(loops-d.get('loops',1))*3
        penalty+=max(0,d.get('spacing',14)-distance)+length*.002
        crosses=0
        for i,a in enumerate(lines):
            for j,b in enumerate(lines[:i]):
                if a.crosses(b):crosses+=1
                if a.intersection(b).length>1e-5:reasons.append(f'Overlapping links {j+1} and {i+1}')
                elif not set(edges[i]).intersection(edges[j]) and a.touches(b):
                    reasons.append(f'Unconnected junction on links {j+1} and {i+1}')
        for k,pt in d.get('lockedCenters',{}).items():
            if nodes.get(k)!=pt:reasons.append('Check locked position '+k)
        for a,b,lo,hi in d.get('travelBounds',[]):
            if not lo<=cost[a][b]<=hi:reasons.append(f'{a} to {b} outside distance limits')
        if d.get('avoidCrossings') and crosses:reasons.append(f'{crosses} unplanned crossings')
        if 'maxDeadEnds' in d and sum(n==1 for n in degree.values())>d['maxDeadEnds']:reasons.append('Too many dead ends')
        if 'maxImbalance' in d and gaps>d['maxImbalance']:reasons.append('Spawn travel times differ too much')
        if 'minLoops' in d and loops<d['minLoops']:reasons.append('Too few independent loops')
        if d.get('protectSpawns'):penalty+=sight*4
        row['metrics']=dict(crossings=crosses,decisions=[k for k,v in degree.items() if v>=3],
            longestLeg=max(l.length for l in lines),travel=times,imbalance=gaps,loops=loops,totalLength=length,
            deadEnds=[k for k,v in degree.items() if v==1],openSpawnLines=sight,minSpacing=distance,
            conflicts=len(reasons),reasons=reasons,penalty=round(penalty,4))
    return sorted(candidates,key=lambda r:(r['metrics']['conflicts'],r['metrics']['penalty']))


def check_design(brief):
    d=brief['design']
    if not d.get('request') or not d.get('loop') or not d.get('requirements'):
        raise ValueError('Record the user request, gameplay loop and required features')
    if not all(brief.get('artDirection',{}).get(k) for k in ('structure','materials','light')):
        raise ValueError('Define structural language, material and lighting intent')
    ids={o['id'] for o in brief['instances']}
    if len(ids)!=len(brief['instances']):raise ValueError('Duplicate design instance')
    if d.get('hero') not in ids:
        raise ValueError('Choose an actual focal object')
    names=set()
    for r in d['requirements']:
        if r['name'] in names or not r['name'] or r['method'] not in METHODS or not r['targets'] or not r.get('proof'):
            raise ValueError('Every unique requirement needs a method, targets and visible proof')
        names.add(r['name'])
    anchors={}
    for anchor in d.get('scaleAnchors',[]):
        ref=anchor['source']
        key=(anchor['target'],anchor['axis'])
        size=anchor['studs']
        tol=anchor.get('tolerance',.05)
        if not ref or key[0] not in ids or key[1] not in ('x','y','z') or size<=0 or tol<0:
            raise ValueError('Specify source, object, axis, positive size and tolerance in studs')
        if anchor.get('inferred'):continue
        lo,hi=anchors.get(key,(0,math.inf))
        lo,hi=max(lo,size-tol),min(hi,size+tol)
        if lo>hi:raise ValueError('Contradictory measured views for '+str(key))
        anchors[key]=(lo,hi)
    if not any(d['hero'] in r['targets'] for r in d['requirements']):
        raise ValueError('Describe what makes the focal object distinctive')
    missing=set(d.get('reviewViews',[])+d.get('heroViews',[])+d.get('fullViews',[]))-{v['id'] for v in brief['views']}
    if missing:raise ValueError('Missing review cameras '+str(sorted(missing)))

def compile_plan(raw,section=None):
    brief=copy.deepcopy(raw)
    d=brief['design']
    options=layouts(brief)
    if options:
        choice=next((o for o in options if o['name']==d.get('chosen',options[0]['name'])),None)
        if not choice or choice['metrics']['conflicts']:
            raise ValueError('Resolve layout constraints or choose a valid alternative')
        d['chosen']=choice['name']
        for obj in brief['instances']:
            if 'district' in obj:
                x,z=choice['nodes'][obj.pop('district')]
                obj['x']=x+obj.get('x',0)
                obj['z']=z+obj.get('z',0)
        for j,(a,b) in enumerate(choice['links']):
            brief.setdefault('routes',[]).append(dict(id='Link'+str(j),kind='walk',
                points=[choice['nodes'][a],choice['nodes'][b]],width=d.get('routeWidth',6)))
    check_design(brief)
    if section:
        from assemble import ident
        ident(section)
        stages={r['id']:r for r in d['sections']}
        if len(stages)!=len(d['sections']):raise ValueError('Duplicate section')
        selected=set()
        def visit(key,stack):
            if key in stack:raise ValueError('Circular section dependency')
            for dep in stages[key].get('after',[]):visit(dep,stack|{key})
            selected.update(stages[key]['members'])
        visit(section,set())
        if not selected or selected-{o['id'] for o in brief['instances']}:
            raise ValueError('Missing section member')
        brief['instances']=[o for o in brief['instances'] if o['id'] in selected]
        d['requirements']=[dict(r,targets=[i for i in r['targets'] if i in selected])
            for r in d['requirements'] if selected.intersection(r['targets'])]
        if d['hero'] not in selected:d['hero']=stages[section].get('hero',sorted(selected)[0])
        d['partial']=section
        brief.pop('refinements',None)
        if 'routes' in stages[section]:
            brief['routes']=[r for r in brief.get('routes',[]) if r['id'] in stages[section]['routes']]
        check_design(brief)
    return brief,options

def framing(cam,hero,bounds):
    """Fit only declared, unconstrained study cameras. Keep reference cameras exact."""
    import itertools, reference_fit
    from assemble import transform
    points=[]
    for x,y,z in itertools.product(*zip(*bounds)):
        bx,by,bz=hero['base']
        scale=hero['scale']
        u,v=transform(bx,bz,hero['yaw'],x*scale,z*scale)
        points.append([u,by+y*scale,v])
    cam.setdefault('aspect',16/9)
    cam.setdefault('fov',60)
    before=cam['fov']
    def extent():
        return max(float(max(abs(reference_fit.project(cam,p)-.5))) for p in points)
    size=extent()
    if size>.46 and cam.get('frameHero') and not (cam.get('locked') or cam.get('image') or cam.get('pins')):
        angle=math.radians(before/2)
        cam['fov']=max(before,min(100,math.degrees(2*math.atan(math.tan(angle)*size/.445))))
    return dict(original=before,final=cam['fov'],clipped=extent()>.5)


def audit(brief,scene,plan):
    from layout_check import Box
    d=brief['design']
    instances={o['id']:o for o in scene['instances']}
    required=[]
    problems=[]
    tips=[]
    for row in d['requirements']:
        for name in row['targets']:
            if name not in instances:
                problems.append([name,'missing',row['name']])
                continue
            obj=instances[name]
            asset=scene['catalog'][obj['asset']]
            size=[(b-a)*obj['scale'] for a,b in zip(*asset['bounds'])]
            ops={p['op'] for p in asset.get('recipe',{}).get('parts',[]) if isinstance(p,dict) and
                 p.get('detail',1)<=asset.get('recipe',{}).get('builtLevel',3)}
            if row.get('kinds') and asset['kind'] not in row['kinds']:
                problems.append([name,'wrong construction',row['name']])
            if set(row.get('ops',[]))-ops:
                problems.append([name,'missing geometry',sorted(set(row['ops'])-ops)])
            if any(a<b-.01 for a,b in zip(size,row.get('minimum',[]))):
                problems.append([name,'undersized',size])
            if any(a>b+.01 for a,b in zip(size,row.get('maximum',[]))):
                problems.append([name,'oversized',size])
            required.append(dict(feature=row['name'],object=name,size=size,method=row['method'],inspect=row['proof']))
    for anchor in d.get('scaleAnchors',[]):
        name=anchor['target']
        if name not in instances:
            if not d.get('partial'):problems.append([name,'missing scale target'])
            continue
        item=instances[name]
        lo,hi=scene['catalog'][item['asset']]['bounds']
        axis='xyz'.index(anchor['axis'])
        extent=(hi[axis]-lo[axis])*item['scale']
        if abs(extent-anchor['studs'])>anchor.get('tolerance',.05):
            if anchor.get('inferred'):tips.append('Recheck inferred size of '+name)
            else:problems.append([name,'measured dimension',anchor['axis'],extent,anchor['source']])
    props=[o for k,o in instances.items() if k!='Landscape']
    if len(props)>=5 and Counter(o['asset'] for o in props).most_common(1)[0][1]/len(props)>.6:
        tips.append('Inspect repetitive silhouettes. Vary massing unless the repetition is intentional.')
    visibility={}
    if d['hero'] in instances:
        hero=instances[d['hero']]
        bounds=scene['catalog'][hero['asset']]['bounds']
        target=list(hero['base'])
        target[1]+=hero['scale']*(bounds[0][1]*.3+bounds[1][1]*.7)
        for cam in scene['views']:
            frame=framing(cam,hero,bounds)
            if frame['clipped'] and (cam.get('frameHero') or cam['id'] in d.get('fullViews',[])):
                problems.append([cam['id'],'landmark bounds exceed frame'])
            eye=cam['eye']
            def unit(t):
                v=[b-a for a,b in zip(eye,t)]
                return [a/max(1e-9,math.hypot(*v)) for a in v]
            cosine=sum(a*b for a,b in zip(unit(cam['target']),unit(target)))
            blockers=[o['id'] for o in plan['objects'] if o.get('visible',True) and
                o.get('group')!=d['hero'] and Box.read(o).covers(eye,target,0,0)]
            visible=cosine>=math.cos(math.radians(cam.get('fov',60)/2)) and not blockers
            visibility[cam['id']]=dict(centerInConeAndClear=visible,proxyBlockers=blockers,frame=frame)
            if not visible and cam['id'] in d.get('heroViews',[]):
                problems.append([cam['id'],'inspect obstructed focal point',blockers])
    for area in d.get('areas',[]):
        x,z,w,h=area['rect']
        local=[o for o in props if abs(o['base'][0]-x)<=w/2 and abs(o['base'][2]-z)<=h/2]
        if len(local)<area.get('minimum',1):problems.append([area['name'],'underfilled',len(local)])
        if len(set(o['asset'] for o in local))<area.get('variety',1):
            problems.append([area['name'],'insufficient variety'])
    return dict(request=d['request'],required=required,problems=problems,review=tips,visibility=visibility,
                artDirection=brief['artDirection'],humanReviewRequired=True)

def proof(brief,root):
    from PIL import Image
    results=[]
    for row in brief['design'].get('references',[]):
        p=root/row['image']
        with Image.open(p) as im:
            im.verify()
        if not row.get('role') or not row.get('observations'):
            raise ValueError('Inspect each design reference before fitting')
        results.append(dict(role=row['role'],sha256=digest(p),observations=row['observations']))
    return results

def main():
    cli=argparse.ArgumentParser(description=__doc__)
    sub=cli.add_subparsers(dest='action',required=True)
    p=sub.add_parser('start')
    p.add_argument('folder',type=Path)
    p.add_argument('concept')
    p.add_argument('--subjects',nargs='+')
    for cmd in ('compare','plan','slice','approve','expand'):
        p=sub.add_parser(cmd)
        p.add_argument('source',type=Path)
        if cmd in ('slice','approve'):p.add_argument('section')
        if cmd=='approve':
            p.add_argument('build',type=Path)
            p.add_argument('--note',required=True)
    a=cli.parse_args()
    if a.action=='start':
        start(a.folder,a.concept,a.subjects)
        return
    raw=read(a.source)
    root=a.source.parent
    if a.action=='compare':
        from layout_board import write
        write(raw,layouts(raw),root)
        return
    refs=proof(raw,root)
    brief,options=compile_plan(raw,getattr(a,'section',None))
    if a.action=='plan':
        save(root/'Candidates.json',options)
        print('Preferred layout',brief['design'].get('chosen','authored'))
        return
    if not refs and not raw['design'].get('referenceException'):
        raise ValueError('Supply reviewed design references or record why they are unavailable')
    def stamp(key):
        payload=[compile_plan(raw,key)[0],refs]
        return hashlib.sha256(json.dumps(payload,sort_keys=True).encode()).hexdigest()
    def receipt(key):
        from assemble import ident
        return root/('Approved-'+ident(key)+'.json')
    if a.action=='approve':
        folder=a.build/read(a.build/'result.json')['best']
        report=read(folder/'report.json')
        contract=read(folder/'intent.json')
        source=root/('Slice-'+a.section+'.json')
        brief['design']['sectionStamp']=stamp(a.section)
        if read(source)!=brief or contract.get('inputSha256')!=digest(source):
            raise ValueError('Rebuild the exact slice from this design before approval')
        if contract.get('sectionStamp')!=stamp(a.section) or report['issues'] or report['supportWarnings']:
            raise ValueError('Build this section and repair open problems before approval')
        if len(a.note.strip())<20:raise ValueError('Describe the observed silhouette, function and clearance')
        images=sorted((folder/'renders').glob('*.png'))
        if not images or not contract.get('renderChecks'):
            raise ValueError('Render the section for inspection first')
        save(receipt(a.section),dict(stamp=stamp(a.section),observations=a.note,
            world=digest(folder/'World.glb'),renders={p.name:digest(p) for p in images}))
        return
    if a.action=='slice':
        out=receipt(a.section).with_name('Slice-'+a.section+'.json')
        brief['design']['sectionStamp']=stamp(a.section)
    else:
        for spec in raw['design'].get('sections',[]):
            if read(receipt(spec['id']))['stamp']!=stamp(spec['id']):
                raise ValueError('Review changed section '+spec['id'])
        out=root/'World.json'
    save(out,brief)
    print(out)

if __name__=='__main__':
    main()
