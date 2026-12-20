# Playable interiors

Use this workflow for every enterable building, furnished window view, spawn room or indoor map. Keep old buildings unchanged unless the task includes their interiors. Read [world generation](world.md), [reference assets](map-vault.md) and [character measurements](clearance.md) alongside this guide.

## Interpret the request before choosing geometry

- Make a short table for each view in `interiorReferences`. Record source, camera direction, observed walls/openings/height cues, use, uncertain space, lighting, hero detail and locks. Distinguish observations from guesses. Inspect the original image before using it. The packaged room renders in `vault:World studies/Rooms/` illustrate the six example briefs. Use the user’s original images for new designs. Create original props, signage and architecture.
- Determine who works, lives, queues, fights or waits there. Trace shell thickness, private versus public rooms, team boundaries, street threshold, window heights, services and upper floor openings. Plan routes and views before adding props. Establish a primary landmark from the entrance, a secondary activity in another corner and a quiet area for silhouettes.
- Match the references scene by scene. A working tavern needs a bar deck, service aisle and back shelves. A minimalist venue can express these with clean broad shapes. A coastal cafe might have a pastry case, bright tile and folding chairs. Repair specific missing equipment with actual geometry. Avoid applying the same furniture set everywhere.
- For an existing detailed model, preserve its facade and protected parts. Survey it and fit a manual plan on a working copy. Use just the station GLBs and local transforms to dress an existing shell. The rectangular generator constructs a new envelope. It cannot infer an arbitrary existing shell, punched curved opening, spiral stair or moving door from a mesh. Author those in Blender with [custom assets](build-assets.md), then verify project collisions and travel again.

## Build and review

From the skill root with the existing Python dependencies and Blender executable on PATH, use a fresh destination per pass.

```powershell
python scripts/map_vault.py find "bar bottles"
python scripts/furniture_library.py work/furniture --style timber
python scripts/world.py references/interior-inn.json work/inn --render --width 960 --samples 10
python scripts/interior_review.py work/review.html work/inn/pass_00
python scripts/world.py references/interior-inn.json work/low --profile low_mobile --offline
```

Use `--roster path/to/measured.json` for the game. The examples explicitly have incomplete rosters and synthetic dimensions. A complete roster must include maximum equipment, transformations and turning diameter as well as height. Never shrink player envelopes or silently widen a locked shell. The character sweep includes R15 and every supplied profile. The planner uses their maximum envelope with at least 4.5 by 8 studs. Re-run after changing floor height, scale, occupancy, geometry, phase or access.

| Example | Study |
| --- | --- |
| [Two-storey inn](interior-inn.json) | Public stair, stocked bar, kitchen, delivery door and three private rooms |
| [House](interior-house.json) | Living, dining, cooking, bedroom and washroom with separate access |
| [Compact cottage](interior-cottage.json) | Trace a 36 by 30 shell with fixed openings, named rooms, a partition and explicit stations |
| [Team spawn](interior-spawn.json) | Staggered protection, team cues, resupply, four pads and two exit choices |
| [Objective](interior-objective.json) | Open centre, two flanks, two staircases, gallery and control station |
| [Bookshop](interior-bookshop.json) | Ground displays, checkout, extra shelves and mezzanine reading table |

Add `"interior":{"use":"inn","state":"busy","occupancy":4}` to a new `kind: building` instance. The world origin is the centre of the front threshold, +Z goes in and +Y goes up. Indoor plan coordinates start at the front left, X in [0,width], Z in [0,depth]. Apply the building yaw and scale once. The finished floor stands 0.085 stud above terrain to avoid coincident surfaces. Use `origin`, `yaw` and `scale` from `interior-plan.json`. The world-space paths, pads and lights are already transformed.

