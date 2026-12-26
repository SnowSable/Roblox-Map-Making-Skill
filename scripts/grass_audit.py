"""Read-only geometric checks against the planned, clipped domains and final World.glb."""
from __future__ import annotations

from collections import defaultdict
import re

import numpy as np
import shapely as sh

from grass_domains import Surface, meshes
from grass_mesh import TIERS
import performance


def closed(t):
    """Compare all directed edges with their reverses after exact position welding."""
    # Within a batch a linear projection can collide. Check both this signature
    # and signed volume and face areas. All vertices are decoded float positions.
    v = t @ np.array([.331941,1.033439,-1.270293])
    nxt = np.roll(v,-1,axis=2)
    a = np.sort((v+.374382*nxt).reshape(len(t),-1),axis=1)
    b = np.sort((nxt+.374382*v).reshape(len(t),-1),axis=1)
    return np.all(a==b,axis=1)


def examine(t, rows, support, stud, tier, domain, pitch, fine):
    """Read base contacts and independent peaks from triangle topology, not counters."""
    size = t.shape[1]
    if stud:
        bases = [j+k for j in range(0,size,12) for k in (0,1)]
        tips = t[:,10::12,2]
        root_y = t[:,::12,1,1]
    elif tier=="near":
        bases = [0,10,20,30,34] + ([38] if size==48 else [])
        tips = t[:,[7,17,27,31,35],1]
        root_y = np.mean(t[:,bases[:5]][:,:,:,1],axis=2)
    elif fine:
        bases = list(range(0,size,4))
        tips = t[:,1::4,1]
        root_y = np.mean(t[:,::4,:,1],axis=2)
    else:
        bases = [0,1]+([12,16] if tier=="mid" else [])
        tips = np.stack((t[:,10,2],t[:,11,1]),axis=1)
        root_y = np.stack((t[:,0,1,1],t[:,1,2,1]),axis=1)
    roots = t[:,bases].reshape(len(t),-1,3)
    points = t.reshape(len(t),-1,3)
    xz = roots[:,:,[0,2]]
    ground = support.elevations(xz.reshape(-1,2)).reshape(xz.shape[:2])
    errors = np.max(abs(ground-roots[:,:,1]),axis=1)
    centers = np.array([r[:2] for r in rows])
    radius = np.array([r[2:4] for r in rows])
    desired = np.array([r[-1] for r in rows])
    edge = np.array([r[8] for r in rows],dtype=bool)
    dxz = points[:,:,[0,2]]-centers[:,None,:]
    in_bounds = np.all(abs(dxz)<=radius[:,None,:]+1e-6,axis=(1,2))
    if np.any(edge):
        # Never allow a tilted tip to overhang a clipped path, bank or rock.
        in_bounds[edge] &= (np.max(np.linalg.norm(dxz[edge],axis=-1),axis=1)
                            <= radius[edge,0]+1e-6)
        in_bounds[edge] &= sh.covers(domain,sh.points(xz[edge])).all(axis=1)
    span = np.ptp(points,axis=1)
    # Compare each peak with its own rooted edge. The downhill peak of a
    # healthy tuft can be below its uphill roots on a terraced bank.
    heights = tips[:,:,1]-root_y
    normal = np.cross(t[:,:,1]-t[:,:,0],t[:,:,2]-t[:,:,0])
    mag = np.linalg.norm(normal,axis=2)
    unit = normal/np.maximum(1e-20,mag[:,:,None])
    spread = np.linalg.norm(np.std(unit,axis=1),axis=1)
    volume = np.sum(np.sum((t[:,:,0]-roots[:,0:1])*normal,axis=2),axis=1)/6
    areas = np.prod(radius,axis=1)
    folded = np.ptp(tips[:,:,[0,2]],axis=1)
    peak_span = np.max(folded/np.maximum(radius,1e-12),axis=1)
    norm = np.linalg.norm(xz-centers[:,None,:],axis=2).min(1)
    # An aggregate must extend into the first and last pitch cells on BOTH axes.
    # The base is an axis-aligned filled rectangle, not a line joining spikes.
    macro = np.asarray([r[6]>1 for r in rows])
    reach = (np.all(xz.min(1)<centers-radius+pitch,axis=1) &
             np.all(xz.max(1)>centers+radius-pitch,axis=1))
    footprint = sh.convex_hull(sh.multipoints(points[:,:,[0,2]]))
    footprint_area = sh.area(footprint)
    failures = {
        "root off support": errors > .001,
        "growth crosses its fragment": ~in_bounds,
        "uncovered subcell": macro & ~reach,
        "insufficient independent peaks": (peak_span<.3)|(np.sum(heights>.12*desired[:,None],axis=1)<2),
        "flat or narrow tuft": ((span[:,1]<desired*.4) | (span[:,0]<radius[:,0]*.4) |
                                (span[:,2]<radius[:,1]*.4) | (footprint_area<areas*.12)),
        "open or zero-volume growth": (~closed(t) | (mag.min(axis=1)<1e-17) |
                                      (volume<desired*areas*.002) | (spread<.45)),
    }
    return failures, dict(rootError=errors,projection=footprint_area,nearestRoot=norm,
                          height=np.max(heights,axis=1),normalSpread=spread,volume=volume)


