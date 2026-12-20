"""Level-aware interior recipes. Coordinates measured from the front-left corner, +Z inward."""

import heapq
import random
import re
from math import ceil, dist

import furnish
import shapely as sh
from clearance import positive

VENUES = {
    "shop": ["display", "checkout", "display"],
    "bookshop": ["bookcase", "checkout", "reading"],
    "restaurant": ["kitchen", "dining", "dining"],
    "workshop": ["toolrack", "workbench", "island"],
    "garage": ["toolrack", "workbench", "trolley"],
    "clinic": ["resupply", "medical", "desk"],
    "lobby": ["locker", "checkout", "sofa"],
    "temple": ["altar", "bench", "bench"],
    "operations": ["console", "desk", "locker"],
    "library": ["bookcase", "reading", "bookcase"],
    "market": ["display", "checkout", "island"],
    "hotel": ["locker", "checkout", "sofa"],
}


def prepare(o, brief):
    c = o["interior"]
    if isinstance(c, str):
        c = {"use": c}
    else:
        c = dict(c)
    o["interior"] = c
    use = c["use"].strip().lower()
    use = {
        "tavern": "inn",
        "pub": "bar",
        "spawn room": "spawn",
        "objective hall": "objective",
        "home": "house",
    }.get(use, use)
    c["use"] = use
    if c.get("access", "playable") not in ("playable", "view", "facade"):
        raise ValueError("access must be playable, view or facade")
    if c.get("access") == "facade":
        return
    if c.get("lockedShell") and (
        "width" not in o or "depth" not in o or not all(k in c for k in ("storey", "entry", "windows"))
    ):
        raise ValueError("locked shell needs dimensions and explicit openings")
    if "permissions" in c and not isinstance(c["permissions"], dict):
        raise ValueError("permissions must map portal IDs to roles")
    if (
        not c.get("custom")
        and use not in {"inn", "bar", "house", "spawn", "objective", *VENUES}
        and not c.get("stations")
    ):
        raise ValueError("define stations for " + use)
    c.setdefault("seed", o.get("seed", brief.get("seed", 7)))
    c.setdefault(
        "style",
        "industrial"
        if use in ("spawn", "operations", "clinic", "objective", "garage")
        else "formal"
        if use in ("temple", "hotel", "lobby")
        else "timber",
    )
    if c["style"] not in furnish.PALETTE:
        raise ValueError("unknown interior palette")
    c.setdefault("state", "kept")
    c.setdefault("occupancy", 4)
    if type(c["occupancy"]) != int or c["occupancy"] < 1:
        raise ValueError("positive occupancy required")
    c["simple"] = brief.get("profile") == "low_mobile" or c.get("detail") == "low"
    f = 2 if use in ("inn", "objective") or c.get("mezzanine") else 1
    w, d = {"inn": (56, 52), "bar": (56, 52), "house": (48, 38), "objective": (64, 56)}.get(use, (56, 46))
    if "bays" in o:
        o.setdefault("width", 8 * o["bays"])
    o.setdefault("width", w)
    o.setdefault("depth", d)
    o.setdefault("floors", f)
    if (o["width"] < w or o["depth"] < d) and not c.get("custom"):
        raise ValueError(f"{use} needs {w} x {d} studs or an explicit compact custom plan")
    if o["floors"] != f:
        raise ValueError("floor count conflicts with interior recipe")
    if c.get("lockedShell") and not c.get("custom"):
        raise ValueError("trace protected shell into custom bounds and openings first")
    if c.get("custom") and ("rooms" not in c or not c["rooms"]):
        raise ValueError("trace rooms for custom plan")
    if c.get("custom") and use in ("inn", "spawn", "objective"):
        raise ValueError(
            "use a custom venue name for manual layouts, protected presets need their own geometry"
        )
    if c.get("custom") and f != 1:
        raise ValueError("custom shell accepts a single floor")
    if c.get("mezzanine") and use in ("bar", "house", "spawn"):
        raise ValueError("use inn or a gallery venue")
    if c.get("access") == "view" and use in ("spawn", "objective"):
        raise ValueError("gameplay spaces must be playable")
    if c.get("state") not in ("kept", "busy", "abandoned"):
        raise ValueError("unknown interior state")


