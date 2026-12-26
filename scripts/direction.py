"""Map-scale construction details, reference measurements and spatially constrained storytelling."""

import math
import random
from statistics import median

from kit_geometry import tint


def measured(brief, diagnostics):
    # Only use triangulations accepted in all views. Keep the evidence beside each inferred proportion.
    anchors = brief.get("anchors", {})
    fits = []
    for obj in brief.get("instances", []):
        if obj.get("protected"):
            continue
        for key, names in obj.get("measure", {}).items():
            if key not in (
                "width",
                "length",
                "height",
                "depth",
                "rise",
                "spring",
                "opening",
                "clearHeight",
                "bays",
                "floors",
                "yaw",
            ):
                raise ValueError("invalid measured property")
            if any(
                name not in anchors or not diagnostics["landmarks"].get(name, {}).get("accepted", True)
                for name in names
            ):
                diagnostics["conflicts"].append(obj["id"] + " " + key + " requires confirmed anchors")
                continue
            a, b = [anchors[n] for n in names]
            length = math.dist(a, b) / obj.get("scale", 1)
            if length < 0.00001:
                raise ValueError("coincident dimension anchors")
            if key == "yaw":
                value = math.degrees(math.atan2(a[0] - b[0], a[2] - b[2]))
            elif key == "bays":
                value = min(range(1, 10, 2), key=lambda n: abs(n * 8 - length))
            elif key == "floors":
                value = max(1, min(8, round(length / 11)))
            else:
                value = length
            obj[key] = value
            fits.append([obj["id"], key, names, value])
    diagnostics["measurements"] = fits
    images = [i for i in diagnostics["views"].values() if "luminance" in i]
    if brief.get("matchLighting", bool(images)) and images:
        col = [median(row["skyCandidate"][j] for row in images) / 255 for j in range(3)]
        lum = median(r["luminance"] for r in images)
        hint = median(r["sideLightHint"] for r in images)
        contrast = median(r["contrast"] for r in images)
        params = dict(
            sky=[round(max(0.025, s**2.2), 4) for s in col],
            ambient=0.4 + lum * 0.77,
            azimuth=55 if hint > 0 else -55,
            softness=max(2, 19 - 42 * contrast),
            exposure=round(min(0.75, max(-1.2, (lum - 0.46) * 1.8)), 3),
        )
        diagnostics["lightingHint"] = params
        if brief.get("mood") in ("evil", "twilight"):
            params.pop("sky")
            params.pop("ambient")
        brief["lighting"] = {**params, **brief.get("lighting", {})}


