"""Measurements for revising camera-matched scenes and testing playable routes."""

from pathlib import Path
import math, json, hashlib
import numpy as np
from PIL import Image, ImageDraw
import layout_check, reference_fit, visual_catalog


def save(file, obj):
    file.write_text(json.dumps(obj, indent=2, allow_nan=False), "utf8")


def light_probe(path):
    im = np.asarray(reference_fit.photo(path).resize((128, 80)), float) / 255
    y = im @ [0.21, 0.72, 0.07]
    bright = y >= np.percentile(y, 96)
    shaded = y <= np.percentile(y, 22)
    v, u = np.nonzero(bright)
    return dict(
        brightCenter=[float(u.mean() / 127), float(v.mean() / 79)],
        highlights=im[bright].mean(0).round(3).tolist(),
        shade=im[shaded].mean(0).round(3).tolist(),
        contrast=float(np.percentile(y, 95) - np.percentile(y, 5)),
    )


def comparison(folder, view, render, reference=None, prefix="Match"):
    src = reference or view["image"]

    def rgb(p):
        return np.asarray(reference_fit.photo(p).resize((240, 135)), float) / 255

    a, b = rgb(src), rgb(render)

    def edges(im):
        return np.hypot(*np.gradient(im @ [0.21, 0.72, 0.07]))

    ea, eb = edges(a), edges(b)
    diff = np.abs(a - b).mean(2)
    zones = dict(view.get("regions", {}))
    zones.update(
        {f"grid-{x}-{y}": [x / 4, y / 3, (x + 1) / 4, (y + 1) / 3] for x in range(4) for y in range(3)}
    )
    results = {}
    for name, (x, y, u, v) in zones.items():
        s = np.s_[int(y * 135) : math.ceil(v * 135), int(x * 240) : math.ceil(u * 240)]
        gap = ea[s].mean() - eb[s].mean()
        d = (a[s] - b[s]).mean((0, 1))
        results[name] = dict(
            error=round(float(diff[s].mean()), 4),
            edgeGap=round(float(gap), 4),
            delta=d.round(3).tolist(),
            action="check missing detail or contrast"
            if gap > 0.019
            else "check excess detail or contrast"
            if gap < -0.019
            else "warm"
            if d[0] - d[2] > 0.06
            else "cool"
            if d[2] - d[0] > 0.06
            else "check value and silhouette",
        )
    # HTML keeps the original images unmodified. A heatmap is generated from the numerical residuals.
    import base64, html

    def src64(path):
        data = Path(path).read_bytes()
        return (
            "data:image/"
            + ("png" if data[:4] == b"\x89PNG" else "jpeg")
            + ";base64,"
            + base64.b64encode(data).decode()
        )

    name = prefix + "-" + view["id"]
    img = np.stack(
        [np.minimum(1, diff * 2.6), np.minimum(1, abs(ea - eb) * 5), np.minimum(1, diff * 0.65)], axis=2
    )
    Image.fromarray((img * 255).astype("uint8")).save(folder / (name + ".png"))
    ordered = sorted(results, key=lambda k: -results[k]["error"])
    page = '<meta charset="utf-8"><style>body{background:#141e2b;color:#eef;font:16px system-ui}figure{display:inline-grid;width:32%;margin:.4%}img{width:100%}</style>'
    for label, file in [
        ("Target", src),
        ("Candidate", render),
        ("Colour and edge differences", folder / (name + ".png")),
    ]:
        page += f'<figure><figcaption>{label}</figcaption><img src="{src64(file)}"></figure>'
    page += (
        "<ol>"
        + "".join(
            "<li>"
            + html.escape(k)
            + " · "
            + str(results[k]["error"])
            + " · "
            + results[k]["action"]
            + "</li>"
            for k in ordered
        )
        + "</ol>"
    )
    (folder / (name + ".html")).write_text(page, "utf8")
    return dict(
        target=light_probe(src), result=light_probe(render), regions=results, inspectFirst=ordered[:3]
    )


