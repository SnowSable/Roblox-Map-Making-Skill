"""Shared construction primitives. Plan coordinates are (u,v), elevation is native to the part."""

import math

import shapely as sh

from kit_geometry import tint


def report(k):
    if not hasattr(k, "construction"):
        k.construction = {}
    return k.construction


def polygons(shape):
    """Extract only finite area components after intersecting courses with shared boundaries."""
    if shape.is_empty:
        return
    if shape.geom_type == "Polygon":
        if shape.area > 1e-7:
            yield shape
    elif hasattr(shape, "geoms"):
        for p in shape.geoms:
            yield from polygons(p)


def prism(k, role, col, shape, point, low, high, *, shade=.81):
    """Extrude clipped polygons, including internal rings. Clockwise UV points face outward.

    point(u,v,elevation) can also shear, grade or bend a section. Triangulate both caps
    from the same vertices so the returns match even at a concave roof penetration.
    """
    area = 0.
    for part in polygons(shape):
        part = sh.orient_polygons(part, exterior_cw=True)
        rings = [list(ring.coords)[:-1] for ring in (part.exterior, *part.interiors)]
        if len(rings) == 1 and len(rings[0]) <= 4 and part.equals(part.convex_hull):
            caps = rings
        else:
            caps = [list(sh.orient_polygons(tri, exterior_cw=True).exterior.coords)[:-1]
                    for tri in sh.constrained_delaunay_triangles(part).geoms]
        points = {p: (point(*p, low), point(*p, high)) for ring in rings for p in ring}
        edge = tint(col, shade)
        for loop in caps:
            k.face(role, col, *(points[p][1] for p in loop))
            k.face(role, edge, *(points[p][0] for p in reversed(loop)))
        for loop in rings:
            for i, p in enumerate(loop):
                a, b = points[loop[i-1]], points[p]
                k.face(role, edge, a[0], b[0], b[1], a[1])
        area += part.area
    return area


def divisions(lo, hi, pitch, shift=0., minimum=.18, origin=0.):
    """Set out from one common datum. Share a short offcut with its neighbor."""
    if not (hi > lo and pitch > 0):
        raise ValueError("invalid course extent or pitch")
    phase = origin + pitch * shift
    i = math.floor((lo-phase) / pitch) + 1
    pts = [lo]
    while (at := phase + i * pitch) < hi - 1e-7:
        if min(at-lo, hi-at) >= minimum:
            pts.append(at)
        i += 1
    pts.append(hi)
    return list(zip(pts, pts[1:]))

