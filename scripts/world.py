"""Assemble comparable, non-destructive map passes. Retain the strongest valid result."""

import argparse
import copy
import json
import subprocess
from pathlib import Path

import assemble
import direction
import world_review, living, environment_review, surface_registry, field_materials
import visual_quality
import escort
import performance
import playtest
import reference_fit
from assemble import write
from clearance import load, positive

WEIGHTS = dict(
    reference=25,
    architecture=15,
    terrain=10,
    vegetation=10,
    materials=10,
    lighting=10,
    detailing=5,
    placement=5,
    gameplay=5,
    performance=5,
)


def quality(report, diag, loss, review):
    blockers = list(report["issues"]) + list(report["supportWarnings"]) + diag["conflicts"]
    if not report["clearance"]["verifiedAll"] or not report["clearance"]["floorCoverage"]["checked"]:
        blockers.append("roster or walking routes unverified")
    if not str(review.get("studio", "")).strip() or not isinstance(review.get("studio"), str):
        blockers.append("missing Studio playtest evidence")
    weights = dict(WEIGHTS)
    if report.get("indoorOnly"):
        weights["layout"] = weights.pop("terrain")
        weights["furnishing"] = weights.pop("vegetation")
    if report.get("reviewWeights") is not None:
        weights=report["reviewWeights"]
        if not isinstance(weights,dict) or not all(isinstance(x,(float,int)) and 0<x<=100 for x in weights.values()) or abs(sum(weights.values())-100)>1e-6:
            raise ValueError("Review weights must be positive and total 100")
    scores = {}
    for key in weights:
        row = review.get(key, {})
        if not row:
            continue
        if not str(row.get("evidence", "")).strip() or not 0 <= row["score"] <= 100:
            raise ValueError("provide score 0..100 and evidence for " + key)
        scores[key] = row["score"]
    pending = sorted(weights.keys() - scores.keys())
    total = round(sum(v * weights[k] for k, v in scores.items()) / 100, 2) if not pending else None
    return dict(
        weights=weights,
        review=review,
        missing=pending,
        score=total,
        blockers=blockers,
        passed=not blockers and total is not None and total >= 90,
        imageLoss=loss,
    )


def candidate(best, step, measure):
    trial = copy.deepcopy(best)
    options = best.get("refinements", [])
    if step <= len(options):
        patch = options[step - 1]
        if "design" in trial:
            from design import check_design
            for field in ("terrain","artDirection","navigation"):
                if field in patch:trial.setdefault(field,{}).update(patch[field])
            for field in ("routes","stories"):
                if field in patch:trial[field]=copy.deepcopy(patch[field])
            removed=set(patch.get("remove",[]))
            for item in trial["instances"]:
                if item["id"] in removed and item.get("protected"):
                    raise ValueError("Cannot remove protected "+item["id"])
            trial["instances"]=[o for o in trial["instances"] if o["id"] not in removed]
            for obj in copy.deepcopy(patch.get("add",[])):
                if "model" in obj or "vaultRecipe" in obj:
                    raise ValueError("Resolve new external assets in a fresh source revision")
                trial["instances"].append(obj)
            check_design(trial)
        for field in ("palette", "lighting"):
            if field in patch:
                trial.setdefault(field, {}).update(patch[field])
        for ident, delta in patch.get("objects", {}).items():
            obj = next(o for o in trial["instances"] if o["id"] == ident)
            if obj.get("protected") or {"id", "kind", "protected", "model", "vaultRecipe"} & delta.keys():
                raise ValueError("protected identity or object " + ident)
            obj.update(delta)
    else:
        if direction.tuning(trial, step - len(options) - 1):
            return trial
        # Estimate a bounded exposure step from weighted image residuals. Hold cameras fixed.
        light = trial.setdefault("lighting", {})
        change = max(-0.85, min(0.85, measure / 53))
        if abs(change) < 0.018:
            return None
        light["exposure"] = max(-4, min(4, light.get("exposure", 0) + change))
    return trial


def module(path, data):
    text = json.dumps(data, separators=(",", ":"), allow_nan=False)
    eq = "="
    while "]" + eq + "]" in text:
        eq += "="
    path.write_text(
        'return game:GetService("HttpService"):JSONDecode([' + eq + "[" + text + "]" + eq + "])\n",
        encoding="utf8",
    )


