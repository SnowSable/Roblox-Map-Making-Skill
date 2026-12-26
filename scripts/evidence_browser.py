"""Local search for public evidence. No network, storage or external scripts."""
import re,json,sys
from pathlib import Path
from urllib.parse import quote

def public(p):
    return not (p.get('reserved') or p.get('withheld') or p.get('collection','').lower()=='independent' or p.get('evaluatorOnly'))

def catalog(root):
    load=lambda name:json.loads((root/name).read_bytes())
    cards=load('Phase 2/Study cards.json')
    records=[]
    for p in load('Photos.json')['photos']:
        if not public(p):continue
        family=p['family']
        key=family.split()[0].replace('moss-covered','moss')+'-summer'
        if key not in cards:
            key='River-4-1024' if family in ('riverbank','waterside','water','reflections') else 'Wharf-maintained' if family in ('wood','rope','steel','canvas','glazing','painted_steel') else None
        if key:
            env='Quay' if key.startswith('Wharf') else 'River' if key.startswith('River') else 'Outcrop'
            source='Studies/'+key
            failure='UV stretch' if env=='Outcrop' else 'Transfer'
            view=source+'/Approach-neutral.png'
            fix='Phase 1/index.html' if env=='Outcrop' else 'Phase 2/index.html#J04'
        else:
            env='Garden' if family in ('roots','crown','grass','scrub','litter') else 'Street'
            source='Phase 2/'+('plants/oakMature' if env=='Garden' else 'weather/Wet')
            view=source+'/Views/'+('Front' if env=='Garden' else 'Approach')+'-neutral.png'
            failure='Grounding' if env=='Garden' else 'Joint'
            fix='Phase 2/index.html#'+('M01' if env=='Garden' else 'G03')
        photo=(root/p['file']).resolve()
        if not photo.is_relative_to(root.resolve()):raise ValueError('Unsafe file')
        links=dict(recipe=source+'/Design.json',view=view,review=fix,budget=source+('/Proof.json' if key else '/Result.json'))
        for label,q in links.items():
            if not (root/q.split('#')[0]).is_file():raise FileNotFoundError(q)
        records.append(dict(id=p['id'],subject=p['subject'],family=family,scale=p['scale'],environment=env,
            quality='high',failure=failure,photo=quote('../'+p['file']) if photo.is_file() else None,
            links={k:quote('../'+q,safe='/#') for k,q in links.items()},credit=p.get('creditLine',''),
            source=p.get('source',''),terms=' '.join(str(p.get(k,'')) for k in ('title','build','material','observation')).lower()))
    from quality_matrix import MODES
    for mode in MODES:
        folder='Phase 3/Matrix/'+mode+'/'
        if not (root/folder/'Design.json').exists():continue
        records.append(dict(id='MODE-'+mode.upper(),subject='Gate and curved street',family='course',
            scale='local',environment='Street',quality=mode,failure='Transfer',photo=quote('../'+folder+'Gate-neutral.png'),
            links={k:quote('../'+folder+n) for k,n in [('recipe','Design.json'),('view','Return-neutral.png'),('budget','Result.json')]},
            credit='Matched quality study',source='',terms='door lane path return'))
    return records

def find(rows,query,**filters):
    q,_,exclude=query.lower().partition(' without ')
    words=lambda text:re.findall('[a-z0-9]+',text)
    out=[]
    for r in rows:
        if any(v and r[k]!=v for k,v in filters.items()):continue
        title=(r['subject']+' '+r['family']).lower()
        text=title+' '+r['terms']
        if any(x in text for x in words(exclude)):continue
        if q.strip().startswith('mode-') or re.fullmatch('[a-z]+[0-9]+',q.strip()):
            if q.strip()!=r['id'].lower():continue
        elif q.strip() and not any(w in text for w in words(q)):continue
        score=sum(8*(w in title)+(w in text) for w in words(q))
        out.append((-score,r['id'],r))
    return [x[2] for x in sorted(out)]

def page(root):
    data=catalog(root)
    page=Path(__file__).with_name('evidence_browser.html').read_text(encoding='utf8')
    (root/'Phase 3/Search.html').write_text(page.replace('/*DATA*/',json.dumps(data).replace('<','\\u003c')),encoding='utf8')
    return data

if __name__=='__main__':print(len(page(Path(sys.argv[1]))))

