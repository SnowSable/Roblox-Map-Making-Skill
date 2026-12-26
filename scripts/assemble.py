"""Compile a single measured blueprint to reusable GLBs, a full scene, colliders and an auditable plan."""

from __future__ import annotations

import hashlib
import json
import math
import random
import re
from pathlib import Path

import art_direction
import visual_quality, stud_world, rock_forms
import interior_plan, interior_build
import botanical, shrubs
import clearance
import direction
import layout_check
import materials, masonry, pavement, sky, surface_depth
import performance, grass, field_materials
import pieces
import galaxy, galaxy_geo
import shapely as sh
import shrine
import windows
import environment
import doors, entrances, lighting_fixtures as lamps
from landscape import Ground, footprint, spline
from shapely.ops import nearest_points

TREES = {"garden", "golden", "woodland", "sakura", "orchard", "pine", *botanical.EXTRA_TREES}
WINDOWS = {"arcade", "gable", "dormer"}
SOFT = {
    "reed",
    "fern",
    "wildflower",
    "petals",
    "ivy",
    "vine",
    "mushroom",
    "flowers",
    "meadow",
    "tuft",
    *shrubs.KINDS,
}


def write(p, v):
    p.write_text(json.dumps(v, indent=2, allow_nan=False), encoding="utf8")


def ident(s):
    if not re.fullmatch("[A-Za-z][A-Za-z0-9_-]{0,54}", s):
        raise ValueError("use a short unique alphanumeric ID " + s)
    return s


def transform(x, z, deg, u, v):
    r = math.radians(deg)
    return x + u * math.cos(r) + v * math.sin(r), z - u * math.sin(r) + v * math.cos(r)


def bounds(kit, group=None):
    pts = [p for g, fs in kit.groups.items() if group is None or group == g for t, _, _ in fs for p in t]
    if not pts:
        raise ValueError("empty geometry")
    return [list(map(f, zip(*pts))) for f in (min, max)]


def make_piece(o, features, need, land, far):
    kind = o["kind"]
    seed = o.get("seed", 7)
    size = o.get("height", 24)
    quality = features.get("quality", "auto")
    is_stud = quality in visual_quality.STUD_MODES
    quality = visual_quality.base(quality)
    flat = quality in visual_quality.FLAT
    if kind=="section":
        from sections import Section
        unit=Section(features.get('quality','auto'),seed,o.get('surfaces',features.get('surfaces'))).build(o['operations'])
        unit.k.sections=unit
        return unit.k
    if kind=="form":
        import fabricate
        return fabricate.mesh(o,features,far)
    if kind=="cosmic":
        level=min(o.get("_cosmicLevel",3),{"high":3,"medium":2,"low":1,"auto":2,"slop":1}[quality])
        return galaxy_geo.mesh(o, min(level,2) if far else level, is_stud)
    if kind in rock_forms.KINDS and not (is_stud and kind=="cliff"):
        return rock_forms.mesh(o,quality,is_stud,far)
    if is_stud:
        if kind in TREES:
            return stud_world.tree(kind,size,seed,far,quality)
        if kind in stud_world.PROPS | {"bush","shrub","topiary"}:
            return stud_world.prop(o,"low" if far else quality)
        if kind=="hedge":
            o = dict(o, _tier="slop" if quality=="slop" else "low")
        if kind=="building":
            o = dict(o, _studTier=quality)
    elif kind in ("studDock","studBlocks","studLamp","studIsland","studSign","fence"):
        return stud_world.prop(o,quality)
    if kind=="backdrop" and o.get("scene","mountain")=="mountain" and not o.get("legacyPeaks"):
        return environment.mesh(dict(o,stepped=is_stud),quality if quality!='auto' else o['_tier'])
    if kind in environment.KINDS:return environment.mesh(o,o["_tier"])
    if kind in doors.KINDS:return doors.make(o,o.get("_tier","high"))
    if kind in lamps.KINDS:return lamps.make(o,o.get("_tier","high"))
    if kind in shrubs.KINDS:

        def soil(u, v):
            x, z = transform(o["x"], o["z"], o["yaw"], u * o["scale"], v * o["scale"])
            return (land.floor(x, z) - o["y"]) / o["scale"]

        return shrubs.make(o, o.get("_tier", quality), soil)
    if kind in shrine.KINDS:
        return shrine.make(
            o, need, features.get("mood") == "evil", far or features["architecture"] == "low"
        )
    if kind == "wall":
        return masonry.wall(o, far or features["architecture"] == "low", need)
    if kind == "building":
        simple = features["architecture"] == "low"
        if o.get("interior") and o["interior"].get("access") != "facade":
            return interior_build.build(o, need, far or simple or quality == "medium")
        params = dict(o)
        if quality == "medium":
            params["reducedTrim"] = True
        if simple:
            params.setdefault("roof", "flat" if features["windows"] == "block" else "gable")
        params["simpleWindows"] = (
            features["windows"] in ("simple", "block", "flat") or quality == "medium"
        )
        masonry.prepare(params, far or simple)
        return pieces.building(params, need, far or simple)
    if kind in WINDOWS or kind == "window":
        style = kind if kind != "window" else ("arcade" if features["windows"] == "ornate" else "dormer")
        if flat or o.get("_tier") in visual_quality.FLAT:
            return visual_quality.flat_window(
                style, o.get("bays", 1), o.get("glass", "clear"), o.get("depth")
            )
        return windows.bay(
            style,
            o.get("bays", 1),
            o.get("glass", "clear"),
            far or quality == "medium" or features["windows"] in ("simple", "block"),
            o.get("seat", True),
            o.get("depth"),
            o,
        )
    if kind == "arch":
        w = max(need[0] / o["scale"] + 0.6, o.get("width", 8))
        h = max(need[1] / o["scale"] + 0.3, o.get("spring", 9))
        return pieces.arch(w, h, far=far or features["architecture"] == "low")
    if kind in TREES:
        form = features["trees"]
        if form in ("faceted", "rounded", "stud"):
            return art_direction.simple_tree(
                form,
                "garden" if flat and kind in ("pine", "snowpine", "redwood") else kind,
                size,
                seed,
                far,
            )
        tree=botanical.natural(kind,seed,size,o.get("density",.67 if form=="painted" else 1),far)
        if "age" in o or "exposure" in o:
            botanical.habit(tree,size,o.get("age","adult"),o.get("exposure",0))
        return tree
    if kind == "flowers":
        return botanical.spray_detail(seed, o.get("height", 1))
    if kind in ("meadow", "tuft"):
        x, z = o["x"], o["z"]
        if o["scale"] != 1 or o["yaw"] != 0:
            raise ValueError("set grass width and wind rather than rotating or scaling its tile")

        def ground(a, b):
            if sh.contains_xy(land.blocked, a, b) or not sh.contains_xy(land.region, a, b):
                return None
            return land.height(a, b) - o["y"]

        simple = features["grass"] != "blades"
        return botanical.grass(
            kind,
            seed,
            o.get("height", 0.44 if simple else 1),
            o.get("density", 0.36 if simple else 1),
            far or simple,
            o.get("width", 10),
            o.get("wind", 18),
            (x, z),
            ground,
        )
    return pieces.prop(kind, seed, far or features["props"] == "low",dict(o,_tier=quality))


