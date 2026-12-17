"""Shared curved carriageways with crossfall, wheel paths and junction-aware paint."""

import math, random
import shapely as sh
from shapely.ops import substring
from kit_geometry import tint


def configure(roads, brief, art):
    text = brief.get("concept", "").lower()
    realistic = art["style"] == "realistic"
    for r in roads:
        modern = r.get("type") in ("highway", "freeway", "motorway", "asphalt") or any(
            s in text for s in ("asphalt", "freeway", "highway", "motorway")
        )
        if r.get("finish") == "asphalt" or (
            not r.get("finish")
            and (modern or realistic and r.get("type") == "street")
            and art["features"]["roads"] != "low"
        ):
            r["finish"] = "asphalt"
            r.setdefault("lanes", 3 if r.get("type") in ("highway", "freeway", "motorway") else 2)
            r.setdefault("paint", True)
            r.setdefault("crown", 0.075)
            r.setdefault("wear", 0.54)
            r.setdefault("drains", bool(r.get("pavement", 3)))
            if (
                not isinstance(r["lanes"], int)
                or not 1 <= r["lanes"] <= 8
                or r["width"] / r["lanes"] < 2
                or not 0 <= r["crown"] <= 0.14
                or not 0 <= r["wear"] <= 1
            ):
                raise ValueError("check lanes, road width, wear and crown")
            r["dashes"] = False


def regions(land):
    land.runs = []
    cover = sh.Polygon()
    for r, path in zip(land.t_roads, land.lines):
        if r.get("finish") != "asphalt":
            continue
        region = path.buffer(r["width"] / 2, cap_style="flat").intersection(land.region)
        land.runs.append((r, path, region, region.difference(cover)))
        cover = cover.union(region)
    land.standard = land.street.difference(cover)


def level(land, x, z):
    y = land.height(x, z) + 0.095
    if not land.runs:
        return y
    p = sh.Point(x, z)
    return y + max(
        [0]
        + [
            r["crown"] * max(0, 1 - 2 * line.distance(p) / r["width"])
            for r, line, area, _ in land.runs
            if area.distance(p) < 0.0001
        ]
    )


