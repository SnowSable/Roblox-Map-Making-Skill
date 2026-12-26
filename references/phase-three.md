# Delivery checks for custom maps

Start in the paired vault at **Assets/High surfaces/Phase 3/index.html**. Use a fresh output folder outside the vault. In the examples below HIGH is the absolute High surfaces directory. Run from the skill folder with scripts on PYTHONPATH. Use the paired Python environment and a local Blender executable for camera renders.

## Establish intent

- Look up material, scale, setting and failure in Search.html. Use the photo credit and the linked recipe to check relevance. Some links show a related treatment. Confirm the actual reference matches the brief.
- For example, run `python scripts/fieldbook.py --surface-index "HIGH" --quality studmedium --environment Street --failure Transfer gate`. Use `without` to exclude a term. Omit held-out records. Keep a copy of the design, quality, profile, protected owners, seed, routes and camera settings.
- For ordinary High only, try `scene_grade.dress(design)` on a copy when exposure, shelter and waterline are appropriate. Preview the result. Preserve explicit overrides and leave fictional finishes alone.
- Use `python scripts/quality_matrix.py OUT` to reconstruct the eight gate approaches, two courses and floating garden. For each subfolder render with `blender -b --factory-startup --python-exit-code 1 -P scripts/section_views.py -- OUT/high`. Compare Gate and Return with identical cameras and collision. Read the schedule as an estimate at 30 updates per second per active group. Keep required groups active. Trim finishes, ornament, remote detail and optional motion within the chosen tier. Inspect sky on approach and return, the open centre lane, the island underside and locked crystal finishes. Repeat in Studio.

## Repair a named fault

Use the control under Repairs/Repair/0. Run this with the actual paths in place of the three placeholders.

```python
from pathlib import Path
import json, surface_trials
design = json.loads(Path("HIGH/Phase 3/Repairs/Repair/0/Design.json").read_bytes())
goal = dict(kind="sight", station=[0,3,3], camera="Front")
decision = surface_trials.trial(design, "Prop", "at", [[5,0,7]], Path("NEW_OUTPUT"), goal, "BLENDER")
```

For placement, set kind to placement and axis to 0, 1 or 2 for the world bounds centre. For density, give role and minimum median pixels per stud. Check station, camera and owner first. Keep a single factor and up to four alternatives. Inspect Decision.json, both full frames and the crops. Reject missing evidence, changed routes, protected changes, any new blocker or local growth above 5% in Sections. Stop at the first eligible alternative. A person still decides whether to use it. Never overwrite the control.

## Verify transfer and cost

1. Run `python scripts/surface_controls.py OUT.json` after detector edits. Keep each clean, injected and unusual case together. Log false alarms or misses in visual reviews separately with the image, owner and station.
2. Use `scene_proof.transfer(folder)` on Workshop output. Review every owner over 1.5 times source triangles. Inspect tile splits, including the wash floor. Compare with `transfer_checks.reconcile(folder, production, file)` and `transfer_checks.check(rows, expected)` on each pipeline's mixed assembly. Compare bounds and materials to the design and attributes to that pipeline's trusted snapshot. Native and split triangles can differ. Compare Studio bindings separately.
3. Use `transfer_checks.grid(folder, ["Beam"])` for Grid/Design.json. Check all roles, zero phase or axis misses and spacing at ends and joins. Curves can compress along the inner edge. Name physical relief StudRelief_ followed by the surface role. Audit other custom meshes visually for unlabelled relief. Independently tiled Root and Stratum members need a seam check. Inspect cap, side, underside, oblique and split views after import.
4. Use `scene_proof.residency(folder, regions, spans, locks)` with each owner mapped to a region and lifetime and each role to its physical span. Reuse only identical image, channel, sampler and span. Keep locked owners and transparent surfaces separately editable. Track incoming and retiring cost together at the worst boundary. Pause, reverse and teleport. Compare actual on-device timing before any performance claim.
5. Try duplicate removal first, then distant small hardware and transparency layers. Use `scene_proof.admit_saving(before, after, metric, proof)` only with measured counts and observed evidence for all seven protections in Savings.json. Any hidden removal needs a closed replacement and all reachable views. Keep the complete underside.

## Studio and independent review

Run in a disposable copy of the exact imported build. Verify scale and every colour, normal and packed channel against Probes/NAME.json and preserve the slot evidence. Measure the largest rigs using studio/PlayableClearance.luau and use the project collision group. Replace the example rigs or streaming setting when the actual brief differs. Bind a new job to any changed Sections.glb. Test both directions, both paces and the worst camera at each crossing. Repeat at the fixed roof, Market junction and grass cell transition. Keep the isolated command from the matching .luau file separate from avatar walks.

Run `python scripts/walk_evidence.py JOB.json RECORD.json`. Record studioBuild, buildHash, verifiedBindings, streaming, cameraClearance, isolated ray result and runs. Each run needs rig, route, direction (forward or reverse), pace, speed, reachedEnd and samples. Record time in seconds, owner, surface and proxy errors in studs, plus snag, blocked, buried and missingDeck booleans. Capture every transition. Keep failed runs even when incomplete. Review coverage manually. A clean report never grants approval.

Rebuild with `python scripts/study_manifest.py "HIGH" STUDY OUT`. Compare digests before replacing anything. Missing required inputs halt the rebuild. A missing optional preview leaves text and links usable.

Give two independent reviewers only the Panels folder. Each works separately and supplies an original CSV with comments. Keep the reveal outside the vault. Run `python scripts/blind_review.py REVIEW_COPY` on completed copies. Resolve two-point gaps, low ratings and critical defects before any approval. A moving camera cannot establish walkability.
