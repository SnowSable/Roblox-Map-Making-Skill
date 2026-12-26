"""Decide once, retain source roles through batching, and verify the embedded image bytes."""
from pathlib import Path
from functools import lru_cache
import hashlib, json, platform, sys
import numpy as np
from PIL import __version__ as PIL_VERSION
import materials, performance, mineral

def digest(data):
    return hashlib.sha256(data).hexdigest()
def stable(obj):
    return digest(json.dumps(obj,sort_keys=True,allow_nan=False).encode())

def override(brief,spec):
    # An asset can restrict reuse without making the whole scene immutable.
    selected={**brief.get('materials',{}),**spec.get('materials',{})}
    locks={}
    for scope in (brief,spec):
        for role,tile in scope.get('finishLocks',{}).items():
            if role in locks and locks[role]!=tile:raise ValueError('Conflicting finish locks '+role)
            if any(role in ctx.get('materials',{}) and ctx['materials'][role]!=tile for ctx in (brief,spec)):
                raise ValueError('Locked finish conflict '+role)
            locks[role]=tile
    return {**selected,**locks},locks

def fallback(role):
    if 'Leaf' in role:
        return {'Wood':'cedar','Cross':'cedar','Steel':'metal','Metal':'metal'}.get(role.split('_')[-1])
    return materials.ROLES.get(role)

def plan(kit,styles,rules,brief,spec,mode,asset,section=None):
    custom,locks=override(brief,spec)
    heroes=set(brief.get('heroRoles',()))|set(spec.get('heroRoles',()))
    rows=[]
    owners={}
    if section:
        for row in section.owners:owners.setdefault(row['role'],[]).append(row['owner'])
    for role,faces in kit.groups.items():
        if not faces:continue
        tile=styles.get(role,fallback(role))
        authored=role in kit.textures
        reason=rules.get(role,'assembly' if role in styles else 'role default')
        if authored:
            tile=custom.get(role) or 'authored' if mode=='high' else 'authored'
            reason='authored UV'
        elif mode=='high' and role in custom:
            tile=custom[role]
            if styles.get(role)!=tile:raise ValueError('Lost selected material '+role)
            if role in locks:reason='locked'
        if not tile:
            reason='explicit pigment' if role in custom and not custom[role] else (
                'vertex pigment' if mode=='high' else 'quality palette')
        if mode=='high' and role in heroes and not tile:raise ValueError('Unbound hero surface '+role)
        if mode=='high' and role in brief.get('requiredSurfaceRoles',[]) and not tile:
            raise ValueError('Unexplained fallback '+role)
        if mode=='high' and not tile and role.startswith(('Crag','TideMark','SweepDeck','Talus','OakEnd','Cord')) and role not in custom:
            raise ValueError('Unexplained structural surface '+role)
        fact={**brief.get('surfaceFacts',{}).get(role,{}),**spec.get('surfaceFacts',{}).get(role,{})}
        parent=tile[4:] if tile and tile.startswith('geo_') else None
        substrate=mineral.FAMILIES[parent][-1] if parent else (
            'oak' if tile in ('oak','salt_oak','oak_end') else tile or 'pigment')
        if fact.get('expectedParent') and fact['expectedParent']!=substrate and mode=='high':
            raise ValueError('Changed parent geology '+role)
        if fact.get('wet') is False and tile in ('wet_rock','wet_sand','salt_oak','canvas_wet'):
            raise ValueError('Unexpected wet state '+role)
        method='bedding and cap' if parent else 'member axes' if role in ('Post','Beam','Brace','OakEnd','TideMark') else (
            'authored UV' if kit.uv.get(role) else 'dominant plane')
        rows.append(dict(role=role,owners=sorted(set(owners.get(role,[asset]))),id=asset+'/'+role,
            requested=custom.get(role),resolved=tile,reason=reason,locked=role in locks,hero=role in heroes,
            substrate=substrate,structure=parent,exposure=fact.get('exposure',spec.get('surfaces',{}).get('climate','authored')),
            state='damp' if tile in ('wet_rock','wet_sand','salt_oak','canvas_wet') else fact.get('state','authored'),
            evidence=fact.get('evidence',[]),confidence=fact.get('confidence','inferred'),
            mapping=dict(method=method,origin=fact.get('origin',[0,0,0]),units='stud',
                         span=materials.repeat_span(tile) if tile and not authored else None),
            triangles=len(faces)))
    if mode=='high':
        required=set(spec.get('heroRoles',[]))|set(spec.get('requiredSurfaceRoles',[]))
        if section and spec is brief:required|=heroes
        absent=required-{row['role'] for row in rows}
        if absent:raise ValueError('Missing required roles '+str(sorted(absent)))
    return rows