def tuning(brief, step):
    # Explicit safe domains, evaluated in both directions against the same reference cameras.
    controls = brief.get("optimize", [])
    if not controls:
        return False
    for i in range(len(controls) * 2):
        index = step + i
        control = controls[(index // 2) % len(controls)]
        key = control["field"]
        if key not in (
            "rise",
            "width",
            "height",
            "depth",
            "scale",
            "yaw",
            "x",
            "z",
            "opening",
            "clearHeight",
            "exposure",
            "sun",
            "azimuth",
            "altitude",
            "ambient",
            "softness",
        ):
            raise ValueError("unsupported optimization field")
        if control["id"] == "lighting":
            obj = brief.setdefault("lighting", {})
        else:
            obj = next(o for o in brief["instances"] if o["id"] == control["id"])
        if obj.get("protected"):
            raise ValueError("cannot tune protected object")
        lo, hi = control["range"]
        if lo >= hi:
            raise ValueError("invalid optimization range")
        start = obj.get(key, control.get("initial", (hi + lo) / 2))
        scale = (hi - lo) * 0.25 * (0.5 ** (index // (2 * len(controls))))
        value = max(lo, min(hi, start + scale * (1 if index % 2 == 0 else -1)))
        if abs(start - value) > 1e-6:
            obj[key] = value
            return True
    return False


STORIES = {
    "garden": [("topiary",-4,0),("topiary",4,0),("bush",-7,1),("bush",7,1)],
    "market": [("stall", 0, 0), ("crate", 4, 1), ("cart", -5, 2), ("lamp", 4, -2)],
    "ruin": [("dead", -5, 1), ("rock", 2, -1), ("shrub", 5, -2), ("fern", 2, 2), ("rock", 6, 1)],
    "pilgrimage": [
        ("stoneLantern", -5, 0),
        ("stoneLantern", 5, 0),
        ("petals", 2, -1),
        ("petals", -3, 1),
    ],
    "workshop": [("bench", -3, 0), ("crate", 2, 0), ("crate", 5, 1), ("cart", 3, 5)],
    "shore": [("reed", 0, 0), ("fern", -2, 0), ("rock", 3, 1), ("reed", 1, 1)],
}


def dress(brief):
    out = []
    for j, group in enumerate(brief.get("stories", [])):
        a = math.radians(group.get("yaw", 0))
        x, z = group["at"]
        import activity
        if group["type"] in activity.USES and group["type"] not in STORIES:
            out.append(dict(kind="dressing", use=group["type"], id=f"story{j}",x=x,z=z,yaw=math.degrees(a),seed=brief.get("seed",7)+j,repair=group.get("repair",False)))
            continue
        if group["type"] not in STORIES:
            raise ValueError("Unrecognised activity "+group["type"]+". Define its equipment, support and clear working space using form parts or custom assets.")
        for i, (kind, u, v) in enumerate(STORIES[group["type"]]):
            out.append(
                dict(
                    kind=kind,
                    id=f"story{j}_{i}",
                    x=x + u * math.cos(a) + v * math.sin(a),
                    z=z - u * math.sin(a) + v * math.cos(a),
                    yaw=math.degrees(a),
                    seed=brief.get("seed", 7) + i,
                    repair=True,
                    optional=True,
                    zone=group.get("zone", ""),
                )
            )
    return out


def finish(k, spec, w, h, end, sx, sy, roof):
    from pieces import tube

    patina = spec.get("condition", "kept")
    rng = random.Random(spec.get("seed", 7))
    aged = patina in ("aged", "ruin")
    metal = (78, 96, 99) if not aged else (96, 81, 62)
    wood = spec.get("wood", (92, 56, 38))
    wall = spec.get("stone", (177, 166, 145))

    def box(group, c, p, d):
        k.box(group, c, p, d)

    # Drain drops and bands follow both returns rather than obstructing front door openings.
    if spec.get("drainage", spec.get("style", "shop") != "shoji"):
        for s in (-1, 1):
            x = s * (w / 2 + 0.48)
            tube(k, "Metal", metal, (x, 0.42, 1.94), (x, h + 0.13, 1.94), 0.136, n=10)
            tube(k, "Metal", metal, (x, 0.42, 1.94), (x + s * 0.43, 0.26, 1.94), 0.151, n=10)
            for y in range(2, int(h), 4):
                tube(k, "Metal", tint(metal, 1.32), (x, y, 1.94), (x, y + 0.131, 1.94), 0.188, n=10)
            tube(k, "Metal", metal, (x, h + 0.11, 1.94), (s * (w / 2 + 1.24), h + 0.29, 1.94), 0.14)
            tube(
                k,
                "Metal",
                metal,
                (s * (w / 2 + 1.24), h + 0.29, -1.36),
                (s * (w / 2 + 1.24), h + 0.29, end + 1.36),
                0.174,
            )
    if spec.get("services", False):
        for j in range(3):
            x = w * 0.22 + j * 1.5
            box("Metal", metal, (x, 3.1, end + 0.29), (1.32, 2.02, 0.55))
            for i in range(6):
                box("Metal", tint(metal, 0.42), (x, 2.5 + i * 0.18, end + 0.58), (0.88, 0.065, 0.072))
            tube(k, "Metal", metal, (x, 4, end + 0.31), (x, h * 0.8, end + 0.31), 0.083)
    if spec.get("doors"):
        for side in (-1, 1):
            x = side * (sx * 2.5 + 0.09)
            leaf = 2.46 * sx
            box("Door", wood, (x, 4 * sy, 1 + leaf / 2), (0.16, 7.95 * sy, leaf))
            for y in (1.3 * sy, 6.7 * sy):
                box("Metal", metal, (x - side * 0.1, y, 1.54), (0.08, 0.17, 1.01))
                tube(k, "Metal", metal, (x, y - 0.2, 1.08), (x, y + 0.2, 1.08), 0.124)
            tube(
                k,
                "Gilt",
                (218, 163, 61),
                (x, 3.6, leaf + 0.65),
                (x - side * 0.23, 3.6, leaf + 0.65),
                0.116,
            )
    if aged:
        for side in (-1, 1):
            for j in range(max(2, int(end / 2))):
                x = side * (w / 2 + 0.16)
                z = rng.uniform(2, end - 2)
                box(
                    "Moss",
                    tint((85, 102, 57), rng.uniform(0.71, 1.2)),
                    (x, 0.22, z),
                    (0.39, rng.uniform(0.18, 0.58), rng.uniform(0.33, 1.04)),
                )
            for j in range(4 if patina == "ruin" else 1):
                x = side * rng.uniform(1, w * 0.41)
                y = rng.uniform(0.8, h - 0.8)
                for i in range(4):
                    dx = rng.uniform(-0.25, 0.25)
                    tube(
                        k,
                        "Crack",
                        tint(wall, 0.48),
                        (x, y, end + 0.012),
                        (x + dx, y - 0.31, end + 0.012),
                        0.024,
                        n=4,
                    )
                    x += dx
                    y -= 0.31
    if spec.get("condition") == "ruin":
        for j in range(11):
            x = rng.uniform(-w * 0.4, w * 0.4)
            k.box(
                "Board",
                wood,
                (x, 0.13, end + rng.uniform(1, 2.5)),
                (rng.uniform(0.35, 1.6), 0.19, 0.33),
                rng.uniform(-0.2, 0.2),
            )
