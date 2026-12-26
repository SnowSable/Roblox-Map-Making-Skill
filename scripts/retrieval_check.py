"""Replay the labelled queries against a standalone kit. Labels are lexical proxies for human review."""
from pathlib import Path
import sys,json,re
def run(root):
    sys.path.insert(0,str(root.resolve()/'scripts'))
    import fieldbook,vault_link
    cases=json.loads((Path(__file__).resolve().parents[1]/'references/retrieval.json').read_bytes())
    with vault_link.session(Path('.'),True):
        for case in cases:
            case['returns']=[]
            direct=set(fieldbook.tokens(case['direct']))
            component=set(fieldbook.tokens(case['component']))
            for row in fieldbook.search(case['q'],5):
                subject=set(fieldbook.tokens(row['subject']+' '+row['title']))
                tag='direct' if direct and direct<=subject else 'component' if component and component<=subject else 'misleading' if direct else 'unavailable'
                case['returns'].append(dict(id=row['id'],subject=row['subject'],tag=tag))
    groups={}
    for group in ('all','development','reserved','probe','absent'):
        rows=[c for c in cases if group in ('all',c['group'],'reserved' if c['reserved'] else 'development')]
        def hits(tag):return sum(any(r['tag']==tag for r in c['returns']) for c in rows)
        groups[group]=dict(answerable=sum(bool(c['direct']) for c in rows),direct=hits('direct'),component=hits('component'),queries=len(rows))
    return dict(summary=groups,cases=cases)
if __name__=='__main__':
    r=run(Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[1])
    print(json.dumps(r,indent=1))

