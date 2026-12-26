"""Recover supports and contact geometry before sampling any grass."""
from __future__ import annotations

from collections import defaultdict
import math
import re

import numpy as np
import shapely as sh

from environment_review import array
from landscape import footprint, spline
import performance

HABITATS = {
    "turf": (.22, (102, 158, 62)), "meadow": (.68, (113, 159, 68)),
    "rough": (.46, (121, 151, 66)), "verge": (.39, (117, 154, 65)),
    "under-canopy": (.43, (83, 137, 64)), "bank": (.57, (103, 155, 72)),
    "tussock": (.82, (146, 151, 75)), "cropped strip": (.16, (117, 162, 74)),
    "roof garden": (.32, (119, 154, 68)),
}
BARE = {"water", "paving", "footpath", "bare soil", "stone", "rock", "plinth", "foundation"}
GREEN_ZONES = {"meadow","jungle","cherry","autumn","alienplanet","celestialparadise"}


def matrix(node):
    if "matrix" in node:
        return np.asarray(node["matrix"]).reshape(4,4).T
    x,y,z,w = node.get("rotation", [0,0,0,1])
    mat = np.eye(4)
    mat[:3,:3] = [
        [1-2*y*y-2*z*z, 2*(x*y-z*w), 2*(x*z+y*w)],
        [2*(x*y+z*w), 1-2*x*x-2*z*z, 2*(y*z-x*w)],
        [2*(x*z-y*w), 2*(y*z+x*w), 1-2*x*x-2*y*y]]
    mat[:3,:3] *= node.get("scale", [1,1,1])
    mat[:3,3] = node.get("translation", [0,0,0])
    return mat


def meshes(doc, raw, roots, transform=None):
    """Apply hierarchy, scale, rotations and indexing on library and world readback."""
    for idx in roots:
        node = doc["nodes"][idx]
        mat = matrix(node)
        if transform is not None:
            mat = transform @ mat
        if "mesh" in node:
            mesh = doc["meshes"][node["mesh"]]
            for p in mesh["primitives"]:
                if p.get("mode",4) != 4:
                    continue
                xyz = array(doc, raw, p["attributes"]["POSITION"])
                if "indices" in p:
                    xyz = xyz[array(doc,raw,p["indices"]).ravel()]
                xyz = xyz @ mat[:3,:3].T + mat[:3,3]
                yield mesh.get("name", node.get("name","")), xyz.reshape(-1,3,3), p
        yield from meshes(doc,raw,node.get("children",[]),mat)


def placed(record, assets):
    doc, raw = performance.read(assets / (record["asset"]+".glb"))
    a = math.radians(record.get("yaw",0))/2
    mat = matrix(dict(translation=record["base"], rotation=[0,math.sin(a),0,math.cos(a)],
                      scale=[record.get("scale",1)]*3))
    for role, tris, _ in meshes(doc,raw,doc["scenes"][doc.get("scene",0)]["nodes"],mat):
        yield re.sub(r"_\d+$","",role), tris


class Surface:
    """Fast vectorized vertical raycasts against upward terrain or a named prop top."""
    def __init__(self, tris, y=None):
        t = np.asarray(tris)
        norm = np.cross(t[:,1]-t[:,0], t[:,2]-t[:,0])
        mask = norm[:,1] > 1e-10
        if y is not None:
            mask &= (abs(t[:,:,1]-y) < 1e-4).all(axis=1)
        self.tris = t[mask]
        if not len(self.tris):
            raise ValueError("grass support has no upward triangles at the requested level")
        self.polys = sh.polygons(self.tris[:,:,[0,2]])
        self.index = sh.STRtree(self.polys)
        self.slopes = -norm[mask][:,[0,2]] / norm[mask][:,1:2]
        self.offsets = self.tris[:,0,1] - np.sum(self.slopes * self.tris[:,0,[0,2]],axis=1)

    def elevations(self, coords):
        coords = np.asarray(coords)
        a,b = self.index.query(sh.points(coords),predicate="intersects")
        y = np.full(len(coords),-np.inf)
        np.maximum.at(y,a,self.offsets[b]+np.sum(self.slopes[b]*coords[a],axis=1))
        return y

    def height(self,x,z):
        h = self.elevations([[x,z]])[0]
        if not math.isfinite(h):
            # Slope probes at a prop edge may lie just outside its polygon.
            i = self.index.nearest(sh.Point(x,z))
            h = self.offsets[i] + self.slopes[i] @ [x,z]
        return float(h)


