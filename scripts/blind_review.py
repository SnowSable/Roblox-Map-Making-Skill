"""Pack matched camera pairs without the version key. Keep the key outside reviewer files."""
import csv,json,hashlib,shutil,html,sys
from pathlib import Path
from PIL import Image
import surface_challenge as sc

def pack(root,out,key):
    if key.resolve().is_relative_to(out.resolve()) or key.exists():raise ValueError('Choose a fresh external key')
    out.mkdir(parents=True,exist_ok=False)
    panels=[];manifest=[];answers=[]
    read=lambda p:json.loads(p.read_bytes())
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    for i,title in enumerate(sc.TITLES):
        versions=['Baseline','Candidate'][::1 if i%2==0 else -1]
        roots=[root/k/f'{i:02}' for k in versions]
        public=out/f'{i:02}';public.mkdir()
        specs=[read(x/'Design.json') for x in roots]
        for spec in specs:
            for obj in spec['operations']:obj.pop('surfaces',None)
        if any(specs[0][k]!=specs[1][k] for k in ('operations','seed','quality','views')):raise ValueError('Layout drift')
        answers.append(dict(brief=title,candidate='AB'[(i+1)%2],hashes=[sha(x/'World.glb') for x in roots]))
        panels.append('<h2>'+html.escape(title)+'</h2>')
        for walk in (False,True):
            sources=[(x/'Walk' if walk else x)/'Views' for x in roots]
            a,b=[read(x/'Cameras.json') for x in sources]
            if a!=b or len(a)!=(18 if walk else 5):raise ValueError('Camera mismatch '+title)
            for cam in a:
                pair=[x/cam['file'] for x in sources]
                if not all(list(Image.open(f).size)==cam['dimensions'] for f in pair):raise ValueError('Size mismatch')
                manifest.append(dict(brief=title,walk=walk,camera=cam,images=list(map(sha,pair))))
                if walk:continue
                panels.append('<div>')
                for side,f in zip('AB',pair):
                    dest=public/(side+'-'+cam['file'])
                    shutil.copyfile(f,dest)
                    panels.append(f'<figure>{side} · {cam["name"]}<img loading="lazy" src="{dest.relative_to(out).as_posix()}"></figure>')
                panels.append('</div>')
            if walk:
                panels.append('<div>')
                for side,x in zip('AB',sources):
                    frames=[Image.open(x/cam['file']).convert('RGB') for cam in a]
                    dest=public/(side+'.webp')
                    frames[0].save(dest,save_all=True,append_images=frames[1:],duration=90,loop=0,quality=91)
                    panels.append(f'<figure>{side} · approach<img loading="lazy" src="{dest.relative_to(out).as_posix()}"></figure>')
                panels.append('</div>')
    for reviewer in (1,2):
        with (out/f'Reviewer{reviewer}.csv').open('x',newline='',encoding='utf8') as f:
            writer=csv.writer(f)
            writer.writerow(['Brief','Panel','Form','Material','Contact','Coherence','Traversal','Style','Reason'])
            for title in sc.TITLES:
                for panel in 'AB':writer.writerow([title,panel]+['']*7)
    (out/'Cameras.json').write_text(json.dumps(manifest,indent=1))
    (out/'index.html').write_text("""<!doctype html><meta charset=utf-8><title>Paired field review</title>
    <style>body{background:#182229;color:#eae5dc;font:16px system-ui;margin:4%}div{display:flex;gap:1rem}figure{width:50%;margin:6px 0}img{display:block;width:100%}a{color:#90ecd6}h2{margin-top:3em}</style>
    <h1>Paired field review</h1><p>Work separately. Choose <a href="Reviewer1.csv">sheet 1</a> or <a href="Reviewer2.csv">sheet 2</a>. Record 1–5 for both sides on each brief. 1 means a clear defect, 3 means usable, 5 means excellent. Explain your lowest rating and name the view. Judge form, material, grounding, coherence, perceived traversal and style. The moving approach is a camera path only. Leave unreadable examples unresolved.</p>"""+''.join(panels),encoding='utf8')
    key.write_text(json.dumps(answers,indent=1))

def evaluate(folder):
    for i in (1,2):
        with (folder/f'Reviewer{i}.csv').open(encoding='utf-8-sig') as f:rows=list(csv.DictReader(f))
        if len(rows)!=20 or any(not x.get('Reason','').strip() for x in rows):raise ValueError('Incomplete independent sheets or missing comments')
    return sc.decision(folder)

if __name__=='__main__':
    if len(sys.argv)==4:pack(*map(Path,sys.argv[1:]))
    else:print(json.dumps(evaluate(Path(sys.argv[1])),indent=2))

