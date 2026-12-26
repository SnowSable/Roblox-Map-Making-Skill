"""Portable GLB contact sheets, geometry checks and local colour/shape search."""

import argparse, json, io, math
from pathlib import Path
from urllib.parse import quote
import numpy as np
from PIL import Image, ImageDraw
import performance, map_vault, vault_link


def access(doc, data, i):
    a = doc["accessors"][i]
    v = doc["bufferViews"][a["bufferView"]]
    if v.get("buffer", 0) or "sparse" in a:
        raise ValueError("external or sparse accessor")
    t = np.dtype(
        {5126: "<f4", 5125: "<u4", 5123: "<u2", 5121: "u1", 5120: "i1", 5122: "<i2"}[a["componentType"]]
    )
    n = dict(SCALAR=1, VEC2=2, VEC3=3, VEC4=4)[a["type"]]
    arr = np.ndarray(
        (a["count"], n),
        dtype=t,
        buffer=data,
        offset=v.get("byteOffset", 0) + a.get("byteOffset", 0),
        strides=(v.get("byteStride", n * t.itemsize), t.itemsize),
    )
    return arr.astype(float) / np.iinfo(t).max if a.get("normalized") else arr


def transform(n):
    if "matrix" in n:
        return np.array(n["matrix"]).reshape(4, 4).T
    x, y, z, w = n.get("rotation", [0, 0, 0, 1])
    m = np.eye(4)
    m[:3, :3] = np.array(
        [
            [1 - 2 * y * y - 2 * z * z, 2 * x * y - 2 * z * w, 2 * x * z + 2 * y * w],
            [2 * x * y + 2 * z * w, 1 - 2 * x * x - 2 * z * z, 2 * y * z - 2 * x * w],
            [2 * x * z - 2 * y * w, 2 * y * z + 2 * x * w, 1 - 2 * x * x - 2 * y * y],
        ]
    ) * n.get("scale", [1, 1, 1])
    m[:3, 3] = n.get("translation", [0, 0, 0])
    return m


