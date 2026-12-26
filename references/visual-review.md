# Visual review and controlled local repair

The existing 80 × 45 visibility pass is useful for fast screening. It can find some blocked views. It cannot establish that a small dial reads clearly, glass works, a texture is repeated at the correct scale or a bent roof support reaches its bearing.

## Capture recipe

| Review | Proposed starting evidence | Decision |
|---|---|---|
| Blockout | Existing proxy plus 960 × 540 clay views, silhouette and route overlay | Are the major forms, spaces and path readable? |
| Material | 1920 × 1080 reference camera where supported, actual mobile resolution, close crop at 1:1 and grazing angle | Are joins, scale, shading and contact correct? |
| Technical | Object ID, depth, normal, UV grid, collision, vegetation ownership, intended openings | Which source component owns the defect? |
| Motion | Forward and reverse walkthrough, sprint and turn, threshold and highest reachable view | Does the cue stay readable during travel? Do details pop or clip? |
| Delivery | Same camera transforms in Studio, device and graphics settings, cold and warm traversals | Has the delivered scene preserved the intended result and budget? |

## Use measurements that correspond to the problem

- **Framing.** Render the landmark alone and in scene. Compare its visible area and important subparts. A clock face and its hands get separate masks. An intentional reveal has its own expected visibility curve. Never punish a hidden object before its scheduled reveal.
- **Reference fidelity.** Match field of view, horizon and known anchors first. Compare silhouette, footprint, support points, primary openings and proportions. Measure projected distance only for correspondences supported by the reference. For unrelated photographs compare construction relationships and material scale rather than raw pixels.
- **Contact.** Sample vertices and edge intervals along bearings, hems, stairs, roots and bridges. Compare against the intended surface in world space. Define a tolerance per joint from working scale and export precision. Check for excessive intrusion as well as gaps.
- **Repetition.** Compare neighbouring silhouettes, transforms, texture patches and repeated prop groups. Flag suspicious runs for review. Protect intentional rhythm such as a colonnade or a row of train sleepers.
- **Appearance.** Review a surface at distance and up close. Distinguish intended broad quiet areas from missing activity. A reviewer records the clearest visible defect, the view where it matters and why the proposed change helps.
- **Motion.** Sample an entire path at regular distances and increase sampling at turns, transitions and visibility changes. Inspect the worst adjacent frames for abrupt changes in coverage, detail level and brightness.

## Local repair policy

1. Save the candidate, recipe, camera, seed, source hashes, protected objects and baseline scores. A finding carries severity, object ID, owner script, view, expected state, observed evidence and proposed remedy.
2. Repair one cause. For a hidden dial, adjust the conflicting canopy first. For a lifting curb, fix its common curve. For a dark opening, inspect the light record and normals before touching global lighting.
3. Rebuild only the impacted dependency chain where practical. A grade change invalidates paving, contact, roots, collision and drainage. A dial adjustment invalidates the clock and its required views.
4. Capture the failing camera, two neighbouring cameras, the reverse view and every relevant clearance test. If a critical test regresses, restore the last accepted state. Compare proposals using the same criteria.
5. After two attempts with no material improvement, change the construction method or isolate the unresolved case for review. Do not loop indefinitely, loosen acceptance thresholds or replace an approved district to hide one fault.
6. Persist a regression only after confirming its cause. Save the smallest failing recipe, the correction, why it works, exceptions and a transfer test where applying it indiscriminately would be wrong.

# Quality levels and real device budgets

**Separate three decisions.** Quality controls visible detail. Stud mode controls the shape language. The device profile sets a measured resource target. Preserve the selected quality and disclose unresolved tradeoffs. A performance setting must not silently change the brief.

| Mode | Construction and vegetation | Keep invariant |
|---|---|---|
| /high | Full player-range construction, dimensional ground and cloth, species variation, layered terrain, all eligible grass in 3D | All intended forms, detailed contact, scale and material cues |
| /studhigh | Stepped courses and canopies, deliberate stud orientation, designed block relief, 3D grass clumps throughout eligible areas | Openings, landmarks, palette, stairs and consistent stud scale |
| /medium | Combine repeated minor trim, retain leading seams and shadows, simplify distant vegetation and erosion | Major depth, critical joins and reads from normal play |
| /studmedium | Fewer modular subdivisions and canopy layers, shared stud finishes | Block silhouette and route language |
| /low | Simplify secondary profiles, group branches and rely on broad finish variation | Load path, roof and arch outline, destination and usable floor |
| /studlow | Larger steps and merged plant groups, retain clear changes of grade | Step access, landmarks and stud identity |
| /slop | Deliberately simple bold volumes, sparse detail and strong contrast | Required subject, movement and designed voids |
| /studslop | Chunky grid-aligned masses with selective iconic details | Recognisable theme and unobstructed play |

Test /auto independently. Record what it chooses and why. For /zone preserve lane width, route length, biome order, checkpoints and transitions. Bare /zone and /zone stud currently use Stud Medium. Run the course with all eight explicit qualities, including independent crops crossing the same pass. Keep /galaxy opt-in. Test a cosmic scene, a sky-only edit and an ordinary map to catch accidental palette or environment changes.

## Current internal planning values

These are values in performance.py, not engine limits or promises about frame rate. The high **profile** and /high **art setting** are independent. Confirm which profile the actual build declares.

| Device profile | Scene triangles | Asset triangles | Texture edge | Light count | Batches | Texture estimate MiB |
|---|---:|---:|---:|---:|---:|---:|
| low_mobile | 120,000 | 10,000 | 256 | 3 | 240 | 48 |
| mobile | 240,000 | 20,000 | 512 | 5 | 480 | 96 |
| desktop | 450,000 | 50,000 | 1,024 | 12 | 900 | 256 |
| high | 900,000 | 90,000 | 1,024 | 24 | 1,600 | 512 |
| cinematic | 2,000,000 | 200,000 | 2,048 | 48 | 3,500 | 1,024 |

The market's recorded 302,852 placed triangles and estimated 113.25 MiB exceed both mobile planning values. Its source project uses desktop. This is a good mobile adaptation test. Capture an actual device trace before choosing a compromise.

## Repeatable performance experiment

1. Define the device model, build revision, graphics setting, viewport, camera track, active systems, player count and frame target before optimising. Use a named low-end phone, a mainstream phone and a desktop where available. Label emulation separately.
2. Record a cold spawn and first reveal followed by three identical warm traversals. Include the longest vista, densest foliage, indoor threshold, fast turn, streaming boundary, night market and return. Record missing assets and time until safe movement.
3. Collect median, 95th and 99th percentile frame time, worst visible hitch, CPU and GPU time where exposed, memory peak, texture residency, draw calls, transparent overlap, physics and streaming behaviour. Distinguish measured values from estimates. Label unavailable counters.
4. Select a target before the test. A proposed 60 fps target has about 16.7 ms per frame. A proposed 30 fps target has about 33.3 ms. Compare the 95th percentile with the agreed budget and inspect outliers separately. Do not hide hitches inside an average.
5. Optimise the measured bottleneck first. Reuse identical prototypes and texture sets, batch by material and streaming cell, remove hidden duplicate surfaces, simplify distant profiles, reduce transparent overlap, then limit unimportant light or shadow contributors. Preserve actual opening and movement semantics. Recheck authored shadow features.
6. Rerun the same camera track with the same settings. Record actual improvement, any changed material or silhouette and the decision to accept or revert. If the preset cannot meet both the artistic promise and the target device, identify the exact expensive feature and surface options to the user.