def polygon(spec, land):
    if "bounds" in spec:
        x,z,u,v = spec["bounds"]
        result = footprint((x+u)/2,(z+v)/2,spec.get("yaw",0),u-x,v-z)
    elif "polygon" in spec:
        result = sh.Polygon(spec["polygon"],spec.get("holes",[]))
    elif "center" in spec:
        result = sh.Point(spec["center"]).buffer(spec["radius"],quad_segs=24)
    elif "points" in spec:
        result = spline(spec["points"],1).buffer(spec["width"]/2,cap_style="flat")
    elif "road" in spec:
        idx = spec["road"]
        road = land.t_roads[idx]
        lane = land.lines[idx].buffer(road["width"]/2,cap_style="flat").buffer(road.get("pavement",3))
        result = lane.buffer(spec.get("width",1.25)).difference(lane)
    else:
        return None
    if not result.is_valid or result.area <= 0:
        raise ValueError("grass domain needs a valid, positive-area polygon")
    return result


def contacts(tris, height):
    """Clip real solids against a shallow ground slice, never their canopy or bounds.

    Horizontal undersides on grade contribute their projected faces. Crossing
    sides contribute a closed section, including trunks sunk below the terrain.
    """
    pts = tris.reshape(-1,3)
    if isinstance(height, (float,int)):
        dz = pts[:,1] - height
    else:
        dz = pts[:,1] - np.fromiter((height(x,z) for x,_,z in pts),float,count=len(pts))
    delta = dz.reshape(-1,3)
    near = (delta.min(axis=1) <= .085) & (delta.max(axis=1) >= -.07)
    t, d = tris[near][:,:,[0,2]], delta[near]
    if not len(t):
        return None
    flat = np.max(abs(d),axis=1) <= .085
    polys = sh.polygons(t[flat])
    keep = list(polys[sh.area(polys) > 1e-9])
    # Slicing the solids instead of projecting overhangs preserves narrow passages.
    mid = .037
    sides = (d.min(axis=1) <= mid) & (d.max(axis=1) > mid)
    if sides.any():
        a,b = t[sides], d[sides]-mid
        c = np.roll(b,-1,axis=1)
        r,i = np.where((b>0) != (c>0))
        hit = a[r,i] + (a[r,(i+1)%3]-a[r,i])*(b[r,i]/(b[r,i]-c[r,i]))[:,None]
        segments = sh.linestrings(hit.reshape(-1,2,2).round(6))
        keep.extend(sh.get_parts(sh.polygonize(segments)))
    if not keep:
        return None
    # Socket plates and box sides can project to submicron triangles. Reduce
    # those before overlay, otherwise a rounded shared edge may flip winding.
    cleaned = sh.set_precision(sh.make_valid(keep),.00001)
    return sh.union_all(cleaned[sh.area(cleaned)>0])