def verify(kit,rows,blob,merged,mode,bank):
    doc,raw=materials.read_glb(blob)
    batch={name:dst for dst,names in merged.items() for name in names}
    byrole={}
    cache={}
    def channel(slot):
        if not slot:return None
        i=doc['textures'][slot['index']]['source']
        if i not in cache:
            view=doc['bufferViews'][doc['images'][i]['bufferView']]
            start=view.get('byteOffset',0)
            cache[i]=digest(raw[start:start+view['byteLength']])
        return cache[i]
    hashes={}
    for mat in doc['materials']:
        name=mat['name']
        dst=kit.source_roles.get(name,name)
        pbr=mat.get('pbrMetallicRoughness',{})
        tile=kit.finish_keys.get(name)
        maps=[channel(slot) for slot in (pbr.get('baseColorTexture'),mat.get('normalTexture'),pbr.get('metallicRoughnessTexture'))]
        if tile:
            if tile not in hashes:hashes[tile]=[digest(x) for x in bank[tile]]
            if maps!=hashes[tile]:raise ValueError('Bound image differs from requested channels '+name)
        elif maps[0]:tile='authored'
        byrole.setdefault(dst,[]).append(dict(mesh=name,tile=tile,maps=maps))
    for row in rows:
        role=row['role']
        row['batch']=dst=batch.get(role,role)
        chunks=byrole.get(dst,[])
        if not chunks or len({item['tile'] for item in chunks})!=1:raise ValueError('Missing or mixed chunks '+role)
        row['exported']=got=chunks[0]['tile']
        row['chunks']=[c['mesh'] for c in chunks]
        row['images']=chunks[0]['maps']
        if row['resolved']=='authored' and got is not None and not row['locked'] and not row['requested']:
            row['resolved']=got
        if mode=='high' and (got!=row['resolved'] or (row['hero'] and not got)):
            raise ValueError(f"High finish {role} changed from {row['resolved']} to {got}")
    return rows

@lru_cache(maxsize=1)
def versions():
    root=Path(__file__).resolve().parent
    return dict(python=platform.python_version(),platform=platform.system(),numpy=np.__version__,pillow=PIL_VERSION,
                scripts={p.name:digest(p.read_bytes()) for p in sorted(root.glob('*.py'))})
def evidence(folder,data,mode,bindings,files):
    if mode=='high':
        requested=set(data.get('heroRoles',()))|set(data.get('requiredSurfaceRoles',()))
        missing=requested-{r['role'] for r in bindings if r['exported']}
        if missing:raise ValueError('Unresolved High hero roles '+str(sorted(missing)))
    profile=data.get('profile','desktop')
    target=data.get('target',{})
    if not isinstance(target,dict):target={}
    views=data.get('views',data.get('cameras',[]))
    rig=data.get('rig',data.get('avatar',{}))
    import field_capture
    report=dict(capture=field_capture.record(data),inputSHA256=stable(data),mode=mode,seed=data.get('seed',7),style=data.get('style',data.get('concept','authored')),
        profile=profile,limits=performance.profile(profile),targetDevices=target.get('devices',[profile]),
        speedsStudsPerSecond=target.get('speeds',dict(walk=16,sprint=26)),defaultSpeeds='speeds' not in target,
        rig=rig,views=views,viewHash=stable(views),cameraTrack=target.get('track',data.get('walkProbes',[])),
        protected=data.get('surfaces',{}).get('protected',[]),finishLocks=data.get('finishLocks',{}),
        versions=versions(),boundSurfaces=len(bindings),bindingsHash=stable(bindings),
        files={p.relative_to(folder).as_posix():digest(p.read_bytes()) for p in files if p.is_file() and p.name!='BuildEvidence.json'})
    (folder/'BuildEvidence.json').write_text(json.dumps(report,indent=1,allow_nan=False),encoding='utf8')
    return report


def ranges(table,doc):
    """Intersect original triangle ownership with serializer splits, without relying on suffixes."""
    from collections import defaultdict
    by_name={chunk:row['role'] for row in table['bindings'] for chunk in row.get('chunks',[row['role']])}
    owners=defaultdict(list)
    for row in table['owners']:owners[row['role']].append(row)
    ends=defaultdict(int)
    spans={}
    for m in doc['meshes']:
        chunk=m['name']
        role=by_name.get(chunk,chunk)
        start=ends[role]
        end=start+sum(doc['accessors'][p.get('indices',p['attributes']['POSITION'])]['count']//3 for p in m['primitives'])
        row=[]
        for rec in owners.get(role,[]):
            a=max(start,rec['first'])
            b=min(end,rec['first']+rec['count'])
            if a<b:row.append((rec['owner'],a-start,b-start))
        if not row and role not in owners:row=[(role,0,end-start)]
        if sum(b-a for _,a,b in row)!=end-start or any(a!=b for (_,_,a),(_,b,_) in zip(row,row[1:])):
            raise ValueError('Uncovered or duplicate source triangles '+chunk)
        spans[chunk]=(role,row)
        ends[role]=end
    return spans

