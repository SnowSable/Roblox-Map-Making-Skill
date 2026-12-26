# High surfaces

## Phase 1 inspection

Open **Assets/High surfaces/Phase 1/index.html** in the paired vault. Use the six checks below for custom work as well as the examples. Run commands from the skill directory. Replace HIGH with the absolute High surfaces folder and use a new output path each time.

1. Record target.graphics, devices, frameMs, memoryMiB, display [width, height], speeds.walk, speeds.sprint and track, plus rig.width, height and cameraClearance in studs. Each track stop needs name, time in seconds starting at zero, eye, target and horizontal fov. Copy the structure of Walk/Wash/Brief.json. Run “python scripts/field_capture.py "HIGH/Phase 1/Walk/Wash/Capture.json" frames.json --fps 12”. Record missing inputs. An offline track cannot establish device performance.
2. Give texturePlan.priorityViews a list of owner/role strings per view, for example {"Approach":["Floor/EarthCut"]}. A wildcard applies to every camera. Give skipped cameras a reason in exclusions. Keep priority as a separate list of material tiles. Review the priority mask, visible area and weaker UV axis in World and Sections. A hidden target or an unmeasured view cannot pass. Require 90% of the designated pixels at 75% of target per view. Check coverage above twice target and cost before increasing a tile. Prefer 512 when both pass with comparable appearance.
3. Compare the three clay silhouettes for a similar family in Profiles. Confirm route, toe contact, skyline and scale at the intended distance before adding detail. Inspect changed outlines after detailing. Use Calibration under identical lighting, exposure and display settings. Separate neutral, clay and mood tests.
4. Compare a finish change against the same geometry and camera. Check the decoded streams, collision and route in Control. Inspect every flagged mip in Seams, then walk each suspect joint under both light directions and review the return journey. Record unresolved issues separately from automatic flags.
5. Run “python scripts/photo_review.py HIGH” and inspect Shot list.csv. Match each reference against its exact objective. Check attribution and terms before distribution. Keep private evaluation photographs outside the searchable folders and call photo_review.inventory with the private list during intake. Never count a similar crop twice.
6. Run “python scripts/study_manifest.py HIGH” to verify the index, then supply a study ID and new output folder to rebuild it. Compare the new hash with the original. Preserve the old record if a dependency changes and repeat review before creating a new index.


Use this guide for /high landscapes, streets, waterfronts, material work and mixed briefs. The paired vault opens at **Environment workshop → High surfaces**. The portable browser is Assets/High surfaces/index.html. Open the comparison first, look at the field photographs, then inspect a matching installed study. Only use real photographs as visual evidence. Generated panels document the builds.

## Before building

1. Preserve the brief, exclusions, original objects, locked layers, seed, route and entrance positions. Record actual character width, height, camera clearance, FOV, motion, target profile, permitted budget and intended surface age. Flag missing evidence. Never introduce damage, openings or missing supports through a weather setting.
2. Separate parent material from weather. On an unfamiliar site, collect a skyline, a construction junction, a close surface, a contact and another weather state. Run python scripts/fieldbook.py "basalt columns without granite" --limit 5 or use --id Q0206. Read the image and credits. Check that a suggestion actually applies. Q records live in the paired vault. Standalone offline search keeps its smaller bundled index. Keep withheld evidence outside ordinary retrieval.
3. Sketch broad masses and route clearance in clay. Trace load paths, water flow, habitat and heights on that sketch. Compare an eye-height approach and return before layering details. Establish a neutral light and hold exposure fixed. Add a warm mood only for an explicit request or approved reference. The target and raking renders are diagnostics and do not set game lighting.
4. Use real geometry where the outline, parallax, contact or cast shadow changes. Reserve fine pigment, normals and roughness for pores and scratches. High grass covers every eligible area with dimensional blades. Keep the far stand resident during replacement. Stud High retains block silhouettes and stud pitch. Never layer the mineral treatment over the studs.

## Select a surface

Production rockWall, canyonWall, ridge, cliff, mesa and butte accept geology. Workshop bank and scree take kind in params. Use the same parent material on toe chips unless a distinct deposit is visible. Old rock, lava, ice, soil and mesa inputs remain valid. Use an explicit material override for a named role where necessary. A heroRoles list marks roles that require a binding. Compare expected and actual roles in surfaces.json and the production manifest.

