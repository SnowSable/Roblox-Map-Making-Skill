"""Create and validate a self-contained High surfaces/Studies index."""
from pathlib import Path
import sys,json,hashlib,math

def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(p):return json.loads(p.read_bytes())
def make(root):
    folder=root/'Studies'
    sources=load(root/'Photos.json')['photos']
    code=Path(__file__).parent
    scripts={f.name:digest(f) for f in sorted(code.glob('*.py'))}
    index={}
    for p in sorted(folder.glob('*/Design.json')):
        d=load(p)
        k=p.parent.name
        proof=load(p.parent/'Proof.json')
        if k!=proof['study']:raise ValueError('Mismatched evidence '+k)
        theme=k.split('-')[0].lower()
        subject={'wash':'Sandstone','river':'River bank','wharf':'Cut timber','edge':'Basalt','coastal':'Coastal rock',
          'moss':'Moss-covered stone','desert':'Desert outcrop','glacial':'Glacial rock','alpine':'Weathered alpine ridge','volcanic':'Volcanic scoria or flow'}.get(theme,theme.capitalize())
        photos=[q for q in sources if q['subject']==subject and not (q.get('withheld') or q.get('reserved') or q.get('collection')=='Independent')][:3]
        if not photos:raise ValueError('No matching study photos for '+subject)
        files=[p,p.parent/'Proof.json',*sorted(p.parent.glob('*.png'))]
        for q in photos:
            f=root/q['file']
            if not f.resolve().is_relative_to(root.resolve()) or digest(f)!=q['sha256']:raise ValueError('Source drift '+q['id'])
            files.append(f)
        cams=[dict(cam,distanceStuds=round(math.dist(cam['eye'],cam['target']),4)) for cam in proof['cameras'] if (p.parent/cam['file']).is_file()]
        if not cams:raise ValueError("No retained camera evidence for "+k)
        index[k]=dict(id=k,recipe=p.relative_to(root).as_posix(),quality=d['quality'],seed=d['seed'],family=subject,
            relatedReferences={q['id']:dict(file=q['file'],source=q['source'],geometry=q['build'],finish=q['material']) for q in photos},
            provenance='Related references curated after the original builds. Output hash belongs to the recorded build.',
            surfaces=d.get('surfaces',{}),operations=d['operations'],cameras=cams,originalOutput=proof['glb'],review=proof['review'],
            files={f.relative_to(root).as_posix():digest(f) for f in files})
    return dict(studies=index,toolkit=scripts)
def verify(root):
    expected=load(root/'Studies.json')
    actual=make(root)
    if expected!=actual:raise ValueError('Study inputs, outputs or code changed. Repeat review before replacing the index.')
    return len(actual['studies'])
def rebuild(root,k,out):
    import workshop
    verify(root)
    item=load(root/'Studies.json')['studies'][k]
    result=workshop.build(load(root/item['recipe']),out,item['quality'],True)
    return dict(id=k,expected=item['originalOutput'],actual=result['glb'],matches=result['glb']==item['originalOutput'])
if __name__=='__main__':
    root=Path(sys.argv[1])
    if len(sys.argv)==2:print(verify(root))
    elif sys.argv[2]=='--index':
        data=make(root)
        with (root/'Studies.json').open('x',encoding='utf8') as f:json.dump(data,f,indent=1)
    else:
        result=rebuild(root,sys.argv[2],Path(sys.argv[3]))
        print(result)
        sys.exit(int(not result['matches']))

