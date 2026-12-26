"""Convert a static, embedded native GLB for Studio and inspect the written geometry.

UV cuts operate in barycentric space. Each original face is intersected with
every touched unit square and then triangulated, including when the original
UV triangle is a line or a point. No modulo operation is applied to vertices.
The original GLB remains untouched. A geometric pass is never live import proof.
"""
from __future__ import annotations

import argparse
import copy
import json
from collections import defaultdict
from pathlib import Path
import tempfile

import numpy as np
import shapely as sh
import materials
import performance
from grass_domains import meshes

LIMIT = 19000
TYPES = {"SCALAR":1,"VEC2":2,"VEC3":3,"VEC4":4}
DTYPES = {5120:"i1",5121:"u1",5122:"<i2",5123:"<u2",5125:"<u4",5126:"<f4"}


def attribute(doc, raw, idx):
    item = doc["accessors"][idx]
    if "sparse" in item or "bufferView" not in item:
        raise ValueError("Expand sparse GLB accessors before static mesh conversion")
    view = doc["bufferViews"][item["bufferView"]]
    if view.get("buffer",0):
        raise ValueError("Use an embedded GLB buffer")
    dtype = np.dtype(DTYPES[item["componentType"]])
    cols = TYPES[item["type"]]
    values = np.ndarray((item["count"],cols),dtype,raw,
                        view.get("byteOffset",0)+item.get("byteOffset",0),
                        (view.get("byteStride",dtype.itemsize*cols),dtype.itemsize))
    if item.get("normalized"):
        return np.maximum(-1,values.astype(float)/np.iinfo(dtype).max)
    return values


def clip(polys, lengths, axis, bound, side):
    """One vectorized Sutherland-Hodgman half-plane clip of a convex polygon."""
    n,width,_ = polys.shape
    i = np.arange(n)[:,None]
    j = np.arange(width)
    valid = j < lengths[:,None]
    distance = side*(polys[:,:,axis]-bound)
    prev = np.where(j>0,j-1,lengths[:,None]-1)
    before = distance[i,prev]
    inside = valid & (distance>=0)
    crosses = valid & (((distance>0)&(before<0)) | ((distance<0)&(before>0)))
    end = np.cumsum(inside.astype(int)+crosses,axis=1)
    sizes = end[:,-1]
    out = np.zeros((n,width+1,5))
    a,b = np.where(inside)
    out[a,end[a,b]-1] = polys[a,b]
    a,b = np.where(crosses)
    if len(a):
        f = before[a,b,None]/(before[a,b,None]-distance[a,b,None])
        first = polys[a,prev[a,b]]
        point = first+(polys[a,b]-first)*f
        point[:,axis] = bound
        out[a,end[a,b]-1-inside[a,b]] = point
    return out,sizes


