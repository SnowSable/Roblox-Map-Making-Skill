"""Visual design choices, independent of device budgets and gameplay."""

import colorsys
from functools import lru_cache
from kit_geometry import Kit

MODES = ("auto", "high", "medium", "low", "slop")
STUD_MODES = tuple("stud" + q for q in MODES[1:])
MODES += STUD_MODES
FLAT = ("low", "slop", "studlow", "studslop")


def base(q):
    return q[4:] if q in STUD_MODES else q


def mode(value):
    if isinstance(value, str):
        name = (
            value.strip()
            .lower()
            .removeprefix("/")
            .replace("_", " ")
            .replace("-", " ")
            .removesuffix(" quality")
            .strip()
        )
        if name in MODES:
            return name
    raise ValueError("quality must be one of " + ", ".join(MODES))


def resolve_brief(brief, override=None):
    """Read one standalone prefix from the user's concept, never from reference files."""
    words = brief.get("concept", "").split(None, 1)
    if words and words[0].casefold() == "$kyronixstudiosmaps":
        words = words[1].split(None, 1) if len(words) > 1 else []
    shortcuts = {"/" + name: name for name in MODES}
    token = words[0].casefold() if words else ""
    if token == "/galaxy":
        rest = words[1] if len(words)>1 else ""
        terms = rest.split(None,1)
        if terms and terms[0].lower().lstrip("/") in MODES:
            brief=dict(brief,quality=mode(terms[0]))
            rest=terms[1] if len(terms)>1 else ""
            if rest.split() and rest.split()[0].lower() in shortcuts:
                raise ValueError("Choose one quality")
        brief=dict(brief,galaxy=brief.get("galaxy",{}),concept=rest)
        words=[]
    if token == "/zone" or (
        token.startswith("/zone") and token[5:] in (*MODES, "stud")
    ):
        rest = words[1] if len(words) > 1 else ""
        choice = token[5:]
        terms = rest.split(None, 1)
        if not choice and terms and terms[0].casefold().lstrip("/") in (*MODES, "stud"):
            choice = terms[0].casefold().lstrip("/")
            rest = terms[1] if len(terms) > 1 else ""
        if choice == "stud":
            terms = rest.split(None, 1)
            if terms and terms[0].casefold().lstrip("/") in (
                "high",
                "medium",
                "low",
                "slop",
            ):
                choice += terms[0].casefold().lstrip("/")
                rest = terms[1] if len(terms) > 1 else ""
            else:
                choice = "studmedium"
        if rest.split() and rest.split()[0].casefold() in shortcuts:
            raise ValueError("Choose one map quality shortcut per request")
        brief = dict(
            brief,
            zone=brief.get("zone", {}),
            quality=choice or brief.get("quality", "studmedium"),
            concept=rest,
        )
        words = []
    selected = shortcuts.get(words[0].casefold()) if words else None
    if selected is not None:
        text = words[1] if len(words) > 1 else ""
        if text.split(None, 1) and text.split(None, 1)[0].casefold() in shortcuts:
            raise ValueError("Choose one map quality shortcut per request")
        brief = dict(brief, concept=text, quality=selected)
    if override is not None or "quality" in brief:
        return dict(
            brief, quality=mode(override if override is not None else brief["quality"])
        )
    return brief


def features(q):
    if q == "auto":
        return {}
    if q in STUD_MODES:
        return dict(
            features(base(q)), quality=q, trees="stud", grass="stepped" if q=="studhigh" else "ground", studs=True
        )
    level = "low" if q in FLAT else q
    trees, grass, windows, materials, light = {
        "high": ("leafy", "blades", "ornate", "pbr", "natural"),
        "medium": ("painted", "tufts", "layered", "paint", "soft"),
        "low": ("rounded", "ground", "flat", "flat", "soft"),
        "slop": ("rounded", "ground", "flat", "flat", "bright"),
    }[q]
    return dict(
        quality=q,
        detail=level,
        architecture=level,
        props=level,
        roads=level,
        effects=level,
        water=level,
        trees=trees,
        grass=grass,
        windows=windows,
        materials=materials,
        light=light,
        terrain=materials,
    )


def surface(o, q, profile):
    q = base(q)
    if q == "auto":
        return
    if q == "high" and o.get("style") != "shoji" and not o.get("wallFinish") and "masonry" not in o:
        o["masonry"] = "brick"
    if q == "medium" or q in FLAT:
        o["relief"] = False
    if q in FLAT:
        o["pipes"] = False
        o["flatFacade"] = True
        if o["kind"] == "building":
            o["masonry"] = None