def definitions(brief, specs, cfg, natural):
    """One ordered list. First owner wins intersections on the same support."""
    if cfg.get("enabled") is False:
        return []
    regions = list(cfg.get("regions",[]))
    galaxy = brief.get("galaxy") or {}
    for o in specs:
        if o["kind"] in ("meadow","tuft"):
            w = o.get("width",10)*o.get("scale",1)/2
            x,z = o["x"],o["z"]
            regions.append(dict(id=o["id"], kind="meadow" if o["kind"]=="meadow" else "tussock",
                                bounds=[x-w,z-w,x+w,z+w],yaw=o.get("yaw",0),
                                **{k:o[k] for k in ("height","wind","seed","density") if k in o}))
        if o.get("grassTop"):
            opts = o["grassTop"] if isinstance(o["grassTop"], dict) else {}
            regions.append(dict({"id":o["id"]+"Top","kind":"roof garden","support":o["id"]}, **opts))
        elif o.get("grassTop") is not False:
            sod = o["kind"]=="studIsland" or (o["kind"]=="cliff" and brief.get("quality")=="studhigh")
            floating = (o["kind"]=="cosmic" and o.get("design")=="island" and
                        o.get("seed",7)%3!=0 and galaxy.get("grass") is not False)
            if sod or floating:
                regions.append(dict(id=o["id"]+"Top",support=o["id"],role="Sod" if sod else "CrustTop",
                                    kind="rough",topmost=True))
    if "course" in brief:
        if "regions" not in cfg:
            for zone in brief["course"]["biomes"]:
                if zone["theme"] in GREEN_ZONES:
                    regions.append(dict(id=zone["id"],kind="rough",zone=zone["id"],height=.39,
                                        color=zone["colors"][0]))
    elif galaxy.get("void"):
        if cfg.get("whole") or galaxy.get("grass",galaxy["style"] in ("paradise","alien","dream")):
            for i,(_,y,_,_) in enumerate(galaxy["islands"]):
                regions.append(dict(id=f"Island{i}", support="Landscape", role=f"GroundIsland{i}",level=y))
    elif natural:
        regions.append(dict(id="GrowingGround",kind=cfg.get("kind","meadow")))
    return regions


