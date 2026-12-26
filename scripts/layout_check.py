"""Check a Y-up placement plan before building. Oriented boxes are bounds, not mesh tests."""

from __future__ import annotations

import argparse
import json
import math
from dataclasses import dataclass
from pathlib import Path

import clearance


def number(x, positive=False):
    if type(x) not in (float, int) or not math.isfinite(x) or (positive and x <= 0):
        raise ValueError(f"expected {'positive ' if positive else ''}finite number, got {x!r}")
    return x


def vector(values, positive=False):
    if len(values) != 3:
        raise ValueError("expected three coordinates")
    return tuple(number(x, positive) for x in values)


def check_keys(row, required, optional):
    missing = set(required) - row.keys()
    extra = row.keys() - set(required) - set(optional)
    if extra or missing:
        raise ValueError(
            f"missing {sorted(missing)}, unexpected {sorted(extra)} in {row.get('id', 'plan')}"
        )
    if "id" in row and (not isinstance(row["id"], str) or not row["id"].strip()):
        raise ValueError("each id must be a nonempty string")


@dataclass
class Box:
    name: str
    base: tuple
    size: tuple
    axes: tuple
    group: str
    solid: bool
    visible: bool

    @classmethod
    def read(cls, row):
        check_keys(
            row, ["id", "base", "size"], ["yaw", "group", "solid", "visible", "supportY", "triangles", "walkable", "slope"]
        )
        a = math.radians(number(row.get("yaw", 0)))
        slope = abs(math.radians(number(row.get("slope", 0))))
        if slope >= math.pi/2:raise ValueError("invalid slope")
        # Conservative extent in the yaw frame. Use route_review for exact floor contact.
        centre = vector(row["base"])
        size = vector(row["size"], True)
        if slope:
            w,h,d = size
            co,si = math.cos(slope),math.sin(slope)
            size = (w*co+h*si,h*co+w*si,d)
            centre = (centre[0],centre[1]+(h-size[1])/2,centre[2])
        for field in ("solid", "visible", "walkable"):
            if not isinstance(row.get(field, True), bool):
                raise ValueError(f"{field} must be true or false")
        group = row.get("group", "")
        if not isinstance(group, str):
            raise ValueError("group must be a string")
        return cls(
            row["id"],
            centre,
            size,
            ((math.cos(a), -math.sin(a)), (math.sin(a), math.cos(a))),
            group,
            row.get("solid", True),
            row.get("visible", True),
        )

    def radius(self, axis):
        return sum(
            abs(x * axis[0] + z * axis[1]) * w / 2 for (x, z), w in zip(self.axes, self.size[::2])
        )

    def intersects(self, other):
        if (
            min(self.base[1] + self.size[1], other.base[1] + other.size[1])
            - max(self.base[1], other.base[1])
            <= 1e-6
        ):
            return False
        dx, dz = other.base[0] - self.base[0], other.base[2] - self.base[2]
        for axis in self.axes + other.axes:
            if abs(dx * axis[0] + dz * axis[1]) >= self.radius(axis) + other.radius(axis) - 1e-6:
                return False
        return True

    def covers(self, start, end, width, height):
        """Clip a swept segment in box-local space. Square padding overestimates corners."""

        def local(p):
            x, y, z = (i - j for i, j in zip(p, self.base))
            return (
                x * self.axes[0][0] + z * self.axes[0][1],
                y,
                x * self.axes[1][0] + z * self.axes[1][1],
            )

        lo, hi = 0.0, 1.0
        rx, rz = (s * 0.5 + width * 0.5 for s in self.size[::2])
        for a, b, (left, right) in zip(
            local(start), local(end), [(-rx, rx), (-height, self.size[1]), (-rz, rz)]
        ):
            left += 1e-6
            right -= 1e-6
            if abs(b - a) < 1e-10:
                if not left < a < right:
                    return False
                continue
            t, u = sorted(((left - a) / (b - a), (right - a) / (b - a)))
            lo, hi = max(lo, t), min(hi, u)
            if lo >= hi:
                return False
        return True


