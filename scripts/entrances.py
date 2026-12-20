"""Fit moving assemblies in measured wall openings and audit travel in world coordinates."""

from math import radians, cos, sin
import doors
from layout_check import Box


def rotate(p, origin, yaw, s=1):
    x, y, z = p
    a = radians(yaw)
    return [
        origin[0] + s * (x * cos(a) + z * sin(a)),
        origin[1] + s * y,
        origin[2] + s * (z * cos(a) - x * sin(a)),
    ]


def mount(k, child, origin, yaw=0, scale=1, tag=""):
    def point(p):
        return rotate(p, origin, yaw, scale)

    for role, faces in child.groups.items():
        g = tag + role if role.startswith("Leaf") else role
        for tri, n, c in faces:
            k.groups[g].append(([point(p) for p in tri], rotate(n, [0, 0, 0], yaw), c))
        if role in child.textures:
            if g in k.textures and k.textures[g] != child.textures[role]:
                raise ValueError("different artwork needs independent fixture instances")
            k.textures[g] = child.textures[role]
            k.uv[g].extend(child.uv[role])
    if not hasattr(k, "lights"):
        k.lights = []
    k.lights.extend(
        dict(v, at=point(v["at"]), range=v["range"] * scale, power=v["power"] * scale**2)
        for v in getattr(child, "lights", [])
    )
    if not hasattr(k, "entries"):
        k.entries = []
    for row in getattr(child, "entries", []):
        k.entries.append(dict(row, origin=origin, yaw=yaw, prefix=tag + row["prefix"], set=tag))


def fit(k, spec, opening, at, tier, default="panel", yaw=0, tag="Entry", closed=True):
    cfg = spec.get("entry", {})
    if isinstance(cfg, str):
        cfg = {"design": cfg}
    cfg = dict({"design": default}, **cfg)
    cfg.setdefault("motion", "sealed" if closed else doors.mechanism(cfg, cfg["design"]))
    if cfg["motion"] in ("slide", "roll", "lift"):
        at = [at[0] - 0.46 * sin(radians(yaw)), at[1], at[2] - 0.46 * cos(radians(yaw))]
    if cfg["design"] == "arched" and "transom" not in cfg:
        cfg.update(transom=False)
    mount(k, doors.make(dict(cfg, frame=False), tier, opening), at, yaw, tag=tag)


def expand(items):
    out = []
    for o in items:
        if o["kind"] != "prisonCorridor":
            out.append(o)
            continue
        rows = o.get("cells", 3)
        pitch = o.get("pitch", 11.6)
        aisle = o.get("aisle", 12)
        if not 1 <= rows <= 40 or pitch < 9 or aisle < 6:
            raise ValueError("check prison corridor pitch, cells and aisle")

        def place(name, x, y, z, yaw, **kw):
            u, v, w = rotate([x, y, z], [o["x"], o.get("y", 0), o["z"]], o.get("yaw", 0))
            out.append(dict(kw, id=o["id"] + name, x=u, y=v, z=w, yaw=o.get("yaw", 0) + yaw))

        for i in range(rows):
            x = (i - (rows - 1) / 2) * pitch
            for j in range(2 if o.get("paired", True) else 1):
                s = 1 - 2 * j
                num = i + rows * j + o.get("first", 1)
                name = "Cell" + str(num)
                place(
                    name,
                    x,
                    0,
                    s * aisle / 2,
                    j * 180,
                    kind="cellFront",
                    sideWidth=(pitch - 6.15) / 2,
                    number=str(num),
                    locked=o.get("locked", True),
                    finish=o.get("finish", "galvanized"),
                )
                place(
                    name + "Back",
                    x,
                    0,
                    s * (aisle / 2 + 12),
                    j * 180,
                    kind="wall",
                    width=pitch,
                    height=10,
                    masonry="block",
                )
                if i == 0:
                    place(
                        name + "End",
                        x - pitch / 2,
                        0,
                        s * (aisle / 2 + 6),
                        90,
                        kind="wall",
                        width=11,
                        height=10,
                        masonry="block",
                    )
                place(
                    name + "Side",
                    x + pitch / 2,
                    0,
                    s * (aisle / 2 + 6),
                    90,
                    kind="wall",
                    width=11,
                    height=10,
                    masonry="block",
                )
            place("Light" + str(i), x, 8.89, aisle / 2 - 1, 0, kind="prisonLight", mounted=True)
    return out


def collect(o, k, boxes):
    rows = []
    for i, m in enumerate(getattr(k, "entries", [])):
        if m["mode"] == "sealed":
            continue
        rows.append(
            dict(
                m,
                id=o["id"] + "_" + m.get("set", "Door"),
                owner=o["id"],
                node=o["id"] + "__" + m["prefix"],
                proxy=o["id"] + "_leaf" + str(i),
                base=rotate(m.get("origin", [0, 0, 0]), [o["x"], o["y"], o["z"]], o["yaw"], o["scale"]),
                yaw=o["yaw"] + m.get("yaw", 0),
                scale=o["scale"],
            )
        )
    return rows


def check(rows, plan, need):
    obstacles = [Box.read(o) for o in plan["objects"] if o.get("solid", True)]
    issues = []
    seen = set()
    for m in rows:
        w, h = m["opening"]
        mode = m["mode"]
        s = m["scale"]
        side = m["side"]
        available = w - (
            {
                "fold": 0.64,
                "pivot": w * 0.16 + 0.4,
                "swing": 0.36 if m["size"][0] > w * 0.6 else 0.72,
            }.get(mode, 0)
        )
        if mode in ("pivot", "swing") and m["angle"] < 90:
            available -= w * cos(radians(m["angle"]))
        if m["id"] not in seen and (available * s < need[0] or (h - 0.05) * s < need[1]):
            issues.append([m["id"], "check clear width/height", available * s, (h - 0.05) * s])
        seen.add(m["id"])
        for step in range(1, 17):
            t = step / 16
            x, y, z = m["center"]
            angle = 0
            if mode == "slide":
                x -= side * m["travel"] * t
            elif mode == "lift":
                y += (h + 0.13) * t
            elif mode == "roll":
                y += t * (h + 0.25 + m["index"] * 0.045 - y)
            elif mode == "fold":
                angle = side * 88 * t
                x = -w / 2 + (x + w / 2) * cos(radians(angle))
                z -= w * 0.25 * sin(radians(abs(angle)))
            else:
                angle = m["angle"] * side * t
                u, v, b = m["pivot"]
                x, y, z = rotate([x - u, y - v, z - b], [u, v, b], angle)
            a, b, c = rotate([x, y - m["size"][1] / 2, z], m["base"], m["yaw"], s)
            trial = Box.read(
                dict(id="sweep", base=[a, b, c], yaw=m["yaw"] + angle, size=[s * v for v in m["size"]])
            )
            hits = [b.name for b in obstacles if b.group != m["owner"] and trial.intersects(b)]
            if hits:
                issues.append([m["id"], "travel obstruction", step, hits])
                break
    return issues