def proxy(o, k, cost, need):
    kind = o["kind"]
    s = o["scale"]
    yaw = o["yaw"]
    items = []

    def box(tag, x, y, z, w, h, d, solid=True, visible=True):
        u, v = transform(o["x"], o["z"], yaw, x * s, z * s)
        items.append(
            dict(
                id=o["id"] + "_" + tag,
                base=[u, o["y"] + y * s, v],
                yaw=yaw,
                group=o.get("structuralGroup",o["id"]),
                size=[max(0.001, a * s) for a in (w, h, d)],
                solid=solid,
                visible=visible,
                triangles=0,
            )
        )

    lo, hi = bounds(k)
    if kind=="section":
        for j,row in enumerate(k.sections.collision):
            xx,yy,zz=row["center"]
            w,h,d=row["size"]
            u,v,n=row["axes"]
            if row["role"] in ("Road","WetRoad"):
                box(str(j),xx,yy-h*.5,zz,w,h,d,True,False)
                items[-1].update(yaw=yaw+math.degrees(math.atan2(-u[2],u[0])),
                                 slope=math.degrees(math.asin(u[1])),walkable=True)
                continue
            count=max(1,math.ceil(abs(u[1])*w/.28))
            for i in range(count):
                delta=((i+.5)/count-.5)*w
                box(str(j)+"_"+str(i),xx+delta*u[0],yy+delta*u[1]-h*.5,zz+delta*u[2],w/count,h,d,True,False)
                items[-1]["yaw"]+=math.degrees(math.atan2(-u[2],u[0]))
    elif kind=="form" and "colliders" in o:
        if not o["colliders"]:
            raise ValueError("Declare form colliders, or explicitly mark a visual non-solid")
        for j,shape in enumerate(o["colliders"]):
            box(str(j),*shape["base"],*shape["size"],shape.get("solid",True),shape.get("visible",True))
            items[-1]["yaw"]+=shape.get("yaw",0)
            if shape.get("walkable"):items[-1]["walkable"]=True
    elif kind=="cosmic":
        if o["design"]=="gateway":
            for side in (-1,1):
                r=o.get("radius",4)
                box("pillar"+str(side),side*r,0,0,.44*r,r*2,.44*r,True)
            box("lintel",0,1.82*r,0,r*2.6,.33*r,.38*r,True)
        else:
            box("bounds",(hi[0]+lo[0])/2,lo[1],(hi[2]+lo[2])/2,*[v-u for u,v in zip(lo,hi)],o.get("solid",False))
    elif hasattr(k,"shelves"):
        for index,shelf in enumerate(k.shelves):
            box("shelf"+str(index),*shelf,o.get("solid",True))
    elif kind=="studDock":
        box("deck",0,-.5,0,7,.5,10)
        for x in (-3,3):
            for z in (-4,0,4):
                box("post"+str(x+3)+str(z+4),x,-2,z,.8,3.5,.8)
    elif kind in ("studSign","studLamp"):
        box("post",0,0,0,1,hi[1],1)
        box("head",0,6 if kind=="studSign" else 8,0,hi[0]-lo[0],hi[1]-(6 if kind=="studSign" else 8),hi[2]-lo[2])
    elif kind=="studBlocks":
        for i,(_,_,p,d,_) in enumerate(k.blocks):
            box("block"+str(i),p[0],p[1]-d[1]/2,p[2],*d,o.get("solid",True))
    elif kind in environment.KINDS:
        for i,row in enumerate(k.fixed):box("support"+str(i),*row)
        if kind=="backdrop":
            r=o.get("radius",116)
            for side in [-1,1]:
                box("rimX"+str(side+1),side*r,lo[1],0,r*.18,hi[1]-lo[1],r*2,False,False)
                box("rimZ"+str(side+1),0,lo[1],side*r,r*1.8,hi[1]-lo[1],r*.18,False,False)
        elif not k.fixed:
            box("surface",(lo[0]+hi[0])/2,lo[1],(lo[2]+hi[2])/2,*[b-a for a,b in zip(lo,hi)],o.get("solid",kind not in environment.DECOR))
    elif kind in doors.KINDS:
        for i,row in enumerate(k.fixed):box("fixed"+str(i),*row)
    elif kind in lamps.KINDS:
        post=lamps.choose(o) in ("streetLamp","tripleLamp","gas","stoneGarden","bollard")
        if post:box('post',0,0,0,.86,hi[1],.86)
        box('light',(hi[0]+lo[0])/2,lo[1],(hi[2]+lo[2])/2,*[b-a for a,b in zip(lo,hi)],False)
    elif hasattr(k, "hedge"):
        for j, (x, z, dx, dz, length, y0, y1, width, height) in enumerate(k.hedge):
            box(
                str(j),
                x + dx * length / 2,
                min(y0, y1),
                z + dz * length / 2,
                length,
                height + abs(y1 - y0),
                width,
                o.get("solid", False),
            )
            items[-1]["yaw"] -= math.degrees(math.atan2(dz, dx))
    elif kind in ("temple", "pagoda", "pavilion", "torii", "oniGate"):
        h = max(need[1] / s + 1, o.get("clearHeight", 11))
        w = max(need[0] / s + 2.3, o.get("opening", 11))
        for i, (role, _, p, span, _) in enumerate(k.blocks):
            if role in ("Wall", "Floor", "Altar") and p[1] < h:
                box(str(i), p[0], p[1] - span[1] / 2, p[2], *span)
        if kind in ("torii", "oniGate"):
            for side in (-1, 1):
                box("post" + str(side), side * (w / 2 + 0.91), 0, 0, 2.72, h, 2.72)
            box("lintel", 0, h - 1, 0, w + 5, hi[1] - h + 1, 2.4)
        else:
            width = max(w + 14, o.get("width", 28))
            depth = o.get("depth", 20)
            for i in (-1, 1):
                for j in (-1, 1):
                    box(
                        f"column{i}_{j}",
                        i * (width / 2 - 0.45),
                        0,
                        j * (depth / 2 - 0.45),
                        1.21,
                        h,
                        1.21,
                    )
                    if "Pillar" in k.groups or "Molding" in k.groups:
                        box(f"inner{i}_{j}", i * (w / 2 + 0.52), 0, j * (depth / 2 - 0.45), 1.48, h, 1.48)
                        box(
                            f"rail{i}_{j}",
                            i * ((width + w) / 4 + 0.79),
                            0,
                            j * (depth / 2 + 1.134),
                            (width - w) * 0.5 - 1.1,
                            3.13,
                            0.4,
                        )
            box("roof", 0, h, 0, width + 7, hi[1] - h, depth + 7)
    elif kind == "woodBridge":
        length = o.get("length", 30)
        width = max(o.get("width", 12), need[0] / s + 2)
        box("deck", 0, -0.44, 0, width, 0.44, length)
        for side in (-1, 1):
            box("rail" + str(side), side * (width / 2 - 0.38), 0, 0, 0.43, 3.64, length)
    elif hasattr(k, "indoor"):
        for i, (role, x, y, z, w, h, d) in enumerate(k.indoor["collision"]):
            box(
                ("step" if role == "Tread" else "slab" if role == "Floor" else "inside") + str(i),
                x - k.indoor["size"][0] / 2,
                y,
                z,
                w,
                h,
                d,
            )
    elif kind == "building":
        for i, (role, _, p, span, _) in enumerate(k.blocks):
            if role in (
                "Wall",
                "Pane",
                "GlazingBarrier",
                "Floor",
                "Ceiling",
                "Door",
                "Counter",
                "Tread",
                "Balcony",
                "Railing",
                "Shelf",
            ):
                box(str(i), p[0], p[1] - span[1] / 2, p[2], *span)
        # The eaves and roof need camera clearance even above walkable doors.
        y = max(b["base"][1] + b["size"][1] for b in items) - o["y"]
        if hi[1] * s - y > 0.1:
            box("roof", 0, y / s, (hi[2] + lo[2]) / 2, hi[0] - lo[0], hi[1] - y / s, hi[2] - lo[2], False)
    elif kind == "wall":
        for i, (role, _, p, span, _) in enumerate(k.blocks):
            if role in ("Wall", "Door"):
                box(str(i), p[0], p[1] - span[1] / 2, p[2], *span)
    elif kind == "arch":
        w = max(need[0] / s + 0.6, o.get("width", 8))
        h = max(need[1] / s + 0.3, o.get("spring", 9))
        for side in (-1, 1):
            box("pillar" + str(side), side * (w / 2 + 0.8), 0, 0, 1.9, h, 2.4)
        box("head", 0, h, 0, w + 3.2, hi[1] - h, 2)
    elif kind in TREES:
        r = o.get("height", 24) * (0.046 if kind in ("garden", "orchard", "ancient") else 0.024)
        if "Bark" in k.groups:
            # Rounded/faceted models have a wider tapered stem. Stud models use a square post.
            h = o.get("height", 24)
            base = [p for tri, _, _ in k.groups["Bark"] for p in tri if p[1] < h * 0.1]
            r = max([r, *[max(abs(p[0]), abs(p[2])) for p in base]])
            if not k.blocks:
                r = max(r, h * 0.068)
        box("stem", 0, 0, 0, 2 * r, hi[1] * 0.59, 2 * r)
        if "Foliage" in k.groups:
            a, b = bounds(k, "Foliage")
            box(
                "crown",
                (a[0] + b[0]) / 2,
                a[1],
                (a[2] + b[2]) / 2,
                *[v - u for u, v in zip(a, b)],
                False,
            )
    elif (kind in WINDOWS or kind == "window") and o.get("glass") == "open":
        stone = kind == "arcade" or (kind == "window" and hi[1] > 17)
        w = 11 if stone else 12
        radius = 2.75 if stone else 2.47
        base = 0.88 if stone else 1.18
        top = 15.4 if stone else 6.72
        for i in range(o.get("bays", 1)):
            x = (i - (o.get("bays", 1) - 1) / 2) * w
            d = o.get("depth", 2.35 if stone else 0.84)
            for side in (-1, 1):
                box(
                    str(i) + "post" + str(side),
                    x + side * (w / 2 + radius) / 2,
                    0,
                    d / 2,
                    w / 2 - radius,
                    hi[1],
                    d,
                )
            box(str(i) + "base", x, 0, d / 2, 2 * radius, base, d)
            box(str(i) + "head", x, top, d / 2, 2 * radius, hi[1] - top, d)
    elif kind == "bridge":
        box("deck", 0, -0.28, 0, 9, 0.28, 20)
        for i in (-1, 1):
            box("rail" + str(i), 4.26 * i, 0, 0, 0.21, 3.1, 20)
    elif kind not in ("meadow", "tuft", "petals"):
        box(
            "bounds",
            (hi[0] + lo[0]) / 2,
            lo[1],
            (hi[2] + lo[2]) / 2,
            *[v - u for u, v in zip(lo, hi)],
            o.get("solid", False) if kind in shrubs.KINDS else kind not in SOFT,
        )
    for i,m in enumerate(getattr(k,"entries",[])):
        x,y,z=entrances.rotate(m["center"],m.get("origin",[0,0,0]),m.get("yaw",0))
        a,b,c=m["size"]
        box("leaf"+str(i),x,y-b/2,z,a,b,c,True,not m["barred"])
        items[-1]["yaw"]+=m.get("yaw",0)
    if items:
        items[0]["triangles"] = cost
    return items