def blockout(folder, brief):
    # An editable overhead massing plan. Detailed checks use the final geometry.
    from kit_geometry import Kit
    import entrances

    k = Kit()
    rows = []
    for item in brief.get("instances", []):
        if "x" not in item or "z" not in item or "id" not in item:
            continue
        kind = item["kind"]
        w = item.get("width", item.get("bays", 3) * 8 if kind == "building" else 5)
        d = item.get("depth", 20 if kind == "building" else 1 if kind == "wall" else 4)
        h = item.get("height", item.get("floors", 1) * 11 if kind == "building" else 9)
        if not all(isinstance(n, (float, int)) and n > 0 for n in (w, h, d)):
            continue
        p = [item["x"], item.get("y", 0), item["z"]]
        child = Kit()
        child.box(
            "Mass",
            (118, 141, 155) if kind == "building" else (202, 174, 118),
            (0, h / 2, d / 2 if kind == "building" else 0),
            (w, h, d),
        )
        entrances.mount(k, child, p, item.get("yaw", 0), item.get("scale", 1))
        rows.append(
            dict(
                id=item["id"], kind=kind, base=p, estimate=[w, h, d], locked=item.get("protected", False)
            )
        )
    if rows:
        (folder / "Massing.glb").write_bytes(k.glb())
    save(
        folder / "reference-plan.json",
        dict(
            masses=rows,
            views=[
                dict(
                    id=v["id"],
                    regions=v.get("regions", {}),
                    lighting=light_probe(v["image"]) if v.get("image") else None,
                )
                for v in brief["views"]
            ],
            assumptions=brief.get("assumptions", []),
            unpositioned=[
                v.get("id") for v in brief.get("instances", []) if "x" not in v or "z" not in v
            ],
        ),
    )


def routes(folder, plan, brief, scene):
    obs = [layout_check.Box.read(row) for row in plan["objects"] if row.get("solid", True)]
    visible = [v for v in obs if v.visible]
    cfg = brief.get("balance", {})
    speed = cfg.get("speed", 16)
    follow=cfg.get("cameraDistance",6)
    diameter=cfg.get("cameraDiameter",.45)
    if follow<0 or diameter<0:raise ValueError("Invalid camera boom size")
    if speed <= 0:
        raise ValueError("speed must be positive")
    threats = cfg.get("threats", [])
    focus = cfg.get("objective")
    roster = scene["profiles"]["characters"]

    def lift(p, h):
        return [p[0], p[1] + h, p[2]]

    def clear(a, b, boxes=visible):
        return not any(box.covers(a, b, 0, 0) for box in boxes)

    result = []
    warnings = []
    times = {}
    paths = [r for r in plan["routes"] if r["kind"] == "walk"]
    for route in paths:
        pts = route["points"]
        length = 0
        samples = []
        for a, b in zip(pts, pts[1:]):
            dist = math.dist(a, b)
            length += dist
            n = max(1, math.ceil(dist / 4))
            for i in range(n+1):
                p = [x + (y - x) * i / n for x, y in zip(a, b)]
                eye = lift(p, 4.6)
                exposed = sum(clear(t, eye) for t in threats) / len(threats) if threats else None
                nearby = sum(
                    not clear(
                        eye,
                        [
                            eye[0] + 8 * math.cos(j * math.pi / 4),
                            eye[1],
                            eye[2] + 8 * math.sin(j * math.pi / 4),
                        ],
                    )
                    for j in range(8)
                )
                camera = [
                    eye[0] - (b[0] - a[0]) * follow / max(0.1, dist),
                    eye[1] + 2,
                    eye[2] - (b[2] - a[2]) * follow / max(0.1, dist),
                ]
                reverse=[2*eye[0]-camera[0],camera[1],2*eye[2]-camera[2]]
                def obstructed(end):
                    return any(box.covers(lift(eye,-diameter/2),lift(end,-diameter/2),diameter,diameter) for box in obs)
                samples.append(
                    dict(
                        xyz=p,
                        exposed=exposed,
                        cover=nearby / 8,
                        cameraBlocked=obstructed(camera),
                        reverseBlocked=obstructed(reverse),
                        objectiveVisible=clear(eye, focus) if focus else None,
                    )
                )
        if not samples:
            continue
        for key in ("cameraBlocked","reverseBlocked"):
            if any(x[key] for x in samples):warnings.append([route["id"],key,next(x["xyz"] for x in samples if x[key])])
        if samples[0]["exposed"]:
            warnings.append([route["id"], "start visible from threat"])
        times[route["id"]] = round(length / speed, 2)
        result.append(
            dict(
                id=route["id"],
                seconds=times[route["id"]],
                length=length,
                longestLegSeconds=round(max(math.dist(a,b) for a,b in zip(pts,pts[1:]))/speed,2),
                changesOfView=sum(x["objectiveVisible"]!=y["objectiveVisible"] for x,y in zip(samples,samples[1:])),
                perRig={
                    r["id"]: round(length / max(0.01, cfg.get("speeds", {}).get(r["id"], speed)), 2)
                    for r in roster
                },
                samples=samples,
            )
        )
    for a, b in cfg.get("compare", []):
        if abs(times[a] - times[b]) > cfg.get("timeTolerance", 2):
            warnings.append([a, b, "travel time difference", round(times[a] - times[b], 2)])
    if result:
        w, d = brief.get("terrain", {}).get("size", [150, 150])
        s = min(480 / w, 480 / d)

        def pt(p):
            return 260 + p[0] * s, 265 + p[2] * s

        im = Image.new("RGB", (1040, 550), "#101928")
        dr = ImageDraw.Draw(im)
        for offset, title in [
            (0, "EXPOSURE   /   red = visible, grey = no probes"),
            (520, "COVER   /   cyan = nearby cover, rings = camera obstruction"),
        ]:
            dr.text((offset + 16, 12), title, fill="#e0e8f5")
            for box in obs:
                x, y = pt(box.base)
                u, v = box.size[0] * s / 2, box.size[2] * s / 2
                dr.polygon(
                    [
                        (
                            x + offset + du * box.axes[0][0] + dv * box.axes[1][0],
                            y + du * box.axes[0][1] + dv * box.axes[1][1],
                        )
                        for du, dv in [(-u, -v), (u, -v), (u, v), (-u, v)]
                    ],
                    fill="#394558",
                )
            for route in result:
                for j, row in enumerate(route["samples"]):
                    x, y = pt(row["xyz"])
                    x += offset
                    r = row["exposed"]
                    v = row["cover"]
                    col = (
                        (43, round(70 + 184 * v), round(94 + 150 * v))
                        if offset
                        else (176, 183, 195)
                        if r is None
                        else (round(43 + 211 * r), round(209 - 127 * r), 86)
                    )
                    dr.ellipse(
                        (x - 5, y - 5, x + 5, y + 5),
                        fill=col,
                        outline="white" if offset and row["cameraBlocked"] else None,
                    )
                    if j == 0:
                        dr.text(
                            (x + 6, y - 12), route["id"] + " " + str(route["seconds"]) + "s", fill="white"
                        )
            for t in threats:
                x, y = pt(t)
                dr.text((x + offset - 4, y - 7), "X", fill="#ffb357")
        im.save(folder / "RouteHeat.png")
    return dict(
        routes=result,
        flags=warnings,
        assumes="Authored paths at constant speed, closed solid proxies, elevated eye probes. Verify live.",
    )


