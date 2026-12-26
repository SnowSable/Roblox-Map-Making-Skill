"""Pavement in chainage and offset space, clipped against one junction-aware street mask."""

import math
import random

import shapely as sh
from construction import polygons, prism, report
from kit_geometry import Kit, tint
from pavement import level, walk_level


def stations(line, pitch, shift=0.):
    n = max(1,round(line.length/pitch))
    phase = .5 + shift
    for j in range(n):
        t = (j+phase) * line.length/n
        yield line.interpolate(t)


def clipped_cells(section,seeds):
    """Bisectors fan at bends. Neighboring units share one exact cut before adding kerf."""
    if not seeds:
        seeds = [section.representative_point()]
    seeds = sh.remove_repeated_points(sh.MultiPoint(seeds))
    sites = sh.extract_unique_points(seeds)
    if len(sites.geoms)==1:
        return list(polygons(section))
    cells = sh.voronoi_polygons(sites,extend_to=section)
    return [p for piece in sh.intersection(sh.get_parts(cells),section)
            for p in polygons(piece)]


def offsets(line,offset):
    for curve in sh.get_parts(line.offset_curve(offset,quad_segs=8) if offset else line):
        if curve.geom_type=="LineString" and curve.length>.001:
            yield curve


def transverse(land, area, pitch, curb):
    seeds=[]
    sh.prepare(area)
    for path,r in zip(land.lines,land.t_roads):
        half = r["width"]*.5
        width = r.get("pavement",3)
        if width<=0:
            continue
        n = 1 if curb else max(1,round((width-.36)/pitch))
        for side in (-1,1):
            for j in range(n):
                axis = half+(.18 if curb else .36+(width-.36)*(j+.5)/n)
                for run in offsets(path,axis*side):
                    seeds.extend(p for p in stations(run,pitch) if area.covers(p))
        # Flat road ends leave a real return through the pavement at each cap.
        for endpoint,near in ((0,.08),(path.length,max(0,path.length-.08))):
            p,q = path.interpolate(endpoint),path.interpolate(near)
            span = p.distance(q)
            if span<1e-7:
                continue
            tx,tz = (p.x-q.x)/span,(p.y-q.y)/span
            count = max(1,round(r["width"]/pitch))
            for i in range(n):
                v = .18 if curb else .36+(width-.36)*(i+.5)/n
                for j in range(count):
                    u = (j+.5)*r["width"]/count-half
                    at = sh.Point(p.x+tx*v-tz*u,p.y+tz*v+tx*u)
                    if area.covers(at):
                        seeds.append(at)
    # Plazas and isolated curb remnants have no road axis. Fill their uncovered
    # interior with the same physical module, without extending into lane courses.
    if seeds:
        missing = area.difference(sh.MultiPoint(seeds).buffer(pitch*1.13,quad_segs=4))
    else:
        missing = area
    for piece in polygons(missing):
        if piece.area < .065:
            continue
        x,z,u,v = piece.bounds
        nx,nz = max(1,round((u-x)/pitch)), max(1,round((v-z)/pitch))
        extra=[]
        for j in range(nz):
            for i in range(nx):
                p=sh.Point(x+(i+.5)*(u-x)/nx,z+(j+.5)*(v-z)/nz)
                if piece.covers(p):
                    extra.append(p)
        seeds.extend(extra or [piece.representative_point()])
    return clipped_cells(area,seeds)


def setts(land,area,pitch,depth):
    covered = sh.Polygon()
    for path,r in zip(land.lines,land.t_roads):
        if r.get("finish") not in ("cobble","stone","flagstone"):
            continue
        radius = r["width"]*.5
        section = area.intersection(path.buffer(radius,cap_style="flat")).difference(covered)
        covered = covered.union(section)
        n = max(1,round(radius/depth))
        inner = sh.Polygon()
        for i in range(n):
            outer = path.buffer(radius*(i+1)/n,cap_style="flat")
            band = section.intersection(outer).difference(inner)
            inner = outer
            if band.area<.0001:
                continue
            seeds = []
            for sign in (-1,1):
                offset = radius*(i+.5)/n * sign
                for run in offsets(path, offset):
                    seeds.extend(p for p in stations(run,pitch,.25*(-1)**i*sign) if band.covers(p))
            yield from clipped_cells(band,seeds)


def merge_cuts(parts, minimum):
    if not parts:
        return []
    tree = sh.STRtree(parts)
    for i in sorted(range(len(parts)),key=lambda n:parts[n].area):
        piece = parts[i]
        if piece is None or piece.area>minimum:
            continue
        candidates=[]
        for j in tree.query(piece):
            if j==i or parts[j] is None:
                continue
            overlap = piece.boundary.intersection(parts[j].boundary).length
            if overlap>1e-5:
                candidates.append((overlap,j))
        if candidates:
            _,j=max(candidates)
            union = parts[j].union(piece)
            if union.geom_type=="Polygon":
                parts[j]=union
                parts[i]=None
    return [p for p in parts if p is not None]