| Look | Read first | Build and check |
|---|---|---|
| sandstone | Bed dip, weak seams | Run shelves along the district, interrupt ledges at faults, cut into weak bands. Match sand and scree at the toe. |
| granite | Large joints and rounded blocks | Separate block masses and place weight on one or two feet. Use discrete mineral flecks. |
| basalt | Bundled shafts | Vary broken tops and darken narrow vertical cracks. Add actual columns for a close causeway. |
| limestone | Channels and dissolved pits | Follow drainage, cut larger cavities by hand and reserve small pocks for the normal. |
| slate | Inclined leaves | Keep chip fall coherent with thin parent beds. Avoid random full rotations. |
| marble | Vein scale and cut direction | Run veins across exposed cuts. Separate a sawn face from broken spoil. |
| volcanic | Vesicles and flow | Group cavities and oxidation independently. Avoid generic black noise. |
| moss | Sheltered cracks | Use the moss finish only on supported, damp surfaces. Keep dry exposures clear. |
| coastal | Abrasion shelf | Match the tide level, salt splash and rock returns. Check the reverse side. |
| glacial | Abrasion direction | Align scouring across the face. Check that rock remains recognisable below ice. |
| desert | Dry channels | Use broad dusty deposits, exposed broken edges and sparse scrub. |
| alpine | Spurs and valleys | Break the skyline into unequal groups. Add snow according to slope and shelter. |

## Reproducible controls

A workshop Design.json can contain this block. A production section accepts the same surfaces object. Width and waterline use the section's stud coordinates. Only explicitly described surfaces get seasonal changes. Local age and climate changes modulate pigment. These controls do not simulate erosion, add real snow thickness or enable swimming.

~~~json
{
  "surfaces": {
    "stage": 4,
    "climate": "salt",
    "season": "wet",
    "age": "aged",
    "waterline": -3.1,
    "width": 1.4,
    "protected": ["Pier", "Aisle"],
    "owners": {"Landing": {"age": "maintained", "protectedRoles": ["Cord"]}}
  }
}
~~~

Use dry, humid, salt or freezing. Season can be summer, wet or snow. Snow requires freezing conditions. Choose new, maintained, lightly_weathered, aged, abandoned, ruined or ancient. With no age, the authored patina is preserved. Set protection before generating. A protected owner skips optional wear and scatter, but cannot preserve an old mesh across regeneration. Keep artist-built pieces separate. Season masks prioritise snow, then wetness, then deposits. Compare narrow, medium and broad waterline transitions at the actual scale.

For a dry wash run stages 1 through 4 in order. Stage 1 uses legacy walls with the corrected finish. Stage 2 tests side-panel scale on the same shapes. Stage 3 adds the new connected strata. Stage 4 adds verge chips, grounded scrub and exposure. The plates are diagnostic variants. Stage 1 already includes revised talus and the new trail recipe. Use the frozen baseline for original geometry. Large workshop caps fit a single island to preserve closure. Review top surfaces seen from above and rebuild a hero cap if it stretches.

The usual desktop maximum is 1,024 pixels. Respect the target profile and any explicit texture plan. Use a 512 comparison to justify extra resolution. Reserve 2,048 for named hero approvals. The separate bake command accepts a list of those names. Use the most visible surfaces, including return views, to set texturePlan.priority. The budget report uses unique RGBA8 images plus mips and a 35% working reserve. It does not measure device memory.

## Construction checklist

- Carry the same stations into the deck, landings, crossfall, paver cuts, borders and collision. Use edge lengths and redistribute narrow joints. Test each side through bends in both directions and diagonally across branch mouths. Run site_trials.access with vehicle width, swept length and real obstructions where relevant. Add grates only at drainage lows. Inspect the deck alone for holes.
- On a quay inspect the upper and lower ties, pile seats, braces, eaves, roofing and ridge. Check both cut ends, net suspension, fasteners and waterline. On another building add bearings in the recipe at its true joints. Check the gable centre and side studs from below. Remove the roof in a disposable copy to inspect the room. Avoid a closed door across a navigation link.
- Trace long grain down rotated members. Use oak_end on exposed cross cuts, salt_oak at post tide marks and rope on cords. Keep thickness at cloth returns. Sag between actual supports. Place hardware through its seat. Preserve functional parts across distance tiers. Reduce tiny fasteners first.
- Sample ground triangles and exclude doors, water, cliff footprints, protected roots and clear lanes before using surface_trials.habitat. Input samples have point, height, species, material and optional up, water, age and wind. Pass XZ exclusion rectangles as xmin, xmax, zmin, zmax. Keep crown spacing at adult size. Wind ranges from −1 to 1 along local X. Align yaw with the intended world wind. Verify palm trunks, tip motion and cloth separately. This is static posing.
- Keep flow aligned with the channel. Read depth from bed to water. Only add broken foam at an actual obstruction. Label swimming, wading and cosmetic water in gameplay data separately. Compare wet and dry geometry before adding atmosphere. Base mist on low areas, light shafts on real openings and contact darkening on recesses. Never use bloom to conceal a seam.

## Inspect and repair

Run from the skill folder with the project Python environment. Supply fresh output paths. Replace the sample design with a copy from Field lab or High surfaces/Studies.

