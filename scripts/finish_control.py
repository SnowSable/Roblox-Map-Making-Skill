"""Make a diagnostic GLB copy with the original meshes, transforms and UV accessors."""
import json,hashlib,copy,csv,shutil
from pathlib import Path
import materials
def sha(b):return hashlib.sha256(b).hexdigest()
def replace(blob,changes,size=512):
    doc,raw=materials.read_glb(blob)
    frozen=copy.deepcopy(doc)
    buf=bytearray(raw)
    table={}
    applied={}
    for mat in doc['materials']:
        name=mat['name']
        if name not in changes:continue
        tile=changes[name]
        pbr=mat['pbrMetallicRoughness']
        if tile not in table:
            table[tile]=[]
            for channel,content in enumerate(materials.bake(tile,size)):
                buf.extend(bytes(-len(buf)%4))
                doc['bufferViews'].append(dict(buffer=0,byteOffset=len(buf),byteLength=len(content)))
                buf.extend(content)
                doc['images'].append(dict(bufferView=len(doc['bufferViews'])-1,mimeType='image/png',name=tile+str(channel)))
                table[tile].append(len(doc['images'])-1)
        for slot,image in zip((pbr['baseColorTexture'],mat['normalTexture'],pbr['metallicRoughnessTexture']),table[tile],strict=True):
            texture=dict(doc['textures'][slot['index']],source=image)
            slot['index']=len(doc['textures'])
            doc['textures'].append(texture)
        applied[name]=tile
    if set(applied)!=set(changes):raise ValueError('Absent finish role')
    buf.extend(bytes(-len(buf)%4))
    result=materials.pack(doc,bytes(buf))
    after,payload=materials.read_glb(result)
    if raw!=payload[:len(raw)] or any(after[key]!=frozen[key] for key in ('meshes','nodes','accessors','scenes')):
        raise ValueError('Geometry changed')
    return result,dict(original=sha(blob),variant=sha(result),geometryAndUVBytes=sha(raw),rebound=applied)
def wash(source,baseline,output):
    rows=list(csv.DictReader(baseline.open(encoding='utf-8-sig')))
    output.mkdir(parents=True,exist_ok=False)
    for k in ['Original','Dry']:(output/k).mkdir()
    log={}
    for name in ('World.glb','Sections.glb'):
        data=(source/name).read_bytes()
        entries=[r for r in rows if r['Study']=='Wash' and r['File']==name]
        if {r['SHA256'] for r in entries}!={sha(data)}:raise ValueError('Wrong baseline')
        edits={r['Material']:'geo_sandstone' if r['Material'].startswith('Crag') else 'cut_trail' if 'Trail' in r['Material'] else 'dry_sand' for r in entries}
        out,log[name]=replace(data,edits)
        (output/'Original'/name).write_bytes(data)
        (output/'Dry'/name).write_bytes(out)
    for name in ('Design','routes','collision','alignment'):
        data=(source/(name+'.json')).read_bytes()
        log[name]=sha(data)
        for k in ['Original','Dry']:(output/k/(name+'.json')).write_bytes(data)
    (output/'Comparison.json').write_text(json.dumps(log,indent=2))
if __name__=='__main__':
    import sys
    wash(*map(Path,sys.argv[1:]))

