"""Select scene-wide and per-feature art direction from the brief, view analysis and explicit overrides."""

import random
import re
from collections import Counter
from math import cos, pi, sin, tau

import numpy as np
from kit_geometry import Kit, add, radial, tint
from pieces import tube
from reference_fit import photo
import visual_quality

STYLES = {
    "classic": ("stud", "low", "flat", "block", "flat", "bright"),
    "minimal": ("rounded", "low", "flat", "simple", "flat", "soft"),
    "lowpoly": ("faceted", "low", "flat", "simple", "flat", "bright"),
    "anime": ("painted", "medium", "paint", "layered", "paint", "soft"),
    "cozy": ("rounded", "medium", "paint", "layered", "paint", "warm"),
    "stylized": ("leafy", "high", "paint", "layered", "paint", "soft"),
    "realistic": ("leafy", "high", "pbr", "ornate", "pbr", "natural"),
    "gothic": ("leafy", "high", "pbr", "ornate", "pbr", "dusk"),
}
CUES = {
    "classic": "classic roblox|studs|studdy|studded|studify|brickbuilt",
    "minimal": "minimal|blobby|blob trees|simple|rounded|toy|cute|cartoon",
    "lowpoly": "low[ -]?poly|faceted|angular|flat shaded",
    "anime": "anime|cel shaded|hand.painted|watercolou?r",
    "cozy": "co[sz]y|storybook|pastel|cottagecore",
    "stylized": "styli[sz]ed realism|detailed|styli[sz]ed|fantasy",
    "realistic": "photo.real|realistic|realism|physical|naturalistic|pbr",
    "gothic": "gothic|dark fantasy|horror|haunted",
}


def infer(brief):
    brief = visual_quality.resolve_brief(brief)
    text = brief.get("concept", "").lower()
    votes = Counter()
    evidence = []
    for c in brief.get("views", []):
        if "image" not in c:
            continue
        a = np.asarray(photo(c["image"]).resize((224, 144)), float) / 255
        contrast = np.max(a, axis=2) - np.min(a, axis=2)
        gray = a @ np.array([0.213, 0.715, 0.072])
        dif = np.abs(np.diff(gray, axis=1))
        detail = float(np.mean(dif > 0.064))
        flat = float(np.mean(dif < 0.009))
        saturation = float(np.mean(contrast))
        style = (
            "minimal"
            if flat > 0.77
            else "lowpoly"
            if flat > 0.58
            else "gothic"
            if gray.mean() < 0.26 and saturation < 0.18
            else "realistic"
            if detail > 0.17 and saturation < 0.24
            else "anime"
            if saturation > 0.32
            else "stylized"
        )
        evidence.append(
            dict(view=c["id"], flat=flat, edgeDensity=detail, chroma=saturation, suggestion=style)
        )
        votes[style] += c.get("weight", 1)
        if c.get("observedStyle"):
            votes[c["observedStyle"]] += 4 * c.get("weight", 1)
    global_text = re.sub(
        r"\b(?:simple|detailed|blob|rounded|faceted|leafy|ornate|realistic) (?:trees|windows|props|buildings|roads|water|grass)\b",
        "",
        text,
    )
    for style, pattern in CUES.items():
        votes[style] += 5 * len(re.findall(r"\b(?:" + pattern + r")\b", global_text))
    chosen = brief.get("style", "auto")
    if chosen == "auto":
        chosen = votes.most_common(1)[0][0] if sum(votes.values()) else "stylized"
    custom = chosen not in STYLES
    basis = "stylized" if custom else chosen
    if custom or brief.get("style","auto")=="auto":
        basis = brief.get("artDirection",{}).get("basis",basis)
    if basis not in STYLES:
        raise ValueError("Choose a supported rendering basis for the custom style")
    values = dict(zip(("trees", "detail", "materials", "windows", "terrain", "light"), STYLES[basis]))
    values["grass"] = (
        "blades" if values["detail"] == "high" else "tufts" if values["detail"] == "medium" else "patch"
    )
    for k in ("architecture", "props", "water", "effects", "roads"):
        values[k] = values["detail"]
    # Explicit per-category descriptions beat a global hint. The authoring agent can supply observations per feature.
    for words, key, val in [
        ("simple trees|blob trees|rounded trees", "trees", "rounded"),
        ("detailed trees|leafy trees", "trees", "leafy"),
        ("simple windows", "windows", "simple"),
        ("ornate windows|arched windows", "windows", "ornate"),
        ("tall grass|individual blades", "grass", "blades"),
        ("simple props", "props", "low"),
        ("simple buildings", "architecture", "low"),
        ("detailed buildings", "architecture", "high"),
        ("faceted trees", "trees", "faceted"),
        ("detailed props", "props", "high"),
        ("simple roads", "roads", "low"),
        ("detailed roads", "roads", "high"),
        ("simple water", "water", "low"),
        ("reflective water|realistic water", "water", "high"),
    ]:
        if re.search(words, text):
            values[key] = val
    values.update(brief.get("features", {}))
    values.update(visual_quality.features(visual_quality.mode(brief.get("quality","auto"))))
    values.update(language(brief,values))
    return {
        "style": chosen,
        "basis":basis,
        "language":brief.get("artDirection",{}),
        "needsDesign":custom and not brief.get("artDirection"),
        "features": values,
        "evidence": evidence,
        "votes": dict(votes),
        "confidence": "explicit" if brief.get("style", "auto") != "auto" else "heuristic, inspect views",
    }