def stone(k,role,c,part,base,lift,round_lip):
    """Close both caps and the skirt, with a separate worn shoulder at readable sizes."""
    part = sh.orient_polygons(part,exterior_cw=True)
    lip = .01 if round_lip else lift
    inset = part.buffer(-min(.061,math.sqrt(part.area)*.055),join_style="mitre") if round_lip else None
    if (not round_lip or part.interiors or inset.is_empty or inset.geom_type!="Polygon"
        or inset.area<.006 or inset.interiors):
        return prism(k,role,c,part,base,-.019,lift)
    # Top inset, narrow bevel and bottom all share the same outer ring.
    for tri in sh.constrained_delaunay_triangles(part.difference(inset)).geoms:
        if tri.area<=1e-9:
            continue
        pts = list(sh.orient_polygons(tri,exterior_cw=True).exterior.coords)[:-1]
        k.face(role,tint(c,.94),*(base(x,z,lift if inset.distance(sh.Point(x,z))<1e-6 else lip)
                                   for x,z in pts))
    for domain,direction,up in ((inset,True,lift),(part,False,-.019)):
        for tri in sh.constrained_delaunay_triangles(domain).geoms:
            if tri.area<=1e-9:
                continue
            pts=list(sh.orient_polygons(tri,exterior_cw=direction).exterior.coords)[:-1]
            k.face(role,c if direction else tint(c,.72),*(base(x,z,up) for x,z in pts))
    loop = list(part.exterior.coords)
    for a,b in zip(loop,loop[1:]):
        k.face(role,tint(c,.76),base(*a,-.019),base(*b,-.019),base(*b,lip),base(*a,lip))
    return part.area


def build(k,land,brief,mode,budget):
    paved = sh.union_all([p.buffer(r["width"]/2,cap_style="flat")
        for p,r in zip(land.lines,land.t_roads) if r.get("finish") in ("cobble","stone","flagstone")])
    areas = [
        ("Kerbstone",land.curb,2.75,.36,.052,(188,178,161)),
        ("Paver",land.walk,2.75,2.75,.037,land.palette.get("paving",(196,181,152))),
        ("Setts",land.standard.intersection(paved),1.45,1.02,.046,land.palette.get("road",(121,117,107)))]
    areas=[a for a in areas if a[1].area>.001 and (mode!="medium" or a[0]=="Kerbstone")]
    if not areas:
        return
    full = mode=="high"
    expected = sum(s.area/(w*d)*(28 if full else 18) for role,s,w,d,*_ in areas)
    factor = max(1,math.sqrt(expected/max(1,budget)))
    # Rebuild the entire allocation if it is too costly, never abandon a partial street.
    for attempt in range(3):
        trial = Kit()
        reports=[]
        rng = random.Random(brief.get("seed",7))
        for role,area,width,depth,lift,col in areas:
            pitch = width * min(factor,2.4)
            curb=role=="Kerbstone"
            lane=role=="Setts"
            parts = (list(setts(land,area,pitch,depth*min(factor,2.4))) if lane
                     else transverse(land,area,pitch,curb))
            parts = merge_cuts(parts,.11 if curb else .19)
            coverage = sum(p.area for p in parts)
            if abs(area.area-coverage)>max(.002,area.area*.00001):
                raise ValueError(f"incomplete {role} courses: {coverage:.3f} / {area.area:.3f}")
            def base(x,z,h):
                return x, (level if lane else walk_level)(land,x,z)+h,z
            filled = 0.
            units = 0
            for part in parts:
                # Kerf is narrowed at cut edges in proportion to the remaining unit.
                piece = part.simplify(.014,preserve_topology=True).intersection(part)
                inset = piece.buffer(-.017,join_style="mitre")
                if inset.is_empty:
                    inset = piece.buffer(-.003,join_style="mitre")
                if inset.is_empty:
                    inset = piece
                for slab in polygons(inset):
                    if slab.area<.00001:
                        continue
                    slab=sh.set_precision(slab,.00001)
                    for obj in polygons(slab):
                        filled+=stone(trial,role,tint(col,rng.uniform(.88,1.11)),obj,base,
                                      lift*rng.uniform(.89,1.1),full)
                        units+=1
            reports.append(dict(role=role,area=area.area,completedArea=coverage,units=units,
                          pitch=pitch,jointArea=area.area-filled,triangles=len(trial.groups[role])))
        count = sum(len(v) for v in trial.groups.values())
        if count<=budget or factor>=2.4:
            break
        factor*=max(1.2,math.sqrt(count/budget)*1.08)
    for role,faces in trial.groups.items():
        k.groups[role].extend(faces)
    report(k)["paving"]=reports
    report(k)["pavingBudget"]=dict(target=budget,triangles=count,passes=attempt+1,
                                   excess=max(0,count-budget),complete=all(a["units"] for a in reports))