def audit(folder, brief, scene, plan):
    costs = []
    pieces = {}
    cells = {}
    warnings = []
    for key, row in scene["catalog"].items():
        info = visual_catalog.geometry(folder / "library" / (key + ".glb"))
        pieces[key] = info
        if info["review"]:
            warnings.append([key, info["review"]])
    for v in scene["views"]:
        visible = []
        for o in scene["instances"]:
            p = o["base"]
            key = o["asset"]
            radius = max(pieces[key]["size"]) * o["scale"]
            if math.dist(p, v["eye"]) <= scene["limits"]["lod"] * 1.5 + radius:
                visible.append(pieces[key]["triangles"])
        costs.append(dict(view=v["id"], nearTriangles=sum(visible)))
    for o in scene["instances"]:
        if o["asset"] == "Landscape":
            continue
        x, y, z = o["base"]
        tag = str(math.floor(x / 64)) + "," + str(math.floor(z / 64))
        cells.setdefault(tag, []).append(o["id"])
        if not o.get("far") and max(pieces[o["asset"]]["size"]) > 250:
            warnings.append([o["id"], "large bounds"])
    # Flag repeated runs and unusually crowded cells for artistic review.
    from collections import Counter
    runs=Counter(o["asset"] for o in scene["instances"] if scene["catalog"][o["asset"]]["kind"]=="building")
    for key,total in runs.items():
        if total>=4:warnings.append([key,"identical building instances",total])
    for cell,items in cells.items():
        if len(items)>45:warnings.append([cell,"dense area",len(items)])
    return dict(
        geometry=pieces,
        inspect=warnings,
        cells64=cells,
        estimatedCameras=sorted(costs, key=lambda x: -x["nearTriangles"]),
        balance=routes(folder, plan, brief, scene),
        buildId=hashlib.sha256((folder / "World.glb").read_bytes()).hexdigest(),
    )


def evidence(folder, brief, scene, build):
    out = {"buildId": build, "measured": False, "issues": []}
    if not brief.get("studioCapture"):
        return out
    data = json.loads(Path(brief["studioCapture"]).read_bytes())
    if data.get("buildId") != build:
        out["issues"].append("capture belongs to another build")
    if not data.get("device") or data.get("frames", 0) < 60 or not 0 < data.get("p95ms", 0) < 10000:
        out["issues"].append("capture needs device and >=60 frame samples")
    if data.get("p95ms", 0) > brief.get("targetMs", 33.34):
        out["issues"].append("frame target exceeded")
    if not data.get("traversalPassed"):
        out["issues"].append("traversal unverified")
    out["measured"] = not out["issues"]
    out["data"] = data
    return out