def tile_faces(values, uv):
    """Yield faces from one input primitive. Attribute dimensions are concatenated."""
    if uv is None:
        yield values
        return
    coords = values[:,:,uv]
    if not np.all(np.isfinite(coords)):
        raise ValueError("nonfinite UV coordinates")
    # Canonicalize sub-texel noise at a seam before clipping. A nearly integral
    # float32 corner can otherwise become a collapsed sliver after GLB packing.
    nearest = np.rint(coords)
    coords[:] = np.where(abs(coords-nearest)<2e-7,nearest,coords)
    lo = np.floor(coords.min(1)).astype(np.int64)
    hi = np.maximum(lo,np.ceil(coords.max(1)).astype(np.int64)-1)
    span = hi-lo+1
    single = (span==1).all(1)
    if np.any(single):
        out = values[single].copy()
        out[:,:,uv] -= lo[single,None,:]
        yield out
    if single.all():
        return
    idx = np.flatnonzero(~single)
    repeats = np.prod(span[idx],axis=1)
    end = np.cumsum(repeats)
    start = end-repeats
    # Bound peak memory for long terrain strips without cutting off the last
    # tile. Slices of one very large source triangle can cross work batches.
    for k in range(0,int(end[-1]),16384):
        seq = np.arange(k,min(k+16384,int(end[-1])))
        loc = np.searchsorted(end,seq,side="right")
        owner = idx[loc]
        offsets = seq-start[loc]
        xsize = span[owner,0]
        tiles = lo[owner]+np.column_stack((offsets%xsize,offsets//xsize))
        bary = np.empty((len(seq),3,5))
        bary[:,:,:3] = np.eye(3)
        bary[:,:,3:] = coords[owner]-tiles[:,None,:]
        lengths = np.full(len(seq),3)
        for axis,bound,side in ((3,0,1),(3,1,-1),(4,0,1),(4,1,-1)):
            bary,lengths = clip(bary,lengths,axis,bound,side)
        a,b = np.where(np.arange(1,6)<lengths[:,None]-1)
        if not len(a):
            continue
        corners = np.column_stack((np.zeros_like(b),b+1,b+2))
        verts = bary[a[:,None],corners]
        # A candidate whose only contact is a tile corner has no source area.
        v = verts[:,1:,:2]-verts[:,:1,:2]
        keep = abs(v[:,0,0]*v[:,1,1]-v[:,1,0]*v[:,0,1])>1e-15
        if np.any(keep):
            out = verts[keep,:,:3] @ values[owner[a[keep]]]
            out[:,:,uv] = np.clip(verts[keep,:,3:],0,1)
            yield out


def orthogonalize(parts, fields):
    """Normalize interpolated shading frames, keeping glTF tangent handedness."""
    if "NORMAL" in fields:
        n = parts[:,fields["NORMAL"]]
        n /= np.maximum(1e-16,np.linalg.norm(n,axis=1,keepdims=True))
    if "TANGENT" in fields:
        t = parts[:,fields["TANGENT"]]
        if "NORMAL" in fields:
            t[:,:3] -= (n*t[:,:3]).sum(1,keepdims=True)*n
        t[:,:3] /= np.maximum(1e-16,np.linalg.norm(t[:,:3],axis=1,keepdims=True))
        t[:,3] = np.where(t[:,3]<0,-1,1)


def chunks(doc,raw,p,fit=False):
    if p.get("mode",4)!=4 or "targets" in p or p.get("extensions"):
        raise ValueError("Convert only uncompressed static triangle primitives")
    fields,arrays,offset = {},[],0
    for name,idx in p["attributes"].items():
        if name.startswith(("JOINTS_","WEIGHTS_")):
            raise ValueError("Keep rigged assets in a separate animated export")
        if name.startswith("TEXCOORD_") and name!="TEXCOORD_0":
            raise ValueError("Bake secondary UV sets to the first UV set")
        arr = attribute(doc,raw,idx)
        fields[name] = slice(offset,offset+arr.shape[1])
        arrays.append(arr)
        offset += arr.shape[1]
    source = np.concatenate(arrays,axis=1).astype(float)
    if "indices" in p:
        source = source[attribute(doc,raw,p["indices"]).ravel()]
    if len(source)%3 or not np.isfinite(source).all():
        raise ValueError("invalid triangle positions or attributes")
    source = source.reshape(-1,3,offset)
    if fit and 'TEXCOORD_0' in fields:
        # Preserve each triangle and the UV aspect. The user deliberately trades
        # tiling density for an uncut silhouette on specified assemblies.
        coords=source[:,:,fields['TEXCOORD_0']]
        coords-=coords.min(axis=(0,1))
        coords/=max(1.,float(coords.max()))
    batch = np.empty((LIMIT,3,offset))
    n = 0
    for start in range(0,len(source),16384):
        for faces in tile_faces(source[start:start+16384],fields.get("TEXCOORD_0")):
            # A valid UV cut can collapse when written to the actual float32 buffer.
            # Keep original invalid input visible, only omit new zero-area cut fragments.
            if 'TEXCOORD_0' in fields and not fit:
                pos=faces[:,:,fields['POSITION']].astype('<f4').astype(float)
                source_pos=source[start:start+16384,:,fields['POSITION']]
                def area(x):return np.linalg.norm(np.cross(x[:,1]-x[:,0],x[:,2]-x[:,0]),axis=1)
                if not np.any(area(source_pos)<1e-12):
                    faces=faces[area(pos)>=1e-12]
            while len(faces):
                step = min(LIMIT-n,len(faces))
                batch[n:n+step] = faces[:step]
                n += step
                faces = faces[step:]
                if n==LIMIT:
                    yield fields,batch.reshape(-1,offset)
                    n = 0
    if n:
        yield fields,batch[:n].reshape(-1,offset)


def append_view(doc,buf,data,**extras):
    idx = len(doc["bufferViews"])
    doc["bufferViews"].append(dict(buffer=0,byteOffset=len(buf),byteLength=len(data),**extras))
    buf.extend(data)
    buf.extend(b"\0"*(-len(buf)%4))
    return idx


def write_part(doc,buf,fields,values,prim,name):
    orthogonalize(values,fields)
    # Clean interpolation round-off only. Retain the authored float32 positions.
    pos=values[:,fields['POSITION']]
    if pos.dtype.itemsize==8:
        pos[:]=np.round(pos,10)
    stream = values.astype("<f4")
    stride = 4*stream.shape[1]
    if stride>252:
        raise ValueError("Too many interleaved attributes in "+name)
    view = append_view(doc,buf,stream.tobytes(),byteStride=stride,target=34962)
    attributes = {}
    for key,where in fields.items():
        width = where.stop-where.start
        entry = dict(bufferView=view,byteOffset=4*where.start,count=len(values),componentType=5126,
                     type="SCALAR" if width==1 else "VEC"+str(width))
        if key=="POSITION":
            entry.update(min=stream[:,where].min(0).tolist(),max=stream[:,where].max(0).tolist())
        attributes[key] = len(doc["accessors"])
        doc["accessors"].append(entry)
    out = dict(prim,attributes=attributes)
    out.pop("indices",None)
    doc["meshes"].append(dict(name=name,primitives=[out]))
    return len(doc["meshes"])-1


def cut_points(xyz):
    """Find a clipped neighbor's interior seam vertices on unmatched half edges.

    UV axes may differ across a corner or material change. Match collinear,
    opposing edges in 3D only. An unrelated nearby corner cannot close a hole.
    """
    v = np.ascontiguousarray(np.rint(xyz*1e10).astype("<i8"))
    v[v==0] = 0
    pts,ids = np.unique(v.view("V24").ravel(),return_inverse=True)
    t = ids.reshape(-1,3).astype(np.int64)
    u = np.roll(t,-1,axis=1)
    key = (np.minimum(t,u)*len(pts)+np.maximum(t,u)).ravel()
    _,first,count = np.unique(key,return_index=True,return_counts=True)
    single = first[count==1]
    if not len(single):
        return {}
    a = xyz.reshape(-1,3)[single].astype(float)
    b = np.roll(xyz,-1,axis=1).reshape(-1,3)[single].astype(float)
    edge = b-a
    length = np.linalg.norm(edge,axis=1)
    direction = edge/np.maximum(1e-15,length[:,None])
    # Use the two axes of greatest spread for the broad phase, including walls.
    axes = np.argsort(np.ptp(a,axis=0))[-2:]
    targets = np.vstack((a,b))
    tree = sh.STRtree(sh.points(targets[:,axes]))
    cuts = defaultdict(dict)
    eps = 1e-8
    for start in range(0,len(a),512):
        end = start+512
        lo = np.minimum(a[start:end],b[start:end])[:,axes]-eps
        hi = np.maximum(a[start:end],b[start:end])[:,axes]+eps
        i,j = tree.query(sh.box(*lo.T,*hi.T))
        i += start
        align = np.sum(direction[i]*direction[j%len(a)],axis=1)<-.999999
        i,j = i[align],j[align]
        relative = targets[j]-a[i]
        distance = np.sum(relative*direction[i],axis=1)
        near = np.linalg.norm(relative-direction[i]*distance[:,None],axis=1)<eps
        keep = near & (distance>eps) & (distance<length[i]-eps)
        for ix,jx,f in zip(i[keep],j[keep],distance[keep]/length[i[keep]]):
            cuts[int(single[ix])][float(f)] = targets[jx]
    return cuts


def conform(sections):
    """Copy missing split points across a seam without changing UV islands."""
    xyz = np.concatenate([values[:,fields["POSITION"]] for fields,values,_ in sections]).reshape(-1,3,3)
    cuts = cut_points(xyz)
    if not cuts:
        return 0
    groups = defaultdict(lambda:defaultdict(dict))
    stops = np.cumsum([len(values) for _,values,_ in sections])
    for edge,points in cuts.items():
        i = int(np.searchsorted(stops,edge,side="right"))
        local = edge-(stops[i-1] if i else 0)
        groups[i][local//3][local%3] = points
    extra = 0
    for i,affected in groups.items():
        fields,values,_ = sections[i]
        tris = values.reshape(-1,3,values.shape[1])
        keep = np.ones(len(tris),bool)
        new = []
        for idx,edges in affected.items():
            tri = tris[idx].astype(float)
            keep[idx] = False
            def side(j):
                first,last = tri[j],tri[(j+1)%3]
                path = [first]
                # The same location can arrive from two cut neighbours with fractions
                # differing by round-off. Never insert it twice in the final float grid.
                key=lambda pt:tuple(np.rint(np.asarray(pt,dtype='<f4').astype(float)*1e6))
                seen={key(first[fields["POSITION"]]),key(last[fields["POSITION"]])}
                for f,pos in sorted(edges.get(j,{}).items()):
                    stamp=key(pos)
                    if stamp in seen:continue
                    seen.add(stamp)
                    p = first+f*(last-first)
                    p[fields["POSITION"]] = pos
                    path.append(p)
                return path
            if len(edges)==1:
                j = next(iter(edges))
                path = side(j)+[tri[(j+1)%3]]
                new.extend((a,b,tri[(j+2)%3]) for a,b in zip(path,path[1:]))
            else:
                # A centroid fan avoids zero-area faces along two cut sides.
                path = side(0)+side(1)+side(2)
                center = tri.mean(0)
                new.extend((a,b,center) for a,b in zip(path,path[1:]+path[:1]))
        extra += len(new)-len(affected)
        sections[i][1] = np.concatenate((tris[keep],np.asarray(new))).reshape(-1,values.shape[1])
    return extra


def build(src,fit_uv=()):
    original,raw = performance.read(src)
    if original.get("skins") or original.get("animations"):
        raise ValueError("Studio mesh conversion accepts static GLBs only")
    if len(original["buffers"])!=1 or "uri" in original["buffers"][0]:
        raise ValueError("Use one embedded binary buffer")
    doc = {key:copy.deepcopy(value) for key,value in original.items()
           if key not in ("meshes","bufferViews","accessors","buffers")}
    doc.update(meshes=[],bufferViews=[],accessors=[])
    buf = bytearray()
    for image in doc.get("images",[]):
        if "bufferView" not in image:
            raise ValueError("Embed external images before Studio conversion")
        view = original["bufferViews"][image["bufferView"]]
        start = view.get("byteOffset",0)
        image["bufferView"] = append_view(doc,buf,raw[start:start+view["byteLength"]])
    mapping,source_count = {},0
    prepared = defaultdict(list)
    fitted=set()
    wanted=set(fit_uv)
    for node in original["nodes"]:
        if node.get("name") not in wanted:continue
        if 'mesh' in node:fitted.add(node['mesh'])
        for child in node.get('children',[]):
            sub=original['nodes'][child]
            if 'mesh' in sub:fitted.add(sub['mesh'])
    matched={node.get("name") for node in original["nodes"] if node.get("mesh") in fitted or
             any(original["nodes"][j].get("mesh") in fitted for j in node.get("children",[]))}
    if wanted-matched:raise ValueError("Unmatched UV assemblies "+str(sorted(wanted-matched)))
    for i,mesh in enumerate(original["meshes"]):
        for p in mesh["primitives"]:
            source_count += original["accessors"][p.get("indices",p["attributes"]["POSITION"])]["count"]//3
            for fields,values in chunks(original,raw,p,i in fitted):
                # Clip both sides in double precision before quantizing shared seams.
                # Keep owned copies because chunks reuses its streaming buffer.
                prepared[i].append([fields,values.copy(),p])
    # Join only siblings that actually share an untransformed local frame.
    # Each unique prototype is fitted once even with many placed instances.
    pending = set(prepared)
    splits = 0
    for node in original["nodes"]:
        children = [original["nodes"][j] for j in node.get("children",())]
        siblings = sorted({n["mesh"] for n in children if n.get("mesh") in pending
                           and not any(k in n for k in ("rotation","scale","translation","matrix"))})
        if len(siblings)>1:
            splits += conform([item for idx in siblings for item in prepared[idx]])
            pending.difference_update(siblings)
    for idx in sorted(pending):
        splits += conform(prepared[idx])
    for i,mesh in enumerate(original["meshes"]):
        ids = mapping[i] = []
        for fields,values,p in prepared.pop(i,[]):
            for start in range(0,len(values),3*LIMIT):
                name = mesh.get("name",f"Mesh{i}")+(f"_Studio{len(ids):03d}" if ids else "")
                ids.append(write_part(doc,buf,fields,values[start:start+3*LIMIT],p,name))
        if not ids:
            raise ValueError("empty mesh "+str(i))
    sidecar = {}
    names = set()
    def unique(name):
        candidate = name
        suffix = 0
        while candidate in names:
            suffix += 1
            candidate = f"{name}_{suffix}"
        names.add(candidate)
        return candidate
    for i,n in enumerate(doc["nodes"]):
        n["name"] = unique(n.get("name") or f"Node{i}")
    for n in list(doc["nodes"]):
        if "mesh" not in n:
            continue
        ids = mapping[n["mesh"]]
        n["mesh"] = ids[0]
        outputs = sidecar[n["name"]] = [n["name"]]
        for i,mesh_idx in enumerate(ids[1:],1):
            child = unique(f"{n['name']}_Studio{i:03d}")
            outputs.append(child)
            n.setdefault("children",[]).append(len(doc["nodes"]))
            doc["nodes"].append(dict(name=child,mesh=mesh_idx))
    return materials.pack(doc,buf),sidecar,source_count,splits


def topology(tris):
    """Weld geometric seam vertices across UV/material cuts, in placed space.

    Conservative counting keeps mismatched subdivisions as open edges instead
    of quietly accepting T-junctions or double walls as sealed solids.
    """
    xyz = np.asarray(tris)
    normal = np.cross(xyz[:,1]-xyz[:,0],xyz[:,2]-xyz[:,0])
    degenerate = np.linalg.norm(normal,axis=1)<1e-12
    # A microunit only absorbs floating point noise in the GLB readback.
    positions = np.ascontiguousarray(np.rint(xyz.reshape(-1,3)*1e6).astype("<i8"))
    welded,ids = np.unique(positions.view("V24").ravel(),return_inverse=True)
    t = ids.reshape(-1,3).astype(np.int64)
    nxt = np.roll(t,-1,axis=1)
    degenerate |= np.any(t==nxt,axis=1)
    t,nxt = t[~degenerate],nxt[~degenerate]
    key = (np.minimum(t,nxt)*len(welded)+np.maximum(t,nxt)).ravel()
    _,which,count = np.unique(key,return_inverse=True,return_counts=True)
    direction = np.bincount(which,weights=np.where(t<nxt,1,-1).ravel())
    boundary = int(np.sum(count==1))
    nonmanifold = int(np.sum(count>2))
    bad = int(np.sum((count==2)&(direction!=0)))
    signed = np.einsum("ij,ij->",normal,xyz[:,0]-xyz[0,0])/6
    inward = not (boundary or nonmanifold or bad) and signed < -1e-10
    return dict(triangles=len(tris),weldedVertices=len(welded),degenerateTriangles=int(degenerate.sum()),
                boundaryEdges=boundary,nonManifoldEdges=nonmanifold,windingErrors=bad,
                invertedSolid=int(inward),signedVolume=round(float(signed),9))


def inspect(path):
    doc,raw = performance.read(path)
    result = dict(meshes=len(doc["meshes"]),triangles=0,maxTriangles=0,uvViolations=0,
                  degenerateTriangles=0,boundaryEdges=0,nonManifoldEdges=0,windingErrors=0,
                  invertedSolid=0,invalidFrames=0,missingUV=0,topology={},issues=[])
    for m in doc["meshes"]:
        count = 0
        for p in m["primitives"]:
            attrs = p["attributes"]
            count += doc["accessors"][p.get("indices",attrs["POSITION"])]["count"]//3
            if "TEXCOORD_0" in attrs:
                uv = attribute(doc,raw,attrs["TEXCOORD_0"])
                result["uvViolations"] += int(np.sum(~np.isfinite(uv)|(uv<0)|(uv>1)))
            elif "material" in p:
                mat = doc["materials"][p["material"]]
                if "normalTexture" in mat or "baseColorTexture" in mat.get("pbrMetallicRoughness",{}):
                    result["missingUV"] += 1
            for name in ("NORMAL","TANGENT"):
                if name in attrs:
                    v = attribute(doc,raw,attrs[name])
                    length = np.linalg.norm(v[:,:3],axis=1)
                    result["invalidFrames"] += int(np.sum(~np.isfinite(length)|(abs(length-1)>1e-4)))
        result["triangles"] += count
        result["maxTriangles"] = max(result["maxTriangles"],count)
    result["placedTriangles"] = 0
    for root in doc["scenes"][doc.get("scene",0)]["nodes"]:
        key = doc["nodes"][root].get("name",str(root))
        geometry = [t for _,t,_ in meshes(doc,raw,[root])]
        if not geometry:
            continue
        stats = topology(np.concatenate(geometry))
        result["topology"][key] = stats
        result["placedTriangles"] += stats["triangles"]
        for prop in ("degenerateTriangles","boundaryEdges","nonManifoldEdges","windingErrors","invertedSolid"):
            result[prop] += stats[prop]
    for key in ("uvViolations","degenerateTriangles","boundaryEdges","nonManifoldEdges",
                "windingErrors","invertedSolid","invalidFrames","missingUV"):
        if result[key]:
            result["issues"].append([key,result[key]])
    if result["maxTriangles"]>LIMIT or not result["placedTriangles"]:
        result["issues"].append(["mesh triangle limit or empty scene",result["maxTriangles"]])
    result.update(geometryReady=not result["issues"],ready=False,studioVerified=False,
                  weldTolerance=1e-6,triangleLimit=LIMIT,
                  status="Inspect Studio import and bindings" if not result["issues"] else "Repair geometry before import")
    return result


def convert(src: Path, dst: Path,fit_uv=()):
    """Write a separate Studio GLB and JSON sidecar. Never overwrite the native export."""
    src,dst = Path(src),Path(dst)
    if src.resolve()==dst.resolve() or dst.suffix.lower()!=".glb":
        raise ValueError("Use a distinct .glb path for the Studio candidate")
    dst.parent.mkdir(parents=True,exist_ok=True)
    # Workshop solids that touch need a split at the member boundary. Generic
    # triangle-only welding turns an intentional butt joint into a four-face edge.
    if src.name == "World.glb" and not fit_uv and all((src.parent/p).is_file() for p in
            ("Design.json","materials.json","Result.json","parts.json","surfaces.json")):
        import section_export
        return section_export.export(src.parent,dst)
    payload,nodes,source_count,splits = build(src,fit_uv)
    with tempfile.NamedTemporaryFile(dir=dst.parent,suffix=".glb",delete=False) as f:
        tmp = Path(f.name)
        f.write(payload)
    del payload
    try:
        result = inspect(tmp)
        result.update(conversionRatio=round(result["triangles"]/max(1,source_count),5),
                      growthReview=result["triangles"]>1.5*source_count)
        if fit_uv:result.update(fittedUV=list(fit_uv),tradeoff='Reduced texture repetition on listed assemblies and shared prototypes')
        result.update(source=src.name,output=dst.name,sourceTriangles=source_count,nodes=nodes,
                      seamRepairTriangles=splits)
        tmp.replace(dst)
    finally:
        tmp.unlink(missing_ok=True)
    dst.with_suffix(".json").write_text(json.dumps(result,allow_nan=False,indent=2),"utf8")
    return result


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source",type=Path)
    parser.add_argument("destination",type=Path)
    parser.add_argument('--fit-uv',action='append',default=[],help='Fit one named assembly into one UV tile. Changes texture scale.')
    args = parser.parse_args()
    proof = convert(args.source,args.destination,args.fit_uv)
    print(json.dumps({k:v for k,v in proof.items() if k not in ("nodes","topology")},indent=2))
    raise SystemExit(0 if proof["geometryReady"] else 1)