def roads(settings, q):
    stud = q in STUD_MODES
    q = base(q)
    if stud:
        pal = settings["palette"] = dict(settings.get("palette", {}))
        pal.setdefault("grass", [123, 190, 62] if q != "slop" else [126, 220, 39])
        pal.setdefault("water", [45, 185, 214])
        pal.setdefault("road", [191, 100, 78] if q != "slop" else [229, 37, 58])
    if q == "auto":
        return
    if q in FLAT:
        palette = dict(settings.get("palette", {}))
        if not stud and not (settings.get("design") or settings.get("artDirection")):
            palette.update(grass=[91, 164, 72] if q == "low" else [80, 246, 42])
        palette.setdefault("road", [83, 87, 94])
        settings["palette"] = palette
    for r in settings["roads"]:
        if q in ("high", "medium") and "lanes" not in r and r.get("width", 10) < 6:
            r["lanes"] = max(1, int(r.get("width", 10) // 2))
            if r.get("width", 10) < 2 and not r.get("finish"):
                r["finish"] = "plain"
        if q in FLAT:
            r.update(
                finish="plain",
                drains=False,
                studs=False,
                repairs=False,
                crown=0,
                wear=0,
            )
        elif q == "medium":
            r.update(drains=False, studs=False, repairs=False, crown=0, wear=0.16)
            if r.get("type", "street") == "street":
                r.setdefault("finish", "asphalt")
        elif r.get("type", "street") in (
            "street",
            "asphalt",
            "highway",
            "freeway",
            "motorway",
        ):
            r.setdefault("finish", "asphalt")
            r.setdefault("repairs", True)
            r.setdefault("studs", True)


def sky_options(brief, art, look):
    q = base(art["features"].get("quality"))
    if q in FLAT:
        if q == "slop":
            look.update(
                sky=[0.095, 0.56, 1],
                ambient=1.08,
                sun=2.65,
                sunColor=[1, 0.98, 0.94],
                softness=13,
            )
            look.pop("haze", None)
        return dict(brief, clouds=False)
    if q in ("high", "medium"):
        request = brief.get("clouds", look.get("clouds", "auto"))
        if q == "medium" and isinstance(request, dict):
            return dict(brief, clouds=request.get("preset", "fair"))
        if request == "auto" and not brief.get("indoorOnly"):
            import sky

            probe = dict(look)
            sky.settings(brief, art, probe)
            if not probe.get("clouds") and not any(
                v in brief.get("concept", "").lower()
                for v in ("clear sky", "cloudless")
            ):
                return dict(
                    brief,
                    clouds="storm" if art["features"]["mood"] == "evil" else "fair",
                )
    return brief


@lru_cache(maxsize=4096)
def vivid(rgb):
    h, s, v = colorsys.rgb_to_hsv(*(max(0, min(255, x)) / 255 for x in rgb))
    if s < 0.08:
        return tuple(round(x) for x in rgb)
    return tuple(
        round(x * 255)
        for x in colorsys.hsv_to_rgb(
            h, min(1, s * 1.65 + 0.18), min(1, v * 1.2 + 0.085)
        )
    )


def bright(c):
    if isinstance(c[0], (tuple, list)):
        return tuple(vivid(tuple(a)) for a in c)
    return vivid(tuple(c))


def palette(kit, q):
    if q in STUD_MODES:
        if q == "studslop":
            for role, faces in kit.groups.items():
                kit.groups[role] = [(p, n, bright(c)) for p, n, c in faces]
        return
    q = base(q)
    if q not in FLAT:
        return
    for role, faces in kit.groups.items():
        if role == "Ground":
            color = (91, 164, 72) if q == "low" else (80, 246, 42)
            kit.groups[role] = [(p, n, color) for p, n, _ in faces]
        elif q == "slop":
            kit.groups[role] = [(p, n, bright(c)) for p, n, c in faces]


def flat_window(style, bays, glass, depth):
    if (
        style not in ("arcade", "dormer", "gable")
        or not 1 <= bays <= 16
        or glass not in ("open", "clear", "sky", "night")
    ):
        raise ValueError("invalid window settings")
    k = Kit()
    w = 11 if style == "arcade" else 12
    h = {"arcade": 19.58, "dormer": 10.62, "gable": 12.93}[style]
    d = depth if depth is not None else (2.35 if style == "arcade" else 0.84)
    if d < 0.55:
        raise ValueError("wall depth must be >= 0.55")
    for j in range(bays):
        x = w * (j - (bays - 1) / 2)
        for sign in (-1, 1):
            k.box(
                "Wall",
                (207, 199, 175),
                (x + sign * w * 0.4, h / 2, d / 2),
                (w * 0.2, h, d),
            )
            k.box(
                "Wall",
                (207, 199, 175),
                (x, h * (0.5 + sign * 0.44), d / 2),
                (w * 0.6, h * 0.12, d),
            )
        if glass != "open":
            k.box(
                "Pane",
                (54, 72, 103) if glass == "night" else (100, 180, 220),
                (x, h / 2, d / 2),
                (w * 0.6, h * 0.76, d),
            )
    return k