def audit(out, target, report):
    report.update(issues=[],coveredFragments=0,verifiedWorld=False,coverage=None,largestGapArea=0)
    if not target["regions"]:
        if report["eligibleFragments"]:
            report["issues"].append(dict(region="all",at=[0,0],camera="overhead",reason="no grass domains",
                                         action="Restore the growing-area plan before export"))
        return
    doc, raw = performance.read(out/"World.glb")
    nodes = {doc["nodes"][idx]["name"]:idx for idx in doc["scenes"][doc.get("scene",0)]["nodes"]}
    summaries = {r["id"]:r for r in report["regions"]}
    table = {r["id"]:r for r in target["regions"]}
    by_region = defaultdict(list)
    for tile in target["tiles"]:
        by_region[tile["region"]].append(tile)
    coverage = {key:dict(eligible=0,covered=0) for key in TIERS}
    failures = 0
    def fail(name, row, reason, repair):
        nonlocal failures
        failures += 1
        if len(report["issues"])<40:
            report["issues"].append(dict(region=name,at=[round(row[0],6),round(row[1],6)],
                                         camera=row[5],reason=reason,action=repair))
    checked = {}
    for name,summary in summaries.items():
        summary.update(coveredFragments=0,coverage=None)
        default = [0,0,0,0,None,"overhead"]
        if name not in table:
            fail(name,default,"missing region","Restore the omitted support mask")
            continue
        region = table[name]
        domain = sh.from_geojson(region["eligible"])
        requested = sh.from_geojson(region["requested"])
        if not requested.is_empty:
            default[:2] = list(requested.representative_point().coords[0])
        sh.prepare(domain)
        for ex in region["exclusions"]:
            mask = sh.from_geojson(ex["geometry"])
            if abs(mask.area-ex["area"])>1e-6 or mask.difference(requested).area>1e-6:
                default[:2] = list(mask.representative_point().coords[0])
                fail(name,default,"exclusion exceeds recorded contact: "+ex["owner"],
                     "Reslice the named solid at support height")
            requested = requested.difference(mask)
        if (requested.symmetric_difference(domain).area>1e-6 or
                abs(domain.area-summary["eligibleArea"])>1e-6):
            fail(name,default,"domain changed after clipping","Regenerate cuts from verified contacts")
        if domain.area <= 1e-10:
            continue
        source = region["source"]
        owner = source["node"]
        if owner not in nodes:
            fail(name,default,"missing support","Export the original support node and replant")
            continue
        if owner not in checked:
            checked[owner] = [(re.sub(r"_\d+$","",key),t) for key,t,_ in meshes(doc,raw,[nodes[owner]])]
        pieces = [t for key,t in checked[owner] if key==source["role"] or
                  (source["role"]=="Ground" and key=="WetBank") or
                  (source["role"]=="Scenery" and key.startswith("Scenery"))]
        if not pieces:
            fail(name,default,"lost support role","Retain the named terrain or prop-top mesh")
            continue
        try:
            surface = Surface(np.concatenate(pieces),source.get("level"))
        except ValueError:
            fail(name,default,"support elevation changed","Refit roots to the revised mesh")
            continue
        bad = []
        areas = 0
        proof = defaultdict(list)
        for tile in by_region[name]:
            rows, key = tile["roots"],tile["id"]
            for row in rows:
                coverage[row[4]]["eligible"] += row[6]
                areas += row[7]
            actual = list(meshes(doc,raw,[nodes[key]])) if key in nodes else []
            if (len(actual)!=1 or len(actual[0][1])!=tile["triangles"] or
                    tile["triangles"]!=sum(r[9] for r in rows)):
                fail(name,rows[0],"missing or altered tile "+key,"Rebuild the entire tile and check both seams")
                bad.extend(rows)
                continue
            _, t, prim = actual[0]
            mat = doc["materials"][prim["material"]]
            if mat.get("alphaMode","OPAQUE")!="OPAQUE" or "normalTexture" not in mat:
                fail(name,rows[0],"lost opaque finish","Rebind the live blade maps to the closed growth")
            offsets = np.cumsum([0]+[r[9] for r in rows[:-1]])
            groups = defaultdict(list)
            for i,r in enumerate(rows):
                groups[r[4],r[9],target["version"]>=2 and r[6]==1].append(i)
            for (tier,size,fine),indices in groups.items():
                group = [rows[i] for i in indices]
                tris = t[offsets[indices,None]+np.arange(size)]
                errors, measurements = examine(tris,group,surface,target["stud"],tier,domain,region["pitch"],fine)
                rejected = np.zeros(len(group),bool)
                for reason, mask in errors.items():
                    rejected |= mask
                    if mask.any():
                        fail(name,group[np.flatnonzero(mask)[0]],reason,
                             "Resample this support and rebuild the closed "+tier+" clumps")
                bad.extend(group[j] for j in np.flatnonzero(rejected))
                success = sum(r[6] for j,r in enumerate(group) if not rejected[j])
                coverage[tier]["covered"] += success
                summary["coveredFragments"] += success
                for measure, values in measurements.items():
                    proof[measure].extend(values[~rejected].tolist())
        if abs(areas-domain.area) > max(1e-6,domain.area*1e-9):
            fail(name,default,"unplanned bare area","Reclip every grid cell including the narrow remnants")
        if proof["height"]:
            # Hulls of distinct cells are disjoint by construction. This is
            # projected clump envelope area, not an opaque pixel measurement.
            summary.update(projectedEnvelopeFraction=round(sum(proof["projection"])/domain.area,6),
                           maxRootError=round(max(proof["rootError"]),7),
                           nearestRootP95=round(float(np.percentile(proof["nearestRoot"],95)),5),
                           minHeight=round(min(proof["height"]),5),
                           minNormalSpread=round(min(proof["normalSpread"]),5),
                           minVolume=min(proof["volume"]))
        if bad:
            boxes = [sh.box(r[0]-r[2],r[1]-r[3],r[0]+r[2],r[1]+r[3]) for r in bad]
            gap = sh.union_all(boxes).intersection(domain)
            report["largestGapArea"] = max([report["largestGapArea"],*(p.area for p in sh.get_parts(gap))])
        if summary["eligibleFragments"]:
            summary["coverage"] = summary["coveredFragments"]/summary["eligibleFragments"]
            if summary["coverage"] != 1 and not bad:
                fail(name,default,"incomplete region","Check for omitted clumps and streaming tiles")
        report["coveredFragments"] += summary["coveredFragments"]
    if report["eligibleFragments"]:
        report["coverage"] = report["coveredFragments"]/report["eligibleFragments"]
    report.update(verifiedWorld=not failures,failureCount=failures,tierCoverage=coverage)
