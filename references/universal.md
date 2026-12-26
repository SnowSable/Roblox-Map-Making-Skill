# Building from an unfamiliar brief

Use this workflow when the requested layout, landmark, material language or gameplay has no adequate example. Apply it to the missing part of a hybrid map. Preserve existing projects, reference cameras, named modes, protected assets and authored dimensions. A small repair only needs local checks.

Use [environment design](environment.md) for measured dimensions, locked district positions, alternate route graphs, physical surfaces, camera tests and the six integrated studies.

## 1. What makes this place recognizable?

Write down the player's first action, destination, movement type, scale, device, loop and the cues specific to this place. Record constraints, intentional empty space and any forbidden substitutions. Keep a separate list of guesses. Describe the recognizable silhouette in plain words and decide which smaller features prove its function.

Work from the toolkit root with its requirements installed. Use a fresh project folder outside the skill and vault. For example, run these commands one stage at a time. Replace the subject, filenames and executable as needed.

~~~sh
python scripts/design.py start Tides "/medium Tidal turbine sanctuary" --subjects "tidal turbine" "rotor" "monastery" "sluice"
~~~

Read Discovery.json. Search the vault again by structure, purpose, material and scale. Inspect promising previews and notes. A hit marked component only is an analogy. Check fit, openings and clearances. A false match is a reason to build a new part. Record reuse, adapt, combine, create or sculpt per requirement. If the vault is unavailable, author the JSON directly using the same fields and run world.py with --offline.

## 2. Layout and concept art

Before committing to a layout, run `python -B scripts/design.py compare Tides/Design.json` after filling in terrain.size and design.districts or design.layouts. This early comparison works before the full asset list or reference review is ready. Open Layouts.html and read the reasons in Layouts.json. Keep each revision in its own folder. The comparison never approves a layout or replaces authored routes.

Use design.routeMargin for an additional clearance on each side in studs. A reserved rectangle uses [minX, minZ, maxX, maxZ]. The full buffered link must fit the site. Movement time uses design.speed and straight links. Use design.maxImbalance in seconds, minLoops and maxDeadEnds only when the activity calls for them. Confirm the final swept distance and the actual rig after building. Each junction needs a shared node. For vertically separated crossings use explicit XYZ routes.

Review design.excluded, design.lockNotes, profileCandidates in Evidence ledger.json and the source request together. The text parser recognizes common terms. Translate protected locations to lockedCenters and actual dimensions. Confirm ambiguous devices and local exceptions. A negative search term does not remove an object from an existing design. Inspect every proposed component, including sod caps on stud cliffs. An empty match calls for original construction.

For new full environments, sketch at least three genuinely different arrangements when the brief allows. Compare where the player arrives, which object leads them onward, the first reveal, choices, return paths, cover, vertical shortcuts and the view back. Respect a fixed reference layout. Mark blocked areas, water and playable heights.

In Design.json fill the world fields (terrain, instances, routes, roster and views) and the following design fields. All lengths are studs. Y is up. Use short, unique alphanumeric IDs. The vault includes complete editable examples under Assets/Construction. Work on copies. Remove the sample reference exception and fictional roster before production.

- design.request and loop describe the brief and actions. hero is an instance ID. A requirement has name, method, targets (instance IDs) and proof (what the reviewer must actually see). Optional kinds, ops and minimum/maximum XYZ local dimensions apply to each target. Split different parts into separate requirements. Keep essential shapes at detail 1.
- For generated networks supply districts (three or more ordered names). Set an instance's district and x,z as offsets. The planner compares spine, loop and hub routes. Or supply layouts with name, nodes (ID to [x,z]) and links (pairs of IDs). Omit both for measured, authored paths. Generated walk links augment explicit routes. Use one system for each connection.
- Optional starts, objective, speed (studs/sec), travelSeconds, loops, spacing, routeWidth, requiredLinks and reserved rectangles [minX,minZ,maxX,maxZ] express intent. Check Candidates.json and specify chosen to override ranking. Conflicts require new placement. Metrics estimate travel on straight links. Validate final geometry separately. Check open spawn lines manually for cover or vistas. Draw vertical paths with explicit XYZ points.
- Set style to the art direction, even for a new style. artDirection.basis selects an existing technical baseline such as stylized. Describe structure, materials and light in artDirection. Its features can refine supported trees, windows, light, materials, terrain and grass. Set the actual palette, surface bindings and lighting too. Use quality for detail and profile for performance. Keep landmark identity and traversal at every tier. Stud treatments and low-cost material limits still apply.
- reviewViews lists camera IDs to inspect, heroViews checks the line to the focal volume, fullViews checks framing. Per camera frameHero=true allows widening an unlocked study lens. Preserve reference lenses, images and pins. Rectangular areas with name, rect [centerX,centerZ,width,depth], minimum and variety check occupancy and distinct assets. Reserve deliberate breathing room outside those areas.

~~~sh
python scripts/design.py plan Tides/Design.json
~~~

For unfamiliar worlds, open [physical construction](production.md) and Photo candidates.json. Inspect user evidence first, then real analogues by component, and record what the camera actually shows. Establish the district silhouette, joint detail and material finish independently. Use a measured blockout to decide unknown depths. Generate concept sheets only when explicitly requested. Keep speculative views separate from photographic evidence.

Record design.references as rows with image (relative file), role and observations. Use design.referenceException for a documented text-only, offline or test case with no images. Never count a generated viewpoint as measured evidence. Only use calibrated images in views[].image for fitting. Keep one coherent plan across all cameras.