def rect(x, z, w, d):
    return sh.box(x - w / 2, z - d / 2, x + w / 2, z + d / 2)


def poly(b):
    return sh.box(*b)


def plan(o, need):
    c = o["interior"]
    use = c["use"]
    W = o["width"]
    D = o["depth"]
    F = o["floors"]
    S = positive(o.get("scale", 1))
    A, B = [v / S for v in need]
    door = max(7, A + 1)
    H = positive(c.get("storey", max(14, ceil(B + 4))))
    if H < max(12, B + 3):
        raise ValueError("insufficient ceiling clearance")
    p = dict(
        version=1,
        brief=c,
        size=[W, H, D],
        levels=[],
        rooms=[],
        walls=[],
        portals=[],
        stairs=[],
        stations=[],
        targets=[],
        lamps=[],
        pads=[],
        windows=[],
        views=[],
        reserves=[],
        rejected=[],
    )
    rooms = p["rooms"]
    stairs = p["stairs"]
    walls = p["walls"]
    targets = p["targets"]

    def room(i, r, x, z, l=0, access="public"):
        rooms.append(dict(id=i, bounds=r, level=l, access=access))
        target(i, x, z, l)

    def target(i, x, z, l=0):
        targets.append(dict(id=i, level=l, x=x, z=z))

    def wall(i, x, z, end, along="x", cuts=(), l=0, outer=False):
        a = x if along == "x" else z
        if end <= a:
            raise ValueError("invalid wall " + i)
        w = dict(id=i, x=x, z=z, end=end, axis=along, level=l, outer=outer, gaps=[])
        walls.append(w)
        for row in cuts:
            name, at, *rest = row
            width = rest[0] if rest else door
            if width < A + 0.51 or at - width / 2 < a + 0.5 or at + width / 2 > end - 0.5:
                raise ValueError("opening too tight " + name)
            x1, z1 = (at, z) if along == "x" else (x, at)
            gap = dict(id=name, at=at, width=width, kind="door", height=max(9, B + 0.25), bottom=0)
            if name in c.get("closed", []) or (outer and c.get("access") == "view"):
                gap["kind"] = "closed"
            w["gaps"].append(gap)
            p["portals"].append(
                dict(
                    gap,
                    x=x1,
                    z=z1,
                    level=l,
                    wall=i,
                    exterior=outer,
                    permission=c.get("permissions", {}).get(
                        name,
                        "staff"
                        if name in ("delivery", "service")
                        else "friendly"
                        if use == "spawn"
                        else "public",
                    ),
                )
            )
            if gap["kind"] == "door":
                off = A / 2 + 0.9
                target(
                    name,
                    x1 + (off if x == 0 else -off) if outer and along == "z" else x1,
                    z1 + (off if z == 0 else -off) if outer and along == "x" else z1,
                    l,
                )
                p["reserves"].append(
                    dict(
                        id=name,
                        level=l,
                        bounds=list(
                            rect(
                                x1,
                                z1,
                                width - 0.48 if along == "x" else A + 2,
                                width - 0.48 if along == "z" else A + 2,
                            ).bounds
                        ),
                    )
                )

    pending = []

    def station(i, n, x, z, yaw=0, l=0, optional=False, **kw):
        pending.append(dict(id=i, asset=n, x=x, z=z, yaw=yaw, level=l, optional=optional, **kw))

    entry = [["entry", W / 2]]
    rear = []
    start = 9
    stop = 36
    if use == "spawn" and any(c.get(k) for k in ("windows", "west", "east", "rear", "entry")):
        raise ValueError("protected spawn requires its two shielded openings")
    if use == "spawn":
        entry = [["left", 10, 10], ["right", W - 10, 10]]
    if use == "objective":
        entry = [["attack", W / 2, 12]]
        rear = [["defend", W / 2, 12]]
    if use in ("inn", "bar"):
        rear = [["delivery", W - 7.5]]
    if use == "house":
        entry = [["entry", W - 24]]
    entry = c.get("entry", entry)
    rear = c.get("rear", rear)
    for l in range(F):
        prefix = f"L{l}"
        wall(prefix + "front", 0, 0, W, "x", entry if not l else [], l, True)
        wall(prefix + "back", 0, D, W, "x", rear if not l else [], l, True)
        wall(prefix + "west", 0, 0, D, "z", c.get("west", []) if not l else [], l, True)
        wall(prefix + "east", W, 0, D, "z", c.get("east", []) if not l else [], l, True)
        floors = [[0, 0, W, D]]
        if l:
            floors = [[0, stop, W, D]]
            if use == "inn":
                floors.extend([[10, 0, W, stop], [0, 0, 10, start]])
            for j, x in enumerate([5, W - 5] if use == "objective" else [5]):
                n = ceil(H / 0.59)
                if A > 7.3 or (stop - start) / n < 0.76:
                    raise ValueError("stair width or rise/run cannot fit roster")
                stairs.append(
                    dict(
                        id="stair" + str(j),
                        x=x,
                        width=8,
                        start=start,
                        end=stop,
                        count=n,
                        rise=H / n,
                        run=(stop - start) / n,
                    )
                )
                target("foot" + str(j), x, start - 3.65)
                target("landing" + str(j), x, stop + 3.65, 1)
        p["levels"].append(dict(id=prefix, y=l * H, ceiling=(l + 1) * H - 0.5, slabs=floors))
    if c.get("custom"):
        for r in c["rooms"]:
            room(r["id"], r["bounds"], *r["point"], access=r.get("access", "public"))
        for r in c.get("partitions", []):
            wall(**r)
    elif use in ("inn", "bar"):
        room("taproom", [0, 0, W - 15, D], 27, 18)
        room("kitchen", [W - 15, 26, W, D], W - 8, D - 11, access="staff")
        wall("prep", W - 15, 26, D, "z", [["service", D - 12]])
        wall("pantry", W - 15, 26, W)
        station("deck", "bar", 25, D - 18, approach=[0, 5.6])
        station("shelves", "backbar", 25, D - 2.1)
        station("wash", "kitchen", W - 2.12, D - 13, 90)
        station("cold", "coldstore", W - 7.5, 28.2, 180, approach=[-1, 4.3])
        for j in range(5):
            station("seat" + str(j), "stool", 17 + 4 * j, D - 21.3)
        target("bartender", 25, D - 11)
        target("pickup", 37.6, D - 24)
        station("table", "dining", W - 10, 14, 90)
        station("friends", "dining", 17, 15)
        station("cellar", "display", 25, 2.1, 180, optional=True)
        if F == 2:
            room("hall", [10, 19, W, D], 23, 28, 1)
            for j in range(3):
                a = 10 + j * (W - 10) / 3
                b = 10 + (j + 1) * (W - 10) / 3
                wall("suite" + str(j), a, 0, 19, "z", [], 1)
                wall("screen" + str(j), a, 19, b, "x", [["private" + str(j), b - 5]], 1)
                room("guest" + str(j), [a, 0, b, 19], b - 4.6, 10, 1, "private")
                station("bed" + str(j), "bed", a + 4.5, 5.5, 180, 1, approach=[6, 2])
                station("storage" + str(j), "wardrobe", a + 4.2, 16.8, 0, 1, service=False)
            station("lounge", "sofa", W - 9, D - 3, 0, 1)
            station("study", "reading", W - 10, 30, 0, 1)
    elif use == "house":
        x = W - 17
        room("living", [0, 0, x, 19], 18, 10)
        room("dining", [0, 19, x, D - 7], 19, 25)
        room("cooking", [0, D - 7, x, D], 18, D - 6.5)
        wall("private", x, 0, D, "z", [["bathDoor", 10], ["bedDoor", D - 10]])
        wall("divider", x, 18, W)
        room("washroom", [x, 0, W, 18], x + 7, 10, access="private")
        room("bedroom", [x, 18, W, D], x + 6, D - 10, access="private")
        station("sofa", "sofa", 11, 5, 180)
        station("fire", "hearth", 2.1, 12, -90)
        station("meal", "dining", 10, 25)
        station("cook", "kitchen", 14, D - 2.1)
        station("sleep", "bed", W - 5, D - 5.5, approach=[-6, 0])
        station("wash", "bath", W - 8, 3, 180)
        station("clothes", "wardrobe", W - 5, 20.2, 180)
    elif use == "spawn":
        room("ready", [0, 14, W, D], W / 2, 25, access="friendly")
        room("exitHall", [0, 0, W, 14], W / 2, 7, access="friendly")
        wall("shield", 8, 13, W - 8)
        station("supply", "resupply", W / 2, D - 2.2)
        station("gear", "locker", 7, D - 2.2)
        station("intel", "console", W - 7, D - 2.2)
        for j in range(c["occupancy"]):
            x = W / 2 + ((j % 4) - 1.5) * (A + 1)
            z = 30 + (j // 4) * (A + 1)
            if z > D - 5 - A / 2:
                raise ValueError("spawn capacity exceeded")
            target("pad" + str(j), x, z)
            p["pads"].append(dict(id="pad" + str(j), x=x, z=z, facing=[0, 0, -1]))
    elif use == "objective":
        room("arena", [0, 0, W, D], W / 2, D / 2)
        room("gallery", [0, stop, W, D], W / 2, D - 8, 1)
        for j, x in enumerate([17, W - 17]):
            station("cover" + str(j), "cover", x, D / 2)
            target("flank" + str(j), x, 19)
        station("control", "console", W / 2, D - 2.2, 0, 1)
        p["reserves"].append(
            dict(id="capture", level=0, bounds=[W / 2 - 7, D / 2 - 7, W / 2 + 7, D / 2 + 7])
        )
    else:
        room("main", [0, 0, W, D], W / 2, 17)
        if F == 2:
            room("gallery", [0, stop, W, D], W / 2, D - 5, 1)
        if use in VENUES and not c.get("replace", False):
            for j, (n, (x, z, yaw)) in enumerate(
                zip(VENUES[use], [(W / 2, D - 3, 0), (W - 12, 20, 0), (16, 21, 0)])
            ):
                station("task" + str(j), n, x, z, yaw)
    if not c.get("custom") and c.get("state") == "busy":
        station("fern", "plant", W - 3, 4, optional=True)
    for item in c.get("stations", []):
        pending.append(dict({"level": 0, "yaw": 0, "optional": False}, **item))
    for item in pending:
        change = c.get("edit", {}).get(item["id"], {})
        if item.get("locked") and change:
            raise ValueError("station locked " + item["id"])
        if "id" in change:
            raise ValueError("station ID is stable")
        item.update(change)
    if set(c.get("edit", {})) - {s["id"] for s in pending}:
        raise ValueError("unknown station edit")
    if set(c.get("requiredRooms", [])) - {r["id"] for r in rooms}:
        raise ValueError("missing required room")
    if set(c.get("disabled", [])) - {r["id"] for r in stairs}:
        raise ValueError("unknown connector")
    if set(c.get("windows", {})) - {r["id"] for r in walls if r["outer"]}:
        raise ValueError("unknown window wall")
    if set(c.get("permissions", {})) - {r["id"] for r in p["portals"]}:
        raise ValueError("unknown permission portal")
    if set(c.get("closed", [])) - {r["id"] for r in p["portals"]}:
        raise ValueError("unknown door state")
    if not any(r["exterior"] and r["kind"] == "door" for r in p["portals"]) and c.get("access") != "view":
        raise ValueError("no usable entrance")
    return finish(p, pending, A, B)


def segment(w, a, b, t=0.78):
    return (
        sh.box(a, w["z"] - t / 2, b, w["z"] + t / 2)
        if w["axis"] == "x"
        else sh.box(w["x"] - t / 2, a, w["x"] + t / 2, b)
    )


def chunks(w):
    start = w[w["axis"]]
    for g in sorted(w["gaps"], key=lambda g: g["at"]):
        a = g["at"] - g["width"] / 2
        b = a + g["width"]
        if a < start + 0.39 or b > w["end"] - 0.39:
            raise ValueError("colliding openings " + w["id"])
        yield start, a, None
        yield a, b, g
        start = b
    yield start, w["end"], None


def finish(p, pending, A, B):
    W, H, D = p["size"]
    c = p["brief"]
    use = c["use"]
    F = len(p["levels"])
    rng = random.Random(c["seed"])
    floors = [sh.union_all([poly(b) for b in l["slabs"]]) for l in p["levels"]]
    walls = [[] for _ in floors]
    occupied = [[] for _ in floors]
    blocked = [[] for _ in floors]

    def obstacle(l, b):
        walls[l].append(b)
        occupied[l].append(b)
        blocked[l].append(b)

    for w in p["walls"]:
        l = w["level"]
        i = w["id"]
        if w["axis"] not in ("x", "z") or not re.fullmatch("[A-Za-z0-9_-]+", i):
            raise ValueError("bad wall")
        if not w["outer"] and not sh.box(0, 0, W, D).covers(segment(w, w[w["axis"]], w["end"], 0.01)):
            raise ValueError("partition outside")
        if w["outer"]:
            windows = c.get("windows")
            loc = (
                windows.get(i, [])
                if windows is not None
                else (
                    [8, W - 8]
                    if i.endswith("front") and use != "spawn"
                    else [12, 23]
                    if i.endswith("east") and use not in ("house", "spawn", "inn", "bar")
                    else []
                )
            )
            if windows is None and i == "L1front" and use == "inn":
                loc = [[10 + (j + 1) * (W - 10) / 3 - 4.5, 5.5, 3, 7] for j in range(3)]
            if windows is None and i == "L0west" and use == "house":
                loc = [24, 32]
            if windows is None and i == "L0east" and use == "inn":
                loc = [10, 19]
            for raw in loc:
                at, width, bottom, h = raw if isinstance(raw, list) else [raw, 6, 3, 7]
                if bottom + h >= H - 0.6 or min(width, bottom, h) <= 0:
                    raise ValueError("invalid window")
                if windows is None and any(
                    abs(g["at"] - at) < (width + g["width"]) / 2 + 1 for g in w["gaps"]
                ):
                    continue
                aperture = segment(w, at - width / 2, at + width / 2, 1.5)
                if any(
                    aperture.intersects(segment(v, v[v["axis"]], v["end"]))
                    for v in p["walls"]
                    if v != w and v["level"] == l
                ):
                    if windows is not None:
                        raise ValueError("partition crosses window")
                    continue
                g = dict(kind="window", at=at, width=width, bottom=bottom, height=h, id=i + "_" + str(at))
                w["gaps"].append(g)
                p["windows"].append(dict(g, wall=i, level=l))
        for a, b, g in chunks(w):
            if g and g["kind"] == "door":
                for a1 in (a, b):
                    obstacle(l, segment(w, a1 - 0.24, a1 + 0.24, 1.06))
            else:
                obstacle(l, segment(w, a, b, 1.02))
    for r in p["rooms"]:
        t = next(t for t in p["targets"] if t["id"] == r["id"])
        if not poly(r["bounds"]).buffer(0.001).covers(sh.Point(t["x"], t["z"])):
            raise ValueError("room target outside bounds " + r["id"])
        if not floors[r["level"]].covers(poly(r["bounds"])):
            raise ValueError("unsupported room " + r["id"])
        for other in p["rooms"]:
            if (
                other is not r
                and r["level"] == other["level"]
                and poly(r["bounds"]).intersection(poly(other["bounds"])).area > 0
            ):
                raise ValueError("overlapping room " + r["id"])
    for i in p["reserves"]:
        occupied[i["level"]].append(poly(i["bounds"]))
    for pad in p["pads"]:
        occupied[0].append(rect(pad["x"], pad["z"], A, A))
    for stair in p["stairs"]:
        x = stair["x"]
        obstacle(0, sh.box(x - 4.28, stair["start"], x + 4.28, stair["end"]))
        for l, z in [(0, stair["start"] - 3.65), (1, stair["end"] + 3.65)]:
            occupied[l].append(rect(x, z, 8, 7.3))
    if F == 2:
        rails = [[9.7, 9, 10, 36], [0.4, 8.75, 10, 9]] if use == "inn" else []
        if use != "inn":
            rails.append([9.42, 36, W - 9.42 if use == "objective" else W - 0.4, 36.34])
        p["rails"] = rails
        for b in rails:
            obstacle(1, poly(b).buffer(0.14, join_style=2))

    for key in ("rooms", "portals", "walls", "targets"):
        ids = [r["id"] for r in p[key]]
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate " + key)
    if len({s["id"] for s in pending}) != len(pending):
        raise ValueError("duplicate station")
    for s in sorted(pending, key=lambda s: s["optional"]):
        i = s["id"]
        l = s["level"]
        n = s["asset"]
        if not re.fullmatch("[A-Za-z0-9_-]+", i) or n not in furnish.SIZE or l not in range(F):
            raise ValueError("bad station " + str(i))
        if s["optional"] and c["simple"]:
            continue
        opts = [[s["x"], s["z"], s["yaw"]]]
        if not s.get("locked"):
            opts.extend(s.get("alternatives", []))
        feasible = []
        for x, z, yaw in opts:
            if yaw % 90:
                raise ValueError("axis-aligned station rotation required")
            w, h, d = furnish.SIZE[n]
            if yaw % 180:
                w, d = d, w
            area = rect(x, z, w, d)
            if (
                not floors[l].covers(area)
                or h > H - 1
                or any(area.intersection(b).area > 0.00001 for b in occupied[l])
            ):
                continue
            if any(
                win["level"] == l
                and h > win["bottom"]
                and area.intersects(
                    segment(
                        next(v for v in p["walls"] if v["id"] == win["wall"]),
                        win["at"] - win["width"] / 2,
                        win["at"] + win["width"] / 2,
                        1.7,
                    )
                )
                for win in p["windows"]
            ):
                continue
            dx, _, dz = furnish.spin((0, 0, -(furnish.SIZE[n][2] / 2 + A / 2 + 0.18)), yaw)
            if "approach" in s:
                dx, dz = s["approach"]
            ax, az = x + dx, z + dz
            access = rect(ax, az, A, A)
            if s.get("service", n not in ("plant", "stool", "cover", "bench", "trolley")):
                if (
                    not floors[l].covers(access)
                    or area.intersection(access).area > 0.00001
                    or any(access.intersection(b).area > 0.00001 for b in blocked[l])
                ):
                    continue
            else:
                access = None
            score = dist([x, z], [s["x"], s["z"]]) + rng.random() * 0.001
            feasible.append((score, x, z, yaw, area, access, ax, az))
        if not feasible:
            if s["optional"]:
                p["rejected"].append(i)
                continue
            raise ValueError("no supported fit or free approach for " + i)
        _, x, z, yaw, area, access, ax, az = min(feasible, key=lambda a: a[0])
        s.update(
            x=x,
            z=z,
            yaw=yaw,
            bounds=list(area.bounds),
            anchor="floor",
            room=next(
                (
                    r["id"]
                    for r in p["rooms"]
                    if r["level"] == l and poly(r["bounds"]).covers(area.centroid)
                ),
                "circulation",
            ),
        )
        if access is not None:
            p["targets"].append(dict(id="use_" + i, x=ax, z=az, level=l))
            s["useArea"] = list(access.bounds)
            occupied[l].append(access)
        occupied[l].append(area)
        blocked[l].append(area)
        p["stations"].append(s)
    if c.get("access") != "view":
        if c["occupancy"] * A**2 > sum(
            f.difference(sh.union_all(b)).area for f, b in zip(floors, blocked)
        ):
            raise ValueError("insufficient standing area for occupancy")
        validate(p, floors, blocked, walls, A, B)
    return p


def validate(p, floors, blocked, walls, A, B):
    c = p["brief"]
    W, H, D = p["size"]
    r = A / 2
    free = [
        f.buffer(-r, join_style=2).difference(sh.union_all([b.buffer(r, join_style=2) for b in obs]))
        for f, obs in zip(floors, blocked)
    ]
    targets = p["targets"]
    nodes = {t["id"]: (t["level"], t["x"], t["z"]) for t in targets}
    if len(nodes) != len(targets):
        raise ValueError("duplicate target")
    for name, (l, x, z) in nodes.items():
        if not free[l].covers(sh.Point(x, z)):
            raise ValueError(f"blocked {name} on level {l} at {x},{z} for width {A}")
    for l, f in enumerate(free):
        for piece in sh.get_parts(f):
            for ring in [piece.exterior, *piece.interiors]:
                for x, z in ring.coords[:-1]:
                    nodes["#" + str(len(nodes))] = (l, x, z)
    graph = {a: {} for a in nodes}
    for f in free:
        sh.prepare(f)
    for i, (a, (l, x, z)) in enumerate(nodes.items()):
        for b, (m, u, v) in list(nodes.items())[:i]:
            if l == m and ((x, z) == (u, v) or free[l].covers(sh.LineString([(x, z), (u, v)]))):
                graph[a][b] = graph[b][a] = dist((x, z), (u, v))
    for j, s in enumerate(p["stairs"]):
        if s["id"] in c.get("disabled", []):
            continue
        a = "foot" + str(j)
        b = "landing" + str(j)
        graph[a][b] = graph[b][a] = dist((s["start"], 0), (s["end"], H)) + 7.3
    sources = [q["id"] for q in p["portals"] if q["exterior"] and q["kind"] == "door"]
    paths = []
    for start in sources:
        costs = {start: 0}
        prev = {}
        Q = [(0, start)]
        while Q:
            d, a = heapq.heappop(Q)
            if d != costs[a]:
                continue
            for b, v in graph[a].items():
                if d + v < costs.get(b, 1e20):
                    costs[b] = d + v
                    prev[b] = a
                    heapq.heappush(Q, (d + v, b))
        for t in targets:
            end = t["id"]
            if end == start:
                continue
            if end not in costs:
                raise ValueError(f"unreachable {start} to {end}")
            cur = end
            ids = [cur]
            while cur != start:
                cur = prev[cur]
                ids.append(cur)
            points = []
            via = []
            for i, key in enumerate(ids):
                l, x, z = nodes[key]
                if i and nodes[ids[i - 1]][0] != l:
                    s = next(s for s in p["stairs"] if s["x"] == x)
                    via.append(s["id"])
                    steps = [
                        [x, (j + 1) * s["rise"], s["start"] + (j + 0.5) * s["run"]]
                        for j in range(s["count"])
                    ]
                    points.extend(steps if l else reversed(steps))
                points.append([x, l * H, z])
            paths.append(
                dict(id=start + "_" + end, points=points[::-1], via=via, length=round(costs[end], 3))
            )
    p["routes"] = paths
    p["connections"] = []
    for q in p["portals"]:
        w = next(w for w in p["walls"] if w["id"] == q["wall"])
        sides = []
        for sign in [-1, 1]:
            pt = sh.Point(
                q["x"] + (sign if w["axis"] == "z" else 0), q["z"] + (sign if w["axis"] == "x" else 0)
            )
            sides.append(
                next(
                    (
                        r["id"]
                        for r in p["rooms"]
                        if r["level"] == q["level"] and poly(r["bounds"]).covers(pt)
                    ),
                    "outside" if not floors[q["level"]].covers(pt) else "circulation",
                )
            )
        p["connections"].append(
            dict(portal=q["id"], sides=sides, permission=q["permission"], open=q["kind"] == "door")
        )
    for stair in p["stairs"]:
        p["connections"].append(
            dict(connector=stair["id"], levels=[0, 1], open=stair["id"] not in c.get("disabled", []))
        )
    p["sightTests"] = []
    if c["use"] == "spawn":
        screens = sh.union_all(
            [segment(w, w["x"], w["end"]) for w in p["walls"] if not w["outer"] and w["axis"] == "x"]
        )
        if len(sources) < 2:
            raise ValueError("spawn needs two usable exits")
        for q in p["portals"]:
            if q["kind"] != "door":
                continue
            for pad in p["pads"]:
                for f in (-0.46, 0, 0.46):
                    a = (q["x"] + q["width"] * f, q["z"])
                    b = (pad["x"], pad["z"])
                    if not screens.intersects(sh.LineString([a, b])):
                        raise ValueError("exposed spawn pad " + pad["id"])
                    for eye in (3, B - 0.6):
                        p["sightTests"].append([[a[0], eye, a[1]], [b[0], eye, b[1]]])
    p["clearance"] = dict(
        width=A,
        height=B,
        method="maximum roster envelope, level visibility graph",
        required=len(paths),
        states=c.get("closed", []),
    )
