"""Offline intake gates. Never feed a study photograph to a material slot."""
import hashlib, json, re
from pathlib import Path
from PIL import Image
def audit(row,root):
    path=(root/row['file']).resolve()
    if not path.is_relative_to(root.resolve()) or not path.is_file():raise ValueError('missing photo '+row['id'])
    if not re.fullmatch('[PQ][0-9]{4}',row['id']):raise ValueError('source ID')
    if not all(row.get(k) for k in ['artist','license','source','observation','build','subject']):raise ValueError('incomplete evidence')
    if not row['source'].startswith('https://commons.wikimedia.org/wiki/File:'):raise ValueError('provider')
    if not row['license'].startswith(('CC BY ','CC BY-SA ','CC0','Public domain')) or row.get('restrictions'):raise ValueError('licence')
    if row['license'].startswith('CC BY') and not row.get('terms','').startswith(('http://creativecommons.org/','https://creativecommons.org/')):raise ValueError('terms')
    if hashlib.sha256(path.read_bytes()).hexdigest()!=row['sha256']:raise ValueError('photo drift')
    with Image.open(path) as im:
        im.load()
        if im.format!='JPEG' or min(im.size)<175:raise ValueError('format or size')
        import numpy as np
        a=np.array(im.convert('L').resize((17,16)))
        return int.from_bytes(np.packbits(a[:,1:]>a[:,:-1]).tobytes(),'big')
def check(rows,root):
    seen=set()
    hashes={}
    for r in rows:
        fingerprint=audit(r,root)
        for k in ['sha256','id','source','observation']:
            if r[k] in seen:raise ValueError('repeated '+k)
            seen.add(r[k])
        for k,f in hashes.items():
            if (fingerprint^f).bit_count()<25:raise ValueError('similar to '+k)
        hashes[r['id']]=fingerprint
    return len(hashes)
def prints(path):
    import numpy as np
    from PIL import ImageOps
    with Image.open(path) as im:
        rgb=ImageOps.exif_transpose(im).convert('RGB')
        digest=hashlib.sha256(str(rgb.size).encode()+rgb.tobytes()).hexdigest()
        small=rgb.convert('L').resize((96,96))
        result=[]
        for crop in [small]+[small.crop((x,y,x+72,y+72)) for x,y in [(0,0),(24,0),(0,24),(24,24),(12,12)]]:
            a=np.array(crop.resize((17,16)))
            result.append(int.from_bytes(np.packbits(a[:,1:]>a[:,:-1]).tobytes(),'big'))
    return digest,result

def collisions(records):
    """Report exact repeats separately from candidate crops. Review crop matches visually."""
    seen={}
    groups=[]
    issues=[]
    for name,path in records:
        digest,hashes=prints(path)
        if digest in seen:issues.append([name,seen[digest],'same decoded pixels'])
        else:seen[digest]=name
        for previous,old in groups:
            if (hashes[0]^old[0]).bit_count()<25:issues.append([name,previous,'similar view'])
            elif min((hashes[0]^n).bit_count() for n in old[1:])<18 or min((old[0]^n).bit_count() for n in hashes[1:])<18:
                issues.append([name,previous,'possible crop'])
        groups.append((name,hashes))
    return issues

def inventory(rows,root,private=()):
    """Private inputs are (metadata, separate archive folder) pairs. No holdouts in the public index."""
    paths=[]
    seen=set()
    for row,folder,sealed in [(r,root,False) for r in rows]+[(r,p,True) for r,p in private]:
        if sealed != bool(row.get('withheld') or row.get('reserved') or row.get('collection')=='Independent'):
            raise ValueError('Wrong photo collection')
        if sealed and folder.resolve().is_relative_to(root.resolve()):raise ValueError('Holdouts inside searchable archive')
        audit(row,folder)
        for key in ('source','sha256','id'):
            if row[key] in seen:raise ValueError('Repeated '+key)
            seen.add(row[key])
        if not all(row.get(k) for k in ('material','scaleCue','uncertainty','test')):raise ValueError('Missing notes '+row['id'])
        paths.append((row['id'],folder/row['file']))
    return collisions(paths)
if __name__=='__main__':
    import sys
    p=Path(sys.argv[1])
    rows=json.loads((p/'Photos.json').read_bytes())['photos']
    if rows and rows[0]['id'].startswith('Q'):
        hits=inventory(rows,p)
        print(json.dumps(dict(count=len(rows),review=hits)))
        sys.exit(bool(hits))
    print(check(rows,p))