def detail(land, k, surface):
    for r, line, region, lane in land.runs:
        width = r["width"]
        n = r["lanes"]
        step = width / n
        color = r.get("color", land.palette.get("road", (95, 93, 90)))

        def asphalt(x, z):
            p = sh.Point(x, z)
            s = line.project(p)
            a = (line.distance(p) + width / 2) % step / step
            rut = math.exp(-(((abs(a - 0.5) - 0.26) * 7) ** 2))
            fade = math.sin(0.34 * s + 0.24 * x) * 0.044 + 0.038 * math.cos(0.71 * z - 0.4 * x)
            return tint(
                color,
                1 + r["wear"] * (fade - 0.38 * rut + 0.16 * math.exp(-abs(line.distance(p) - width / 2))),
            )

        def top(x, z):
            return level(land, x, z)

        surface(k, lane, "RoadAsphalt", asphalt, top, min(1.35, step / 5))
        # Keep dashes away from junctions, crosswalks and stop bars.
        allowed = lane
        for other, spec in zip(land.lines, land.t_roads):
            if other is not line:
                allowed = allowed.difference(other.buffer(spec["width"] / 2 + 0.32, cap_style="flat"))
        for station in r.get("crossings", []):
            allowed = allowed.difference(
                substring(line, max(0, station - 3), station + 3).buffer(width * 0.55, cap_style="flat")
            )

        def line_at(offset):
            return line.offset_curve(offset, quad_segs=5) if offset else line

        def stripe(shape, group, col, lift=0.016):
            p = shape.intersection(allowed)
            if not p.is_empty and p.area > 1e-5:
                surface(k, p, group, col, lambda x, z: top(x, z) + lift, 1.4)

        if r.get("repairs"):
            rng = random.Random(r.get("seed", 71))
            for s in range(6, int(line.length) - 6, 13):
                i = rng.randrange(n)
                shift = (i + 0.5) * step - width / 2
                p, q = line.interpolate(s), line.interpolate(s + 0.16)
                yaw = math.atan2(q.y - p.y, q.x - p.x)
                dx, dz = math.cos(yaw), math.sin(yaw)

                def local(u, v):
                    return p.x + dx * u - dz * (v + shift), p.y + dz * u + dx * (v + shift)

                if s % 3 == 0:
                    w = min(1.65, step * 0.2)
                    patch = sh.Polygon(
                        [
                            local(u, v)
                            for u, v in [(-2, -w), (-1.82, w), (0.72, w * 0.84), (1.9, w), (2, -w)]
                        ]
                    )
                    stripe(patch, "Repair", (75, 75, 76), 0.008)
                    stripe(patch.boundary.buffer(0.037), "Seal", (54, 50, 48), 0.012)
                else:
                    trace = sh.LineString(
                        [
                            local(0.24 * j - 2.4, 0.7 * math.sin(0.19 * j) + rng.uniform(-0.235, 0.235))
                            for j in range(20)
                        ]
                    )
                    stripe(trace.buffer(0.029, quad_segs=2), "Seal", (51, 48, 45), 0.011)
        if r["paint"]:
            for j in range(n + 1):
                border = j in (0, n)
                shift = j * step - width / 2
                offset = shift if not border else math.copysign(width / 2 - 0.46, shift)
                col = (
                    (245, 189, 70)
                    if (j == 0 and r.get("oneWay", False)) or (j * 2 == n and not r.get("oneWay", False))
                    else (234, 230, 212)
                )
                for curve in sh.get_parts(line_at(offset)):
                    if border:
                        stripe(curve.buffer(0.094, cap_style="flat"), "LanePaint", col)
                    else:
                        for start in range(1, int(curve.length - 2), 10):
                            stripe(
                                substring(curve, start, start + 3.6).buffer(0.089, cap_style="flat"),
                                "LanePaint",
                                col,
                            )
                            if r.get("studs") and start + 6 < curve.length:
                                p = curve.interpolate(start + 6)
                                if allowed.contains(p) and allowed.boundary.distance(p) > 0.16:
                                    k.box(
                                        "CatEye",
                                        col,
                                        (p.x, top(p.x, p.y) + 0.025, p.y),
                                        (0.163, 0.054, 0.22),
                                    )
            for side in (-1, 1):
                stripe(
                    line_at(side * (width / 2 - 0.12)).buffer(0.115, cap_style="flat"),
                    "Gutter",
                    (153, 148, 137),
                    0.012,
                )
        if r["drains"]:
            for side in (-1, 1):
                for s in range(9, int(line.length) - 2, 26):
                    p, q = line.interpolate(s), line.interpolate(s + 0.1)
                    dx, dz = q.x - p.x, q.y - p.y
                    l = math.hypot(dx, dz)
                    if l < 1e-6:
                        continue
                    dx /= l
                    dz /= l

                    def at(u, v):
                        d = side * (width / 2 - 0.52 + v)
                        return p.x - d * dz + dx * u, p.y + d * dx + dz * u

                    grate = sh.Polygon(
                        [
                            at(u, v)
                            for u, v in [(-0.88, -0.42), (0.88, -0.42), (0.88, 0.42), (-0.88, 0.42)]
                        ]
                    )
                    if not allowed.covers(grate):
                        continue
                    stripe(grate, "IronDrain", (61, 53, 45), 0.039)
                    for j in range(-5, 6):
                        a = j * 0.14
                        stripe(
                            sh.Polygon(
                                [
                                    at(u, v)
                                    for u, v in [
                                        (a, -0.33),
                                        (a + 0.064, -0.33),
                                        (a + 0.064, 0.33),
                                        (a, 0.33),
                                    ]
                                ]
                            ),
                            "Slots",
                            (20, 18, 14),
                            0.049,
                        )
