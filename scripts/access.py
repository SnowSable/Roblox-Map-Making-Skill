"""Offline walk-network proof on the assembled collision proxies and graded terrain.

The reported transfer paths are proposed connections verified separately from
authored routes. They do not modify the plan or simulate a live controller.
"""
from __future__ import annotations

import argparse
import copy
import json
import math
from pathlib import Path

import shapely as sh

import canyon_floor
import clearance
from landscape import Ground, footprint
from layout_check import Box


def connectors(scene,plan,brief):
    """Candidate approach corridors in XZ. Fallible until each point is checked."""
    paths = []
    names = {r['id'] for r in plan.get('routes',()) if r['kind']=='walk'}
    if {'Upper','DryBypass','EastExit'} <= names:
        # Inside gap by the supports is too narrow for the full body sweep.
        for side,name,z in ((-1,'DryBypass',-48),(1,'EastExit',-46)):
            x = -42 if side<0 else 44
            paths.append(dict(route=name,points=[[x,z],[x,-53],[side*72,-53],[side*72,0],[side*55,0]]))
        if any(o["id"]=="Platform_0" for o in plan['objects']):
            paths.append(dict(route="EastExit",points=[[36,14],[36,16.5]]))
            paths.append(dict(route="PlatformLanding",deck="Platform_0",points=[[36,1.5,24],[36,1.5,57]]))
    if {'NorthLink','SouthLink','Garden','WestReading','EastReading'} <= names:
        paths.append(dict(route='Garden',to='NorthLink',points=[[-40,32],[-40,53],[-24,53]]))
        for x in (-24,24):
            paths.append(dict(route='SouthLink',points=[[x,-48],[x,-45]]))
            paths.append(dict(route='NorthLink',points=[[x,53]]))
    if {'Entry','Sorting'} <= names:
        paths.append(dict(route='Entry',points=[[0,-5],[16,-5]]))
    return paths+brief.get('navigation',{}).get('connectors',[])


def _near(route,point):
    """Project onto individual 3D segments, avoiding ambiguity at folded routes."""
    def candidates():
        for a,b in zip(route,route[1:]):
            dx,dz = b[0]-a[0],b[2]-a[2]
            t = max(0,min(1, ((point[0]-a[0])*dx+(point[1]-a[2])*dz)/max(dx*dx+dz*dz,1e-12)))
            p = tuple(u+t*(v-u) for u,v in zip(a,b))
            yield math.dist(p[::2],point),p
    return min(candidates())


def _samples(a,b,spacing=.5):
    count = max(1,math.ceil(math.dist(a,b)/spacing))
    for j in range(count+1):
        yield tuple(u+(v-u)*(j/count) for u,v in zip(a,b))


def _intersections(a,b,step):
    """Solve crossing heights on each segment, including collinear overlaps."""
    for p,q in zip(a,a[1:]):
        for u,v in zip(b,b[1:]):
            cross = sh.LineString([p[::2],q[::2]]).intersection(sh.LineString([u[::2],v[::2]]))
            diffs = []
            for pos in cross.coords:
                one,two = _near([p,q],pos)[1],_near([u,v],pos)[1]
                diff = one[1]-two[1]
                if abs(diff)<=step:
                    return one
                diffs.append((diff,one))
            if len(diffs)==2 and diffs[0][0]*diffs[1][0]<0:
                t=diffs[0][0]/(diffs[0][0]-diffs[1][0])
                return tuple(x+t*(y-x) for x,y in zip(diffs[0][1],diffs[1][1]))
    return None


def _terrain(brief):
    settings = copy.deepcopy(brief)
    settings.setdefault('terrain',{})
    settings.setdefault('roads',[])
    settings['terrain'].setdefault('erosion',2)
    canyon_floor.configure(settings,settings.get("instances",[]),settings.get("quality","high"))
    import art_direction,pavement,visual_quality
    mode=settings.get('quality','high')
    visual_quality.roads(settings,mode)
    pavement.configure(settings["roads"],settings,art_direction.infer(settings))
    pads = [(footprint(o["x"],o["z"],o.get("yaw",0),*(v*o.get("scale",1) for v in o["pad"])),o.get("y",0))
            for o in settings.get("instances",[]) if o.get("pad") and o["kind"] in ("custom","form")]
    return Ground(settings,pads)


