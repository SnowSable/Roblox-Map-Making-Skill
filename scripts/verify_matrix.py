"""Build all six smoke briefs twice in all nine modes, isolated from the installed vault.

Example: python -B scripts/verify_matrix.py NewChecks --jobs 4
For deliberately partial reruns, repeat --site/--tier to replace just those results.
The command never edits the source studies and never promotes the result to Studio evidence.
"""
import argparse
import contextlib
from concurrent.futures import ProcessPoolExecutor, as_completed
import io
import json
from pathlib import Path
import tempfile
import traceback
from types import SimpleNamespace

import design
import environment_sites
import visual_quality


def probe(root, site, tier, trial):
    """One separate invocation. Do not reuse GLBs, manifests, material banks or cached worlds."""
    import world
    source = environment_sites.SITES[site]()
    source["quality"] = tier
    design.check_design(source)
    with tempfile.TemporaryDirectory(dir=root, prefix=f"{site}-{tier}-{trial}-") as path:
        tmp = Path(path)
        src = tmp/"Design.json"
        design.save(src,source)
        args = SimpleNamespace(brief=src,out=tmp/"Run",roster=None,offline=True,vault=tmp/"offline",
                               render=False,strict=False,rounds=0,review=None)
        with contextlib.redirect_stdout(io.StringIO()):
            world.run(args)
        folder = args.out/"pass_00"
        report = design.read(folder/"report.json")
        surfaces = design.read(folder/"surface-review.json")
        manifest = design.read(folder/"manifest.json")
        intent = design.read(folder/"intent.json")
        clearance = report["clearance"]
        digest = design.digest(folder/"World.glb")
        issues = list(report["issues"])
        if surfaces["buildId"]!=digest or manifest["buildId"]!=digest:
            issues.append("Inspection hash mismatch")
        if not clearance["verifiedAll"] or not clearance["floorCoverage"]["checked"]:
            issues.append("Missing offline clearance or floor coverage")
        if report["supportWarnings"]:
            issues.append(["support",report["supportWarnings"]])
        if intent["problems"]:
            issues.append(["intent",intent["problems"]])
        if surfaces["errors"]:
            issues.append(["surfaces",surfaces["errors"]])
        checks = surfaces.get("routeCost",{}).get(source["design"]["hero"],{})
        if not checks.get("pixels"):
            issues.append("No landmark samples")
        placed = report["placedTriangles"]
        views = len(manifest["views"])
        if not placed or not views or placed!=report["performance"]["placedTriangles"]:
            issues.append("Bad scene count, missing views or inconsistent GLB cost")
        return dict(buildId=digest,placed=placed,views=views,instances=len(manifest["instances"]),
                    inputSha256=design.digest(src),landmarkPixels=checks.get("pixels",0),
                    offlineClear=not issues,issues=issues)


def pair(attempts):
    a,b = attempts
    row = dict(a)
    row["hashes"] = [v.get("buildId") for v in attempts]
    row["deterministic"] = all(row["hashes"]) and a==b
    if not row["deterministic"]:
        row.update(offlineClear=False,replay=b)
    return row


def save(path,data):
    stage=path.with_suffix(".tmp")
    stage.write_text(json.dumps(data,indent=2,allow_nan=False)+"\n",encoding="utf8")
    stage.replace(path)


def main(root, sites, modes, jobs):
    root = root.resolve()
    if (root.parent/"Toolkit").is_dir() or (root/"Index.json").is_file():
        raise ValueError("Use a separate output directory outside vault assets")
    root.mkdir(parents=True,exist_ok=True)
    results,attempts={},{}
    for site in sites:
        folder=root/site
        if (folder/"Design.json").exists():
            raise ValueError("Choose a separate output, not a distributed study")
        folder.mkdir(exist_ok=True)
        old=folder/"Checks.json"
        results[site]=design.read(old) if old.is_file() and set(modes)!=set(visual_quality.MODES) else {}
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        pending = {pool.submit(probe,root,site,tier,n):(site,tier,n)
                   for tier in modes for site in sites for n in (0,1)}
        for future in as_completed(pending):
            site,tier,n=pending[future]
            try:
                value=future.result()
            except Exception:
                value=dict(offlineClear=False,issues=[traceback.format_exc()])
            builds=attempts.setdefault((site,tier),[None,None])
            builds[n]=value
            if all(builds):
                check=pair(builds)
                results[site][tier]=check
                save(root/site/"Checks.json",{m:results[site][m] for m in visual_quality.MODES if m in results[site]})
                print(site,tier,check.get("placed"),"OK" if check["offlineClear"] else
                      str(check["issues"] or check.get("replay"))[-510:],flush=True)
    failed=[(s,t) for s in sites for t in modes if not results[s][t]["offlineClear"]]
    print(json.dumps(dict(builds=len(pending),pairs=len(attempts),failures=failed)),flush=True)
    return int(bool(failed))


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root",type=Path)
    cli.add_argument("--jobs",type=int,default=2,choices=range(1,17))
    cli.add_argument("--site",action="append",choices=environment_sites.SITES)
    cli.add_argument("--tier",action="append",choices=visual_quality.MODES)
    args=cli.parse_args()
    raise SystemExit(main(args.root,list(dict.fromkeys(args.site or environment_sites.SITES)),
                          list(dict.fromkeys(args.tier or visual_quality.MODES)),args.jobs))