def build(brief, out):
    import zone_course
    brief = zone_course.prepare(galaxy.prepare(visual_quality.resolve_brief(brief)))
    import tower
    tower.expand(brief)
    out.mkdir(parents=True, exist_ok=False)
    assets = out / "library"
    assets.mkdir()
    maps = out / "materials"
    maps.mkdir()
    art = art_direction.infer(brief)
    f = art["features"]
    mode = f.get("quality", "auto")
    stud = mode in visual_quality.STUD_MODES
    quality = visual_quality.base(mode)
    if stud:
        f["studSpacing"] = float(brief.get("studSpacing",1.0))
    f["mood"] = brief.get(
        "mood",
        "evil"
        if re.search(r"\b(evil|cursed|demonic|ominous)\b", brief.get("concept", "").lower())
        else "day",
    )
    roster = brief.get("roster")
    profiles = clearance.profiles(roster)
    need = (max(4.5, profiles["minWidth"]), max(8, profiles["minHeight"]))
    specs = [dict(o) for o in brief.get("instances", [])] + direction.dress(brief)
    generated=galaxy.dress(brief)
    specs=entrances.expand(specs)+generated
    automatic_ids={i["id"] for i in generated}
    cosmos=brief.get("galaxy") or {}
    for item in specs:
        if item["kind"]=="cosmic":
            item["_cosmicLevel"]=galaxy.level(brief)
            item["independent"]=True
            item.setdefault("mounted",item["design"] in galaxy_geo.PLANETS or item["design"] in ("island","asteroid"))
    
    for item in specs:
        if item["kind"]=="backdrop":item.update(mounted=True,y=item.get("y",0))
        if item["kind"] in ("building","wall","door","gate") or item["kind"] in environment.KINDS:
            item.setdefault("patina",brief.get("patina",0))
    if brief.get("boundary"):
        specs.append(dict(kind="backdrop",id="Horizon",x=0,z=0,mounted=True,y=0,**brief["boundary"]))
    interiors = []
    for obj in specs:
        if "interior" in obj:
            if obj["kind"] != "building":
                raise ValueError("interior needs a building")
            interior_plan.prepare(obj, brief)
        if obj["kind"] in ("wall", "building") and obj.get("style") != "shoji":
            surface_depth.resolve(obj,brief,mode)
            inferred = masonry.infer(brief, art)
            if inferred or "masonry" in brief or quality == "auto":
                obj.setdefault("masonry", brief.get("masonry", inferred))
            if brief.get("profile") == "low_mobile":
                obj.setdefault("relief", False)
        if obj["kind"] in ("wall", "building"):
            if brief.get("design") or brief.get("artDirection"):
                obj.setdefault("masonry",None)
            visual_quality.surface(obj, quality, brief.get("profile"))
    rng = random.Random(brief.get("seed", 7))
    roads = [spline(r["points"]) for r in brief.get("roads", [])]
    log = []
    pads = []
    for o in specs:
        if o["kind"] in ("torii", "oniGate") and f["mood"] == "evil":
            o.setdefault("clearHeight", max(13, need[1] / o.get("scale", 1) + 1.5))
        if "road" in o:
            line = roads[o["road"]]
            p = line.interpolate(o["distance"])
            q = line.interpolate(min(line.length, o["distance"] + 0.01))
            if p.equals(q):
                raise ValueError("use a road distance before the end")
            a = math.atan2(q.x - p.x, q.y - p.y)
            offset = o["offset"]
            o.update(x=p.x + math.cos(a) * offset, z=p.y - math.sin(a) * offset)
            o["yaw"] = math.degrees(math.atan2(o["x"] - p.x, o["z"] - p.y))
        elif o.get("faceRoad"):
            p = sh.Point(o["x"], o["z"])
            q = nearest_points(p, sh.union_all(roads))[1]
            o["yaw"] = math.degrees(math.atan2(p.x - q.x, p.y - q.y))
        o.setdefault("yaw", 0)
        o.setdefault("scale", 1)
        if o["kind"] in (
            "temple",
            "pagoda",
            "pavilion",
            "zen",
            "arcade",
            "gable",
            "dormer",
            "torii",
            "oniGate",
        ):
            kind = o["kind"]
            width, dep = {
                "zen": (16, 12),
                "arcade": (11 * o.get("bays", 1), 4),
                "gable": (12 * o.get("bays", 1), 4),
                "dormer": (12 * o.get("bays", 1), 4),
                "torii": (20, 4),
                "oniGate": (22, 5),
            }.get(kind, (o.get("width", 28), o.get("depth", 20)))
            pads.append(
                (
                    footprint(o["x"], o["z"], o["yaw"], width * o["scale"], dep * o["scale"]),
                    o.get("y", 0),
                )
            )
        if o["kind"] in ("custom","form") and o.get("pad"):
            w, d = o["pad"]
            pads.append(
                (footprint(o["x"], o["z"], o["yaw"], w * o["scale"], d * o["scale"]), o.get("y", 0))
            )
        if o["kind"] == "building":
            dep = o.get("depth", 20) * o["scale"]
            width = 8 * o.get("bays", 3) * max(o["scale"], (need[0] + 0.35) / 5)
            if o.get("interior") and o["interior"].get("access") != "facade":
                width = o["width"] * o["scale"]
            poly = footprint(o["x"], o["z"], o["yaw"], width, dep, dep / 2)
            pads.append((poly, o.get("y", brief.get("terrain", {}).get("roadLevel", 0))))
    settings = dict(brief)
    settings["terrain"] = dict(brief.get("terrain", {}))
    settings["terrain"].setdefault("segments", 32 if f["terrain"] == "flat" else 64)
    settings["terrain"].setdefault("erosion", 0 if f["terrain"] == "flat" else 2)
    settings["roads"] = [
        dict(r, dashes=r.get("dashes", f["roads"] == "high" and r.get("type") == "street"))
        for r in brief.get("roads", [])
    ]
    if f["mood"] == "evil":
        settings["palette"] = {
            "grass": [51, 56, 54],
            "water": [19, 45, 52],
            "stone": [66, 62, 73],
            **brief.get("palette", {}),
        }
    if stud:
        settings["terrain"].setdefault("relief",0)
    visual_quality.roads(settings, mode)
    pavement.configure(settings["roads"], brief, art)
    import canyon_floor
    canyon_floor.configure(settings,specs,mode)
    land = Ground(settings, pads)
    land.t_roads = settings["roads"]
    if quality=="high":grass.substrate(brief,land,specs)
    plan = {
        "objects": [],
        "routes": [],
        "roster": roster,
        "triangleBudget": brief.get("triangleBudget", 450000),
    }
    suspended = galaxy.shelves(brief,land,plan,need) if cosmos.get("void") else None
    for route in brief.get("routes", []):
        pts = [[p[0], land.floor(p[0], p[1]), p[1]] if len(p) == 2 else p for p in route["points"]]
        plan["routes"].append(dict(route, points=pts))
    for index, line in enumerate(land.lines):
        if settings["roads"][index].get("walk", True):
            plan["routes"].append(
                dict(
                    id="road" + str(index),
                    kind="walk",
                    points=[[x, land.floor(x, z), z] for x, z in line.coords],
                )
            )
    observers=surface_depth.observers(brief,plan)
    door_data=[]; fixture_data=[]
    window_lights = []
    audit = []
    records = []
    catalog = {}
    bank = {}
    cache = {}
    used = {"Landscape"}
    budget = plan["triangleBudget"]
    count = 0

    def register(key, data, kind, features, source):
        nonlocal count
        if key not in catalog:
            if ("zone" in brief or land.canyon or suspended) and kind=="terrain" and quality in visual_quality.FLAT:
                # Preserve each biome's floor hue, including plain Low.
                if quality=="slop":visual_quality.palette(data,"studslop")
            else:
                terrain_colors = kind=="terrain" and (brief.get("design") or brief.get("artDirection"))
                if not terrain_colors:
                    visual_quality.palette(data, mode)
            styles = dict(brief.get("materials", {}))
            if kind=="section" and quality in ("high","medium"):
                from swept_route import finishes
                for role,tile in finishes(data.groups).items():styles.setdefault(role,tile)
            if kind=="cosmic" or (kind=="terrain" and suspended):
                styles={**galaxy_geo.ROLES,**styles}
                if suspended and kind=="terrain":
                    for g in data.groups:
                        if g.startswith("GroundIsland"):styles.setdefault(g,"alien_moss" if cosmos.get("grass",cosmos["style"] in ("paradise","alien","dream")) else "lunar_rock")
            if kind=="terrain" and land.canyon:
                styles.setdefault("Ground","wash_sand")
                styles.setdefault("Shale","granite")
            if (
                kind in shrine.KINDS
                or kind in WINDOWS
                or kind in ("building", "window", "arch", "furnishing")
            ):
                styles = {**materials.ARCH, **styles}
                if kind in shrine.KINDS:
                    styles["Wall"] = "boards"
                    styles["Roof"] = "granite"
                    styles["Tile"] = None
                if kind in WINDOWS or kind == "window":
                    styles["Trim"] = "granite"
                styles.update(brief.get("materials", {}))
                styles.update(source.get("materials", {}))
            if not stud and features["materials"]!="flat":
                bindings=surface_depth.style_map(kind,source,brief)
                if kind=="building" and source.get("covering") in ("metal","clay") and "Roof" not in brief.get("materials",{}):
                    styles["Roof"]=source["covering"]
                if kind in ("building","wall") and source.get("wallFinish") and "Wall" not in brief.get("materials",{}):
                    styles["Wall"]=source["wallFinish"]
                styles={**bindings,**styles}
            if not stud and features["materials"]!="flat" and getattr(data,"range_normals",None):
                styles.setdefault("Skyline","granite")
            styles.update(source.get("materials",{}))
            if features["materials"] == "flat":
                styles.update({name: None for name in data.groups})
            if features["materials"] == "paint" and kind not in shrine.KINDS | WINDOWS | {
                "window",
                "building",
                "arch",
            }:
                styles.update({name: None for name in ("Trim", "Metal", "Wall", "Frame", "Roof")})

            rules={}
            if quality=="high" and not stud:
                rules=field_materials.assign(data,styles,kind,source,brief)
            source_costs={role:len(tris) for role,tris in data.groups.items() if tris}
            expected={r:styles.get(r,materials.ROLES.get(r)) for r in source_costs if r not in data.textures and not stud}
            if "Plank" in source_costs and styles.get("Floor","boards")=="boards" and not any("Floor" in cfg.get(k,{}) for cfg in (brief,source) for k in ("materials","finishLocks")):
                styles["Floor"]=expected["Floor"]="cedar"
            import binding_proof as registry
            decisions=registry.plan(data,styles,rules,brief,source,mode,key,getattr(data,'sections',None))
            merged = {}
            if kind not in ("terrain","section") and brief.get("mergeStatic", True) and not source.get("independent"):
                merged = performance.batch(data, styles, materials.ROLES)
            if stud and kind!="grass":
                stud_world.attach(data,maps,bank,f["studSpacing"])
            import exposure
            args=exposure.budget(brief,data.sections) if kind=="section" and quality=="high" else dict(resolution=brief.get("textureSize",512),density=brief.get("texturePlan"))
            if kind in rock_forms.KINDS and quality=='high' and not stud and 'textureSize' not in brief:
                args['resolution']=min(1024,performance.profile(brief.get('profile','desktop'))['texture'])
            blob = materials.export(data, maps, bank, styles, **args)
            resolved=registry.verify(data,decisions,blob,merged,mode,bank)
            (assets / (key + ".glb")).write_bytes(blob)
            catalog[key] = dict(
                kind=kind,
                bounds=bounds(data),
                triangles=sum(map(len, data.groups.values())),
                parts={g: len(t) for g, t in data.groups.items()},
                sha256=hashlib.sha256(blob).hexdigest(),
                surfaceBindings=resolved,finishes=data.finish_keys, expected=expected, sourceTriangles=source_costs, chunks=getattr(data,"source_roles",{}),
                recipe=source, materialRules=rules, construction=getattr(data,"construction",{}),
                merged=merged,
                windows=getattr(data, "dressings", []),
            )
        return catalog[key]["triangles"]

    if "zone" in brief:
        for index,(label,z0,landscape) in enumerate(zone_course.chunks(brief,plan)):
            key = "Landscape" if not index else label
            used.add(key)
            landscapeCost=register(key,landscape,"terrain",f,dict(chunk=label))
            records.append(dict(id=key,asset=key,base=[0,0,z0],yaw=0,scale=1,zone=label))
            plan["objects"][-1]["triangles"]=landscapeCost
            count+=landscapeCost
    else:
        landscape = suspended or land.generate()
        if not suspended:
            surface_depth.streets(landscape,land,brief,mode)
            surface_depth.habitat(landscape,land,brief,plan,mode)
        environment.age(landscape,brief.get("patina",0),quality,brief.get("seed",7))
        landscapeCost = register("Landscape", landscape, "terrain", f, settings["terrain"])
        records.append(dict(id="Landscape", asset="Landscape", base=[0, 0, 0], yaw=0, scale=1))
        count += landscapeCost
    for j, scatter in enumerate(brief.get("scatter", [])):
        x0, z0, x1, z1 = scatter["bounds"]
        for i in range(scatter["count"]):
            kind = rng.choice(scatter["kinds"])
            specs.append(
                dict(
                    id=f"grove{j}_{i}",
                    x=rng.uniform(x0, x1),
                    z=rng.uniform(z0, z1),
                    seed=i % scatter.get("variants", 3) + brief.get("seed", 7),
                    kind=kind,
                    yaw=rng.uniform(0, 360),
                    scale=rng.uniform(*scatter.get("scales", [0.82, 1.2])),
                    scatter=j,
                    repair=True,
                    zone=scatter.get("zone", ""),
                    **scatter.get("options", {}),
                )
            )
    prior = []
    for o in sorted(
        specs, key=lambda v: (not v.get("protected", False) and v.get("repair", False), "scatter" in v)
    ):
        objid = ident(o["id"])
        if objid in used:
            raise ValueError("duplicate instance " + objid)
        used.add(objid)
        kind = o["kind"]
        if quality != "auto" and "scatter" in o and kind in ("tuft", "meadow"):
            o.update(scale=1, yaw=0)
        if quality=="high" and kind in ("tuft","meadow"):
            continue
        if (stud or quality in visual_quality.FLAT) and kind in ("tuft", "meadow"):
            log.append([objid, "grass replaced by green ground"])
            continue
        if (
            f["mood"] == "evil"
            and kind in ("sakura", "orchard")
            and not o.get("protected")
            and o.get("seasonal", True)
        ):
            kind = o["kind"] = "dead"
        if kind == "custom":
            path = Path(o["model"])
            meta = clearance.load(path.with_suffix(".json"))
            blob = path.read_bytes()
            check = performance.glb(path)
            if check["placedTriangles"] != meta["triangles"]:
                raise ValueError("refresh the custom model and metadata together")
            digest = hashlib.sha256(blob).hexdigest()
            key = "custom_" + digest[:14]
            if key not in catalog:
                (assets / (key + ".glb")).write_bytes(blob)
                catalog[key] = dict(
                    kind=kind,
                    bounds=[meta["min"], meta["max"]],
                    triangles=meta["triangles"],
                    parts=meta["batches"],
                    sha256=digest,
                    recipe=dict(model=path.name),
                    surfaceBindings=[dict(role=tag,owners=[objid],id=key+'/'+tag,requested=None,resolved='authored',
                        exported='authored',reason='locked model',locked=True,hero=False,sourceSHA256=digest)
                        for tag in (meta['batches'] if isinstance(meta['batches'],dict) else ['model'])],
                    motions=meta.get("motions", {}),
                )
            size = clearance.positive(o["scale"])
            y = o.get("y", land.floor(o["x"], o["z"]))
            records.append(
                dict(id=objid, asset=key, base=[o["x"], y, o["z"]], yaw=o["yaw"], scale=size, custom=True)
            )
            count += meta["triangles"]
            proxies = o.get("colliders", meta.get("colliders"))
            if proxies is None:
                lo, hi = meta.get("motionBounds", [meta["min"], meta["max"]])
                proxies = [
                    dict(
                        base=[(lo[0] + hi[0]) / 2, lo[1], (lo[2] + hi[2]) / 2],
                        size=[b - a for a, b in zip(lo, hi)],
                    )
                ]
            if not proxies:
                raise ValueError("declare a non-solid visual box to opt out of collision")
            for idx, box in enumerate(proxies):
                u, v, w = box["base"]
                x, z = transform(o["x"], o["z"], o["yaw"], u * size, w * size)
                proxy_box = dict(
                    id=objid + "_" + str(idx),
                    group=objid,
                    base=[x, y + v * size, z],
                    size=[n * size for n in box["size"]],
                    yaw=o["yaw"] + box.get("yaw", 0),
                    solid=box.get("solid", True),
                    triangles=meta["triangles"] if idx == 0 else 0,
                )
                if box.get("walkable"):proxy_box["walkable"]=True
                plan["objects"].append(proxy_box)
                prior.append(layout_check.Box.read(proxy_box))
            if meta.get("issues"):
                audit.append([objid, "model quality", meta["issues"]])
            continue
        if kind == "tree":
            kind = o["kind"] = "garden"
        features = art_direction.directions(art, o, brief)
        if kind=="section" and "surfaces" in brief:features["surfaces"]=brief["surfaces"]
        scale = clearance.positive(o["scale"])
        auto = "scatter" in o
        limits = brief["scatter"][o["scatter"]] if auto else {}
        near = min(
            (
                math.hypot(c["eye"][0] - o["x"], c["eye"][2] - o["z"])
                for c in brief.get("views", [])
                if c.get("player", True)
            ),
            default=0,
        )
        far = o.get(
            "far",
            near > brief.get("lodDistance", 85)
            and not o.get("protected")
            or (auto and count > budget * 0.85),
        )
        if (
            quality == "high"
            and "far" not in o
            and not auto
            and brief.get("profile") != "low_mobile"
            and kind not in shrubs.KINDS | WINDOWS | {"window", "building"}
        ):
            far = False
        far=surface_depth.select(o,brief,observers,mode,far)
        if kind in doors.KINDS | lamps.KINDS | shrine.KINDS | environment.KINDS or kind == "wall":
            tier=quality if quality!="auto" else features.get("props","high")
            if tier not in visual_quality.FLAT and (far or brief.get("profile")=="low_mobile"):tier="far" if far else "medium"
            o["_tier"]=tier
            if kind in lamps.KINDS:
                o.setdefault("theme",brief.get("concept",""))
                o["fixture"]=lamps.choose(o,o["theme"])
        if kind in shrubs.KINDS or kind in WINDOWS or kind in ("building", "window"):
            tier = quality
            if tier == "auto":
                if kind in shrubs.KINDS:
                    tier = (
                        "low"
                        if features["trees"] in ("rounded", "stud", "faceted")
                        else ("medium" if features["trees"] == "painted" else "high")
                    )
                else:
                    tier = (
                        "low"
                        if features["windows"] in ("flat", "block")
                        else ("medium" if features["windows"] == "simple" else "high")
                    )
            if tier not in visual_quality.FLAT:
                if far:
                    tier = "far"
                elif brief.get("profile") == "low_mobile":
                    tier = "medium"
                elif tier == "high" and o.get("hero"):
                    tier = "hero"
            o["_tier"] = tier
            if kind in shrubs.KINDS:
                o.setdefault("theme", brief.get("biome", "") + " " + brief.get("concept", ""))
                o.setdefault("season", brief.get("season", ""))
                o.setdefault("species", shrubs.choose(o, f["mood"]))
            else:
                o["window"] = {**brief.get("window", {}), **o.get("window", {})}
                if re.search(
                    r"\b(?:arched|round[- ]headed|semicircular) windows?\b",
                    brief.get("concept", ""),
                    re.I,
                ):
                    o["window"].setdefault("shape", "arch")
                if "use" not in o["window"] and not o.get("interior"):
                    text = str(o.get("use", o.get("theme", brief.get("concept", "")))).casefold()
                    for word in (
                        "office",
                        "horror",
                        "abandoned",
                        "japanese",
                        "victorian",
                        "palace",
                        "gothic",
                        "hotel",
                        "warehouse",
                        "laboratory",
                        "modern",
                    ):
                        if word in text:
                            o["window"]["use"] = word
                            break
                if "finish" not in o["window"]:
                    if o["window"].get("use") in ("horror", "abandoned"):
                        o["window"]["finish"] = "dirty"
                    elif brief.get("weather") == "rain":
                        o["window"]["finish"] = "rain"
                if tier == "low" and kind == "building":
                    o["flatFacade"] = True
                o.setdefault("night", f["mood"] == "night" or brief.get("time") == "night")
        x0, z0 = o["x"], o["z"]
        can = (
            o.get("repair", False)
            and not o.get("protected")
            and kind not in ("building", "meadow", "tuft")
        )
        if auto and count >= budget:
            log.append([objid, "culled at budget"])
            continue
        accepted = False
        for attempt in range(21 if can else 1):
            if attempt and auto:
                a, b, c, d = limits["bounds"]
                o["x"], o["z"] = rng.uniform(a, c), rng.uniform(b, d)
            elif attempt:
                o["x"], o["z"] = transform(x0, z0, attempt * 137.51, 2 * math.sqrt(attempt), 0)
            x, z = o["x"], o["z"]
            on = land.floor(x, z)
            if suspended and not auto and not o.get("mounted") and not land.region.covers(sh.Point(x,z)):
                raise ValueError(objid+" has no island support")
            if auto:
                if land.blocked.distance(sh.Point(x, z)) < limits.get(
                    "buffer", 1
                ) or not land.region.contains(sh.Point(x, z)):
                    continue
                if "nearWater" in limits and (
                    land.wet.is_empty or land.wet.distance(sh.Point(x, z)) > limits["nearWater"]
                ):
                    continue
                if math.hypot(
                    land.height(x + 1, z) - land.height(x, z), land.height(x, z + 1) - land.height(x, z)
                ) > limits.get("maxSlope", 0.48):
                    continue
            if "y" not in o or can:
                o["y"] = on
            if o.get("interior") and o["interior"].get("access") != "facade":
                o["y"] = o["y"] + 0.085
            recipe = {
                k: v
                for k, v in o.items()
                if k
                not in (
                    "id",
                    "x",
                    "y",
                    "z",
                    "yaw",
                    "road",
                    "distance",
                    "offset",
                    "zone",
                    "protected",
                    "repair",
                    "scatter",
                    "anchor",
                    "faceRoad",
                )
            }
            if kind == "hedge":
                recipe.update(x=x, z=z, y=o["y"], yaw=o["yaw"])
            if kind in ("meadow", "tuft"):
                recipe.update(x=x, z=z)
            if kind not in ("hedge", "arch", "building", "wall", "meadow", "tuft", *shrine.KINDS):
                recipe.pop("scale", None)
            if kind=="form":
                import fabricate
                level=fabricate.LEVEL.get(features.get("props"),2)
                recipe["builtLevel"]=max(1,level-int(far))
            if quality=="high" and not stud and (kind in TREES or kind in rock_forms.KINDS or rock_forms.is_stack(o)):
                recipe.update(x=x,z=z,y=o["y"],yaw=o["yaw"],scale=scale)
            recipe.update(far=far, features=features)
            key = (
                kind + "_" + hashlib.sha256(json.dumps(recipe, sort_keys=True).encode()).hexdigest()[:10]
            )
            if key not in cache:
                cache[key] = make_piece(o, features, need, land, far)
                if kind=="building" and not stud:
                    surface_depth.floors(cache[key],o)
                if not far and brief.get("profile")!="low_mobile" and brief.get("surfaceDetail") is not False:
                    surface_depth.accents(cache[key],o,mode)
                if quality=="high" and not stud:rock_forms.fit(cache[key],o,land)
                environment.age(cache[key],o.get("patina",0),o.get("_tier",quality),o.get("seed",7))
            kit = cache[key]
            cost = sum(map(len, kit.groups.values()))
            boxes = proxy(o, kit, cost, need)
            trial = [layout_check.Box.read(v) for v in boxes]
            if can and (
                any(a.intersects(b) for a in trial for b in prior)
                or any(
                    (b.solid or kind in shrubs.KINDS) and b.covers(p, q, max(need[0],route.get("width",0)), max(need[1],route.get("height",0)))
                    for b in trial
                    for route in plan["routes"]
                    if route["kind"] != "sight"
                    for p, q in zip(route["points"], route["points"][1:])
                )
                or any(
                    b.covers(p, q, route.get("width", 0), route.get("height", 0))
                    for b in trial
                    for route in plan["routes"]
                    if route["kind"] == "sight"
                    for p, q in zip(route["points"], route["points"][1:])
                )
            ):
                continue
            if auto and cost + count > budget:
                break
            if not o.get("mounted") and kind not in (
                "bridge",
                "woodBridge",
                "ivy",
                "vine",
                "flowers",
                "meadow",
                "tuft",
                "petals",
            ):
                r = scale * min(1.6, 0.35 if kind in TREES else 0.7)
                supports = [
                    land.floor(x + dx, z + dz) for dx, dz in ((0, 0), (r, r), (r, -r), (-r, r), (-r, -r))
                ]
                if can and max(supports) - min(supports) > 0.4:
                    continue
                if abs(o["y"] - on) > 0.4 or max(supports) - min(supports) > 0.8:
                    audit.append([objid, "inspect support", supports])
            if kind=="cosmic" and objid in automatic_ids:
                def occupied():
                    return any(a.intersects(b) for a in trial for b in prior) or any(
                        a.covers(p,q,need[0],need[1]) for a in trial
                        for route in plan["routes"] for p,q in zip(route["points"],route["points"][1:])
                    )
                if o.get("solid") and suspended and occupied():
                    islands=cosmos["islands"]
                    cx,cy,cz,rad=islands[cosmos.get("landmarkIsland",-1)]
                    for i in range(16):
                        x=o["x"]=cx+rad*.49*math.cos(i*math.pi/8)
                        z=o["z"]=cz+rad*.49*math.sin(i*math.pi/8)
                        boxes=proxy(o,kit,cost,need)
                        trial=[layout_check.Box.read(v) for v in boxes]
                        if not occupied():
                            log.append([objid,"moved landmark away from a route or structure"])
                            break
                if occupied():
                    log.append([objid,"omitted celestial detail to preserve clear space"])
                    accepted=True
                    break
            if kind=="cosmic" and suspended and (not o.get("mounted") or o.get("solid")):
                for box in boxes:
                    if not box["id"].endswith("_lintel"):
                        bx,by,bz=box["base"]
                        if not land.region.covers(sh.Point(bx,bz)):
                            audit.append([objid,"unsupported over void"])
                        else:
                            box["supportY"]=[land.floor(bx,bz)]
            count += register(key, kit, kind, features, recipe)
            door_data.extend(entrances.collect(o,kit,boxes))
            for light in getattr(kit,"lights",[]):
                fixture_data.append(dict(light,owner=objid,at=entrances.rotate(light["at"],[x,o["y"],z],o["yaw"],scale),range=light['range']*scale,power=light['power']*scale**2))
            for u, v, w in getattr(kit, "windowLights", []):
                lx, lz = transform(x, z, o["yaw"], u * scale, w * scale)
                window_lights.append(
                    dict(
                        at=[lx, o["y"] + v * scale, lz],
                        power=38,
                        brightness=1.1,
                        range=7 * scale,
                        color=[1, 0.68, 0.38],
                    )
                )
            if attempt:
                log.append([objid, "moved", [x0, z0], [x, z]])
            records.append(
                dict(
                    id=objid,
                    base=[x, o["y"], z],
                    yaw=o["yaw"],
                    asset=key,
                    scale=scale,
                    zone=o.get("zone", ""),
                    far=far,
                )
            )
            if hasattr(kit, "indoor"):
                import copy

                p = copy.deepcopy(kit.indoor)
                W, H, D = p["size"]
                c = p["brief"]

                def world(pt):
                    a, b = transform(x, z, o["yaw"], (pt[0] - W / 2) * scale, pt[2] * scale)
                    return [a, o["y"] + pt[1] * scale, b]

                for portal in p["portals"]:
                    portal["world"] = world([portal["x"], H * portal["level"], portal["z"]])
                p["views"] = brief["views"]
                p["referenceNotes"] = brief.get("interiorReferences", [])
                p.update(id=objid, origin=world([0, 0, 0]), yaw=o["yaw"], scale=scale)
                p["lights"] = [
                    dict(t, at=world(t["at"]), power=t["power"] * scale**2) for t in p["lamps"]
                ]
                p["worldRoutes"] = [
                    dict(
                        t,
                        id=objid + "_" + t["id"],
                        points=[world(pt) for pt in t["points"]],
                        length=t["length"] * scale,
                    )
                    for t in p.get("routes", [])
                ]
                p["worldSight"] = [[world(a), world(b)] for a, b in p.get("sightTests", [])]
                for pad in p["pads"]:
                    pad["world"] = world([pad["x"], 0, pad["z"]])
                    pad["lookAt"] = world([pad["x"], 0, pad["z"] - 1])
                for route in p["worldRoutes"]:
                    route["seconds"] = route["length"] / clearance.positive(c.get("walkSpeed", 16))
                for s in p["stations"]:
                    n = s["asset"]
                    seed = s.get("seed", c["seed"])
                    item = kit.assets[(n, seed)]
                    source = dict(
                        asset=n,
                        seed=seed,
                        style=c["style"],
                        state=c["state"],
                        simple=c["simple"]
                        or far
                        or features["architecture"] == "low"
                        or quality == "medium",
                        materials=o.get("materials", {}),
                        features=features,
                    )
                    ref = (
                        n
                        + "_"
                        + hashlib.sha256(json.dumps(source, sort_keys=True).encode()).hexdigest()[:10]
                    )
                    sid = ident(objid + "_" + s["id"])
                    if sid in used:
                        raise ValueError("duplicate furniture id " + sid)
                    used.add(sid)
                    cost = register(ref, item, "furnishing", features, source)
                    s.update(model=ref, triangles=cost, instance=sid)
                    count += cost
                    boxes[0]["triangles"] += cost
                    records.append(
                        dict(
                            id=sid,
                            asset=ref,
                            base=world([s["x"], s["level"] * H, s["z"]]),
                            yaw=o["yaw"] + s["yaw"],
                            scale=scale,
                            zone=objid + "_" + s["room"],
                            far=far,
                        )
                    )
                interiors.append(p)
            plan["objects"].extend(boxes)
            prior.extend(trial)
            accepted = True
            break
        if not accepted:
            if not auto and not o.get("optional", False):
                raise ValueError("cannot relocate required object " + objid + " without collision")
            log.append([objid, "omitted after checks"])
    grass_report=grass.build(brief,land,specs,records,catalog,assets,register,f,used,out,bank)
    count+=grass_report["triangles"]
    if (
        not plan["objects"]
        and quality != "auto"
        and (
            grass_report["triangles"] or any(row[1] == "grass replaced by green ground" for row in log)
            or any(o["kind"] in ("meadow", "tuft") for o in specs)
        )
    ):
        lo, hi = bounds(landscape)
        plan["objects"].append(
            dict(
                id="LandscapeSurface",
                base=[(lo[0] + hi[0]) / 2, lo[1], (lo[2] + hi[2]) / 2],
                size=[hi[0] - lo[0], max(0.001, hi[1] - lo[1]), hi[2] - lo[2]],
                solid=False,
                visible=False,
                triangles=landscapeCost,
            )
        )
    if not plan["objects"] and cosmos:
        plan["objects"].append(dict(id="SurfaceStudy",base=[0,0,0],size=[1,.01,1],solid=False,visible=False,triangles=landscapeCost))
    if not plan["objects"]:
        raise ValueError("provide at least one physical landmark")
    # Allocate non-obstacle triangles to the cost report without blocking sight or walking.
    report = layout_check.check(plan)
    report["grass"]=grass_report
    report["doorTravel"]=entrances.check(door_data,plan,need)
    report["issues"].extend(report["doorTravel"])
    if interiors:
        write(out / "interior-plan.json", dict(version=1, buildings=interiors))
        report["interiors"] = [
            dict(
                id=p["id"],
                rooms=len(p["rooms"]),
                stations=len(p["stations"]),
                routes=len(p["worldRoutes"]),
                sight=len(p["worldSight"]),
                roster=[r["id"] for r in profiles["characters"]],
            )
            for p in interiors
        ]
        report["indoorOnly"] = brief.get("indoorOnly", False)
    report["placedTriangles"] = count
    report["uniqueTriangles"] = sum(r["triangles"] for r in catalog.values())
    report["repairs"] = log
    report["supportWarnings"] = audit
    if count > budget and report["knownTriangles"] <= budget:
        report["issues"].append(["over_budget", count, budget])
    report["clearance"]["floorCoverage"] = "route check pending"
    lighting = {
        "bright": [2.8, 50, 32],
        "soft": [2.1, 36, 42],
        "dusk": [1.6, 16, 100],
        "warm": [2.4, 23, 55],
        "natural": [3.1, 42, 45],
    }[f["light"]]
    look = dict(
        sun=lighting[0], altitude=lighting[1], azimuth=lighting[2], sky=[0.61, 0.76, 0.96], ambient=0.79
    )
    if f["mood"] == "evil":
        look.update(
            sky=[0.015, 0.033, 0.073],
            ambient=0.28,
            sun=0.74,
            sunColor=[0.36, 0.65, 1],
            altitude=16,
            exposure=0.25,
            lampPower=390,
        )
    elif f["mood"] == "night" or brief.get("time") == "night":
        look.update(
            sky=[0.034, 0.055, 0.13],
            ambient=0.26,
            sun=0.42,
            sunColor=[0.56, 0.68, 1],
            altitude=23,
            lampPower=260,
        )
    elif f["mood"] == "twilight":
        look.update(
            sky=[0.13, 0.17, 0.34],
            ambient=0.61,
            sun=1.46,
            sunColor=[1, 0.57, 0.4],
            altitude=17,
            lampPower=310,
        )
    look.update(brief.get("lighting", {}))
    if interiors:
        look["localLights"] = look.get("localLights", []) + [v for p in interiors for v in p["lights"]]
        lights = performance.profile(brief.get("profile", "desktop"))["lights"]
        look["localLights"] = look["localLights"][:lights]
    sky.settings(visual_quality.sky_options(brief, art, look), art, look)
    import daylight
    daylight.apply(brief,art,look)
    if cosmos:
        report["galaxy"]=galaxy.export(brief,look,out)
        if cosmos.get("motion") and cosmos["scope"]=="world" and galaxy.level(brief)>1:
            tracks={}
            for rec in records:
                meta=catalog[rec["asset"]]
                src=meta["recipe"]
                if meta["kind"]!="cosmic" or src.get("solid"):continue
                design=src["design"]
                if design not in (*galaxy_geo.PLANETS,"asteroid"):continue
                tracks[rec["id"]]=dict(center=rec["base"],speed=.07 if design=="asteroid" else .013,drift=.45 if design=="asteroid" else 0)
                if len(tracks)>=8:break
            look["galaxy"]["motion"]=tracks
    else:
        sky.export(look, maps)
    if window_lights:
        look["localLights"] = (look.get("localLights", []) + window_lights)[
            : performance.profile(brief.get("profile", "desktop"))["lights"]
        ]
    if fixture_data:
        cap=performance.profile(brief.get("profile","desktop"))["lights"]
        look["localLights"]=sorted(look.get("localLights",[])+fixture_data,key=lambda l:-l.get('priority',1))[:cap]
    bindings = {
        row["id"] + "__" + name: tile
        for row in records
        for name, tile in catalog[row["asset"]].get("finishes", {}).items()
    }
    write(
        out / "surfaces.json",
        dict(
            nodes=bindings,
            maps={
                tile: {
                    k: f"materials/{tile}_{k}.png" for k in ("color", "normal", "roughness", "metalness")
                }
                for tile in sorted(set(bindings.values()))
            },
        ),
    )
    scene = dict(
        doors=door_data, fixtures=fixture_data,
        surfaces=bindings,
        art=art,
        profile=brief.get("profile", "desktop"),
        limits=performance.profile(brief.get("profile", "desktop")),
        catalog=catalog,
        instances=records,
        views=brief["views"],
        lighting=look,
        water=brief.get("water", []), hydrology=getattr(land,"hydrology",{}),
        curtainMotion=bool(brief.get("curtainMotion", False)),
        weather=brief.get("weather", "clear"),
        routes=plan["routes"],
        profiles=profiles,
    )
    if interiors:
        scene["interiors"] = [
            dict(
                id=p["id"],
                routes=p["worldRoutes"],
                sight=p["worldSight"],
                pads=p["pads"],
                portals=p["portals"],
                brief=p["brief"],
            )
            for p in interiors
        ]
    if "zone" in brief:
        scene["course"]=brief["course"]
        write(out/"course.json",scene["course"])
    if "animals" in brief:
        import rigged_animals
        scene["animals"] = rigged_animals.placements(brief, land)
    write(out / "manifest.json", scene)
    write(out / "plan.json", plan)
    write(out / "blueprint.json", brief)
    (out / "World.glb").write_bytes(materials.combine(assets, records))
    if grass_report["active"]:grass.verify_world(out,grass_report)
    report["issues"].extend([["grass", e] for e in grass_report["issues"]])
    write(out/"report.json",report)
    import binding_proof as registry
    registry.evidence(out,brief,mode,[r for entry in catalog.values() for r in entry['surfaceBindings']],
                      [out/'World.glb',*out.glob('*.json'),*assets.glob('*.glb'),*maps.glob('*.png')])
    return scene, report, land