## 3. Build a functional section

Start with one complete player experience from threshold through destination. Establish load paths, ground contact, usable openings, thickness, stairs, circulation and roof drainage before ornaments. Give every district a function, resource source, delivery path and at least one visible consequence, such as salt on the lower sluice, an overhead hoist or a worn service track. Repeat shared structural dimensions and vary local silhouettes. For natural worlds establish geological layers, erosion and drainage, then colonization by vegetation and signs of use.

Use existing generators for familiar details. For an unfamiliar object use kind form with parts and optional colors by role (shell, frame, trim, accent, RGB bytes). This example builds a service portal with an opening reaching the ground. The top of each collider begins at base Y plus its height.

~~~json
{
  "id":"Sluice","kind":"form","x":0,"z":0,
  "parts":[
    {"op":"profile","outline":[[-7,0],[-4,0],[-4,10],[4,10],[4,0],[7,0],[7,14],[-7,14]],"depth":2},
    {"op":"truss","role":"frame","at":[0,12,-1.6],"size":[13,2,1],"cells":6,"detail":2}
  ],
  "colliders":[
    {"base":[-5.5,0,0],"size":[3,14,2]},
    {"base":[5.5,0,0],"size":[3,14,2]},
    {"base":[0,10,0],"size":[8,4,2]}
  ]
}
~~~

- Each part accepts at XYZ, rotate XYZ degrees, role, detail (1 base, 2 medium, 3 high), count, step XYZ and turn in degrees per repetition about Y. orbit gives the radius of an array. Keep seams joined, avoid duplicate faces and break large objects into reusable modules.
- block uses size XYZ. panel adds grid [columns,rows]. truss uses size, cells and optional radius. scatter uses count, size and spread [X,Z] for seeded local breakup.
- loft uses increasing rings [Y,radiusX,radiusZ,optional centerX,centerZ,twistDegrees]. sweep uses path of XYZ points and radius or radii. ring uses radius and thickness (tube radius), in XY. profile and cutout extrude an XY outline and optional holes by depth. Use a concave outline for an opening touching the boundary. Avoid crossing contours or zero-length paths.
- For bespoke sculpting, silhouettes or UVs outside these operations, build the component in Blender, inspect the reverse and underside, then import it as a custom GLB with colliders. An unconfigured form uses conservative collision. Supply local boxes for entrances, balconies and bridges. Use walkable=true on actual supporting boxes. Test every floor and connector. Never declare an unsupported walkway passable.
- terrain.formations accepts rows with path of [x,z], width (full diameter), signed rise, optional terraces, roughness, color and rim. Stack a basin cut, a sediment fan, then a seam or shelf. Fit pads and routes after shaping. Inspect edges, changes of slope and the ground at player height. Use authored meshes for overhangs.

## 4. Review sections and compose

Specify design.sections as rows with id, members (instance IDs), optional after (dependency IDs), hero and routes (route IDs). Include a requirement for each section's focal object. For later sections include necessary earlier support sections. Start with Core. Review all relevant cameras for each slice. Place other work in separate revisions so unapproved edits cannot inherit old evidence.

~~~sh
python scripts/design.py slice Tides/Design.json Core
python scripts/world.py Tides/Slice-Core.json Tides/CoreBuild --render --blender blender
~~~

Inspect result.json's best folder, renders, intent.json, plan.json, report.json and performance.json. Compare front, reverse, overhead and eye-level views to the agreed design. Identify one specific defect per failed view. Repair the largest error first, then regenerate the section in a fresh revision. Inspect full dimensions as well as the line to the focal point. Bounding boxes can overestimate obstruction. Set repair=true only on movable dressing and check where it moved. Keep protected objects fixed.

~~~sh
python scripts/design.py approve Tides/Design.json Core Tides/CoreBuild --note "Replace this with actual observations from the rendered views and clearance report."
python scripts/design.py expand Tides/Design.json
python scripts/world.py Tides/World.json Tides/Full --render --blender blender
~~~

Repeat slice, build, inspect and approve for every named section before expand. These commands create new files and refuse overwrites. For a revised design use a fresh folder with the source and inputs. Redo changed approvals. Never use placeholder evidence. Inspect the joins again in the full build.

For difficult areas add explicit refinements to the full brief, then run world.py with --rounds N. Each item may patch objects by ID, add or remove instances, adjust terrain, artDirection, navigation, palette or lighting, or replace routes or stories. Keep protected identities and referenced files fixed. Without matched images, rank by conflicts, support, review flags, performance and triangle cost. Compare renders yourself. The simpler candidate may lose the visual intent.

In addition to the regular review scores, supply a review JSON intent object keyed by every requirement name and reviewViews ID. Record specific observations. Check thresholds and camera clearance, spawn facing, movement, edges, material response, repetition, shadows, foreground occlusion, routes in both directions, unseen elevations and phone readability. A strict pass still needs a real roster, honest evidence and the regular quality gates. Report any Studio, streaming, device or visual checks still outstanding. Retain an abstract construction lesson and regression case in the vault for reusable improvements.


## Regression checks

Run `python scripts/check_design_library.py` to compare the vault recipes, silhouettes' finite bounds and per-tier triangle counts. Add `--scenes` for offline builds and route checks. Run `python -B -m unittest discover -s tests` for the full toolkit suite, including new subjects outside the sample library.
