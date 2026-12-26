"""Build optional per-tier grass libraries from a completed High world.

Run python scripts/grass_stream.py BUILD_PATH NEW_OUTPUT [--region NAME].
World.glb in each tier is an audit witness containing the real support surfaces.
Stream only the listed library records. Keep far resident until the whole
replacement cell is available and checked. No live Studio timing is inferred.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import json
import math
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import shapely as sh

import grass
from grass_audit import audit
from grass_domains import Surface, HABITATS, placed
from grass_mesh import TIERS, level, resident
from grass_plant import emit, TILE
import materials


def read(folder,name):
    return json.loads((folder/name).read_text("utf8"))


def supports(folder, plan, summary, brief, scene, region):
    """Re-use the original requested masks and exact support meshes, not previous tufts."""
    info = {r["id"]:r for r in summary["regions"]}
    records = {o["id"]:o for o in scene["instances"]}
    cfg = grass.configuration(brief)
    authored = {r.get("id",f"Grass{i:03d}"):r for i,r in enumerate(cfg.get("regions",[]))}
    legacy = {o["id"]:o for o in brief.get("instances",[]) if o["kind"] in ("meadow","tuft")}
    water,owners,cache,domains = [],{}, {},[]
    for description in plan["regions"]:
        key = description["id"]
        if region and key!=region:
            continue
        src = description["source"]
        node,role,y = src["node"],src["role"],src.get("level")
        rec = owners[node] = records[node]
        asset = rec["asset"]
        if not asset or Path(asset).name!=asset:
            raise ValueError("Invalid library asset name")
        if node not in cache:
            cache[node] = list(placed(rec,folder/"library"))
        polys = [t for name,t in cache[node] if name==role or (role=="Ground" and name=="WetBank")
                 or (role=="Scenery" and name.startswith("Scenery"))]
        surface = Surface(np.concatenate(polys),y)
        h = surface.height if y is None else lambda x,z,height=y:height
        kind = info[key]["kind"]
        rise,color = HABITATS[kind]
        settings = dict(id=key,kind=kind,height=rise,color=color)
        for source in (cfg,authored.get(key,{}),legacy.get(key,{})):
            settings.update({k:source[k] for k in ("height","wind","seed","color","density") if k in source})
        if "course" in brief and role in ("Ground","Scenery"):
            biome = next((z for z in brief["course"]["biomes"] if key.startswith(z["id"]+"_")),None)
            if biome:
                settings.update(zone=biome["id"],color=biome["colors"][0],height=.39,
                                lane=brief["course"]["clearWidth"]*.5 if role=="Ground" else None)
        if description["pitch"]==.5:
            settings.setdefault("density",2)
        for mask in description["exclusions"]:
            if mask["reason"]=="water":
                water.append(sh.from_geojson(mask["geometry"]))
        domains.append(dict(id=key,settings=settings,height=h,source=src,exclusions=description["exclusions"],
                            requested=sh.from_geojson(description["requested"]),
                            eligible=sh.from_geojson(description["eligible"])))
    if not domains:
        raise ValueError("No matching grass region in this build")
    return domains,list(owners.values()),SimpleNamespace(wet=sh.union_all(water))


def poses(cells):
    """Cross cell borders in both directions and change viewpoint abruptly."""
    centers = [c["center"] for c in cells.values()]
    start = min(centers)
    finish = max(centers)
    first = [start[0]-34,start[1]+3,start[2]]
    last = [finish[0]+34,finish[1]+3,finish[2]]
    for name,n,a,b in (("walk",68,first,last),("sprint",13,last,first)):
        for i in range(n+1):
            yield name,[x+(y-x)*i/n for x,y in zip(a,b)],0 if b[0]>=a[0] else math.pi
    for i in range(12):
        yield "turn",[start[0],start[1]+1,start[2]],i*math.pi/6
    for p in (finish,start,finish):
        for i in range(4):
            yield "teleport",[p[0]+.25,p[1]+1.8,p[2]],math.pi
    for h in (1,4,18,32,50,100,100,90,34,18,5,1,1,1):
        yield "elevation",[finish[0],finish[1]+h,finish[2]],math.pi


def stress(cells):
    """Offline asynchronous admission simulation, with a verified coarse fallback."""
    if not cells:
        raise ValueError("No occupied cells in the selected region")
    active,queue,trace = {},{},[]
    missing,swaps,waits,peak,peak_calls,peak_bytes = 0,0,0,0,0,0
    for frame,(action,eye,yaw) in enumerate(poses(cells)):
        triangles,calls,memory = 0,0,0
        for key,cell in cells.items():
            cx,cy,cz = cell["center"]
            dx,dy,dz = cx-eye[0],cy-eye[1],cz-eye[2]
            distance = math.sqrt(max(0,abs(dx)-TILE/2)**2+dy*dy+max(0,abs(dz)-TILE/2)**2)
            visible = dx*math.cos(yaw)+dz*math.sin(yaw)+TILE > .63*math.hypot(dx,dz)
            prior = active.get(key,"far")
            px = min(.101,.145*cell["rise"])*771/max(1,distance)
            wanted = level(px,prior,abs(dy)<2.5) if visible else "far"
            available = {"far",prior}
            if wanted!=prior:
                if key not in queue or queue[key][0]!=wanted:
                    queue[key] = (wanted,frame+(3 if wanted=="near" else 2))
                if frame>=queue[key][1]:
                    available.add(wanted)
            else:
                queue.pop(key,None)
            # Drop every part of a transition until all geometry in that tier passed.
            verified = {t for t,items in cell["levels"].items() if items and all(p["verified"] for p in items)}
            current = resident(prior,wanted,available,verified)
            if current is None:
                missing += 1
                continue
            active[key] = current
            waits += int(current!=wanted)
            swaps += int(prior!=current)
            if visible:
                triangles += sum(p["triangles"] for p in cell["levels"][current])
                calls += len(cell["levels"][current])
            # Upper bound during a handoff, including both complete variants.
            for t in {"far",prior,current,wanted}:
                memory += sum(p["triangles"]*180 for p in cell["levels"].get(t,[]))
        peak,peak_calls,peak_bytes = max(peak,triangles),max(peak_calls,calls),max(peak_bytes,memory)
        trace.append(dict(action=action,eye=eye,visibleTriangles=triangles,meshBatches=calls))
    return dict(simulated=True,frameTimesMs=None,studioVerified=False,missingCellFrames=missing,swaps=swaps,
                retainedCellFrames=waits,simulatedMaxLoadFrames=3,visibleTrianglePeak=peak,
                meshMaterialPairs=sum(len(v) for c in cells.values() for v in c["levels"].values()),
                estimatedDrawCallPeak=peak_calls,estimatedPeakVertexMiB=round(peak_bytes/1048576,3),
                frames=trace)


def compile_variants(folder: Path, out: Path, region=None):
    folder,out = Path(folder),Path(out)
    brief = read(folder,"blueprint.json")
    scene = read(folder,"manifest.json")
    plan = read(folder,"grass-domains.json")
    native = read(folder,"grass-review.json")
    if not native.get("verifiedWorld") or native["coverage"]!=1:
        raise ValueError("First verify complete support and coverage on the native world")
    domains,owners,land = supports(folder,plan,native,brief,scene,region)
    out.mkdir(parents=True,exist_ok=False)
    cells,checks = {},{}
    by_name = {entry["id"]:entry for entry in domains}
    for tier in ("far","mid","near"):
        loc = out/tier
        library = loc/"library"
        library.mkdir(parents=True)
        (loc/"materials").mkdir()
        for owner in owners:
            file = owner["asset"]+".glb"
            (library/file).write_bytes((folder/"library"/file).read_bytes())
        bank,records,metadata = {},[],{}
        for d in domains:
            d["settings"]["tier"] = tier

        def register(key,kit,kind,f,source):
            payload = materials.export(kit,loc/"materials",bank,source["materials"])
            (library/(key+".glb")).write_bytes(payload)
            metadata[key] = source
            return sum(map(len,kit.groups.values()))

        res = dict(active=True,quality=native["quality"],triangles=0,eligibleFragments=0,coveredFragments=0,
                   issues=[],tiers={t:0 for t in TIERS},regions=[])
        target = emit(domains,brief,land,records,register,dict(quality=native["quality"]),
                      {o["id"] for o in owners},loc,bank,res)
        grass.save(loc/"grass-domains.json",target)
        (loc/"World.glb").write_bytes(materials.combine(library,owners+records))
        audit(loc,target,res)
        grass.save(loc/"grass-review.json",res)
        checks[tier] = dict(triangles=res["triangles"],coverage=res["coverage"],verified=res["verifiedWorld"],
                            fragments=res["eligibleFragments"],issues=res["issues"])
        for tile,rec in zip(target["tiles"],records):
            d = by_name[tile["region"]]
            tx,tz = metadata[tile["id"]]["visibilityCell"]
            key = f"{tile['region']}/{tx}/{tz}"
            x,_,z = rec["base"]
            y = d["height"](*tile["roots"][0][:2])
            cell = cells.setdefault(key,dict(center=[x,y,z],rise=d["settings"]["height"],levels=defaultdict(list)))
            cell["levels"][tier].append(dict(asset=tier+"/library/"+rec["asset"]+".glb",base=rec["base"],
                                              triangles=tile["triangles"],canCollide=False,canTouch=False,
                                              canQuery=False,verified=res["verifiedWorld"]))
    eligible = {v["fragments"] for v in checks.values()}
    complete = all(set(c["levels"])==set(TIERS) for c in cells.values()) and len(eligible)==1
    if not complete:
        raise ValueError("Missing tier or mismatched eligibility. Keep the original world resident.")
    data = dict(cells=cells,tiers=checks,resident="far",studioVerified=False,
                allTiersVerified=all(v["verified"] and v["coverage"]==1 for v in checks.values()))
    if data["allTiersVerified"]:
        data["stress"] = stress(cells)
        from field_runtime import transitions
        data["admission"] = transitions(cells)
    grass.save(out/"stream-loadout.json",data)
    return data


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path)
    parser.add_argument("out",type=Path)
    parser.add_argument("--region")
    args = parser.parse_args()
    result = compile_variants(args.folder,args.out,args.region)
    print(json.dumps(result["tiers"],indent=2))
    raise SystemExit(0 if result["allTiersVerified"] and not result["stress"]["missingCellFrames"] else 1)
