"""Concentric circular fanlights shared by cut-through bays and full buildings."""

from math import pi, sin, cos, sqrt
from kit_geometry import Kit, tint
from pieces import tube


def tracery(k, x, spring, r, z, col, pattern="fan", n=48):
    from windows import arc

    if pattern == "plain":
        return
    if pattern == "grid":
        for i in [-1, 0, 1]:
            offset = i * r * 0.5
            h = sqrt(r * r - offset * offset)
            k.box("Lead", col, (x + offset, spring + h / 2, z), (0.075, h, 0.084))
        return
    if pattern not in ("fan", "sunburst"):
        raise ValueError("fanlight must be fan, sunburst, plain or grid")
    inner = r * (0.405 if pattern == "fan" else 0.22)
    line = min(0.078, r * 0.035)
    arc(k, "Lead", col, x, spring, inner - line * 0.5, inner + line * 0.5, z - 0.052, z + 0.052, n)
    count = 6 if pattern == "fan" else 10
    for i in range(1, count):
        a = i * pi / count

        def p(length):
            return x + length * cos(a), spring + length * sin(a), z

        tube(k, "Lead", col, p(inner), p(r), line * 0.46, n=8)


def insert(target, o, idx, x, y, z, w, h, tier, use, real, axis="x", direction=1, depth=0.98):
    """Fit inside an existing rectangular structural opening. Local exterior faces -Z."""
    import window_dressing
    from windows import arc

    k = Kit()
    R = w / 2
    if h <= R + 0.48:
        raise ValueError("arched opening needs taller straight jambs")
    r = R - 0.164
    spring = h - R
    n = 48 if tier in ("high", "hero") else 24
    col = tuple(o.get("archColor", (222, 205, 170)))
    wall = tuple(o.get("wall", (157, 141, 117)))

    def pt(i, rad, t):
        a = i * pi / n
        return rad * cos(a), spring + rad * sin(a), t

    for i in range(n):
        a, b = pt(i, R, 0), pt(i + 1, R, 0)
        for t in [-depth / 2, depth / 2]:
            u, v = pt(i, R, t), pt(i + 1, R, t)
            points = [u, v, (b[0], h, t), (a[0], h, t)]
            if i == n // 2 - 1:
                points.pop(2)
            if i == n // 2:
                points.pop()
            k.face("Reveal", wall, *(points if t < 0 else points[::-1]))
        k.face(
            "Reveal",
            wall,
            pt(i, R, -depth / 2),
            pt(i, R, depth / 2),
            pt(i + 1, R, depth / 2),
            pt(i + 1, R, -depth / 2),
        )
        k.face("Glass", (186, 207, 227), (0, spring, 0), pt(i + 1, r, 0), pt(i, r, 0))
    k.face("Glass", (186, 207, 227), (-r, 0, 0), (-r, spring, 0), (r, spring, 0), (r, 0, 0))
    for radius, band, t, gain in [
        (R, 0.173, -0.155, 0.79),
        (R - 0.05, 0.058, -0.224, 1.16),
        (R - 0.145, 0.046, -0.181, 0.97),
    ]:
        arc(k, "Frame", tint(col, gain), 0, spring, radius - band, radius, t, 0.052, n)
        for s in (-1, 1):
            k.box(
                "Frame",
                tint(col, gain),
                (s * (radius - band / 2), spring / 2, (t + 0.052) / 2),
                (band, spring, 0.052 - t),
            )
    k.box("Frame", col, (0, spring, -0.106), (2 * r, 0.124, 0.21))
    k.box("Frame", col, (0, spring / 2, -0.083), (0.092, spring, 0.152))
    k.box("Lead", col, (0, spring * 0.54, -0.048), (2 * r, 0.053, 0.075))
    tracery(k, 0, spring, r, -0.073, col, o.get("window", {}).get("fanlight", "fan"), n)
    for role, fs in k.groups.items():

        def world(p):
            a, b, c = p
            return (x + a, y + b, z + c * direction) if axis == "x" else (x + c * direction, y + b, z - a)

        for tri, _, shade in fs:
            target.face(role, shade, *(world(p) for p in (tri if direction == 1 else tri[::-1])))
    window_dressing.dress(
        target,
        dict(o, _head=(h + 0.22) / spring),
        idx,
        x,
        y,
        z,
        2 * r,
        spring,
        tier,
        use,
        real,
        axis,
        direction,
    )
