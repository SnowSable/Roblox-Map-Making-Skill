"""Read-only checks of map notes, installed links, recipes and triangle claims."""
import json
from pathlib import Path
import posixpath
import re
import struct
import sys
from urllib.parse import unquote

CARDS={'Doors','Gates','Prison Architecture','Lighting Fixtures','Windows','Bushes','World studies'}
def triangles(path):
    with path.open('rb') as f:
        magic,version,total,n,kind=struct.unpack('<4sIII4s',f.read(20))
        if (magic,version,kind)!=(b'glTF',2,b'JSON') or n>total-20:raise ValueError('Invalid GLB header')
        data=json.loads(f.read(n))
    count=0
    for node in data['nodes']:
        if 'mesh' not in node:continue
        for prim in data['meshes'][node['mesh']]['primitives']:
            if prim.get('mode',4)!=4:raise ValueError('Expected triangle primitives')
            index=prim.get('indices',prim['attributes']['POSITION'])
            count+=data['accessors'][index]['count']//3
    return count

def check(root):
    entries={p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()}
    notes={p:(root/p).read_text(encoding='utf-8-sig') for p in entries if p.endswith('.md')}
    errors=[]
    links=cards=0
    for path,text in sorted(notes.items()):
        f=root/path
        if not text.strip():errors.append([path,'Empty note'])
        fence=None
        for n,line in enumerate(text.splitlines(),1):
            if line.strip().startswith(('```','~~~')):
                mark=line.strip()[:3]
                if not fence:fence=mark
                elif fence==mark:fence=None
                continue
            if fence or re.match(r'^ {4,}[{\["]',line):continue
            line=re.sub(r'`[^`]*`','',line)
            refs=[(q,True) for q in re.findall(r'\[\[([^\]|]+)(?:\|[^]]*)?\]\]',line)]
            refs.extend((q,False) for q in re.findall(r'\]\(([^)]+)\)',line))
            for dest,wiki in refs:
                if dest.startswith(('http://','https://','mailto:','data:')):continue
                links+=1
                name,_,fragment=unquote(dest).partition('#')
                key=posixpath.normpath(posixpath.join('' if wiki else posixpath.dirname(path),name)) if name else path
                if wiki and key not in entries:key+='.md'
                if key not in entries:
                    errors.append([path,n,'Missing or case mismatch',dest])
                elif fragment and key in notes:
                    headings=[re.sub(r'[^\w -]','',s.casefold()).replace(' ','-') for s in re.findall(r'^#+ (.+)$',notes[key],re.M)]
                    if fragment.casefold().replace(' ','-') not in headings:errors.append([path,n,'Missing heading',dest])
        if fence:errors.append([path,'Unclosed code fence'])
        parts=path.split('/')
        if len(parts)<3 or parts[0]!='Assets' or parts[1] not in CARDS|{'Galaxy Studies'}:continue
        try:
            if parts[1]=='Galaxy Studies':
                claim=int(re.search(r'([0-9,]+) placed triangles',text)[1].replace(',',''))
                file=f.parent/'World.glb'
            else:
                data=json.loads(f.with_suffix('.json').read_bytes())
                recipe=json.loads(text.split('```json',1)[1].split('```',1)[0])
                if data['recipe']!=recipe:errors.append([path,'Recipe drift'])
                claim=int(re.search(r'([0-9,]+) triangles',text)[1].replace(',',''))
                if data['triangles']!=claim:errors.append([path,'Sidecar cost drift'])
                file=f.with_suffix('.glb')
            if triangles(file)!=claim:errors.append([path,'GLB cost drift'])
            cards+=1
        except (OSError,ValueError,IndexError,KeyError,TypeError,struct.error) as exc:
            errors.append([path,str(exc)])
    if not notes:errors.append(['No Markdown notes'])
    return dict(notes=len(notes),links=links,modelChecks=cards,errors=errors)

if __name__=='__main__':
    import map_vault
    result=check(map_vault.location(Path(sys.argv[1]) if len(sys.argv)>1 else None))
    print(json.dumps(result,ensure_ascii=True,indent=2))
    sys.exit(int(bool(result['errors'])))
