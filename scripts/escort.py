"""Conservative swept payload envelope, measured from the Blender export. Y up, -Z forward."""

import math

import shapely as sh
from clearance import positive
from landscape import footprint


def audit(spec, meta, plan, report, ground):
    width, height, length = map(positive, meta["size"])
    center = meta["collider"]["center"]
    bounds = meta.get("motionBounds", [meta["min"], meta["max"]])
    width = max(width, 2 * max(abs(bounds[0][0]), abs(bounds[1][0])) - 2 * abs(center[0]))
    length = max(length, 2 * max(abs(bounds[0][2]), abs(bounds[1][2])) - 2 * abs(center[2]))
    width += 2 * abs(center[0])
    length += 2 * abs(center[2])
    side = spec.get("margin", 0.35)
    head = spec.get("headroom", 0.4)
    bob = spec.get("bob", 0)
    if min(head, side, bob) < 0:
        raise ValueError("negative escort margin")
    lanes = spec.get("escortSides", 0)
    if lanes not in (0, 2):
        raise ValueError("escortSides is 0 or 2")
    if lanes:
        width += 2 * report["clearance"]["minWidth"]
    width += 2 * side
    length += 2 * side
    high = max(bounds[1][1] + head + bob, report["clearance"]["minHeight"] if lanes else 0)
    low = 0 if lanes else bounds[0][1] - bob
    route = next(r for r in plan["routes"] if r["id"] == spec["route"])
    if route["kind"] == "sight":
        raise ValueError("choose a ground route")
    points = route["points"]
    masks = []
    for b in plan["objects"]:
        if not b.get("solid", True):
            continue
        x, y, z = b["base"]
        w, h, d = b["size"]
        masks.append((b["id"], footprint(x, z, b.get("yaw", 0), w, d), y, y + h))
    problems = set()
    poses = []
    total = 0
    diagonal = 0.5 * math.hypot(width, length)

    def pose(p, a):
        return footprint(p[0], p[2], math.degrees(a), width, length)

    def sweep(a, b, m, n, i, buffer=0):
        area = sh.union_all([m, n]).convex_hull
        if buffer:
            area = area.buffer(buffer)
        if not ground.region.covers(area):
            problems.add((i, "off_map"))
        bottom = min(a[1], b[1]) + low
        top = max(a[1], b[1]) + high
        for name, shape, y0, y1 in masks:
            if bottom + 1e-5 < y1 and top > y0 and shape.intersects(area):
                problems.add((i, name))

    previous = None
    for i, (a, b) in enumerate(zip(points, points[1:])):
        dx, dy, dz = [q - p for p, q in zip(a, b)]
        run = math.hypot(dx, dz)
        if run < 1e-6:
            raise ValueError("payload requires distinct horizontal positions")
        angle = math.atan2(-dx, -dz)
        if math.degrees(math.atan2(abs(dy), run)) > spec.get("maxSlope", 12):
            problems.add((i, "grade"))
        if previous is not None:
            delta = math.remainder(angle - previous, math.tau)
            steps = max(1, math.ceil(abs(delta) / math.radians(4)))
            for j in range(steps):
                start = previous + j * delta / steps
                sweep(
                    a,
                    a,
                    pose(a, start),
                    pose(a, start + delta / steps),
                    i,
                    diagonal * (1 - math.cos(delta / (steps * 2))) + 0.00001,
                )
        previous = angle
        dist = math.dist(a, b)
        poses.append(dict(distance=total, point=a, yaw=math.degrees(angle)))
        steps = max(1, math.ceil(dist))
        start = a
        for j in range(1, steps + 1):
            end = [x + (y - x) * j / steps for x, y in zip(a, b)]
            sweep(start, end, pose(start, angle), pose(end, angle), i)
            start = end
        total += dist
    poses.append(dict(distance=total, point=points[-1], yaw=math.degrees(previous)))
    marks = spec.get("checkpoints", [0, 0.5, 1])
    if len(marks) < 2 or sorted(set(marks)) != marks or marks[0] != 0 or marks[-1] != 1:
        raise ValueError("use increasing checkpoint fractions from 0 to 1")
    checks = []
    for f in marks:
        d = total * f
        a, b = next((a, b) for a, b in zip(poses, poses[1:]) if a["distance"] <= d <= b["distance"])
        t = (d - a["distance"]) / (b["distance"] - a["distance"])
        checks.append(dict(distance=d, point=[x + (y - x) * t for x, y in zip(a["point"], b["point"])]))
    if bob > bounds[0][1] + 0.001:
        problems.add((0, "bob below ground"))
    report["issues"] += [["escort", i, name] for i, name in sorted(problems)]
    return dict(
        route=route["id"],
        poses=poses,
        distance=total,
        checkpoints=checks,
        clearWidth=width,
        clearHeight=high,
        clearLength=length,
        blockers=sorted(problems),
        vehicle=meta,
        requiresStudioDrive=True,
    )