def directions(art, obj, brief):
    opts = {
        **art["features"],
        **brief.get("zones", {}).get(obj.get("zone"), {}),
        **obj.get("features", {}),
    }
    opts.update(visual_quality.features(art['features'].get('quality','auto')))
    opts.update(language(brief,opts,obj))
    return opts


def language(brief,features,obj=None):
    """Cost tier sets density. Preserve authored shape, palette and finish choices."""
    if not (brief.get('design') or brief.get('artDirection')):
        return {}
    choices={**brief.get('features',{}),**brief.get('artDirection',{}).get('features',{})}
    if obj:
        choices.update(brief.get('zones',{}).get(obj.get('zone'),{}))
        choices.update(obj.get('features',{}))
    out={k:v for k,v in choices.items() if k in ('trees','windows','light','materials','terrain','grass')}
    if features.get('studs'):
        out.update(trees='stud',grass='stepped' if features.get('quality')=='studhigh' else 'ground')
    if features.get('quality') in visual_quality.FLAT:
        out.update(grass='ground',materials='flat',terrain='flat')
    return out


def simple_tree(form, kind, height, seed, far):
    k = Kit()
    rng = random.Random(seed)
    leaf = (
        (242, 149, 182)
        if kind in ("sakura", "orchard", "wisteria")
        else (233, 169, 49)
        if kind in ("autumn", "golden", "maple")
        else (99, 167, 71)
    )
    bark = (119, 76, 49)
    if form == "stud":
        k.box("Bark", bark, (0, height * 0.27, 0), (height * 0.115, height * 0.56, height * 0.115))
        for j in range(3):
            size = height * (0.62 - 0.105 * j)
            k.box(
                "Foliage",
                tint(leaf, 0.84 + j * 0.11),
                (0, height * (0.54 + j * 0.18), 0),
                (size, height * 0.20, size),
            )
        return k
    tube(k, "Bark", bark, (0, -0.02, 0), (0, height * 0.68, 0), height * 0.068, height * 0.032, 8)
    if kind == "dead":
        return k
    for j in range(3 if kind in ("pine", "snowpine", "redwood") else 1 if far else 4):
        a = tau * j / 3
        pine = kind in ("pine", "snowpine", "redwood")
        h = (0.49 + j * 0.16 if pine else 0.73 if j == 0 else 0.60 + rng.random() * 0.09) * height
        p = radial(a, 0 if pine or j == 0 else height * 0.18, h)
        if j and not pine:
            tube(k, "Bark", bark, (0, height * 0.4, 0), p, height * 0.034, height * 0.018, 6)
        r = height * ((0.32 - j * 0.056) if pine else (0.33 if j == 0 else 0.221))
        col = tint(leaf, 0.87 + 0.08 * j)
        if pine:
            tube(
                k,
                "Foliage",
                col,
                add(p, (0, -0.08 * height, 0)),
                add(p, (0, 0.19 * height, 0)),
                r,
                0.01,
                9,
            )
            continue
        n = 7 if far or form == "faceted" else 16
        rows = 4 if n == 7 else 10
        rings = []
        for l in range(rows + 1):
            angle = (l / rows - 0.5) * pi * 0.98
            ring = [
                add(p, radial(i * tau / n + 0.14 * l, cos(angle) * r, sin(angle) * r * 0.8))
                for i in range(n)
            ]
            if rings:
                for i in range(n):
                    k.face(
                        "Foliage",
                        tint(col, 0.74 + 0.37 * l / rows),
                        rings[-1][i - 1],
                        ring[i - 1],
                        ring[i],
                        rings[-1][i],
                    )
            rings.append(ring)
        k.face("Foliage", col, *rings[0])
        k.face("Foliage", col, *reversed(rings[-1]))
    return k
