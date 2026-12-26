"""Fallback vocabulary for function, silhouettes and assembly searches."""
import re
from pathlib import Path

GROUPS = [
 ('transport','rail transit terminal concourse departure depot','railcar clock stairs bridge platform'),
 ('structure','village district market retail vendor bakery','belfry booth stall gate shop shelf'),
 ('ridge','geology desert mesa sandstone butte','canyon rock stack arch strata'),
 ('instrument','astronomical observatory planetary optical','ring orbit instrument globe lens'),
 ('arboretum','archive botanical plants arboretum seeds','canopy tree root shelf gallery'),
 ('enclosure','station facility base habitat outpost laboratory lab research clinic workshop hospital equipment','console office hospital pipe door light dressing'),
 ('sealed opening','underwater submarine pressure airlock airtight bulkhead watertight hatch','metal gate door window tube cage'),
 ('transparent span','glass tube tunnels passage conduit corridor pipe ring tunnel','tube window arch frame bridge glass'),
 ('industrial structure','gantry crane shipyard factory dockyard orbital industrial dock scaffolding truss','bridge dock railway steel wires service run gantry'),
 ('rotating mechanism','clockwork gear gears clock wheel mechanism rotor cog dial','ring wheel tube cylinder round'),
 ('vertical landmark','tower spire belfry lighthouse vertical skyscraper beacon','pagoda spire column pillar beacon'),
 ('eroded surface','pit chasm canyon abyss trench ravine crevasse fissure cavern','cliff strata arch rock canyon'),
 ('canopy','fungi cap mushroom canopy parasol umbrella shelter','cap roof canopy shelter garden'),
 ('organic support','organic bone root skeleton rib vine coral tentacle','arch branch tree root tube rock'),
 ('facade','wall partition walls facade enclosure masonry','wall facade brick limestone arch'),
 ('light','illumination lighting light lamp lantern glow','lamp lantern fixture light'),
]

def interpret(query):
    import re,unicodedata
    q=''.join(c for c in unicodedata.normalize('NFKD',query.casefold()) if not unicodedata.combining(c))
    # Keep exclusions out of all later expansions, even for serial lists.
    nouns=r'(?:golden (?:light(?:ing)?|sun(?:light)?|hour)|clock towers?|street lights?|sandstone|granite|basalt|limestone|slate|marble|volcanic|moss|coastal|glacial|alpine|bricks?|timber|wood|metal|mud|ice|rust|foliage|sand|steel|concrete|glass|fabric|paper|clay|gravel|paving|plants?|roots?|snow|bells?|interiors?|clocks?|dials?|spires?|weapons?|trees?|windows?|water|lamps?|grass|towers?|roads?|bridges?|trains?|cars?|animals?|shops?|stores?|markets?|vendors?|lights?|lighting|buildings?|houses?|fences?|signs?|stairs?|ramps?|lighthouses?|vehicles?|rocks?|mountains?|fog|clouds?|rain|rivers?|doors?|flowers?|bushes|shadows?|neon|lava|portals?|statues?|crystals?|npcs?|decorations?|mobile|desktop)'
    exclude=[]
    def remove(m):
        for noun in re.findall(r'\b'+nouns+r'\b',m[0]):
            word='bush' if noun=='bushes' else noun if noun.endswith('ss') else noun.removesuffix('s')
            if word not in exclude:exclude.append(word)
        return ' '
    q=re.sub(r'\b(?:no|without|exclude|omit|nor|avoid|do not add)\s+(?:(?:an?|any|the)\s+)?'+nouns+r'\b(?:(?:\s*,\s*(?:(?:or|and)\s+)?|\s+(?:and|or|nor)\s+)'+nouns+r'\b)*',remove,q)
    q=re.sub(r'\b'+nouns+r'-free\b',remove,q)
    literal=q.strip()
    families=[]
    q=re.sub(r'\b(?:roof|roofline) ridges?\b','roof crest',q)
    if re.search(r'\b(clock ?towers?|belfr(?:y|ies)|campaniles?|turret clock|time signal|beacon|clock|watchtower|gatehouse)\b',q):
        families.append('T')
        if 'tower' not in exclude and 'clock tower' not in exclude:
            q+=' clock tower' if 'clock' not in exclude and re.search(r'\b(clock\w*|belfr\w*|campanile\w*)\b',q) else ' tower'
    if re.search(r'\b(mountain\w*|massifs?|crags?|aretes?|ridges?|cirques?|scree|plateaus?|foothills?|cliffside|volcan\w*|summits?|alpine|mesa)\b',re.sub(r'\broof ridges?\b','',q)):
        families.append('M')
        q+=' mountain'
        if 'volcan' in q:q+=' cone rim'
        if 'mesa' in q:q+=' plateau bedding'
        if 'scree' in q:q+=' debris talus'
    from brief_parts import parse
    # Positive functions only. Keep the original wording of locks and exceptions.
    clauses=parse(query)
    clauses['functions']=parse(literal)['functions']
    return dict(positive=q.strip(),literal=literal,exclude=exclude,families=families,**clauses)

def related(query):
    from vault_link import tokens
    req=interpret(query)
    words=tokens(req['positive'])
    if 'M' in req['families']:words.add('ravine')
    return {**{role:set(tags.split()) for role,trigger,tags in GROUPS if words.intersection(trigger.split())},**{role:tokens(' '.join(items)) for role,items in interpret(req['positive'])['functions'].items()}}


def alternatives(root,rows,query,mode,kind,limit,sheets):
    from vault_link import tokens,category,details
    words=tokens(query)
    groups=related(query)
    if words & {'ramp','ramps','switchback','switchbacks'} or ('curved' in words and words.intersection({'path','walkway','road'})):
        groups={'continuous route':{'ramp','switchback','viaduct','sweep','road','path','quay','pass','bridge'}}
    if 'continuous route' in groups:words=words & groups['continuous route']
    buckets={}
    for key,row in rows.items():
        cat=category(key)
        if 'continuous route' in groups:
            if not key.startswith('Continuous routes/') or not key.endswith('/World.glb'):continue
            if key.startswith('Continuous routes/Board/'):continue
            buckets.setdefault('route alignment',[]).append((-int('/03/' in key),key,['route']))
            continue
        if cat not in ('model','image','brief','material','source','sound'):continue
        if kind and (not row.get('recipe') if kind=='recipe' else kind!=cat):continue
        if 'modes' in row and mode not in row['modes']:continue
        names=tokens(Path(key).stem+' '+row.get('terms','')+' '+row.get('kind',''))
        direct=names & words
        for role,tags in {**groups,'partial wording':words}.items():
            match=names & tags
            if not match:continue
            score=6*len(direct)+3*len(match)+5*bool(row.get('recipe'))+3*(cat=='model')
            if mode and row.get('sampleMode')==mode:score+=4
            if cat=='model' and key in sheets:
                size=sheets[key].get('size',[])
                if size and min(size)>0 and max(size)/min(size)>3 and role in ('industrial structure','vertical landmark'):score+=2
            buckets.setdefault(role,[]).append((-score,key,sorted(match)))
    out=[]
    seen=set()
    for items in buckets.values():items.sort(reverse=True)
    while buckets and len(out)<limit:
        for role,items in list(buckets.items()):
            while items and items[-1][1] in seen:items.pop()
            if not items:
                del buckets[role]
                continue
            _,key,tags=items.pop()
            seen.add(key)
            out.append(dict(details(root,rows,sheets,key),match='component only',function=role,matched=tags,
                            missing=sorted(words-tokens(Path(key).stem+' '+rows[key].get('terms','')))))
            if len(out)>=limit:break
    return out
