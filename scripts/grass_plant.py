"""Partition a world grid, preserve every clipped fragment, then mesh the plan."""
from __future__ import annotations

import math
import zlib

import numpy as np
import shapely as sh
import performance
from grass_mesh import TIERS, Batch, blade_maps, level

TILE = 32
EPS = 1e-10


def polygons(shape):
    if shape.geom_type=="Polygon":
        if shape.area > EPS:
            yield shape
    elif hasattr(shape, "geoms"):
        for g in shape.geoms:
            yield from polygons(g)


def cameras(brief):
    views = brief.get("views") or [dict(id="Origin",eye=[0,4,0])]
    return [(v.get("id","View"), *v.get("eye",[0,4,0]),
             v.get("heightPx",1080)*.5/math.tan(math.radians(v.get("fov",70))*.5)) for v in views]


def cells(shape, bounds, height, pitch, opts, views, factor):
    """Collapse a group of cells only if the entire footprint can be supported.

    A split at an obstacle is mandatory. Partial edge cells are intersected even
    if the center is outside the domain. Clipped children are never discarded
    merely for being narrower than the target pitch.
    """
    def split(x,z,size,full):
        if not full:
            tile = sh.box(x,z,x+size,z+size)
            if not shape.intersects(tile):
                return
            full = shape.covers(tile)
        a,b = x+size*.5,z+size*.5
        y = height(a,b)
        pixels, cam = max((focal*min(.101,.145*opts["height"])*
                           (1.35 if abs(y-cy)<size+.7 else 1)/
                           max(1,math.dist((cx,cy,cz),(a,y,b))-size*.68), name)
                          for name,cx,cy,cz,focal in views)
        tier = opts.get("tier",level(pixels*factor))
        if tier not in TIERS:
            raise ValueError("grass tier must be near, mid or far")
        if size>pitch:
            collapse = full and size <= {"near":pitch,"mid":2,"far":4}[tier]
            if collapse:
                heights = [height(x+u*size,z+v*size) for u,v in ((0,0),(0,1),(1,0),(1,1))]
                collapse = (max(heights)-min(heights) < .55*opts["height"]
                            and abs(y-sum(heights)/4)<.2*opts["height"])
            if not collapse:
                half = size/2
                for u,v in ((0,0),(1,0),(0,1),(1,1)):
                    yield from split(x+u*half,z+v*half,half,full)
                return
        if full:
            yield (a,b,size/2,size/2,tier,cam,round((size/pitch)**2),size**2,False)
            return
        for p in polygons(shape.intersection(tile)):
            # Inscribed disks ensure that even tilted blades cannot cross a
            # curb, rock, root flare or water edge on concave fragments.
            center = sh.maximum_inscribed_circle(p,tolerance=max(.000002,min(.008,math.sqrt(p.area)*.08)))
            (cx,cz),_ = list(center.coords)
            radius = center.length
            if radius <= 0:
                raise ValueError(f"{opts['id']} has a zero-width planting fragment at {(cx,cz)}")
            yield (cx,cz,radius,radius,tier,cam,1,p.area,True)
    yield from split(bounds[0],bounds[1],TILE,False)


def route_mask(brief):
    # A route through meadow makes a short, bent track, never an exclusion.
    return sh.union_all([sh.LineString([(p[0],p[-1]) for p in r["points"]]).buffer(r.get("width",4)/2)
                         for r in brief.get("routes",[]) if r.get("kind","walk")=="walk" and len(r["points"])>1])


