"""Conservative, optional repair of static Studio candidates. Never alter the source."""
import argparse
import copy
import json
from pathlib import Path
import re
import tempfile

import numpy as np
import materials
import performance
import studio_mesh as sm


SHEETS = {"Sheet","Plane","Panel","Glass","LampGlass","LanePaint","Seal","Repair","RoadAsphalt",
          "Gutter","Paving","Ground","Water","Foam","Cloth","Canvas","Road","Marking","Curb"}
PROBLEMS = ("boundaryEdges","nonManifoldEdges","degenerateTriangles","windingErrors","invertedSolid")


def frames(tris, fields):
    """Build valid frames on new caps and on reversed leaf wings."""
    xyz = tris[:,:,fields["POSITION"]]
    u,v = xyz[:,1]-xyz[:,0],xyz[:,2]-xyz[:,0]
    def normalize(vec):
        return vec/np.maximum(np.linalg.norm(vec,axis=1,keepdims=True),1e-20)
    normal = normalize(np.cross(u,v))
    if "NORMAL" in fields:
        tris[:,:,fields["NORMAL"]] = normal[:,None]
    if "TANGENT" in fields:
        tan = normalize(u)
        hand = np.ones(len(tris))
        if "TEXCOORD_0" in fields:
            uv = tris[:,:,fields["TEXCOORD_0"]]
            a,b = uv[:,1]-uv[:,0],uv[:,2]-uv[:,0]
            d = a[:,0]*b[:,1]-a[:,1]*b[:,0]
            mask = abs(d)>1e-14
            hand[mask] = np.sign(d[mask])
            tan[mask] = normalize((u*b[:,1:]-v*a[:,1:])[mask])*hand[mask,None]
        tris[:,:,fields["TANGENT"]] = np.column_stack((tan,hand))[:,None]
    return tris


def leaf_wedges(t,fields):
    """Recognize the botanical generator's exact folded quad pairs and cap their V."""
    if len(t)%4 or len(t)*2>sm.LIMIT:
        return None
    source = t.reshape(-1,12,t.shape[-1])
    leaves = source[:,[0,1,2,5,7,8]]
    pos = fields["POSITION"]
    if not np.array_equal(source[:,:,pos],leaves[:,[0,1,2,0,2,3,0,4,5,0,5,3],pos]):
        return None
    face = [[0,1,2],[0,2,3],[0,5,4],[0,3,5],[1,4,5],[1,5,2],[0,4,1],[3,2,5]]
    out = leaves[:,face,:].copy()
    # The two narrow end caps sit along atlas rows. Inset just the center UV.
    if "TEXCOORD_0" in fields:
        uv = out[:,:,:,fields["TEXCOORD_0"]]
        uv[:,6,0,1] -= .012
        uv[:,7,0,1] += .012
    xyz = out[:,:,:,pos]-leaves[:,0,None,None,pos]
    vol = np.einsum("ijk,ijk->i",xyz[:,:,0],np.cross(xyz[:,:,1],xyz[:,:,2]))/6
    if np.any(abs(vol)<1e-11):
        return None
    out[vol<0] = out[vol<0,:,::-1]
    return frames(out.reshape(-1,3,t.shape[-1]),fields)


