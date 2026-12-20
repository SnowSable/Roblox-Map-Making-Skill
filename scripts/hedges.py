"""Arc-length hedge runs in local studs. Gaps are distances along the centre line."""

from math import ceil, hypot, sin, cos, tau
from shapely.geometry import LineString
from shapely.ops import substring


def runs(o, ground):
    length = o.get("length", 6)
    path = o.get("path", [[-length / 2, 0], [length / 2, 0]])
    if "radius" in o:
        r = o["radius"]
        if r <= 0:
            raise ValueError("positive hedge radius required")
        n = max(16, ceil(tau * r / 1.5))
        path = [(r * cos(tau * i / n), r * sin(tau * i / n)) for i in range(n + 1)]
    if len(path) < 2 or any(len(p) != 2 for p in path):
        raise ValueError("hedge path needs local x,z pairs")
    line = LineString(path)
    if line.length < 0.1 or line.length > 500:
        raise ValueError("split hedge into runs of 0.1 to 500 studs")
    last = 0
    for start, end in sorted(o.get("gaps", [])) + [(line.length, line.length)]:
        if not last <= start <= end <= line.length:
            raise ValueError("check hedge gap distances")
        if start - last > 0.01:
            pts = list(substring(line, last, start).coords)
            for a, b in zip(pts, pts[1:]):
                x, z = a
                dx, dz = b[0] - x, b[1] - z
                length = hypot(dx, dz)
                if length < 0.001:
                    continue
                count = ceil(length / 2)
                for j in range(count):
                    u = x + dx * j / count
                    v = z + dz * j / count
                    yield (
                        u,
                        v,
                        dx / length,
                        dz / length,
                        length / count,
                        ground(u, v),
                        ground(u + dx / count, v + dz / count),
                    )
        last = end