def geometry(path, preview=False):
    doc, raw = performance.read(path)
    lookup = {}
    chunks = []
    inks = []
    issues = {}
    total = 0
    lo = np.full(3, np.inf)
    hi = -lo

    def flag(k, n=1):
        if n:
            issues[k] = issues.get(k, 0) + int(n)

    def get(i):
        return access(doc, raw, i)

    def visit(i, m, seen):
        nonlocal total, lo, hi
        if i in seen:
            raise ValueError("cycle")
        node = doc["nodes"][i]
        m = m @ transform(node)
        for c in node.get("children", []):
            visit(c, m, seen | {i})
        if "mesh" not in node:
            return
        for prim in doc["meshes"][node["mesh"]]["primitives"]:
            if prim.get("mode", 4) != 4:
                flag("unsupportedTopology")
                continue
            attr = prim["attributes"]
            p = get(attr["POSITION"])
            idx = (get(prim["indices"]) if "indices" in prim else np.arange(len(p))).reshape(-1, 3)
            if not len(idx):
                continue
            if not np.isfinite(p).all():
                raise ValueError("nonfinite position")
            pts = p @ m[:3, :3].T + m[:3, 3]
            lo = np.minimum(lo, pts.min(0))
            hi = np.maximum(hi, pts.max(0))
            tri = pts[idx]
            total += len(idx)
            ab = tri[:, 1] - tri[:, 0]
            ac = tri[:, 2] - tri[:, 0]
            norm = np.cross(ab, ac)
            area = np.linalg.norm(norm, axis=1)
            flag("degenerate", sum(area < 1e-10))
            if "NORMAL" in attr:
                local = p[idx]
                no = np.cross(local[:, 1] - local[:, 0], local[:, 2] - local[:, 0])
                flag(
                    "opposedNormals",
                    np.sum(np.sum(no * get(attr["NORMAL"])[idx].mean(1), axis=1) < -1e-6),
                )
            mat = doc["materials"][prim["material"]] if "material" in prim else {}
            pbr = mat.get("pbrMetallicRoughness", {})
            tex = pbr.get("baseColorTexture")
            uv = None
            if tex:
                name = "TEXCOORD_" + str(tex.get("texCoord", 0))
                if name not in attr:
                    flag("missingUV")
                else:
                    uv = get(attr[name])[idx]
                    a = uv[:, 1] - uv[:, 0]
                    b = uv[:, 2] - uv[:, 0]
                    ua = abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0])
                    flag("collapsedUV", np.sum((area > 1e-5) & (ua < 1e-11)))
                    density = np.sqrt(ua[area > 1e-5] / area[area > 1e-5])
                    if len(density) > 30 and np.percentile(density, 95) > 12 * max(
                        1e-6, np.percentile(density, 5)
                    ):
                        flag("unevenTexelScale")
                src = doc["textures"][tex["index"]].get("source")
                if src not in lookup:
                    lookup[src] = None
                    if src is None or "bufferView" not in doc["images"][src]:
                        flag("externalTexture")
                    else:
                        v = doc["bufferViews"][doc["images"][src]["bufferView"]]
                        start = v.get("byteOffset", 0)
                        with Image.open(io.BytesIO(raw[start : start + v["byteLength"]])) as im:
                            if preview:
                                lookup[src] = np.array(im.convert("RGB").resize((64, 64)), float) / 255
                            else:
                                im.verify()
            if not preview:
                continue
            ink = np.ones((len(idx), 3)) * pbr.get("baseColorFactor", [1, 1, 1])[:3]
            if "COLOR_0" in attr:
                ink *= get(attr["COLOR_0"])[idx, :3].mean(1)
            if uv is not None and lookup[src] is not None:
                u, v = (uv.mean(1) * 64).astype(int).T % 64
                ink *= lookup[src][v, u] ** 2.2
            light = 0.46 + 0.65 * np.abs(norm @ np.array([0.46, 0.76, -0.45])) / np.maximum(area, 1e-8)
            inks.append((255 * np.clip(ink * light[:, None], 0, 1) ** 0.455).astype("uint8"))
            chunks.append(tri)

    for node in doc["scenes"][doc.get("scene", 0)]["nodes"]:
        visit(node, np.eye(4), set())
    if not total:
        raise ValueError("no triangles")
    info = dict(size=(hi - lo).round(3).tolist(), triangles=total, review=issues)
    if not preview:
        return info
    return info, np.concatenate(chunks), np.concatenate(inks)


def feature(im):
    a = np.array(im.convert("RGB").resize((24, 24)), float) / 255
    y = a.mean(2)
    edge = np.hypot(*np.gradient(y))
    # Combine colour distribution, coarse spatial structure and edge density.
    h = np.histogramdd(a.reshape(-1, 3), bins=(4, 4, 4), range=((0, 1),) * 3)[0]
    return (
        np.concatenate(
            [
                np.sqrt(h.flatten() / 576),
                y.reshape(6, 4, 6, 4).mean((1, 3)).ravel() / 6,
                edge.reshape(6, 4, 6, 4).mean((1, 3)).ravel() / 2,
            ]
        )
        .round(4)
        .tolist()
    )


def sheet(file, out):
    meta, t, color = geometry(file, True)
    if len(t) > 70000:
        ids = np.linspace(0, len(t) - 1, 70000, dtype=int)
        t = t[ids]
        color = color[ids]
    im = Image.new("RGB", (1152, 384), (30, 38, 51))
    d = ImageDraw.Draw(im)
    for n, (az, el) in enumerate([(0, 0), (math.pi / 2, 0), (0.61, 0.39)]):
        eye = np.array([math.sin(az) * math.cos(el), math.sin(el), -math.cos(az) * math.cos(el)])
        right = np.array([-math.cos(az), 0, -math.sin(az)])
        p = t @ np.stack([right, np.cross(eye, right), eye]).T
        xy = p[:, :, :2]
        a = xy.min((0, 1))
        b = xy.max((0, 1))
        pos = (
            ((xy - (a + b) / 2) * [1, -1] * 342 / max(0.001, max(b - a)) + [192 + 384 * n, 192])
            .round()
            .astype(int)
            .reshape(-1, 6)
            .tolist()
        )
        for i in np.argsort(p[:, :, 2].mean(1)):
            d.polygon(pos[i], fill=tuple(color[i]))
    im = im.resize((768, 256), Image.Resampling.LANCZOS)
    im.save(out)
    meta["features"] = [feature(im.crop((x, 0, x + 256, 256))) for x in range(0, 768, 256)]
    return meta


