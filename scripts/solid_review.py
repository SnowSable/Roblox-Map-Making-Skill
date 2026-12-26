"""Blender background only. Inspect disconnected closed rock solids and their exact contacts."""
from pathlib import Path
import json,sys,collections

def inspect(obj):
    from mathutils.bvhtree import BVHTree
    ids={};points=[]
    def weld(coord):
        key=tuple(coord)
        if key not in ids:
            ids[key]=len(points)
            points.append(coord.copy())
        return ids[key]
    mesh=obj.data
    vi=[weld(v.co) for v in mesh.vertices]
    mesh.calc_loop_triangles()
    faces=[tuple(vi[j] for j in f.vertices) for f in mesh.loop_triangles]
    parent=list(range(len(faces)))
    def root(i):
        while i!=parent[i]:
            parent[i]=parent[parent[i]]
            i=parent[i]
        return i
    edges=collections.defaultdict(list)
    for i,(a,b,c) in enumerate(faces):
        for u,v in ((a,b),(b,c),(c,a)):
            ids=edges[min(u,v),max(u,v)]
            if ids:parent[root(i)]=root(ids[0][0])
            ids.append((i,u<v))
    broken=sum(len(v)!=2 or v[0][1]==v[1][1] for v in edges.values())
    volumes=collections.defaultdict(float)
    for i,face in enumerate(faces):
        a,b,c=(points[j] for j in face)
        k=root(i);z=points[faces[k][0]]
        volumes[k]+=(a-z).dot((b-z).cross(c-z))/6
    # Ignore deliberate contacts with separate rocks. Contacts inside a connected
    # component are errors. An adjacent vertex or shared edge is not an intersection.
    tree=BVHTree.FromPolygons(points,faces,all_triangles=True)
    crosses=[(i,j) for i,j in tree.overlap(tree) if i<j and root(i)==root(j) and not set(faces[i]).intersection(faces[j])]
    return dict(name=obj.name,triangles=len(faces),solids=len(volumes),inverted=sum(v<=0 for v in volumes.values()),
                brokenEdges=broken,selfIntersections=len(crosses),examples=crosses[:8])

def audit(d,asset):
    import bpy
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str((d/asset).resolve()))
    report=[inspect(obj) for obj in bpy.context.scene.objects if obj.type=='MESH' and obj.name.startswith(('Crag','Outcrop','EarthCut','EarthFlow','Drift','Drape','SnowBed','Column','GlassPanel'))]
    findings=[r for r in report if any(r[k] for k in ('brokenEdges','inverted','selfIntersections'))]
    result=dict(file=asset,blender=bpy.app.version_string,inspected=report,solids=sum(r['solids'] for r in report),issues=findings,
        scope='Exact vertices, signed component volumes, edge pairing and nonadjacent triangle intersections within individual connected shells.')
    (d/(Path(asset).stem+'Solids.json')).write_text(json.dumps(result,indent=1),'utf8')
    print('SOLIDS',d,asset,result['solids'],len(findings),str(findings[:1])[:300],flush=True)
    return findings
if __name__=='__main__':
    import bpy
    if not bpy.app.background or '--factory-startup' not in sys.argv:raise RuntimeError('Run in a new factory background process')
    issues=[]
    for path in sys.argv[sys.argv.index('--')+1:]:
        d=Path(path)
        for name in ('World.glb','Sections.glb'):
            if (d/name).is_file():issues.extend(audit(d,name))
    if issues:raise RuntimeError('Check solid reports in each study folder')

