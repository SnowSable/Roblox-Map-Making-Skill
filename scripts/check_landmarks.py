"""Offline engineering checks for named towers and shared ranges, independent of art review."""
import argparse,json
from pathlib import Path
from collections import Counter
import numpy as np
import tower,ranges,fabricate,studio_mesh,production_sites,landmark_sites
from kit_geometry import Kit

MODES=[prefix+name for prefix in ('','stud') for name in ('high','medium','low','slop')]
SITES=('market','alpine')+landmark_sites.NAMES
def inspect(kit):
    faces=[tri for group in kit.groups.values() for tri,_,_ in group]
    stats=studio_mesh.topology(faces)
    return stats

def audit():
    rows=[]
    failures=[]
    for name in SITES:
        b=production_sites.build(name)
        hero=b['instances'][0]
        for mode in MODES:
            tier=mode.removeprefix('stud')
            stud=tier!=mode
            row=dict(site=name,quality=mode)
            if 'tower' in hero:
                s=tower.build(hero['id'],0,0,hero['tower'],mode)
                row['tower']=inspect(fabricate.mesh(s,dict(props=tier,studs=stud)))
                row['section']=s['section']
                if s['colliders']!=hero['colliders'] or s['section']!=hero['section']:failures.append([name,mode,'section'])
                if name=='pass':
                    for box in s['colliders']:
                        if abs(box['base'][0])-box['size'][0]/2 < 2.5 and box['base'][1]<7.35:
                            failures.append([name,mode,'gate'])
                for f in s['section']['faces']:
                    counts=Counter(p['part'] for p in s['parts'])
                    if any(counts[f+'.'+label]!=1 for label in ('dial','hour','minute','boss')):failures.append([name,mode,f])
                if name=='harbour' and any('bell' in p['part'] for p in s['parts']):failures.append([name,mode,'bell'])
            k=ranges.make(Kit(),b['boundary'],tier,stud)
            row['range']=inspect(k)
            row['snow']=len(k.groups.get('Snow',[]))
            if bool(row['snow'])!=bool(b['boundary'].get('snow')):failures.append([name,mode,'snow'])
            for key in ('tower','range'):
                for code in ('boundaryEdges','windingErrors','invertedSolid','degenerateTriangles','nonManifoldEdges'):
                    if row.get(key,{}).get(code):failures.append([name,mode,key,code,row[key][code]])
            rows.append(row)
    return dict(rows=rows,failures=failures)

def check_pack(root):
    import hashlib
    errors=[]
    for name in SITES:
        d=Path(root)/name
        checks=json.loads((d/'Checks.json').read_text('utf8'))
        h=hashlib.sha256((d/'World.glb').read_bytes()).hexdigest()
        if checks['builds']!=[h,h] or checks['issues']:errors.append([name,'build'])
        for proof in ('Arrival-neutral','Arrival-clay','Arrival-target'):
            if not (d/(proof+'.png')).is_file():errors.append([name,proof])
        for key in ('manifest','Design','report','plan','performance','Import'):
            obj=json.loads((d/(key+'.json')).read_text('utf8'))
            if key=='report' and obj['issues']:errors.append([name,'route'])
    return errors

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--out',type=Path)
    p.add_argument('--pack',type=Path)
    a=p.parse_args()
    doc=audit()
    if a.pack:doc['failures']+=check_pack(a.pack)
    if a.out:a.out.write_text(json.dumps(doc,indent=2),'utf8')
    print(len(doc['rows']),'assembly combinations',doc['failures'])
    raise SystemExit(int(bool(doc['failures'])))