def audit(scene,plan,brief):
    profiles = clearance.profiles(plan.get('roster',brief.get('roster')))
    width,height = profiles['minWidth'],profiles['minHeight']
    nav = brief.get("navigation",{})
    step = nav.get("step",.85)
    tolerance = nav.get("floorTolerance",.64)
    paths = {r["id"]:r["points"] for r in plan.get("routes",scene.get("routes",())) if r['kind']=='walk'}
    result = dict(errors=[],routeCount=len(paths),components=[],intersections=[],stairs=[],treadsChecked=0,
                  transfers=[],unserved=[],envelope=[width,height],maxStep=step,samples=0,
                  scope="Offline proxy sweeps and terrain samples. Transfers are recommendations.")
    errors = result["errors"]
    if not paths:
        if any(r.get("kind")=="walk" for r in brief.get("routes",())):
            errors.append("No assembled walk route")
        return result
    candidates=connectors(scene,plan,brief)
    for item in candidates:
        if item.get("deck"):
            paths.setdefault(item['route'],item['points'])
    for name,path in paths.items():
        if len(path)<2 or any(len(p)!=3 for p in path):
            errors.append(f"{name} needs assembled XYZ positions")
    if errors:
        return result
    ground = _terrain(brief)
    graph = {name:set() for name in paths}
    def link(a,b):
        graph[a].add(b)
        graph[b].add(a)

    obstacles, floors, treads = [],{},{}
    for o in plan['objects']:
        if not o.get('solid',True):
            continue
        if not o.get("walkable"):
            obstacles.append(Box.read(o))
            continue
        x,y,z=o['base']
        w,h,d=o['size']
        mid=(x,y+h,z)
        poly=footprint(x,z,o.get('yaw',0),w,d)
        # Narrow individual treads can form a staircase. A deck must support the stance.
        if min(w,d)<width and max(w,d)>=width:
            treads[o['id']]=(mid,poly,min(w,d))
        else:
            floors[o['id']]=(mid,poly,min(w,d))
    all_walk = {**floors,**treads}
    served=set()
    walk_boxes={o["id"]:Box.read(o) for o in plan["objects"] if o["id"] in all_walk}
    def blocker(a,b,except_walk=None):
        hit=next((obj.name for obj in obstacles if obj.covers(a,b,width,height)),None)
        if hit or except_walk is None:
            return hit
        return next((key for key,box in walk_boxes.items()
                     if key not in except_walk and box.covers(a,b,width,height)),None)
    def grounded(p):
        v=sh.Point(p[::2])
        return ground.region.covers(v) and not ground.wet.contains(v) and abs(p[1]-ground.floor(*p[::2]))<=tolerance
    def check_route(name,points):
        for a,b in zip(points,points[1:]):
            hit=blocker(a,b,())
            if hit:
                return f"{name} intersects {hit}"
            previous=None
            for p in _samples(a,b):
                result["samples"]+=1
                q=sh.Point(p[::2])
                levels=[]
                for key,(mid,poly,_) in all_walk.items():
                    if abs(mid[1]-p[1])<=tolerance and poly.covers(q):
                        levels.append(mid[1])
                        served.add(key)
                if grounded(p):
                    levels.append(ground.floor(*p[::2]))
                if not levels:
                    return f"{name} lacks floor support near {tuple(round(x,2) for x in p)}"
                here=min(levels,key=lambda level:abs(level-p[1]))
                if previous is not None and abs(here-previous)>step+1e-6:
                    return f"{name} exceeds step height"
                previous=here

    for i,(name,path) in enumerate(paths.items()):
        issue=check_route(name,path)
        for item in candidates:
            if item.get("deck") and item["route"]==name:
                result['transfers'].append(dict(item,verified=not issue))
        if issue:
            errors.append(issue)
        for other,q in list(paths.items())[:i]:
            point=_intersections(path,q,step)
            if point and not blocker(point,point):
                link(name,other)
                result['intersections'].append(dict(routes=[name,other],at=list(point)))

    def horizontal(item):
        points=item['points']
        src=item['route']
        if src not in paths or not points:
            return "unknown route or empty transfer"
        dist,p=_near(paths[src],points[0])
        if dist>.05 or not grounded(p):
            return "start misses ground route"
        if item.get("to"):
            if item['to'] not in paths:
                return "unknown destination"
            dist,p=_near(paths[item['to']],points[-1])
            if dist>.05 or not grounded(p):
                return "end misses ground route"

        for a,b in zip(points,points[1:]):
            line=sh.LineString((a,b))
            if ground.wet.intersects(line.buffer(width/2)):
                return "wet approach"
            for key,(mid,shape,_) in all_walk.items():
                if shape.distance(line)<width/2-1e-5 and walk_boxes[key].covers(
                        (a[0],ground.floor(*a),a[1]),(b[0],ground.floor(*b),b[1]),width,height):
                    return f"approach intersects {key}"
            previous=None
            for x,z in _samples(a,b):
                p=(x,ground.floor(x,z),z)
                if not grounded(p):
                    return "unsupported approach"
                if previous is not None:
                    hit=blocker(previous,p)
                    if hit:
                        return f"approach blocked by {hit}"
                    if abs(p[1]-previous[1])>step:
                        return "approach exceeds step height"
                previous=p
                result['samples']+=1

        return None

    approaches=[]
    for item in candidates:
        if item.get("deck"):
            continue
        problem=horizontal(item)
        record=dict(item,verified=not problem)
        result['transfers'].append(record)
        if problem:
            errors.append(item['route']+" transfer "+problem)
        elif item.get('to'):
            link(item['route'],item['to'])
        else:
            approaches.append(record)

    # Follow actual touching tread edges to a deck. A slot, missing step, wrong
    # elevation, blocked headroom or narrow landing prevents a connection.
    used=set()
    for start,(mid,shape,run) in treads.items():
        if mid[1]-ground.floor(*mid[::2])>step:
            continue
        chain=[start]
        top=None
        while True:
            p,poly,depth=treads[chain[-1]]
            options=[]
            for key,(q,adj,n) in all_walk.items():
                rise=q[1]-p[1]
                if key in chain or rise<-.001 or rise>step+.001 or poly.distance(adj)>.015:
                    continue
                if key in treads and (rise<.01 or abs(math.dist(p[::2],q[::2])-(depth+n)/2)>.03):
                    continue
                contact=poly.intersection(adj.buffer(.002))
                if contact.is_empty or contact.length<width*1.95:
                    continue
                options.append((math.dist(p,q),key))
            if not options:
                break
            key=min(options)[1]
            if key in floors:
                top=key
                break
            chain.append(key)
        used.update(chain)
        row=dict(treads=chain,deck=top,connected=False)
        result['stairs'].append(row)
        if top is None:
            errors.append(f"{start} stair has no continuous rise to a deck")
            continue
        centers=[treads[k][0] for k in chain]
        q,deck,span=floors[top]
        if span<width:
            errors.append(f"{top} is too narrow")
            continue
        top_points=[]
        for name,path in paths.items():
            d,p=_near(path,centers[-1][::2])
            if deck.covers(sh.Point(p[::2])) and abs(p[1]-q[1])<.1:
                top_points.append((d,name,p))
        if not top_points:
            errors.append(f"{top} is missing a top route landing")
            continue
        _,high,landing=min(top_points)
        nxt=centers[1] if len(centers)>1 else landing
        distance=math.dist(nxt[::2],mid[::2])
        if distance<.001:
            errors.append(f"{start} has no outward axis")
            continue
        foot=tuple(x+(x-y)*(run/2+width/2+.22)/distance for x,y in zip(mid[::2],nxt[::2]))
        endpoints=[(math.dist(foot,a["points"][-1]),a['route'],tuple(a["points"][-1])) for a in approaches]
        for name,path in paths.items():
            d,p=_near(path,foot)
            if grounded(p):
                endpoints.append((d,name,p[::2]))
        if not endpoints or min(endpoints)[0]>6:
            errors.append(f"{start} has no lower approach")
            continue
        _,low,end=min(endpoints)
        base=(foot[0],ground.floor(*foot),foot[1])
        if abs(mid[1]-base[1])>step or ground.wet.intersects(sh.LineString([end,foot,mid[::2]])):
            errors.append(f"{start} lacks a dry first step")
            continue
        approach=[(x,ground.floor(x,z),z) for x,z in _samples(end,foot)]
        if any(not grounded(p) for p in approach) or any(abs(a[1]-b[1])>step for a,b in zip(approach,approach[1:])):
            errors.append(f"{start} has an unsupported lower landing")
            continue
        ascent=[approach[0],base,*centers,landing]
        allowed=set(chain+[top])
        blocked=next((hit for a,b in zip(ascent,ascent[1:]) if (hit:=blocker(a,b,allowed))),None)
        if blocked:
            errors.append(f"{start} stair blocked by {blocked}")
            continue
        if not all(any(poly.covers(sh.Point(p[::2])) for poly in [treads[chain[-1]][1],deck])
                   for p in _samples(centers[-1],landing,.2)):
            errors.append(f"{start} has a gap before the upper route")
            continue
        link(low,high)
        served.add(top)
        row.update(connected=True,routes=[low,high],ascent=ascent)
    unused=sorted(set(treads)-used)
    if unused:
        errors.append("Unreachable treads "+", ".join(unused))
    result['unserved']=sorted(set(floors)-served)
    if result['unserved']:
        errors.append("No route over walkable decks "+", ".join(result['unserved']))
    result['treadsChecked']=len(used)
    remaining=set(graph)
    while remaining:
        stack=[min(remaining)]
        component=set()
        while stack:
            name=stack.pop()
            if name in component:
                continue
            component.add(name)
            stack.extend(graph[name])
        remaining-=component
        result['components'].append(sorted(component))
    if len(result['components'])>1:
        errors.append("Disconnected walk objectives "+str(result['components']))
    return result


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder",type=Path)
    folder=cli.parse_args().folder
    report=audit(*(json.loads((folder/f"{name}.json").read_text(encoding="utf8"))
                   for name in ("manifest","plan","blueprint")))
    print(json.dumps(report,allow_nan=False,indent=2))
    raise SystemExit(bool(report["errors"]))