def check_views(views):
    seen = set()
    if not views:
        raise ValueError("define at least one view")
    for v in views:
        name = assemble.ident(v["id"]).casefold()
        if name in seen:
            raise ValueError("duplicate view " + name)
        seen.add(name)
        if not 1 < positive(v.get("fov", 60)) < 175 or not 0.2 <= positive(v.get("aspect", 1.78)) <= 6:
            raise ValueError("invalid view dimensions")
        positive(v.get("weight", 1))


def run(args):
    import copy, os, map_vault, vault_link
    root = map_vault.location(getattr(args, "vault", None))
    offline = getattr(args, "offline", False) or os.getenv("MAP_VAULT_OFFLINE") == "1"
    if not offline and (getattr(args, "vault", None) or os.getenv("MAP_VAULT")) and not (root / "Index.json").is_file():
        raise FileNotFoundError("No Index.json at the selected Map Vault: " + str(root))
    if not offline and (root / "Assets/Toolkit/SKILL.md").is_file():
        check = vault_link.status(root)
        if check["errors"]:
            raise ValueError("Map Vault pairing failed. " + " ".join(check["errors"]))
    with vault_link.session(root, offline) as usage:
        return _build(copy.copy(args), usage)


def _build(args, usage):
    import map_vault, vault_link
    args.brief = Path(map_vault.resolve(str(args.brief).replace(chr(92), "/")))
    src = map_vault.resolve_inputs(load(args.brief))
    import zone_course
    import galaxy
    src=visual_quality.resolve_brief(src,getattr(args,"quality",None))
    if getattr(args,"profile",None):src["profile"]=args.profile
    src=galaxy.inputs(src,args.brief)
    src=zone_course.prepare(galaxy.prepare(src))
    import tower
    tower.expand(src)
    if "quality" in src:
        if visual_quality.base(src["quality"]) == "high":
            src.setdefault("textureSize", 1024)
        elif visual_quality.base(src["quality"]) == "medium":
            src.setdefault("textureSize", 512)
    for obj in src.get("instances", []):
        if obj["kind"] == "custom":
            obj["model"] = str((args.brief.parent / obj["model"]).resolve())
    if src.get("terrain",{}).get("heightmap"):
        src["terrain"]["heightmap"]=str((args.brief.parent/src["terrain"]["heightmap"]).resolve())
    if "studioCapture" in src:
        src["studioCapture"]=str((args.brief.parent/src["studioCapture"]).resolve())
    check_views(src["views"])
    if getattr(args, "profile", None):
        src["profile"] = args.profile
    if "profile" in src:
        limits = performance.profile(src["profile"])
        src["triangleBudget"] = min(src.get("triangleBudget", limits["scene"]), limits["scene"])
        src["textureSize"] = min(src.get("textureSize", min(1024, limits["texture"])), limits["texture"])
        src.setdefault("lodDistance", limits["lod"])
        for scatter in src.get("scatter", []):
            if not scatter.get("required"):
                scatter["count"] = round(scatter["count"] * limits["density"])
    if src.get("textureSize", 512) not in (128, 256, 512, 1024, 2048):
        raise ValueError("textureSize")
    if getattr(args, "payload", None):
        src.setdefault("escort", dict(route="road0"))["metadata"] = str(args.payload.resolve())
    if args.roster:
        src["roster"] = load(args.roster)
    import design
    if "design" in src:
        design.check_design(src)
        refs=design.proof(src,args.brief.parent)
        if not refs and not src["design"].get("referenceException"):
            raise ValueError("Review the concept sheets or document the text-only design decision")
    brief, diagnostics = reference_fit.fit(src, args.brief.parent)
    direction.measured(brief, diagnostics)
    check_views(brief["views"])
    numeric_fit=args.render and any(v.get("image") for v in brief["views"])
    if args.rounds and not numeric_fit and ("design" not in brief or not brief.get("refinements")):
        raise ValueError("refinement needs --render and matched images or design refinements")
    root = args.out.resolve()
    root.mkdir(parents=True, exist_ok=False)
    write(root / "fit.json", diagnostics)
    world_review.blockout(root,brief)
    if brief.get("autoRefine") and "optimize" not in brief:
        # Bound single-parameter comparisons to declared editable regions.
        controls=[]
        for view in brief["views"]:
            for name in view.get("regions",{}):
                obj=next((o for o in brief.get("instances",[]) if o.get("id")==name),None)
                if not obj or obj.get("protected"):continue
                for field in ("rise","height","width","scale"):
                    value=obj.get(field)
                    if isinstance(value,(int,float)) and value>0:
                        ctl=dict(id=name,field=field,range=[value*.89,value*1.11])
                        if ctl not in controls:controls.append(ctl)
                        break
        if controls:brief["optimize"]=controls
    payload = None
    if "escort" in brief:
        file = (args.brief.parent / brief["escort"]["metadata"]).resolve()
        payload = load(file)
        brief["escort"]["metadata"] = str(file)
    best = None
    delta = 0.0
    history = []
    for i in range(args.rounds + 1):
        if i:
            if not numeric_fit and i>len(brief.get("refinements",[])):break
            trial = candidate(brief, i, delta)
            if trial is None:
                break
        else:
            trial = brief
        folder = root / f"pass_{i:02d}"
        production=trial.get("production",False)
        intent_cards=surface_registry.prepare(trial) if production else None
        scene, report, land = assemble.build(trial, folder)
        if production:write(folder/"evidence.json",intent_cards)
        plan = load(folder / "plan.json")
        playtest.navigation(report, plan, land, trial)
        if "design" in trial:
            scene["views"]=copy.deepcopy(scene["views"])
            intent=design.audit(trial,scene,plan)
            intent.update(inputSha256=design.digest(args.brief),sectionStamp=trial["design"].get("sectionStamp"),references=refs)
            report["issues"].extend([["intent",*x] for x in intent["problems"]])
            write(folder/"intent.json",intent)
        if scene.get("interiors"):
            playtest.indoor(report, scene, plan)
        if payload:
            scene["escort"] = escort.audit(trial["escort"], payload, plan, report, land)
            report["escort"] = scene["escort"]
            model = Path(trial["escort"]["metadata"]).with_name("Payload.glb")
            if model.is_file():
                import shutil

                shutil.copyfile(model, folder / "Payload.glb")
            report["placedTriangles"] += payload["triangles"]
            if report["placedTriangles"] > plan["triangleBudget"]:
                report["issues"].append(["budget_with_payload", report["placedTriangles"]])
        perf = performance.glb(folder / "World.glb", scene["profile"], True)
        perf["mergedGroups"] = sum(
            len(names) - 1
            for obj in scene["catalog"].values()
            for names in obj.get("merged", {}).values()
        )
        if payload and (folder / "Payload.glb").exists():
            perf["payload"] = performance.glb(folder / "Payload.glb", scene["profile"])
            if perf["payload"]["placedTriangles"] != payload["triangles"]:
                report["issues"].append(
                    ["stale_payload_metadata", payload["triangles"], perf["payload"]["placedTriangles"]]
                )
        elif payload:
            perf["warnings"].append(["missing_payload_glb", "Could not verify payload costs"])
        if scene.get("animals"):
            perf["studioAnimals"] = dict(rigs=len(scene["animals"]),
                meshes=sum(a["meshes"] for a in scene["animals"]),
                joints=sum(a["joints"] for a in scene["animals"]),
                note="Studio only. Check rendered triangle and animation costs separately.")
        if "galaxy" in report:
            g=report["galaxy"]
            perf["galaxy"]=dict(skyMipMiB=g["skyMipMiB"],estimatedLiveParticles=g["estimatedLiveParticles"],skyIdsReady=g["skyIdsReady"])
            total=perf["rgbaMipEstimateMiB"]+g["skyMipMiB"]
            if total>scene["limits"]["textureMiB"]:
                perf["warnings"].append(["textures_with_sky_mib",total,scene["limits"]["textureMiB"]])
        report["performance"] = perf
        if payload and payload.get("issues"):
            report["issues"].append(["payload_review", payload["issues"]])
        if trial.get("strictProfile"):
            for key, data in [("map", perf), ("payload", perf.get("payload", {}))]:
                if data.get("warnings"):
                    report["issues"].append(["performance", key, data["warnings"]])
        scene["life"]=living.runtime(trial,scene,land,folder)
        measurements=world_review.audit(folder,trial,scene,plan)
        scene["buildId"]=measurements["buildId"]
        surfaces=environment_review.audit(folder,trial,scene,plan)
        write(folder/"surface-review.json",surfaces)
        if surfaces["errors"]:report["issues"].append(["materials",surfaces["errors"]])
        report["reviewWeights"]=trial.get("design",{}).get("reviewWeights")
        if production:
            reg=surface_registry.audit(folder,trial,scene,plan,surfaces,report.get("grass",{}),intent_cards)
            for issue in reg["errors"]:report["issues"].append(["construction",issue])
            report["registry"]=dict(file="surface-registry.json",surfaces=len(reg["bindings"]),errors=len(reg["errors"]))
        if trial.get("studioExport"):
            import studio_mesh
            proof=studio_mesh.convert(folder/"World.glb",folder/"Studio.glb")
            report["studioExport"]={k:v for k,v in proof.items() if k not in ("topology","nodes")}
            if proof["issues"]:report["issues"].append(["studio_mesh",proof["issues"]])
        capture=world_review.evidence(folder,trial,scene,scene["buildId"])
        if trial.get("requireCapture") and not capture["measured"]:
            report["issues"].append(["capture",capture["issues"] or ["Studio measurements missing"]])
        report["evidence"]=dict(buildId=scene["buildId"],deviceMeasured=capture["measured"],
            geometryClear=not report["issues"] and not report["supportWarnings"],visualReviewRequired=True)
        write(folder/"inspection.json",measurements)
        write(folder/"device.json",capture)
        write(folder / "performance.json", perf)
        write(folder / "report.json", report)
        write(folder / "manifest.json", scene)
        module(
            folder / "MapData.luau",
            dict(
                plan=plan, buildId=scene["buildId"], life=scene["life"],
                course=scene.get("course"),
                animals=scene.get("animals", []),
                interiors=scene.get("interiors", []),
                profiles=scene["profiles"],
                limits=scene["limits"],
                lighting=scene["lighting"],
                surfaces=scene["surfaces"],materialIds=trial.get("materialIds",{}),
                metalFinishes=sorted(field_materials.METALLIC),
                water=scene["water"],
                zones=trial.get("lightZones", []),
                doors=scene.get("doors",[]), fixtures=scene.get("fixtures",[]),
                weather=scene["weather"],
                curtainMotion=scene.get("curtainMotion",False),
                features=scene["art"]["features"],
                escort=scene.get("escort"),
            ),
        )
        comparisons = {}
        weight = 0
        loss = 0
        change = 0
        if args.render:
            with (folder / "render.log").open("w", encoding="utf8") as stream:
                subprocess.run(
                    [
                        args.blender,
                        "-b",
                        "--factory-startup",
                        "-t",
                        "8",
                        "--python-exit-code",
                        "1",
                        "--python",
                        str(Path(__file__).with_name("render_world.py")),
                        "--",
                        str(folder),
                        "--width",
                        str(args.width),
                        "--samples",
                        str(args.samples),
                    ],
                    stdout=stream,
                    stderr=subprocess.STDOUT,
                    check=True,
                )
            for view in scene["views"]:
                if "image" not in view:
                    continue
                c = reference_fit.compare(
                    view["image"], folder / "renders" / (view["id"] + ".png"), view.get("regions")
                )
                c["diagnosis"]=world_review.comparison(folder,view,folder/"renders"/(view["id"]+".png"))
                comparisons[view["id"]] = c
                w = view.get("weight", 1)
                weight += w
                loss += w * c["loss"]
                change += w * sum(a * b for a, b in zip(c["deltaRGB"], (0.2126, 0.7152, 0.0722)))
        if args.render:
            for view in scene["views"]:
                capture=trial.get("studioViews",{}).get(view["id"])
                if capture:
                    rendered=folder/"renders"/(view["id"]+".png")
                    path=(args.brief.parent/capture).resolve()
                    comparisons.setdefault(view["id"],{})["studio"]=dict(
                        metrics=reference_fit.compare(rendered,path,view.get("regions")),
                        diagnosis=world_review.comparison(folder,view,path,reference=rendered,prefix="Studio"))
        if args.render and "design" in trial:
            intent["renderChecks"]={}
            for v in scene["views"]:
                shot=folder/"renders"/(v["id"]+".png")
                probe=world_review.light_probe(shot)
                intent["renderChecks"][v["id"]]=probe
                if probe["contrast"]<.08:
                    intent["review"].append("Check flat or obscured view "+v["id"])
            write(folder/"intent.json",intent)
        loss = loss / weight if weight else None
        write(folder / "comparison.json", comparisons)
        qualityReport = quality(report, diagnostics, loss, {})
        write(folder / "quality.json", qualityReport)
        rank = (len(report["issues"]), len(report["supportWarnings"]), loss or 0)
        if "design" in trial:
            rank+= (len(intent["review"]),len(perf["warnings"]),perf["placedTriangles"])
        improved = best is None or rank < best
        if improved:
            best = rank
            brief = trial
            chosen = folder
            delta = change / max(0.001, weight)
        entry = dict(folder=folder.name, issues=rank[0], warnings=rank[1], loss=loss, improved=improved)
        history.append(entry)
        print(entry, flush=True)
        result = dict(best=chosen.name, passes=history, conflicts=diagnostics["conflicts"])
        write(root / "result.json", result)
        if not improved and not brief.get("optimize") and i > len(brief.get("refinements", [])):
            break
    reviewed = load(args.review) if args.review else {}
    qualityReport = quality(
        load(chosen / "report.json"), diagnostics, load(chosen / "quality.json")["imageLoss"], reviewed
    )
    if "design" in brief:
        if args.strict or brief["design"].get("requireProof"):
            proof=load(chosen/"report.json")["evidence"]
            if reviewed.get("buildId")!=proof["buildId"]:
                qualityReport["blockers"].append("Review must identify the selected build")
            if not proof["deviceMeasured"]:
                qualityReport["blockers"].append("Measure traversal and performance on the selected device")
            if qualityReport["blockers"]:qualityReport["passed"]=False
        needs=[r["name"] for r in brief["design"]["requirements"]]
        needs+=brief["design"].get("reviewViews") or [view["id"] for view in brief["views"]]
        for key in needs:
            observation=reviewed.get("intent",{}).get(key)
            if not isinstance(observation,str) or not observation.strip():
                qualityReport["blockers"].append("Inspect design evidence for "+key)
                qualityReport["passed"]=False
    if production:
        shipping=load(chosen/"report.json")
        for flag,message in [(not shipping.get("studioExport",{}).get("geometryReady"),"Verify closed Studio meshes and tile conversion"),
            (not shipping.get("evidence",{}).get("deviceMeasured"),"Capture a real traversal on the intended device"),
            (reviewed.get("studioBuildId")!=shipping["evidence"]["buildId"] or not reviewed.get("bindingsVerified"),"Verify imported texture identities and orientation against this build"),
            (bool(shipping.get("performance",{}).get("warnings")),"Resolve profile warnings")]:
            if flag:
                qualityReport["passed"]=False
                qualityReport["blockers"].append(message)
    write(chosen / "quality.json", qualityReport)
    db = usage["root"] / "Index.json"
    paired = not usage["offline"] and db.is_file()
    write(root / "vault-use.json", dict(
        mode="offline" if usage["offline"] else ("paired" if paired else "standalone"),
        toolkit=vault_link.signature(map_vault.read_index(db)) if paired else None,
        recipes=usage["recipes"],
        verifiedInputs={"vault:"+k: v for k,v in sorted(usage["assets"].items())},
        unavailableOptional=sorted(usage["missing"])))
    if args.strict and not qualityReport["passed"]:
        raise SystemExit(2)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("brief", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--vault", type=Path)
    p.add_argument("--offline", action="store_true")
    p.add_argument("--roster", type=Path)
    p.add_argument(
        "--payload",
        type=Path,
        help="Blender payload.json, defaults to road0 unless an escort route is declared",
    )
    p.add_argument("--review", type=Path)
    p.add_argument(
        "--quality",
        type=visual_quality.mode,
        choices=visual_quality.MODES,
        help="Visual mode. Overrides the brief, independent of --profile.",
    )
    p.add_argument("--profile", choices=performance.PROFILES)
    p.add_argument("--render", action="store_true")
    p.add_argument("--blender", default="blender")
    p.add_argument("--samples", type=int, default=6)
    p.add_argument("--width", type=int, default=800)
    p.add_argument("--rounds", type=int, choices=range(13), default=0)
    p.add_argument("--strict", action="store_true")
    run(p.parse_args())
