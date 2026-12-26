"""Offline navigation audit. Test requested lines and separately search for detours on the final terrain."""

from __future__ import annotations

import heapq
import math

import shapely as sh
from landscape import footprint
from layout_check import Box


def navigation(report, plan, ground, brief):
    cfg = brief.get("navigation", {})
    grid = float(cfg.get("grid", 2))
    if grid <= 0:
        raise ValueError("navigation.grid must be positive")
    walk = [r for r in plan["routes"] if r["kind"] == "walk"]
    boxes = [Box.read(o) for o in plan["objects"] if o.get("solid", True)]
    decks={o["id"] for o in plan["objects"] if o.get("walkable")}
    surfaces = []
    for b in boxes:
        if b.name in decks or b.name.endswith("_deck") or (b.size[1] < 0.6 and b.size[0] > 3 and b.size[2] > 3):
            surfaces.append(
                (
                    footprint(
                        *b.base[::2],
                        math.degrees(math.atan2(-b.axes[0][1], b.axes[0][0])),
                        b.size[0],
                        b.size[2],
                    ),
                    b.base[1] + b.size[1],
                )
            )

    def levels(x, z):
        p = sh.Point(x, z)
        if not ground.region.covers(p):
            return []
        floors = [y for area, y in surfaces if area.covers(p)]
        if not ground.wet.contains(p):
            floors.append(ground.floor(x,z))
        return sorted(set(floors))

    def support(x,z,y):
        return min(levels(x,z),key=lambda value:abs(y-value),default=None)

    def segment(a, b):
        n = max(1, math.ceil(math.dist(a, b) / min(1, grid / 2)))
        for i in range(n + 1):
            yield tuple(x + (y - x) * i / n for x, y in zip(a, b))

    floor_hits = []
    for route in walk:
        for i, (a, b) in enumerate(zip(route["points"], route["points"][1:])):
            last = None
            for x, y, z in segment(a, b):
                level = support(x, z, y)
                if (
                    level is None
                    or abs(level - y) > cfg.get("floorTolerance", 0.64)
                    or (last is not None and abs(level - last) > cfg.get("step", 0.85))
                ):
                    floor_hits.append([route["id"], i, [x, y, z], level])
                    break
                last = level
    report["clearance"]["floorCoverage"] = dict(checked=len(walk), issues=floor_hits)
    if floor_hits:
        report["issues"].extend([["floor", *row] for row in floor_hits])
        report["clearance"]["verifiedAll"] = False
        report["clearance"]["passed"] = False
    result = []
    for person in report["clearance"]["characters"]:
        w, h = person["requiredWidth"], person["requiredHeight"]

        def clear(a, b):
            return not any(o.covers(a, b, w, h) for o in boxes)

        def solve(src, dst):
            start=(0,0,src[1])
            q = [(math.dist(src, dst), 0, start)]
            cost = {start:0}
            prev = {}
            world = {start:tuple(src)}
            while q and len(cost) < cfg.get("maxNodes", 5500):
                _, g, site = heapq.heappop(q)
                if g > cost[site]:
                    continue
                p = world[site]
                if math.dist(p, dst) < grid * 1.51 and clear(p, dst) and traversable(p, dst):
                    path = [dst, p]
                    while site in prev:
                        site = prev[site]
                        path.append(world[site])
                    return list(reversed(path))
                for dx, dz in [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1), (-1, 1), (1, -1)]:
                    nb = site[0] + dx, site[1] + dz
                    x = src[0] + nb[0] * grid
                    z = src[2] + nb[1] * grid
                    for y in levels(x,z):
                        key=(*nb,y)
                        target=(x,y,z)
                        ng=g+math.dist(p,target)
                        if ng>=cost.get(key,math.inf) or not clear(p,target) or not traversable(p,target):
                            continue
                        prev[key]=site
                        cost[key]=ng
                        world[key]=target
                        heapq.heappush(q,(ng+math.dist(target,dst),ng,key))
            return []

        def traversable(a, b):
            last = None
            for x, y, z in segment(a, b):
                floor = support(x, z, y)
                if (
                    floor is None
                    or abs(y - floor) > 0.64
                    or (last is not None and abs(floor - last) > 0.85)
                ):
                    return False
                last = floor
            return True

        for route in walk:
            line = route["points"]
            blocked = any(
                t["character"] == person["id"] and t["route"] == route["id"] and t["blockers"]
                for t in report["clearance"]["tests"]
            )
            blocked = blocked or any(hit[0] == route["id"] for hit in floor_hits)
            via = solve(line[0], line[-1]) if blocked and cfg.get("detours", True) else []
            result.append(dict(id=person["id"], route=route["id"], direct=not blocked, detour=via))
    report["navigation"] = result
    for jump in cfg.get("jumps", []):
        a, b = jump["from"], jump["to"]
        dy = b[1] - a[1]
        if math.dist(a[::2], b[::2]) > jump["range"] or dy > jump["rise"]:
            report["issues"].append(["jump", jump["id"]])
    for curve in cfg.get("turns", []):
        a, b, c = curve["points"]
        cross = abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]))
        if (
            cross
            and math.dist(a, b) * math.dist(b, c) * math.dist(c, a) / (2 * cross) < curve["minimumRadius"]
        ):
            report["issues"].append(["turn", curve["id"]])
    spawns=list(cfg.get("spawns", []))
    if plan.get("void"):
        spawns.append(dict(base=plan["void"]["spawn"],id="GalaxySpawn"))
    for s in spawns:
        p = s["base"]
        level = support(p[0],p[2],p[1])
        if (
            level is None
            or abs(level - p[1]) > cfg.get("floorTolerance", 0.64)
            or any(
                b.covers(p, p, report["clearance"]["minWidth"], report["clearance"]["minHeight"])
                for b in boxes
            )
        ):
            report["issues"].append(["spawn", s["id"]])
    for r in walk:
        if cfg.get("abreast", 1) * report["clearance"]["minWidth"] > r.get(
            "width", report["clearance"]["minWidth"]
        ):
            report["issues"].append(["capacity", r["id"]])


