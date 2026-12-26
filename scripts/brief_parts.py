"""Extract scoped constraints and search components without flattening phrases."""
import re
from pathlib import Path
FAMILIES={
 'weather observatory|weather station|meteorological station':('observation deck','instrument mast','roof access','metal railing','skyline'),
 'rescue station|lifeboat station':('service bay','equipment rack','loading apron','warning stripes','access road'),
 'accessible ramp|curved ramp|ramp':('curved path','retaining wall','level landing','non slip paving','drainage'),
 'greenhouse|conservatory':('glazed roof','roof truss','gutter','glass','planting bed'),
 'dry dock|ship lift':('dock basin','hull support','sluice gate','concrete','quay'),
 'cable car|funicular':('cable station','pylon','platform','steel cable','mountain pass'),
 'monastery|abbey|cloister':('cloister courtyard','retaining wall','mountain pass','arcade'),
 'aqueduct|qanat':('gravity channel','inspection shaft','tunnel lining','river bank'),
 'viaduct':('railway viaduct','arch soffit','bearing','abutment'),
 'switchback|hairpin':('hairpin turn','retaining wall','drain','trail'),
 'bazaar|souk':('covered bazaar','arcade','awning','stall'),
 'suspension bridge|suspended crossing':('suspension bridge','hanger','anchor','deck'),
 'rose window|tracery':('rose window','tracery','glass','stone reveal'),
 'cliffside|highland':('rock shelf','cliff','switchback'),
 'boathouse|jetty|pier':('dock','bank','timber','shallows'),
 'forest|woodland':('forest edge','roots','bark','grass'),
 'terrace|rice paddy':('channel','retaining wall','bank'),
 'workshop|repair yard':('workbench','service lane','tool rack'),
 'lighthouse':('lighthouse','rock shelf','lantern room','masonry','rocky shoreline'),
 'harbour|harbor':('beacon','rocky shoreline','pier')}
def parse(q):
    q=q.casefold()
    scoped=re.findall(r'\b(\w+) (?:on|in|at) (?:the )?([\w -]+?) only\b',q)
    exceptions=re.findall(r'\b(?:no|without) (\w+) except (?:the )?([^,.;]+)',q)
    roles={m[0]:list(parts) for key,parts in FAMILIES.items() for m in re.finditer(r'\b(?:'+key+r')s?\b',q)}
    if re.search(r'\b(?:buried|underground|tunnelled)\b',q) and 'aqueduct' in roles:roles['aqueduct'].append('cave entrance')
    locks=re.findall(r'\b(?:keep|preserve|lock) ([^,;.]+)',q)
    return dict(scope=scoped,exceptions=exceptions,functions=roles,locked=locks,
        repair=bool(re.search(r'\b(?:fix|repair|replace|restore)\b',q)),dimensions=re.findall(r'\b\d+(?:\.\d+)?\s*(?:studs?|m|metres?|ft)\b',q))
def terms(positive):
    positive=re.sub(r'(?<!\w)/(?:zone|galaxy|auto|(?:stud)?(?:high|medium|low|slop))\b',' ',positive.casefold())
    scope=parse(positive)
    primary=list(scope['functions'])
    parts=[v for seq in scope['functions'].values() for v in seq]
    words=[w for w in re.findall(r'[a-z0-9-]{3,}',positive) if w not in 'the and for with without only build make this that from into have some more less other please detailed want should scene high low medium slop stud'.split()]
    ignored=set('please keep fixed lock locked preserve retain untouched mobile desktop low_mobile compact platform connected make build create design need should across near along around below above user players player existing only high medium low slop auto mode studhigh studmedium studlow studslop open use place map must include add include using studs'.split())
    covered=set(re.findall(r'[a-z]+',' '.join(primary)))
    ignored.update({'curved','wheelchair-accessible','non','accessible'})
    return list(dict.fromkeys(primary+[w for w in words if w not in ignored|covered and not w.isdigit()]+parts))
def ledger(q,search):
    from discovery import interpret
    info=interpret(q)
    clauses=parse(q)
    clauses['functions']=parse(info['positive'])['functions']
    negatives=''.join(' no '+x for x in info['exclude'])
    candidates=[]
    # Give each named assembly a direct match before filling in contextual views.
    for phrase in clauses['functions']:
        for item in search(phrase+negatives,4):
            if set(phrase.split()) & set(item.get('matched',[])) and item['id'] not in {r['id'] for r in candidates}:
                candidates.append(item)
                break
    for item in search(q,6):
        if item['id'] not in {r['id'] for r in candidates}:candidates.append(item)
    candidates=candidates[:6]
    scope=info['literal'].strip()
    if not re.search(r'[a-z]',scope):
        return dict(clauses,candidates=[],excluded=info['exclude'],request=q,subjects={})
    if not clauses['functions']:
        from fieldbook import tokens
        words=list(dict.fromkeys(tokens(info['positive'])))
        clauses['functions'][q]=[info['positive']]+[w for w in words if len(w)>4][:3]
    result=dict(clauses,candidates=[dict(id=r['id'],subject=r['subject'],matched=r.get('matched',[]),reason=r['match']) for r in candidates],excluded=info['exclude'],request=q,subjects={})
    for phrase,items in clauses['functions'].items():
        used=set()
        slots=[]
        for role,subject in zip(('silhouette','support','junction','material','setting'),items):
            rows=search(subject+''.join(' no '+x for x in info['exclude']),12)
            candidate=next((r for r in rows if r['id'] not in used and r.get('matched')),None)
            if not candidate:
                slots.append(dict(role=role,search=subject,status='missing • author and check locally'))
                continue
            used.add(candidate['id'])
            from map_vault import optional
            try:status='metadata only' if candidate['catalog']=='offline' else ('review required' if optional(candidate['file']) else 'missing JPEG')
            except FileNotFoundError:status='missing JPEG'
            slots.append(dict(role=role,search=subject,status=status,id=candidate['id'],matched=candidate['matched'],
                source=candidate['source'],observation=candidate['observation'],inference=candidate['build'],path=candidate['file']))
        result['subjects'][phrase]=slots
    return result