def thicken(t,fields,thickness):
    """Extrude a consistently oriented sheet along a common inward vector.

    Reject mixed closed/open meshes, folds, branch vertices and non-manifold
    edges. Holes remain holes with their own side walls.
    """
    pos = fields["POSITION"]
    xyz = t[:,:,pos]
    areas = np.cross(xyz[:,1]-xyz[:,0],xyz[:,2]-xyz[:,0])
    axis = areas.sum(0)
    axis /= max(np.linalg.norm(axis),1e-16)
    if np.any(areas@axis <= .85*np.linalg.norm(areas,axis=1)):
        return None
    pts = np.ascontiguousarray(xyz.reshape(-1,3)*1e6).round().astype("<i8")
    _,ids = np.unique(pts.view("V24").ravel(),return_inverse=True)
    a = ids.reshape(-1,3).astype(np.int64)
    b = np.roll(a,-1,axis=1)
    key = (np.minimum(a,b)*len(pts)+np.maximum(a,b)).ravel()
    _,i,n = np.unique(key,return_index=True,return_counts=True)
    edges = i[n==1]
    starts = a.ravel()[edges]
    ends = b.ravel()[edges]
    if (not len(edges) or np.any(n>2) or len(np.unique(starts))!=len(edges) or
            not np.array_equal(np.sort(starts),np.sort(ends)) or (len(t)+len(edges))*2>sm.LIMIT):
        return None
    back = t.copy()
    back[:,:,pos] -= axis*thickness
    side = np.stack((t[edges//3,edges%3],t[edges//3,(edges+1)%3],
                     back[edges//3,(edges+1)%3],back[edges//3,edges%3]),axis=1)
    if "TEXCOORD_0" in fields:
        uv = side[:,:,fields["TEXCOORD_0"]]
        d = uv[:,1]-uv[:,0]
        normal = np.column_stack((d[:,1],-d[:,0]))
        normal *= .003/np.maximum(1e-12,np.linalg.norm(normal,axis=1,keepdims=True))
        uv[:] = .5+(uv-.5)*.99
        uv[:,2:] += normal[:,None]
    walls = side[:,[[0,3,2],[0,2,1]]].reshape(-1,3,t.shape[-1])
    return np.concatenate((t,frames(back[:,::-1].copy(),fields),frames(walls,fields)))


def candidate(source,thickness,blocked=()):
    original,raw = performance.read(source)
    if original.get("skins") or original.get("animations"):
        raise ValueError("Only repair generated static Studio candidates")
    doc = copy.deepcopy(original)
    doc.update(meshes=[],bufferViews=[],accessors=[])
    buf = bytearray()
    for im in doc.get("images",[]):
        v = original["bufferViews"][im["bufferView"]]
        start = v.get("byteOffset",0)
        im["bufferView"] = sm.append_view(doc,buf,raw[start:start+v["byteLength"]])
    repairs,skipped = [],[]
    for idx,m in enumerate(original["meshes"]):
        if len(m["primitives"])!=1 or "indices" in m["primitives"][0]:
            raise ValueError("First run studio_mesh.py to split and expand the native primitives")
        p = m["primitives"][0]
        name = m["name"]
        role = re.sub(r"(_Studio\d+|_\d+)$","",name)
        offset,fields,arrays = 0,{},[]
        for key,a in p["attributes"].items():
            v = sm.attribute(original,raw,a)
            fields[key] = slice(offset,offset+v.shape[1])
            arrays.append(v)
            offset += v.shape[1]
        t = np.concatenate(arrays,axis=1).astype(float).reshape(-1,3,offset)
        before = sm.topology(t[:,:,fields["POSITION"]])
        if any(before[k] for k in PROBLEMS):
            row = dict(index=idx,mesh=name,before=before)
            trial = None
            if idx in blocked:
                reason = "Original mesh retained after a shared assembly failed the welded edge check"
            elif role=="Foliage":
                trial = leaf_wedges(t,fields)
                reason = "Unknown leaf layout or cost above mesh limit"
                method = "close folded leaf wedges"
            elif role in SHEETS and not any(before[k] for k in PROBLEMS[1:]):
                trial = thicken(t,fields,thickness)
                reason = "Mixed face directions, ambiguous boundary or mesh budget"
                method = "back and rim"
            elif before["degenerateTriangles"] or before["nonManifoldEdges"]:
                reason = "Rebuild collapsed faces or shared internal walls at source"
            else:
                reason = "No reliable thickness or closure direction. Inspect adjoining sections"
            if trial is not None:
                after = sm.topology(trial[:,:,fields["POSITION"]].astype("<f4").astype(float))
                if not any(after[k] for k in PROBLEMS) and after["signedVolume"]>0:
                    repairs.append(dict(row,after=after,method=method))
                    t = trial
                else:
                    trial = None
                    reason = "Candidate still has open, collapsed or inconsistent faces"
            if trial is None:
                skipped.append(dict(row,reason=reason))
        sm.write_part(doc,buf,fields,t.reshape(-1,offset),p,name)
    return materials.pack(doc,buf),repairs,skipped


def affected_meshes(src,failures):
    doc,_ = performance.read(src)
    instances = {key for key,reason in failures}
    pending = [i for i in doc["scenes"][doc.get("scene",0)]["nodes"] if doc["nodes"][i].get("name") in instances]
    blocked = set()
    while pending:
        node = doc["nodes"][pending.pop()]
        if "mesh" in node:
            blocked.add(node["mesh"])
        pending.extend(node.get("children",[]))
    return blocked


def problems(before,after):
    changes = [[key,k] for key,row in after["topology"].items() for k in PROBLEMS
               if row[k]>before["topology"][key][k]]
    return changes+[["attributes",k] for k in ("invalidFrames","uvViolations","missingUV") if after[k]>before[k]]


def repair(src: Path,dst: Path,thickness=.004):
    src,dst = Path(src),Path(dst)
    if src.resolve()==dst.resolve() or dst.suffix.lower()!=".glb":
        raise ValueError("Use a separate output GLB")
    if not .0001<=thickness<=.02:
        raise ValueError("Choose a local thickness between 0.0001 and 0.02")
    dst.parent.mkdir(parents=True,exist_ok=True)
    before = sm.inspect(src)
    payload,repairs,skipped = candidate(src,thickness)
    with tempfile.NamedTemporaryFile(delete=False,dir=dst.parent,suffix=".glb") as f:
        tmp = Path(f.name)
        f.write(payload)
    try:
        after = sm.inspect(tmp)
        regressions = problems(before,after)
        rolled_back = list(regressions)
        if regressions:
            # Reused prototypes must stay unchanged at every placement if any
            # instance has a real welded connection to the rejected assembly.
            blocked = affected_meshes(src,regressions)
            if blocked and any(r["index"] not in blocked for r in repairs):
                del payload
                payload,repairs,skipped = candidate(src,thickness,blocked)
                tmp.write_bytes(payload)
                after = sm.inspect(tmp)
                regressions = problems(before,after)
        if regressions:
            # A seemingly open sheet sharing a welded edge with a different
            # material is not an independent shell. Preserve the original.
            tmp.write_bytes(src.read_bytes())
            after = copy.deepcopy(before)
            skipped.extend(dict(r,reason="Rolled back after full assembly check") for r in repairs)
            repairs = []
            regressions = []
        tmp.replace(dst)
    finally:
        tmp.unlink(missing_ok=True)
    after.update(source=src.name,output=dst.name,repairs=repairs,skipped=skipped,
                 thickness=thickness,regressions=regressions,rolledBack=rolled_back,
                 before={k:before[k] for k in (*PROBLEMS,"triangles")})
    sidecar = src.with_suffix(".json")
    if sidecar.exists():
        after["nodes"] = json.loads(sidecar.read_text("utf8")).get("nodes",{})
    dst.with_suffix(".json").write_text(json.dumps(after,allow_nan=False,indent=2),"utf8")
    return after


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("src",type=Path)
    parser.add_argument("dst",type=Path)
    parser.add_argument("--thickness",type=float,default=.004)
    args = parser.parse_args()
    result = repair(args.src,args.dst,args.thickness)
    print(json.dumps(dict(before=result["before"],after={k:result[k] for k in result["before"]},
                          repairs=len(result["repairs"]),issues=result["issues"])))
    raise SystemExit(0 if result["geometryReady"] else 1)