def plan(brief, land, specs, records, catalog, assets, cfg, natural):
    accepted = {r["id"] for r in records}
    regions = definitions(brief,[o for o in specs if o["id"] in accepted or o["kind"] in ("meadow","tuft")],cfg,natural)
    if not regions:
        return []
    owners = {r["id"]:r for r in records}
    support_ids = {o.get("support") for o in regions}
    found = defaultdict(list)
    cuts = [("paving","roads and plazas",land.paved), ("water","waterline",land.wet)]
    if getattr(land,'talus',None):cuts.append(('rock','scree fans',land.scree))
    for ex in cfg.get("exclusions",[]):
        if ex.get("reason") not in BARE or polygon(ex,land) is None:
            raise ValueError("exclusions need a physical reason and boundary, not a route or canopy")
        cuts.append((ex["reason"],ex.get("id","authored"),polygon(ex,land)))
    for rec in records:
        meta = catalog[rec["asset"]]
        terrain = meta["kind"]=="terrain"
        if meta["kind"] in ("backdrop","flowers","petals"):
            continue
        surfaces = []
        for role,t in placed(rec, assets):
            if terrain or rec["id"] in support_ids or role=="CrustTop":
                found[rec["id"],role].append(t)
            if terrain and role not in ("BankRock","Fieldstone","BarGravel","WetRock","Outcrop","Shale","Ore","Plinth") and not role.startswith("GroundBridge"):
                continue
            if role in ("Foliage","Sprig","Petals","Leaves","Blade","Bloom","GrassGrowth"):
                continue
            surfaces.append(t)
        if surfaces:
            tri = np.concatenate(surfaces)
            # Only a narrow vertical band of the object can touch the ground.
            if not (brief.get("galaxy") or {}).get("void"):
                tri = tri[(tri[:,:,1].min(1)<=land.field.max()+.1)&(tri[:,:,1].max(1)>=land.field.min()-.1)]
            shape = contacts(tri, land.height) if len(tri) else None
            if shape is not None and shape.area:
                reason = "stone" if terrain or "rock" in meta["kind"].lower() else "solid contact"
                cuts.append((reason,rec["id"],shape))

    areas = []
    used = {}
    ids = set()
    def add(opts, source, shape, height, masks, level=None):
        name = opts["id"]
        if name in ids:
            raise ValueError("duplicate grass region " + name)
        ids.add(name)
        kind = opts.get("kind","meadow").replace("_"," ")
        if kind=="under canopy":
            kind="under-canopy"
        if kind not in HABITATS:
            raise ValueError("unknown grass habitat "+kind)
        rise, color = HABITATS[kind]
        opts = dict({"height":rise,"color":color}, **opts)
        opts["kind"] = kind
        if not math.isfinite(opts["height"]) or opts["height"] <= 0 or opts.get("density",1) <= 0:
            raise ValueError("positive height and density required on living grass")
        key = (source["node"],source["role"],level)
        eligible = shape
        exclusions = []
        for reason,owner,mask in [*masks, ("prior region","shared root owner",used.get(key))]:
            if mask is None or mask.is_empty or not mask.intersects(eligible):
                continue
            clipped = eligible.intersection(mask)
            if clipped.area <= 0:
                continue
            eligible = eligible.difference(mask)
            exclusions.append(dict(reason=reason,owner=owner,area=clipped.area,geometry=sh.to_geojson(clipped)))
        used[key] = eligible.union(used[key]) if key in used else eligible
        areas.append(dict(id=name,settings=opts,source=source,requested=shape,eligible=eligible,
                          exclusions=exclusions,height=height))

    for i, spec in enumerate(regions):
        opts = dict({k:v for k,v in cfg.items() if k in ("wind","color","height","kind","seed","tier","density")}, **spec)
        opts.setdefault("id",f"Grass{i:03d}")
        if "zone" in spec:
            # Independent floor and shelf supports. Explicit markers are painted
            # hard strips. A navigation line alone never removes growing area.
            zone = next(z for z in brief["course"]["biomes"] if z["id"]==spec["zone"])
            half = brief["course"]["width"]/2
            for rec in records:
                if not rec.get("zone","").startswith(zone["id"]+"_"):
                    continue
                node = rec["id"]
                items = [t for (key,role),arrays in found.items() if key==node and role.startswith("Scenery") for t in arrays]
                decor = np.concatenate(items)
                for y in (0,24,36,39,42,45,48):
                    role = "Scenery" if y else "Ground"
                    if y:
                        broad = (abs(decor[:,:,1]-y)<1e-4).all(1)
                        broad &= np.ptp(decor[:,:,0],axis=1) > 15
                        if not broad.any():
                            continue
                        top = Surface(decor[broad],y)
                    else:
                        top = Surface(np.concatenate(found[node,role]),0)
                    shape = sh.union_all(top.polys)
                    visible = decor[(decor[:,:,1].max(1)>y+.011)&(decor[:,:,1].min(1)<y+.085)]
                    if y:
                        visible = visible[visible[:,:,1].max(1)>y+.1]
                    contact = contacts(visible, y) if len(visible) else None
                    src = dict(node=node,role=role,level=y)
                    add(dict(opts,id=f"{rec['zone']}_{y}",lane=.7*half if y==0 else None),
                        src,shape,lambda x,z,h=y:h,[("zone contact",node,contact)],y)
            continue
        node = opts.get("support","Landscape")
        role = opts.get("role","Ground" if node=="Landscape" else "Roof")
        y = opts.get("level")
        if node not in owners or not found[node,role]:
            raise ValueError(f"{opts['id']} needs a real grass support {node}/{role}")
        if opts.get("topmost"):
            y = float(max(t[:,:,1].max() for t in found[node,role]))
        source = dict(node=node,role=role,level=y)
        shape = polygon(opts,land)
        ground = node=="Landscape" and role=="Ground"
        if ground:
            area, h = land.region, land.height
        else:
            sample = Surface(np.concatenate(found[node,role]),y)
            area = sh.union_all(sample.polys)
            h = sample.height if y is None else lambda x,z,h=y:h
        if shape is None:
            shape = area
        elif not area.covers(shape):
            shape = shape.intersection(area)
            if shape.area <= 0:
                raise ValueError(f"{opts['id']} lies outside its grass support")
        masks = cuts if ground or role.startswith("GroundIsland") else []
        add(opts,source,shape,h,masks,y)
    return areas
