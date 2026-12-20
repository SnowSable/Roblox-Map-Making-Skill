"""Character envelopes, roster measurement and swept route tests. All units in studs."""

from __future__ import annotations

import argparse
import json
import math
import xml.etree.ElementTree as ET
from pathlib import Path


def load(p):
    return json.loads(Path(p).read_text(encoding="utf-8-sig"))


def positive(v):
    if type(v) not in (float, int) or not math.isfinite(v) or v <= 0:
        raise ValueError(f"expected a positive dimension, got {v!r}")
    return v


def profiles(roster=None):
    roster = {} if roster is None else roster
    extra = set(roster) - {"characters", "complete", "margin", "notes"}
    if extra:
        raise ValueError(f"unknown roster keys {extra}")
    pad = roster.get("margin", [0.25, 0.5])
    if len(pad) != 2 or not all(type(x) in (int, float) and math.isfinite(x) and x >= 0 for x in pad):
        raise ValueError("margin is [perSide,overhead] in studs")
    rows = []
    ids = set()
    for c in [dict(id="R15 baseline", width=4, height=6, depth=3), *roster.get("characters", [])]:
        ident = c["id"]
        if not isinstance(ident, str) or not ident.strip() or ident in ids:
            raise ValueError("missing/duplicate playable ID " + str(ident))
        ids.add(ident)
        scale = positive(c.get("maxScale", 1))
        h = positive(c["height"]) * scale
        w = positive(c["width"]) * scale
        d = positive(c.get("depth", c["width"])) * scale
        reach = positive(c.get("turnDiameter", max(c["width"], c.get("depth", 0)))) * scale
        rows.append(
            dict(
                id=ident,
                height=h,
                width=w,
                depth=d,
                requiredWidth=max(w, d, reach) + 2 * pad[0],
                requiredHeight=h + pad[1],
            )
        )
    return dict(
        characters=rows,
        complete=roster.get("complete") is True and len(rows) > 1,
        tallest=max(rows, key=lambda c: c["height"])["id"],
        widest=max(rows, key=lambda c: c["requiredWidth"])["id"],
        minWidth=max(c["requiredWidth"] for c in rows),
        minHeight=max(c["requiredHeight"] for c in rows),
        coverage="declared roster"
        if roster.get("complete") is True and len(rows) > 1
        else "unconfirmed roster, verify character selection and maximum scales",
    )


def measure_xml(path, selection=None):
    """Measure exported, upright playable models, ignoring Tool descendants. Do not classify arbitrary NPCs."""
    from map_auditor_lite import collect_workspace_parts

    root = ET.parse(path).getroot()
    found = []

    def scan(item, prefix, inside):
        cls = item.get("class")
        name = item.findtext("Properties/string[@name='Name']") or cls
        full = (prefix + "/" + name).strip("/")
        playable = (
            (name in selection or full in selection)
            if selection
            else (name == "StarterCharacter" or inside)
        )
        if cls == "Model" and playable:
            found.append((full, item))
            return
        for sub in item.findall("Item"):
            scan(sub, full, inside or name in ("PlayableCharacters", "PlayableRigs"))

    for item in root.findall("Item"):
        scan(item, "", False)
    if not found and not selection and str(path).lower().endswith(".rbxmx"):
        found = [
            (i.findtext("Properties/string[@name='Name']") or Path(path).stem, i)
            for i in root.findall("Item")
            if i.get("class") == "Model"
        ]
    if not found:
        raise ValueError("no playable model found, select explicit model paths")
    if selection:
        for s in selection:
            if not any(n == s or n.split("/")[-1] == s for n, _ in found):
                raise ValueError("missing rig " + s)
    rows = []
    for name, item in found:
        wrapper = ET.Element("roblox")
        wrapper.append(item)
        for parent in list(item.iter("Item")):
            for sub in parent.findall("Item"):
                if sub.get("class") == "Tool":
                    parent.remove(sub)
        parts = collect_workspace_parts(wrapper)[0]
        if not parts:
            raise ValueError("empty rig " + name)
        ext = [max(p.bounds[j + 1] for p in parts) - min(p.bounds[j] for p in parts) for j in (0, 2, 4)]
        pivot = next((p for p in parts if p.name == "HumanoidRootPart"), None)
        offsets = [
            pivot.pos[j]
            if pivot
            else (min(p.bounds[2 * j] for p in parts) + max(p.bounds[2 * j + 1] for p in parts)) / 2
            for j in (0, 2)
        ]
        reach = 2 * max(
            math.hypot(x - offsets[0], z - offsets[1])
            for p in parts
            for x in p.bounds[:2]
            for z in p.bounds[4:]
        )
        rows.append(
            dict(
                id=name,
                width=ext[0],
                height=ext[1],
                depth=ext[2],
                turnDiameter=reach,
                source=Path(path).name,
            )
        )
    return rows


def sweeps(boxes, routes, roster):
    info = profiles(roster)
    tests = []
    for row in info["characters"]:
        for route in routes:
            if route["kind"] not in ("walk", "clear"):
                continue
            pts = route["points"]
            hits = []
            for b in boxes:
                if route["kind"] == "walk" and not b.solid:
                    continue
                for j, (start, end) in enumerate(zip(pts, pts[1:])):
                    if b.covers(start, end, row["requiredWidth"], row["requiredHeight"]):
                        hits.append([b.name, j])
            tests.append(dict(character=row["id"], route=route["id"], blockers=hits))
    info.update(
        tests=tests,
        passed=bool(tests) and all(not t["blockers"] for t in tests),
        verifiedAll=bool(tests) and info["complete"] and all(not t["blockers"] for t in tests),
    )
    return info


def xml_routes(root, plan, roster):
    from layout_check import Box, check
    from map_auditor_lite import collect_workspace_parts

    check(plan)
    boxes = []
    for idx, p in enumerate(collect_workspace_parts(root)[0]):
        if p.in_tool or min(p.size) <= 0:
            continue
        x0, x1, y0, y1, z0, z1 = p.bounds
        upright = abs(p.rot[4]) > 0.99999
        yaw = math.degrees(math.atan2(-p.rot[6], p.rot[0])) if upright else 0
        size = p.size if upright else [x1 - x0, y1 - y0, z1 - z0]
        boxes.append(
            Box.read(
                dict(
                    id=f"{p.path} [{p.referent or idx}]",
                    base=[p.pos[0], y0, p.pos[2]],
                    yaw=yaw,
                    size=size,
                    solid=p.can_collide,
                    visible=p.transparency < 0.95,
                )
            )
        )
    result = sweeps(boxes, plan.get("routes", []), roster)
    if not boxes:
        result.update(passed=False, verifiedAll=False, error="no XML boxes")
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("files", nargs="+", type=Path)
    p.add_argument("--model", action="append", help="model name or full hierarchy in a single source")
    p.add_argument("--out", required=True, type=Path)
    args = p.parse_args()
    rows = [r for f in args.files for r in measure_xml(f, args.model)]
    roster = {"complete": False, "characters": rows, "margin": [0.25, 0.5]}
    print(json.dumps(profiles(roster), indent=2))
    args.out.parent.mkdir(exist_ok=True, parents=True)
    with args.out.open("x", encoding="utf8") as stream:
        json.dump(roster, stream, indent=2)
