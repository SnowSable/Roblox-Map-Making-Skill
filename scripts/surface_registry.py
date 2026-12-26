"""Map intent to evidence, placed GLB nodes, physical scale, contact, cost and proof."""
import json,math,re,hashlib
from pathlib import Path
from collections import Counter
from functools import lru_cache
import numpy as np
from PIL import Image
import fieldbook,materials,field_materials,performance,environment_review

TOPICS=[
 ('grass|live_blade|tuft','grass verge turf grass blades'),
 ('shingle|ridge|roof|slate|clay','tile roof ridge flashing'),
 ('drain|gutter|outlet','drain gutter grating'),
 ('asphalt|road|pav|sett|kerb|curb|sidewalk|cobble','road pavement kerb slab'),
 ('water|flow|gravel|wet|river|shore','river bank gravel water'),
 ('canyon|rock|strata|sand|cliff','rock strata canyon wash'),
 ('sash|glass|glazing|pane','window muntin glass frame'),
 ('fabric|sheer|cloth|fold|canvas|rope','canvas awning cloth tension'),
 ('metal|bronze|steel|iron|lead_sheet','painted steel beam industrial'),
 ('bark|leaf|tree|sprig|pine|root','tree roots bark'),
 ('door|gate|handle','door threshold hinge'),
 ('wood|cedar|oak|boards|plank|post','timber plank joinery'),
 ('brick|mortar|stone|masonry','brick wall joint stone'),
 ('interior|furnish|shelf|book','bookcase furniture interior')]
def topic(role):
    return next((t for pattern,t in TOPICS if re.search(pattern,role,re.I)),None)

def prepare(brief):
    # Rebuild a small lookup per request, never mix vault provenance across builds.
    @lru_cache(None)
    def find(query):
        return fieldbook.search(query,3)
    sources={}
    def pick(query):
        keys=[]
        for photo in find(query):
            key=photo['id']
            sources[key]={k:photo.get(k) for k in ('file','title','source','license','artist','terms','scope','catalog')}
            keys.append(key)
        return keys
    topics={t:pick(t) for _,t in TOPICS}
    cards={}
    objects=[dict(id='Landscape',kind='terrain')]+brief.get('instances',[])
    errors=[]
    for o in objects:
        if not o.get('id'):continue
        key=o['id']
        notes=brief.get('evidence',{}).get(key,{})
        query=notes.get('query') or o.get('assembly') or o.get('label') or o['kind']
        photos=notes.get('photos',[])
        ids=pick(' '.join(photos)) if photos else pick(query)
        if photos:
            ids=[]
            for photo in photos:
                if photo not in pick(photo):errors.append([key,'unknown evidence',photo])
                else:ids.append(photo)
        cards[key]=dict(query=query,photos=ids,method=notes.get('method','candidate' if not photos else 'selected'),
            decision=notes.get('decision',o.get('assembly','Check '+query+' supports and layer order')),
            ratio=notes.get('ratio'),anchor=notes.get('anchor','stud grid and largest roster dimensions'),
            inferred=notes.get('inferred',brief.get('intentNotes','Hidden joins and wear require inspection')),
            joints=notes.get('joints',[]),wear=notes.get('wear',[]),views=notes.get('views',[]))
    return dict(components=cards,topics=topics,sources=sources,errors=errors,
                note='Candidates are search results. Only mark observed after inspecting the photograph. Measurements are in studs.')

def geometry(folder,key,item):
    # Inspect the emitted primitives, including material batches spanning many semantic roles.
    doc,raw=performance.read(folder/'library'/(key+'.glb'))
    result={}
    for mesh in doc['meshes']:
        for p in mesh['primitives']:
            attrs=p['attributes']
            name=doc['materials'][p['material']]['name']
            pts=environment_review.array(doc,raw,attrs['POSITION'])
            ix=environment_review.array(doc,raw,p['indices']).ravel() if 'indices' in p else slice(None)
            v=pts[ix].reshape(-1,3,3)
            area=np.linalg.norm(np.cross(v[:,1]-v[:,0],v[:,2]-v[:,0]),axis=1)
            row=dict(bounds=[pts.min(0).tolist(),pts.max(0).tolist()],triangles=len(area),
                area=round(float(area.sum())*.5,4),degenerate=int((area<1.e-9).sum()),uv=None)
            if 'TEXCOORD_0' in attrs:
                uv=environment_review.array(doc,raw,attrs['TEXCOORD_0'])[ix].reshape(-1,3,2)
                a=uv[:,1]-uv[:,0];b=uv[:,2]-uv[:,0]
                signed=a[:,0]*b[:,1]-a[:,1]*b[:,0]
                valid=area>1.e-8
                ratio=np.sqrt(abs(signed[valid])/area[valid])
                hand=[]
                if 'TANGENT' in attrs:
                    t=environment_review.array(doc,raw,attrs['TANGENT'])
                    hand=[int((t[:,3]<0).sum()),int((t[:,3]>0).sum())]
                row['uv']=dict(tilesPerStud=[round(float(x),5) for x in np.percentile(ratio,[5,50,95])] if len(ratio) else [],
                    collapsed=int((ratio<1.e-7).sum()),tangentMinusPlus=hand,
                    reflected=int((signed<0).sum()))
            result[name]=row
    return result