def indoor(report, scene, plan):
    access = report["clearance"]
    rows = [r for i in scene["interiors"] for r in i["routes"]]
    if not rows:
        return
    boxes = [Box.read(o) for o in plan["objects"] if o.get("solid", True)]
    failures = []
    for spec in scene["interiors"]:
        # Stairs have their own support profile. Sweep the body against every other solid,
        # including props placed by the rest of the map and the slab above each landing.
        solids = [
            b for b in boxes if not (b.group == spec["id"] and b.name.startswith(spec["id"] + "_step"))
        ]
        spans = {
            (tuple(a), tuple(b)): r["id"]
            for r in spec["routes"]
            for a, b in zip(r["points"], r["points"][1:])
        }
        for person in access["characters"]:
            for (a, b), rid in spans.items():
                for ob in solids:
                    if (
                        ob.group == spec["id"]
                        and ob.name.startswith(spec["id"] + "_slab")
                        and a[1] != b[1]
                    ):
                        # At the top step the foot envelope meets the next walking surface.
                        if ob.base[1] + ob.size[1] - max(a[1], b[1]) < person["requiredWidth"] * 0.36:
                            continue
                    if ob.covers(a, b, person["requiredWidth"], person["requiredHeight"]):
                        failures.append(["interiorSweep", rid, person["id"], ob.name])
        for a, b in spec["sight"]:
            if not any(ob.covers(a, b, 0, 0) for ob in solids if ob.group == spec["id"]):
                failures.append(["spawnExposure", spec["id"], a, b])
    report["issues"].extend(failures)
    was_ok = (not access["tests"] or access["passed"]) and not failures
    access["indoorRoutes"] = len(rows)
    access["floorCoverage"]["checked"] += len(rows)
    access["passed"] = was_ok and not access["floorCoverage"]["issues"]
    access["verifiedAll"] = access["passed"] and access["complete"]
    report["indoorNavigation"] = dict(
        maxLength=max(r["length"] for r in rows), routes=len(rows), studioRequired=True
    )
