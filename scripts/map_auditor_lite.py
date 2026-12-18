#!/usr/bin/env python3
"""
KyronixStudiosMaps Offline .rbxlx / .rbxmx Map Spatial, Coplanar Z-Fight & Budget Auditor.

Checks:
1. Studify 0.0001 Coplanar Z-Fighting Sweep across BOTH axis-aligned AND oriented/rotated
   Workspace BaseParts (spline roads, angled roofs, diagonal walls) via 2D SAT face-overlap
   detection, with non-destructive `--fix-zfight-out` XML auto-nudging on the exact local axis.
2. Unanchored static parts (excluding Tools/Accessories).
3. R15 door (< 7.0s) & portal/arch (< 12.0s) height clearances.
4. Invisible colliding traps (Transparency >= 0.95 & CanCollide == true without collider naming).
5. Part/light/emitter counts and likely collidable leaf or crown geometry.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

BASEPART_CLASSES = {
    "Part",
    "WedgePart",
    "CornerWedgePart",
    "MeshPart",
    "TrussPart",
    "SpawnLocation",
    "UnionOperation",
    "PartOperation",
    "Seat",
    "VehicleSeat",
}

COLLIDER_NAME_HINTS = (
    "collider",
    "walkcol",
    "barrier",
    "wall",
    "gate",
    "laser",
    "border",
    "floor",
    "spawn",
    "zone",
    "pad",
    "hitbox",
    "trigger",
    "bound",
)

SUB_DECOR_HINTS = ("trim", "emblem", "brace", "knob", "handle", "hinge", "decor", "sign", "frame", "glass", "pane")


@dataclass
class PartRecord:
    referent: str
    cls: str
    name: str
    path: str
    pos: tuple[float, float, float]
    rot: tuple[float, float, float, float, float, float, float, float, float]
    size: tuple[float, float, float]
    size_tag: str
    axis_aligned: bool
    anchored: bool
    can_collide: bool
    transparency: float
    cast_shadow: bool
    in_tool: bool

    @property
    def bounds(self) -> tuple[float, float, float, float, float, float]:
        x, y, z = self.pos
        r00, r01, r02, r10, r11, r12, r20, r21, r22 = self.rot
        hx, hy, hz = self.size[0] * 0.5, self.size[1] * 0.5, self.size[2] * 0.5
        ex = abs(r00) * hx + abs(r01) * hy + abs(r02) * hz
        ey = abs(r10) * hx + abs(r11) * hy + abs(r12) * hz
        ez = abs(r20) * hx + abs(r21) * hy + abs(r22) * hz
        return (x - ex, x + ex, y - ey, y + ey, z - ez, z + ez)


def _read_prop_dict(props_el: ET.Element | None) -> dict[str, ET.Element]:
    out: dict[str, ET.Element] = {}
    if props_el is None:
        return out
    for child in props_el:
        nm = child.attrib.get("name")
        if nm:
            out[nm] = child
    return out


def _float_child(parent: ET.Element | None, tag: str, default: float = 0.0) -> float:
    if parent is None:
        return default
    el = parent.find(tag)
    if el is not None and el.text is not None:
        try:
            return float(el.text.strip())
        except ValueError:
            return default
    return default


def _parse_bool(el: ET.Element | None, default: bool) -> bool:
    if el is None or el.text is None:
        return default
    return el.text.strip().lower() == "true"


def _parse_float(el: ET.Element | None, default: float) -> float:
    if el is None or el.text is None:
        return default
    try:
        return float(el.text.strip())
    except ValueError:
        return default


def collect_workspace_parts(
    root: ET.Element,
) -> tuple[list[PartRecord], dict[str, int], list[tuple[str, float]]]:
    ws_nodes = [it for it in root.findall("./Item") if it.attrib.get("class") == "Workspace"]
    walk_roots = ws_nodes if ws_nodes else root.findall("./Item")

    parts: list[PartRecord] = []
    stats = {"lightsTotal": 0, "lightsShadowed": 0, "particleEmitters": 0, "meshParts": 0}
    door_models: list[tuple[str, float]] = []

    def walk(item: ET.Element, ancestry: list[str], in_tool: bool, in_door_model: bool) -> None:
        cls = item.attrib.get("class", "")
        props_el = item.find("Properties")
        pdict = _read_prop_dict(props_el)
        name_el = pdict.get("Name")
        name = name_el.text if (name_el is not None and name_el.text) else cls
        cur_path = "/".join(ancestry + [name])
        now_in_tool = in_tool or (cls in ("Tool", "Accessory"))
        now_in_door = in_door_model or (cls == "Model" and "door" in name.lower())

        if cls in ("PointLight", "SpotLight", "SurfaceLight"):
            stats["lightsTotal"] += 1
            if _parse_bool(pdict.get("Shadows"), False):
                stats["lightsShadowed"] += 1
        elif cls == "ParticleEmitter":
            stats["particleEmitters"] += 1

        if cls in BASEPART_CLASSES:
            if cls == "MeshPart":
                stats["meshParts"] += 1
            cf_el = pdict.get("CFrame")
            pos_el = pdict.get("Position")
            rot9 = (1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0)
            if cf_el is not None:
                px = _float_child(cf_el, "X", 0.0)
                py = _float_child(cf_el, "Y", 0.0)
                pz = _float_child(cf_el, "Z", 0.0)
                r00 = _float_child(cf_el, "R00", 1.0)
                r01 = _float_child(cf_el, "R01", 0.0)
                r02 = _float_child(cf_el, "R02", 0.0)
                r10 = _float_child(cf_el, "R10", 0.0)
                r11 = _float_child(cf_el, "R11", 1.0)
                r12 = _float_child(cf_el, "R12", 0.0)
                r20 = _float_child(cf_el, "R20", 0.0)
                r21 = _float_child(cf_el, "R21", 0.0)
                r22 = _float_child(cf_el, "R22", 1.0)
                rot9 = (r00, r01, r02, r10, r11, r12, r20, r21, r22)
                off_max = max(abs(r01), abs(r02), abs(r10), abs(r12), abs(r20), abs(r21))
                axis_aligned = off_max < 1e-3 and min(r00, r11, r22) > 0.999
            elif pos_el is not None:
                px = _float_child(pos_el, "X", 0.0)
                py = _float_child(pos_el, "Y", 0.0)
                pz = _float_child(pos_el, "Z", 0.0)
                axis_aligned = True
            else:
                px, py, pz = 0.0, 0.0, 0.0
                axis_aligned = True

            sz_key = "size" if "size" in pdict else ("Size" if "Size" in pdict else "size")
            sz_el = pdict.get("size") if "size" in pdict else pdict.get("Size")
            sx = _float_child(sz_el, "X", 4.0)
            sy = _float_child(sz_el, "Y", 1.2)
            sz = _float_child(sz_el, "Z", 2.0)

            rec = PartRecord(
                referent=item.attrib.get("referent", ""),
                cls=cls,
                name=name,
                path=cur_path,
                pos=(px, py, pz),
                rot=rot9,
                size=(sx, sy, sz),
                size_tag=sz_key,
                axis_aligned=axis_aligned,
                anchored=_parse_bool(pdict.get("Anchored"), False),
                can_collide=_parse_bool(pdict.get("CanCollide"), True),
                transparency=_parse_float(pdict.get("Transparency"), 0.0),
                cast_shadow=_parse_bool(pdict.get("CastShadow"), True),
                in_tool=now_in_tool,
            )
            parts.append(rec)

        before_len = len(parts)
        for child in item.findall("./Item"):
            walk(child, ancestry + [name], now_in_tool, now_in_door)
        if cls == "Model" and "door" in name.lower() and not in_door_model and len(parts) > before_len:
            sub_parts = parts[before_len:]
            min_y = min(sp.bounds[2] for sp in sub_parts)
            max_y = max(sp.bounds[3] for sp in sub_parts)
            door_models.append((cur_path, round(max_y - min_y, 3)))

    # An exported model may contain loose Parts or a named door as its root.
    for wr in walk_roots:
        walk(wr, [], False, False)

    return parts, stats, door_models


def audit_tree(root: ET.Element) -> dict:
    parts, stats, door_models = collect_workspace_parts(root)
    lights_total = stats["lightsTotal"]
    lights_shadowed = stats["lightsShadowed"]
    emitters_total = stats["particleEmitters"]
    mesh_parts = stats["meshParts"]

    # 1. Coplanar Z-Fight Sweep (axis-aligned + oriented/rotated OBBs) via XZ spatial hashing (cell size = 32 studs)
    cell_sz = 32.0
    cells: dict[tuple[int, int], list[int]] = defaultdict(list)
    sweep_indices = [
        i
        for i, pr in enumerate(parts)
        if pr.transparency < 0.95 and not pr.in_tool and min(pr.size) > 0.01
    ]
    for idx in sweep_indices:
        xmin, xmax, _, _, zmin, zmax = parts[idx].bounds
        cx0, cx1 = int(xmin // cell_sz), int(xmax // cell_sz)
        cz0, cz1 = int(zmin // cell_sz), int(zmax // cell_sz)
        # Skip huge baseplates covering thousands of cells against cell explosion unless needed
        if (cx1 - cx0 + 1) * (cz1 - cz0 + 1) > 400:
            continue
        for cx in range(cx0, cx1 + 1):
            for cz in range(cz0, cz1 + 1):
                cells[(cx, cz)].append(idx)

    seen_pairs: set[tuple[int, int]] = set()
    zfight_hits: list[dict] = []
    eps_plane = 0.00008
    min_ov = 0.05
    cos_parallel = 0.9998  # ~1.15 deg tolerance for coplanar rotated faces
    axis_names = ("X", "Y", "Z")

    def _dot3(u: tuple[float, float, float], v: tuple[float, float, float]) -> float:
        return u[0] * v[0] + u[1] * v[1] + u[2] * v[2]

    def _local_axes(pr: PartRecord) -> tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]:
        r00, r01, r02, r10, r11, r12, r20, r21, r22 = pr.rot
        return (
            (r00, r10, r20),
            (r01, r11, r21),
            (r02, r12, r22),
        )

    def _oriented_2d_rect_overlap(
        a: PartRecord,
        b: PartRecord,
        axes_a: tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]],
        axes_b: tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]],
        ia_norm: int,
        ib_norm: int,
    ) -> bool:
        """2D SAT overlap test (> min_ov) between face rectangles perpendicular to parallel normals."""
        a_inplane = [k for k in (0, 1, 2) if k != ia_norm]
        b_inplane = [k for k in (0, 1, 2) if k != ib_norm]
        ha = (a.size[0] * 0.5, a.size[1] * 0.5, a.size[2] * 0.5)
        hb = (b.size[0] * 0.5, b.size[1] * 0.5, b.size[2] * 0.5)
        delta = (b.pos[0] - a.pos[0], b.pos[1] - a.pos[1], b.pos[2] - a.pos[2])

        # Test all 4 in-plane separating axes (2 from A, 2 from B)
        for ax_idx in a_inplane:
            axis = axes_a[ax_idx]
            dist = abs(_dot3(delta, axis))
            ra = ha[ax_idx]
            rb = sum(hb[bk] * abs(_dot3(axes_b[bk], axis)) for bk in b_inplane)
            if (ra + rb - dist) <= min_ov:
                return False
        for bx_idx in b_inplane:
            axis = axes_b[bx_idx]
            dist = abs(_dot3(delta, axis))
            rb = hb[bx_idx]
            ra = sum(ha[ak] * abs(_dot3(axes_a[ak], axis)) for ak in a_inplane)
            if (ra + rb - dist) <= min_ov:
                return False
        return True

    def _check_pair(ia: int, ib: int) -> None:
        a, b = parts[ia], parts[ib]
        ax0, ax1, ay0, ay1, az0, az1 = a.bounds
        bx0, bx1, by0, by1, bz0, bz1 = b.bounds
        # Fast world-AABB reject (with eps_plane slack for touching coplanar faces)
        if (
            ax1 < bx0 - eps_plane
            or bx1 < ax0 - eps_plane
            or ay1 < by0 - eps_plane
            or by1 < ay0 - eps_plane
            or az1 < bz0 - eps_plane
            or bz1 < az0 - eps_plane
        ):
            return

        vol_a = a.size[0] * a.size[1] * a.size[2]
        vol_b = b.size[0] * b.size[1] * b.size[2]
        nudge_is_a = vol_a <= vol_b
        nudge_target = a if nudge_is_a else b

        if a.axis_aligned and b.axis_aligned:
            ov_x = min(ax1, bx1) - max(ax0, bx0)
            ov_y = min(ay1, by1) - max(ay0, by0)
            ov_z = min(az1, bz1) - max(az0, bz0)
            checks = []
            if ov_y > min_ov and ov_z > min_ov:
                if abs(ax0 - bx0) < eps_plane or abs(ax1 - bx1) < eps_plane:
                    checks.append("X")
            if ov_x > min_ov and ov_z > min_ov:
                if abs(ay0 - by0) < eps_plane or abs(ay1 - by1) < eps_plane:
                    checks.append("Y")
            if ov_x > min_ov and ov_y > min_ov:
                if abs(az0 - bz0) < eps_plane or abs(az1 - bz1) < eps_plane:
                    checks.append("Z")
            if checks:
                zfight_hits.append(
                    {
                        "axes": checks,
                        "oriented": False,
                        "partA": {"referent": a.referent, "path": a.path, "size": a.size},
                        "partB": {"referent": b.referent, "path": b.path, "size": b.size},
                        "nudgeReferent": nudge_target.referent,
                        "nudgeSizeTag": nudge_target.size_tag,
                        "nudgeAxis": checks[0],
                    }
                )
            return

        # Oriented / rotated OBB coplanar face check
        axes_a = _local_axes(a)
        axes_b = _local_axes(b)
        ha = (a.size[0] * 0.5, a.size[1] * 0.5, a.size[2] * 0.5)
        hb = (b.size[0] * 0.5, b.size[1] * 0.5, b.size[2] * 0.5)
        nudge_axes: list[str] = []
        for i_ax in range(3):
            na = axes_a[i_ax]
            for j_ax in range(3):
                nb = axes_b[j_ax]
                if abs(_dot3(na, nb)) < cos_parallel:
                    continue
                ca = _dot3(a.pos, na)
                cb = _dot3(b.pos, na)
                a_lo, a_hi = ca - ha[i_ax], ca + ha[i_ax]
                b_lo, b_hi = cb - hb[j_ax], cb + hb[j_ax]
                if abs(a_lo - b_lo) < eps_plane or abs(a_hi - b_hi) < eps_plane:
                    if _oriented_2d_rect_overlap(a, b, axes_a, axes_b, i_ax, j_ax):
                        ax_nm = axis_names[i_ax if nudge_is_a else j_ax]
                        if ax_nm not in nudge_axes:
                            nudge_axes.append(ax_nm)
        if nudge_axes:
            zfight_hits.append(
                {
                    "axes": nudge_axes,
                    "oriented": True,
                    "partA": {"referent": a.referent, "path": a.path, "size": a.size},
                    "partB": {"referent": b.referent, "path": b.path, "size": b.size},
                    "nudgeReferent": nudge_target.referent,
                    "nudgeSizeTag": nudge_target.size_tag,
                    "nudgeAxis": nudge_axes[0],
                }
            )

    for bucket in cells.values():
        n = len(bucket)
        if n < 2:
            continue
        for i in range(n):
            ia = bucket[i]
            for j in range(i + 1, n):
                ib = bucket[j]
                key = (ia, ib) if ia < ib else (ib, ia)
                if key in seen_pairs:
                    continue
                seen_pairs.add(key)
                _check_pair(ia, ib)

    # Also test giant slab indices (> 400 cells, e.g. Baseplate) directly against all other sweep parts
    huge_indices = [
        i
        for i in sweep_indices
        if ((int(parts[i].bounds[1] // cell_sz) - int(parts[i].bounds[0] // cell_sz) + 1)
            * (int(parts[i].bounds[5] // cell_sz) - int(parts[i].bounds[4] // cell_sz) + 1)) > 400
    ]
    for hi in huge_indices:
        for oi in sweep_indices:
            if hi == oi:
                continue
            key = (hi, oi) if hi < oi else (oi, hi)
            if key not in seen_pairs:
                seen_pairs.add(key)
                _check_pair(hi, oi)

    # 2. Unanchored static parts, invisible colliders, door/portal checks
    unanchored = [pr.path for pr in parts if not pr.anchored and not pr.in_tool]
    invisible_colliders = [
        pr.path
        for pr in parts
        if pr.transparency >= 0.95
        and pr.can_collide
        and not pr.in_tool
        and not any(h in pr.path.lower() for h in COLLIDER_NAME_HINTS)
    ]

    scale_warnings = []
    for d_path, d_h in door_models:
        if d_h < 7.0:
            scale_warnings.append({"kind": "door_model_short", "path": d_path, "height": d_h, "minRecommended": 7.0})
    for pr in parts:
        low = pr.name.lower()
        if any(s in low for s in SUB_DECOR_HINTS):
            continue
        if any(k in low for k in ("portal", "arch", "gate")) and "laser" not in low:
            if pr.size[1] < 12.0:
                scale_warnings.append(
                    {"kind": "portal_short", "path": pr.path, "height": round(pr.size[1], 2), "minRecommended": 12.0}
                )

    # Name-based advisory only. Tree trunks, explicit proxies and interactive items
    # can intentionally collide. Match whole tokens, including CamelCase names.
    def leaf_part(pr: PartRecord) -> bool:
        name = re.sub(r"([a-z])([A-Z])", r"\1 \2", pr.name).lower()
        tokens = set(re.findall(r"[a-z]+", name))
        return (bool(tokens & {"foliage", "leaves", "leaf", "needles", "fronds", "treetop", "blossoms", "grass", "grassblades"})
                and not tokens & {"collider", "proxy", "trunk", "hitbox", "door", "platform"})

    foliage = [pr.path for pr in parts if pr.can_collide and not pr.in_tool and leaf_part(pr)]
    oriented_zfight = sum(1 for h in zfight_hits if h.get("oriented"))
    return {
        "summary": {
            "workspaceBaseParts": len(parts),
            "meshParts": mesh_parts,
            "lightsTotal": lights_total,
            "lightsShadowed": lights_shadowed,
            "particleEmitters": emitters_total,
            "coplanarZFightPairs": len(zfight_hits),
            "orientedZFightPairs": oriented_zfight,
            "unanchoredParts": len(unanchored),
            "invisibleColliders": len(invisible_colliders),
            "scaleWarnings": len(scale_warnings),
            "collidableFoliage": len(foliage),
        },
        "zfightHits": zfight_hits,
        "unanchoredParts": unanchored[:50],
        "invisibleColliders": invisible_colliders[:50],
        "scaleWarnings": scale_warnings[:50],
        "collidableFoliage": foliage[:50],
    }


def apply_zfight_fix_preserve_xml(src_xml: str, zfight_hits: list[dict]) -> str:
    """Surgically nudge targeted BasePart size axes by +0.0002 while keeping CDATA scripts untouched."""
    nudge_map: dict[str, set[str]] = defaultdict(set)
    for hit in zfight_hits:
        ref = hit.get("nudgeReferent")
        if ref:
            for ax in hit.get("axes", []):
                nudge_map[ref].add(ax)

    if not nudge_map:
        return src_xml

    out_text = src_xml
    for ref, axes in nudge_map.items():
        # Match the specific Item block header containing referent="<ref>" and its first <Properties>...</Properties>
        pattern = re.compile(
            rf'(<Item\b[^>]*referent="{re.escape(ref)}"[^>]*>\s*<Properties>)(.*?)(</Properties>)',
            re.DOTALL,
        )
        m = pattern.search(out_text)
        if not m:
            continue
        props_body = m.group(2)
        sz_pat = re.compile(
            r'(<Vector3\b[^>]*name="(?:size|Size)"[^>]*>.*?)(</Vector3>)',
            re.DOTALL,
        )
        sm = sz_pat.search(props_body)
        if not sm:
            continue
        vec_body = sm.group(1)
        new_vec_body = vec_body
        for ax in sorted(axes):
            ax_pat = re.compile(rf"<{ax}>([^<]+)</{ax}>")
            am = ax_pat.search(new_vec_body)
            if am:
                try:
                    val = float(am.group(1).strip())
                    new_vec_body = (
                        new_vec_body[: am.start(1)]
                        + f"{val + 0.0002:.4f}"
                        + new_vec_body[am.end(1) :]
                    )
                except ValueError:
                    pass
        new_props_body = props_body[: sm.start(1)] + new_vec_body + props_body[sm.end(1) :]
        out_text = out_text[: m.start(2)] + new_props_body + out_text[m.end(2) :]
    return out_text


def main() -> int:
    p = argparse.ArgumentParser(description="KyronixStudiosMaps Offline .rbxlx / .rbxmx Map Auditor & Z-Fight Fixer")
    p.add_argument("--rbxlx", required=True, help="Path to .rbxlx or .rbxmx XML file")
    p.add_argument("--fix-zfight-out", default="", help="Optional non-destructive output .rbxlx with +0.0002 nudges")
    p.add_argument("--json", default="", help="Optional JSON report path")
    p.add_argument("--roster",type=Path,help="playable character dimensions")
    p.add_argument("--plan",type=Path,help="route plan in the XML map's world coordinates")
    args = p.parse_args()

    src = Path(args.rbxlx).resolve()
    if not src.is_file():
        print(f"ERROR: XML place file not found: {src}", file=sys.stderr)
        return 2

    outputs = [Path(item).resolve() for item in (args.fix_zfight_out, args.json) if item]
    for protected in (args.roster,args.plan):
        if protected and any(dst==protected.resolve() or (dst.exists() and dst.samefile(protected)) for dst in outputs):
            p.error("output aliases roster or plan")
    if len({src, *outputs}) != len(outputs)+1 or any(
        a.exists() and b.exists() and a.samefile(b)
        for i, a in enumerate([src, *outputs]) for b in outputs[i:]
    ):
        p.error("source, fixed XML and JSON must be different files")
    raw_xml = src.read_text(encoding="utf-8", errors="replace")
    tree_root = ET.fromstring(raw_xml)
    report = audit_tree(tree_root)
    import performance
    report["performance"] = performance.inspect_xml(tree_root)
    print("Performance recommendations",len(report["performance"]["changes"]),"contact checks",len(report["performance"]["reviewContact"]))
    report["sourceFile"] = str(src)
    if args.plan or args.roster:
        import clearance
        plan=clearance.load(args.plan) if args.plan else {}
        roster=clearance.load(args.roster) if args.roster else plan.get("roster")
        info=clearance.xml_routes(tree_root,plan,roster) if plan else clearance.profiles(roster)
        report["clearance"]=info
        print("Clearance",json.dumps(info))
        if not plan: print("No route plan. Character sizes only, passage unverified.")

    if args.fix_zfight_out:
        out_p = Path(args.fix_zfight_out).resolve()
        out_p.parent.mkdir(parents=True, exist_ok=True)
        fixed_xml = raw_xml
        # Up to 2 micro-nudge passes if cascading overlaps happen
        for _ in range(2):
            cur_root = ET.fromstring(fixed_xml)
            cur_rep = audit_tree(cur_root)
            if cur_rep["summary"]["coplanarZFightPairs"] == 0:
                break
            fixed_xml = apply_zfight_fix_preserve_xml(fixed_xml, cur_rep["zfightHits"])
        out_p.write_text(fixed_xml, encoding="utf-8")
        verify_root = ET.fromstring(out_p.read_text(encoding="utf-8"))
        after_rep = audit_tree(verify_root)
        report["fixedOutput"] = {
            "path": str(out_p),
            "remainingZFightPairs": after_rep["summary"]["coplanarZFightPairs"],
            "xmlValid": True,
        }

    if args.json:
        jp = Path(args.json).resolve()
        jp.parent.mkdir(parents=True, exist_ok=True)
        jp.write_text(json.dumps(report, indent=2), encoding="utf-8")

    s = report["summary"]
    print(f"=== KyronixStudiosMaps MAP AUDIT: {src.name} ===")
    print(
        f"  Workspace Parts: {s['workspaceBaseParts']} (MeshParts: {s['meshParts']}, "
        f"Lights: {s['lightsTotal']} [Shadowed: {s['lightsShadowed']}], Emitters: {s['particleEmitters']})"
    )
    print(
        f"  Findings       : ZFightPairs={s['coplanarZFightPairs']} (Oriented={s.get('orientedZFightPairs', 0)}) | "
        f"Unanchored={s['unanchoredParts']} | InvisibleColliders={s['invisibleColliders']} | "
        f"ScaleWarnings={s['scaleWarnings']} | CollidableFoliage={s['collidableFoliage']}"
    )
    for path in report["collidableFoliage"][:8]:
        print(f"    [CHECK FOLIAGE COLLISION] {path}")
    for hit in report["zfightHits"][:8]:
        tag = "ZFIGHT-OBB" if hit.get("oriented") else "ZFIGHT"
        print(f"    [{tag} {','.join(hit['axes'])}] {hit['partA']['path']} <-> {hit['partB']['path']}")
    for sc in report["scaleWarnings"][:8]:
        print(f"    [SCALE] {sc['kind']}: {sc['path']} ({sc['height']}s < {sc['minRecommended']}s)")
    if "fixedOutput" in report:
        fo = report["fixedOutput"]
        print(f"  Fixed Output   : {fo['path']} -> remaining ZFightPairs={fo['remainingZFightPairs']} (XML valid)")
    return int(bool(args.plan and not report["clearance"].get("passed",False)))


if __name__ == "__main__":
    raise SystemExit(main())