def emit(domains, brief, land, records, register, features, used, out, bank, result):
    target = dict(version=2,stud=features["quality"]=="studhigh",regions=[],tiles=[])
    if not domains:
        return target
    views = cameras(brief)
    route = route_mask(brief)
    sh.prepare(route)
    profile = performance.profile(brief.get("profile","desktop"))
    allowance = min(profile["scene"],brief.get("triangleBudget",profile["scene"]))*.21
    total = sum(r["eligible"].area for r in domains)
    factor = min(1, max(.18,(allowance/max(1,total*5))**.5))
    seed = brief.get("seed",7)
    stud = target["stud"]
    texture = blade_maps(out/"materials",bank)
    result.update(eligibleArea=total,allocationTriangles=round(allowance),tileSize=TILE,
                  cameraScale=round(factor,4),collision="support only",runtime="unmeasured",
                  cutoverPixels=dict(near=8,mid=2,hysteresis=.15))
    for region in domains:
        opts, shape, h = region["settings"], region["eligible"], region["height"]
        name = region["id"]
        pitch = .5 if opts["kind"] in ("turf","cropped strip") or opts.get("density",1)>1 else 1
        seed_key = zlib.crc32(name.encode("utf8"), int(opts.get("seed",seed))&0xffffffff)
        summary = dict(id=name,kind=opts["kind"],support=region["source"],requestedArea=region["requested"].area,
                       eligibleArea=shape.area,exclusions=len(region["exclusions"]),pitch=pitch,
                       eligibleFragments=0,coveredFragments=0,clumps=0,slivers=0,triangles=0)
        result["regions"].append(summary)
        target["regions"].append(dict(id=name,source=region["source"],pitch=pitch,
                                      requested=sh.to_geojson(region["requested"]),
                                      eligible=sh.to_geojson(shape),exclusions=region["exclusions"]))
        if shape.area <= EPS:
            continue
        sh.prepare(shape)
        boundary = shape.boundary
        limit = min(18400,profile["asset"]) - 64
        x0,z0,x1,z1 = shape.bounds
        for tx in range(math.floor(x0/TILE),math.ceil(x1/TILE)):
            for tz in range(math.floor(z0/TILE),math.ceil(z1/TILE)):
                x,z = tx*TILE,tz*TILE
                roots = []
                origin = [x+TILE/2,0,z+TILE/2]
                parts = 0
                batch = Batch(origin,h,texture,seed_key,opts,stud)
                def flush():
                    nonlocal batch, roots, parts
                    if not roots:
                        return
                    key = f"Grass{seed_key:08x}_{tx+10000}_{tz+10000}_{parts}"
                    if key in used:
                        raise ValueError("duplicate grass tile "+key)
                    used.add(key)
                    source = dict(region=name,habitat=opts["kind"],support=region["source"],
                                  collision="support only",independent=True,materials={"GrassGrowth":"live_blade"},
                                  transitionId=key,visibilityCell=[tx,tz],stud=stud)
                    triangles = register(key,batch.kit,"grass",features,source)
                    result["triangles"] += triangles
                    summary["triangles"] += triangles
                    records.append(dict(id=key,asset=key,base=origin,yaw=0,scale=1,zone=opts.get("zone",""),
                                        canCollide=False,canTouch=False,canQuery=False))
                    target["tiles"].append(dict(id=key,region=name,roots=roots,triangles=triangles))
                    parts += 1
                    roots = []
                    batch = Batch(origin,h,texture,seed_key,opts,stud)
                for a,b,rx,rz,tier,cam,count,area,edge in cells(shape,(x,z),h,pitch,opts,views,factor):
                    if len(batch.faces)>limit:
                        flush()
                    pt = sh.Point(a,b)
                    border = boundary.distance(pt)
                    wet = 0 if land.wet.is_empty else max(0,1-land.wet.distance(pt)/4)
                    lane = float(bool(opts.get("lane") and abs(a)<opts["lane"]))
                    if route.intersects(pt):
                        lane = max(.72,lane)
                    dx = h(a-.25,b) - h(a+.25,b)
                    dz = h(a,b-.25) - h(a,b+.25)
                    scale = .46/math.sqrt(.25+dx*dx+dz*dz)
                    tris,rise = batch.grow(a,b,rx,rz,tier,border,lane,(dx*scale,dz*scale),.68 if edge else .97,wet,count>1)
                    roots.append([a,b,rx,rz,tier,cam,count,area,edge,tris,rise])
                    summary["clumps"] += 1
                    summary["slivers"] += int(edge and area < pitch*pitch*.2)
                    summary["eligibleFragments"] += count
                    result["eligibleFragments"] += count
                    result["tiers"][tier] += tris
                flush()
    result["tiles"] = len(target["tiles"])
    result["distinctMaterials"] = 1 if target["tiles"] else 0
    result["roughMeshMiB"] = round(result["triangles"]*3*60/(1024**2),3)
    return target