def check(plan):
    check_keys(plan, ["objects"], ["routes", "triangleBudget", "supportTolerance", "roster", "void"])
    tolerance = number(plan.get("supportTolerance", 0.25))
    if tolerance < 0 or not plan["objects"]:
        raise ValueError("provide objects and a nonnegative supportTolerance")
    names = set()
    boxes = []
    issues = []
    unknown = []
    costs = {}
    for obj in plan["objects"]:
        box = Box.read(obj)
        if box.name in names:
            raise ValueError(f"duplicate ID {box.name}")
        names.add(box.name)
        boxes.append(box)
        if "supportY" in obj:
            samples = [number(h) for h in obj["supportY"]]
            if not samples:
                raise ValueError("supportY cannot be empty")
            gaps = [box.base[1] - h for h in samples]
            if max(gaps) > tolerance:
                issues.append(["float", box.name, round(max(gaps), 4)])
            if min(gaps) < -tolerance:
                issues.append(["buried", box.name, round(-min(gaps), 4)])
        if "triangles" in obj:
            cost = obj["triangles"]
            if type(cost) is not int or cost < 0:
                raise ValueError("triangles must be a nonnegative integer")
            costs[box.name] = cost
        else:
            unknown.append(box.name)
    active = []
    for box in sorted(boxes, key=lambda b: b.base[0] - b.radius((1, 0))):
        low = box.base[0] - box.radius((1, 0))
        active = [b for b in active if b.base[0] + b.radius((1, 0)) > low]
        for other in active:
            if box.group and box.group == other.group:
                continue
            if box.intersects(other):
                issues.append(["overlap", box.name, other.name])
        active.append(box)
    for route in plan.get("routes", []):
        check_keys(route, ["id", "points", "kind"], ["width", "height"])
        key = route["id"]
        if key in names or route["kind"] not in ("walk", "sight", "clear"):
            raise ValueError(f"duplicate ID or unknown route kind at {key}")
        names.add(key)
        points = [vector(p) for p in route["points"]]
        if len(points) < 2:
            raise ValueError("use at least two points per route")
        sight = route["kind"] == "sight"
        width = number(route.get("width", 0 if sight else 4.5))
        height = number(route.get("height", 0 if sight else 8))
        if min(width, height) < 0 or (not sight and min(width, height) == 0):
            raise ValueError(f"invalid width or height for {key}")
        for box in boxes:
            if route["kind"] == "walk" and not box.solid:
                continue
            if sight and not box.visible:
                continue
            for i, (a, b) in enumerate(zip(points, points[1:])):
                if box.covers(a, b, width, height):
                    issues.append([route["kind"], key, box.name, i])
                    break
    access = clearance.sweeps(boxes, plan.get("routes", []), plan.get("roster"))
    for test in access["tests"]:
        for name, index in test["blockers"]:
            issues.append(["character", test["character"], test["route"], name, index])
    total = sum(costs.values())
    if "triangleBudget" in plan:
        budget = number(plan["triangleBudget"], True)
        if unknown:
            issues.append(["missing_costs", *unknown])
        if total > budget:
            issues.append(["over_budget", total, budget])
    return {
        "clearance": access,
        "objectCount": len(boxes),
        "routeCount": len(plan.get("routes", [])),
        "knownTriangles": total,
        "uncosted": unknown,
        "largest": sorted(costs.items(), key=lambda kv: -kv[1])[:5],
        "supportChecked": sum("supportY" in o for o in plan["objects"]),
        "issues": issues,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--roster", type=Path)
    parser.add_argument("--require-roster", action="store_true")
    args = parser.parse_args()
    try:
        plan = clearance.load(args.plan)
        if args.roster:
            plan["roster"] = clearance.load(args.roster)
        report = check(plan)
        if args.require_roster and not report["clearance"]["verifiedAll"]:
            report["issues"].append(["incomplete_clearance"])
    except (OSError, KeyError, AttributeError, ValueError, TypeError, OverflowError) as e:
        parser.error(str(e))
    print(json.dumps(report, indent=2))
    raise SystemExit(int(bool(report["issues"])))