- Use `indoorOnly: true` at the brief root to weight layout and furnishing instead of terrain and vegetation. Keep outdoor weights for a mixed map. Referenced camera fitting still uses the normal `views` array and optional `image`. The notes in `interiorReferences` preserve reasoning and do not trigger automatic image matching.
- Set `access` to playable, view (sealed doors, no interior traversal claim) or facade (existing building path). The facade path preserves the legacy generator. For a true decorative facade without a back, build the exposed portion as a custom asset. Select `style` from timber, industrial, formal, coastal. Set `state` to kept, busy or abandoned. Use the reference to choose finishes in `materials`, architectural style and detail. Keep collision and essential furniture on mobile. Use `seed` and `edit` for local changes.
- Preset minimum local sizes are 56 by 52 for inn and bar, 48 by 38 for house, 64 by 56 for objective and 56 by 46 for spawn or generic venues. The default storey is 14 or higher for tall rigs. Inn and objective use two levels. `mezzanine: true` adds a stair and gallery to a generic venue. Larger shells may need intentional extra groups. Presets are starting arrangements. Use a custom single level or author a new planner branch when the space is different.
- For manual plans follow the cottage example. Set `custom: true`, provide non-overlapping rooms with reachable target points and a `partitions` list. A wall starts at (x,z), runs along X or Z and stops at the absolute `end` coordinate. A cut is [id, centre, width]. Lists `entry`, `rear`, `west` and `east` describe the external openings. Set `windows` by wall, e.g. `{"L0west":[[9,6,3,7]]}` for centre, width, sill and height. An empty map disables auto windows. `lockedShell` requires explicit geometry. Bind `closed` to portal IDs and `disabled` to stair IDs to test disconnected plans. `requiredRooms` names rooms that must exist.
- Use `stations` for custom placements and `replace: true` to suppress generic venue defaults. Each group has an ID, asset, x, z, optional level and yaw in 90 degree increments. At zero it faces -Z. The service rectangle is in front unless `approach: [dx,dz]` gives a local floor offset from the group centre. Give each group an actual supported contact point. An occupied seating group includes the chairs and extended envelope. `alternatives` supplies more [x,z,yaw] candidates. The solver ranks feasible local fits by displacement with seeded tie breaking. It checks connectivity after placement. For a disconnected result change candidates, layout or partitions. There is no global optimum guarantee. `locked` prevents relocation and edits. Optional accents can drop on mobile. `edit: {"seat1":{"asset":"stool","seed":27}}` changes one group independently. Preserve shared libraries and existing IDs.
- `lights` accepts [x,z,level] arrays replacing default overhead locations. Put light over work surfaces and landmarks. Keep clear of beams and stair voids. The live light cap applies to the whole map. Set explicit local lights first for important areas. Capture bright windows, dark corners, transitions, reverse views, details, each level, stair approach and both exits. Compare shots on desktop and low mobile.

## Activity recipes

| Use | Required furniture and placement intent |
| --- | --- |
| house or cottage | Guests enter living space. Give kitchen and dining a short route. Separate sleeping and bathing from the public route. Align chairs with tables and give beds a clear side. |
| bar or inn | Check the panels, taps, foot rail, mugs, till, stools, backbar bottles, hanging glasses, sink, cold store and delivery. Reserve staff and pickup space. Add a gate only if it can open fully. |
| shop, bookshop, market, library | Face the till toward customers, protect the queue, align shelves and leave browsing aisles. Compose bookcases, displays, reading groups and special merchandise. |
| restaurant, hotel, lobby | Place guest seating apart from arrival, service and staff paths. The hotel starter covers reception. Plan suites separately. |
| workshop, garage | Put tool storage by work surfaces. Add project-specific machinery and actual vehicle clearance where needed. |
| clinic, operations | Separate private care or briefing areas from public waiting. Use medical beds, resupply, console and task desk groups. |
| temple | Stage approach, altar and benches around a quiet axis. Match the referenced structure and cultural context. |
| spawn, objective | Locate exits, pad sight protection, sightline breaks, landmarks and reachable high ground before dressing. Keep the capture zone and payload envelope clear. |

For an unfamiliar use, list its tasks, signature equipment and access needs first. Combine groups using `stations`, or add a new group in [furnish.py](../scripts/furnish.py) with a measured `SIZE`, stable floor pivot, useful face, material roles and support hierarchy. Model unique pieces with [model.py](../scripts/model.py) and the regular custom asset workflow. For mounted objects measure the correct wall, counter or shelf, then attach the details within the parent kit. Never substitute an unrelated preset. Repeat a physical and visual review after replacing a group.

## Evidence and handoff

Find the complete 28-model starter library in `vault:Furnishings/`. Each GLB includes its own materials. The adjacent `furniture.json` records costs and envelope. Import these as models in Blender or Studio, or use station names in the builder.

The build writes `interior-plan.json` with slabs, walls, cuts, windows, room and portal relationships, stations, service rectangles, light anchors, routes, camera records, collision and world transforms. `manifest.json` and `library` preserve separate GLBs with shared meshes for repeated groups. Static merging stays inside each prototype. Use `World.glb`, `World.blend`, `surfaces.json`, `MapData.luau`, `report.json` and `performance.json` together. A collision proxy for a compound group is conservative. Split or replace it for usable seats, moving drawers or interactive machinery. Provide separate pivots for all moving elements. Re-run the budget and collision tests.

The planner tracks storeys independently and uses stair links. It tests traversability against inflated furniture, wall, landing and rail footprints. It samples spawn sight at three positions and two heights per opening and pad. Use the Studio setup and WorldTest helpers on a clean project copy. Test camera clipping, open and shut doors, door swings, real rigs, jumps, crowds, actual team rules, routes both ways, payload travel, live weapon queries, safe zone policy and frame time on target devices. Test required closed states as separate briefs. Permissions, occupancy, interaction flags and match phases are design metadata. Bind them to the game's own controllers. Approach and capacity estimates do not prove animation reach or multiplayer movement. Handle ramps, lifts and legal drops as custom connectors and verify them in game. Do not report release readiness without evidence.

Use `python scripts/map_vault.py save work/inn/pass_00 --title "My furnished inn"` for a new reusable collection. Preserve the source recipe, all models and dependencies. Run `doctor`, fetch a copy and rebuild it in another folder.