def check(brief,scene,review,grass):
    errors=[]
    byid={i['id']:scene['catalog'][i['asset']] for i in scene['instances']}
    for key,required in brief.get('requiredAssembly',{}).items():
        if key not in byid:
            errors.append([key,'missing assembly']);continue
        obj=byid[key]
        made=Counter(p['op'] for p in obj.get('recipe',{}).get('parts',[]))
        if Counter(required)-made or obj.get('triangles',0)<=0:errors.append([key,'missing construction operations'])
    for key,req in brief.get('requiredSurfaces',{}).items():
        obj=byid.get(key,{})
        for role,finish in req.items():
            if obj.get('sourceTriangles',{}).get(role,0)<=0 or (finish and obj.get('expected',{}).get(role)!=finish):
                errors.append([key,role,'missing geometry or wrong finish',finish])
            if 'surfaceBindings' in obj and finish and not any(row['role']==role and row['exported']==finish for row in obj['surfaceBindings']):
                errors.append([key,role,'exported material differs from request',finish])
    if grass.get('eligibleFragments',0)>0 and (grass.get('coverage')!=1 or not grass.get('verifiedWorld') or grass.get('issues')):
        errors.append(['grass','incomplete independent world coverage'])
    if brief.get('grass') and not grass.get('regions') and not grass.get('eligibleFragments') and brief.get('quality') in ('high','studhigh'):
        errors.append(['grass','requested domain missing'])
    d=brief.get('design',{})
    if d.get('hero'):
        hero=d['hero']
        hits={k:sum(n for tag,n in counts.items() if tag.startswith(hero+'__')) for k,counts in review.get('visiblePixels',{}).items()}
        for v in d.get('heroViews',[]):
            if hits.get(v,0)<d.get('minHeroPixels',12):errors.append([hero,v,'focal point too small or obscured'])
        if max(hits.values(),default=0)<d.get('minHeroPixels',12):errors.append([hero,'no readable landmark view'])
    for k,obj in scene['catalog'].items():
        construction=obj.get('construction',{})
        roof=construction.get('roof')
        if roof and any(x.get('units',1)<=0 for x in roof.get('planes',[])):errors.append([k,'roof plane has no courses'])
        for drain in construction.get('drains',[]):
            if not drain.get('outlet') or not drain.get('bars') or drain.get('depth',0)<=0:errors.append([k,'unseated drain'])
    return errors

def audit(folder,brief,scene,plan,review,grass,evidence=None):
    evidence=evidence or prepare(brief)
    errors=check(brief,scene,review,grass)+evidence['errors']
    maps=json.loads((folder/'surfaces.json').read_text(encoding='utf8'))['maps']
    bank={}
    for key,links in maps.items():
        dims=set()
        hashes={}
        for channel,link in links.items():
            p=folder/link
            if not p.is_file():errors.append([key,'missing '+channel]);continue
            with Image.open(p) as im: dims.add(im.size)
            hashes[channel]=hashlib.sha256(p.read_bytes()).hexdigest()
        if len(dims)!=1 or not {'color','normal','roughness','metalness'}<=hashes.keys():errors.append([key,'inconsistent channel set'])
        size=max(dims,default=(0,0))[0]
        bank[key]=dict(size=size,sha256=hashes,metal=key in field_materials.METALLIC,
                       span=materials.repeat_span(key),normal='OpenGL +Y')
    assets={}
    for key,obj in scene['catalog'].items():
        if not (folder/'library'/(key+'.glb')).is_file():errors.append([key,'missing library']);continue
        parts=geometry(folder,key,obj)
        for name,p in parts.items():
            finish=review['assets'][key]['primitives'][name].get('finish')
            if finish and finish not in bank:errors.append([key,name,'missing PBR bank entry',finish])
            p['finish']=finish
            if finish and p['uv']:
                p['pxPerStud']=[round(s*bank.get(finish,{}).get('size',0),2) for s in p['uv']['tilesPerStud']]
            if name in ('Water','WetBank','Foam') and finish in field_materials.METALLIC:errors.append([key,name,'metal on water'])
        assets[key]=dict(primitives=parts,construction=obj.get('construction',{}),bounds=obj['bounds'])
    registry=[]
    collision={p.get('group') for p in plan['objects'] if p.get('solid',True)}
    for item in scene['instances']:
        key=item['asset'];owner=item['id']
        obj=scene['catalog'][key]
        card=evidence['components'].get(owner,{})
        for role,row in review['assets'][key]['roles'].items():
            nodes=[owner+'__'+t for t in row['targets']]
            fin=obj.get('expected',{}).get(role) or next((scene['surfaces'].get(n) for n in nodes if scene['surfaces'].get(n)),None)
            for node in nodes:
                if fin and scene['surfaces'].get(node)!=fin:errors.append([node,'binding differs from role',fin])
            family=topic(role+' '+str(fin))
            rules=obj.get('materialRules',{}).get(role,'authored or vertex color')
            refs=card.get('photos') if card.get('method') in ('selected','observed') else evidence['topics'].get(family,card.get('photos',[]))
            registry.append(dict(id=owner+'/'+role,asset=key,owner=owner,role=role,
                profile=review['assets'][key]['treatment'],triangles=row['triangles'],targets=nodes,
                finish=fin,rule=rules,photos=refs,proxy=owner in collision,
                views=[v for v,r in review.get('visiblePixels',{}).items() if any(r.get(n,0)>0 for n in nodes)]))
    import access
    routes=access.audit(scene,plan,brief)
    errors+=routes['errors']
    result=dict(version=1,buildId=scene['buildId'],errors=errors,assets=assets,bindings=registry,bank=bank,
        evidence=evidence,access=routes,hydrology=scene.get('hydrology',{}),
        placements=scene['instances'],camera=scene['views'],coverage='80x45 proxy samples. Glass, actual edges and motion require inspection.',
        convention='Local bounding boxes per material batch. Transform by placement scale, yaw and origin. Direction and density measured on exported UVs.')
    (folder/'surface-registry.json').write_text(json.dumps(result,ensure_ascii=False,allow_nan=False,indent=1),encoding='utf8')
    return result