~~~text
python scripts/workshop.py Design.json Review --mode high --convert
python scripts/surface_review.py Review
blender --background --factory-startup --python scripts/section_views.py -- Review
python scripts/section_review.py Review
python scripts/surface_lab.py build Studies
python scripts/surface_lab.py bake Bakes
python scripts/surface_lab.py seeds Variations
python scripts/surface_challenge.py build Challenge
~~~

Set raking to true for opposing keys. Check the native and transferred diagnostics. ID colours locate material batches. Match faces to surfaces.json owner ranges in native order. Normal shows geometric direction, density shows sampling and wet-finish identifies water-related materials only. The coarse visibility test ignores transparency and near-plane intersections. Read p10, median and p90 by area. Check whether the low end is an exposed cap or an invisible base. Inspect flipped tangent convention with both light directions. Review anisotropy above four, collapsed UVs, duplicate content, repeated silhouettes, and conversion growth above 1.5×.

Block on unsupported joints, broken routes, missing hero bindings, invalid frames or unintended open shells. Review exposure, repetition, material scale and lighting visually. For one unlocked owner, run python scripts/surface_trials.py trial Design.json Changes.json Trials with a file such as {"owner":"Block","key":"kind","values":["granite","basalt"]}. Trials permit kind, species, wind, age, season and transition width. The shortlist preserves collision, navigation and cameras and limits transferred growth to 5%. Render every proposed improvement against its control. Reject any worse protected view or change to another owner. Trials never replace the control. Use field_review.py for movable-prop sightlines.

## Release evidence

The Pairs folder has five angles per comparison and two independent score sheets. Score 1–5 and run python scripts/surface_challenge.py compare Pairs after both reviews. Discuss differences of two points or more. Require eight of ten preferences, no category below three and no critical regression. The ten examples are inferred assembly exercises, not verified reproductions. Use fresh scenes as holdouts after tuning.

Test cold and warm entries three times each per device, quality and build. Record a minute of walk, sprint and rotation per run. Use a CSV with build,device,quality,entry,run,frameMs,memoryMiB,motion. Run python scripts/surface_trials.py timings Frames.csv for P50, P95, P99, worst frame and peak memory. Preserve raw records. Never equate an isolated road raycast or Blender preview with imported textures, avatar clearance or a live performance pass.


## Joined roof study

Run python scripts/roof_return.py Corner to build Closed and Interior. The wing operation joins two perpendicular equal-span wings, with a shared cut line from ridge to outlet. Defaults are span 12, length 18, height 10 and pitch 0.54. Keep length at least the span. Pass openRoof only on a review copy. For different dimensions regenerate bearing probes with roof_return.bearings and transform the local positions by the same yaw and translation as the wing. Preserve the material overrides from roof_return.design. The supplied roof geometry represents a weather skin. Collision is for the floor, walls and door jambs. Add separate collision for roof access if requested.

Inspect the valley, gutter and downpipe together. Walk through the door and look up at each stud seat. The provided fault test shortens one centre post from the top. Both gables must pass in the control and only the named post should fail in the fault. Recheck the mesh on both exports after a change of pitch or placement. See High surfaces → Roof valley in the vault.

## Field and installation checks

- Use ground_field.Ground on the finished section. surface_trials.populate(section, candidates) accepts point, species, age and height. It rejects flooded roots, hard surfaces and reserved paths before it spaces the mature crowns. Append the returned grove operations and rebuild. A palm needs tapered individual leaflets along curved stems. Test the ground seat, windward side and crown from below.
- Reserve the entire tunnel segment including its wall thickness before placing talus. View through both portals. Check the profile in clay and the bank toe with colour. Run solid_review.py in background Blender with --factory-startup and pass the exported folders after --. Check the two solid reports alongside the clearance review. Separate solids can still intersect each other.
- Generate six assembly controls with python scripts/surface_install.py Output. Inspect the rear of the pins, the upright glass, folded lead flashing, shaded lantern and both sides of the canvas. Compare the maintained and neglected surfaces at fixed exposure before using the rotated mirror. Preserve the brackets under simplification.
- In route params, set service to {"traffic":"wheels","tactile":true,"drainage":true} for a serviced street. Preserve clearance at branch mouths. Check the inside wheel path, outside return and both diagonals. Never add tactile relief indiscriminately.
- Use surface_trials.rank with durations keyed by camera name in seconds and importance keyed by material. Compare both native and transferred reports. Check BuildEvidence.json and surface_review.py output for unresolved finish names, density loss on the weak UV axis and missing bindings.
- Use python scripts/surface_challenge.py decision Pairs to summarise two completed reviews. Append unresolved critical failures as extra arguments. A tied preference, disagreement or untested device cannot count as approval.
