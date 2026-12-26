"""Read back two local workshop GLBs, compare matched cameras and check evidence."""
from pathlib import Path
import argparse, hashlib, json
import numpy as np
import acceptance, performance, studio_mesh, workshop, fieldbook
def load(p):return json.loads(p.read_bytes())
def trace(path,views,photos):
    doc,raw=performance.read(path)
    cameras={}
    for v in views:
        o=np.array(v['eye'])
        f=np.subtract(v['target'],o)
        f=f/np.linalg.norm(f)
        u=np.cross(f,[0,1,0])
        if np.linalg.norm(u)<1e-5:u=np.cross(f,[1,0,0])
        u=u/np.linalg.norm(u)
        cameras[v['name']]=(o,f,u,np.cross(u,f),np.tan(np.deg2rad(v['fov']/2)))
    records={k:0 for k in cameras}
    errors=[]
    costs={}
    for m in doc['meshes']:
        for p in m['primitives']:
            a=studio_mesh.attribute(doc,raw,p['attributes']['POSITION'])
            if 'indices' in p:a=a[studio_mesh.attribute(doc,raw,p['indices']).reshape(-1)]
            t=a.reshape(-1,3,3).astype(float)
            if not np.isfinite(t).all():errors.append('nonfinite '+m['name'])
            name=doc['materials'][p['material']]['name']
            costs[name]=costs.get(name,0)+len(t)
            centre=t.mean(axis=1)
            radius=np.linalg.norm(t-centre[:,None],axis=2).max(axis=1)
            for k,(origin,f,u,v,tan) in cameras.items():
                d=centre-origin
                z=d@f
                ok=z>=-radius
                for axis,h in [(u,tan),(v,tan*9/16)]:
                    ok &= abs(d@axis)<=h*z+radius*np.hypot(1,h)
                records[k]+=int(ok.sum())
    for i in doc.get('images',[]):
        if 'bufferView' not in i:errors.append('unresolved image');continue
        b=doc['bufferViews'][i['bufferView']]
        start=b.get('byteOffset',0)
        if hashlib.sha256(raw[start:start+b['byteLength']]).hexdigest() in photos:errors.append('reference image embedded')
    return dict(sha256=hashlib.sha256(path.read_bytes()).hexdigest(),triangles=sum(costs.values()),materials=costs,frustum=records,issues=errors)
def review(folder,before=None,editable=()):
    data=load(folder/'Design.json')
    result=load(folder/'Result.json')
    photos={r['sha256'] for r in load(fieldbook.STUDIES.with_name('pilot.json'))['photos']}
    high=fieldbook.map_vault.optional(fieldbook.SURFACES)
    if high:photos.update(r['sha256'] for r in load(high)['photos'])
    refs=data.get('evidence',[])
    found={r['id'] for r in fieldbook.search(refs,len(refs))} if refs else set()
    findings=[['unknown reference',i] for i in refs if i not in found]
    paths=['World.glb','Sections.glb']
    stats={p:trace(folder/p,data['views'],photos) for p in paths if (folder/p).exists()}
    for p in paths:
        if p not in stats:findings.append(['missing',p])
        else:findings.extend(stats[p]['issues'])
    if stats.get('World.glb',{}).get('sha256')!=result['glb']:findings.append('source drift')
    if (folder/'Sections.glb').exists():
        check=studio_mesh.topology
        doc,raw=performance.read(folder/'Sections.glb')
        for m in doc['meshes']:
            for p in m['primitives']:
                pts=studio_mesh.attribute(doc,raw,p['attributes']['POSITION'])
                if 'indices' in p:pts=pts[studio_mesh.attribute(doc,raw,p['indices']).reshape(-1)]
                state=check(pts.reshape(-1,3,3))
                for k in ('degenerateTriangles','boundaryEdges','nonManifoldEdges','windingErrors','invertedSolid'):
                    if state[k]:findings.append([m['name'],k,state[k]])
    findings.extend(result['geometryFindings']+result['clearanceFindings'])
    if (folder/'alignment.json').exists() and len(stats)==2:
        from route_review import check as check_routes
        for a in check_routes(folder):
            findings.extend([a['owner'],finding] for finding in a['findings'])
    for row in data.get('measurements',[]):findings.extend(acceptance.check(row))
    if data.get('bearings') or data.get('sightlines'):
        import field_review
        field=field_review.inspect(folder)
        findings.extend(field['bearings'])
        findings.extend(['blocked sight',key,role] for key,role in field['blocked'].items())
    frames=acceptance.frames(folder)
    if frames['missing']:findings.append(['missing views',frames['missing']])
    for f in frames['comparisons']:
        if f['contrast']<1 or f['dark']>.95 or f['white']>.95:
            findings.append(['empty or blocked frame',f['view'],f['mood']])
    if before:
        diff=acceptance.delta(load(before/'Design.json'),data,editable)
        if diff:findings.append(['changed outside repair',diff])
        old=acceptance.frames(before)
        if old['missing']:findings.append(['missing previous views',old['missing']])
    ratio=stats.get('Sections.glb',{}).get('triangles',0)/max(1,stats.get('World.glb',{}).get('triangles',0))
    return dict(statistics=stats,scope='Workshop mesh-local 16 by 9 frustum upper estimates without occlusion. Exact pilot JPEG identity only.',growth=ratio,growthReview=ratio>1.5,frames=frames,findings=findings,stages=acceptance.release(dict(construction='check findings',appearance='review required',navigation='proxy only')),approved=False)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    p.add_argument('--before',type=Path)
    p.add_argument('--edit',action='append',default=[])
    args=p.parse_args()
    report=review(args.folder,args.before,args.edit)
    workshop.save(args.folder/'Review.json',report)
    print(report['findings'][:10])
    raise SystemExit(int(bool(report['findings'])))