def index(root):
    folder = root / "Visual library"
    folder.mkdir(exist_ok=True)
    db = folder / "search.json"
    old = json.loads(db.read_bytes()) if db.exists() else {}
    rows = {}
    pages = {}
    errors = []
    cached = {}
    files = json.loads((root / "Index.json").read_bytes())
    exact={path.casefold():path for path in files}
    for rel, row in files.items():
        if not rel.lower().endswith(".glb"):
            continue
        path = map_vault.safe(root / "Assets", rel)
        key = row["sha256"]
        thumb = folder / (key[:24] + ".png")
        try:
            if key not in cached:
                if key != map_vault.sha(path):
                    raise ValueError("reindex changed file")
                cached[key] = (
                    old[rel]
                    if thumb.is_file() and old.get(rel, {}).get("sha") == key
                    else dict(sheet(path, thumb), sha=key, thumbnail=thumb.name)
                )
            rows[rel] = cached[key]
            m = rows[rel]
            group = row["group"].replace("/", " - ")
            lines = pages.setdefault(group, ["# " + group, "", "[[Visual library]]", ""])
            lines += [
                "## " + path.stem,
                "",
                "![[Visual library/" + thumb.name + "]]",
                "",
                str(m["triangles"]) + " triangles · " + " × ".join(map(str, m["size"])) + " model units",
                "",
            ]
            links = []
            for ext in [".glb", ".blend", ".rbxmx", ".json", ".md"]:
                name=Path(rel).with_suffix(ext).as_posix()
                if name in files or name.casefold() in exact:
                    sibling=root/'Assets'/(name if name in files else exact[name.casefold()])
                    links.append(
                        "["
                        + ext[1:]
                        + "](../Assets/"
                        + quote(sibling.relative_to(root / "Assets").as_posix())
                        + ")"
                    )
            lines += [" · ".join(links), ""]
        except Exception as e:
            errors.append([rel, str(e)])
    db.write_text(json.dumps(rows, separators=(",", ":")), "utf8")
    home = [
        "# Visual library",
        "",
        "[[Map Vault]]",
        "",
        "Front, side and three-quarter geometry previews. For final materials and lighting inspect the Blender studies. Dimensions are in model units. Shared files reuse one sheet.",
        "",
    ]
    for group, lines in sorted(pages.items()):
        (folder / (group + ".md")).write_text("\n".join(lines), "utf8")
        home.append("- [[Visual library/" + group + "|" + group + "]]")
    (root / "Visual library.md").write_text("\n".join(home) + "\n", "utf8")
    print(len(rows), "models", len(cached), "unique", errors[:10], flush=True)
    if errors:
        raise ValueError("unreadable models: " + str(len(errors)))


def find(root, image, query="", limit=8):
    db = json.loads((root / "Visual library/search.json").read_bytes())
    rows = map_vault.read_index(root/"Index.json")
    if str(image).startswith("vault:"):
        with vault_link.session(root, False):
            image = map_vault.resolve(image)
    with Image.open(image) as im:
        v = np.array(feature(im))
    scores = {}
    for rel, r in db.items():
        if rel not in rows or rows[rel]["sha256"] != r["sha"]:
            raise ValueError("Stale visual index. Run map_vault.py refresh.")
        if vault_link.rank(rel, rows[rel], query) is None:
            continue
        scores.setdefault(
            r["sha"], (float(np.linalg.norm(np.array(r["features"]) - v, axis=1).min()), rel)
        )
    return [
        {**vault_link.details(root,rows,db,rel), "distance": round(d, 4), "sheet": db[rel]["thumbnail"]}
        for d, rel in sorted(scores.values())[:limit]
    ]


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=["index", "find"])
    p.add_argument("image", nargs="?")
    p.add_argument("--vault", type=Path)
    p.add_argument("--filter", default="")
    args = p.parse_args()
    root = map_vault.location(args.vault)
    if args.action == "index":
        index(root)
    else:
        print(json.dumps(find(root, args.image, args.filter), indent=2))
