# Continuous ramps, roads and paths

For variable widths, crossfall, timber or earth finishes and level T branches, see the [field lab](field-lab.md).

Use a single measured alignment for every uninterrupted run, at every quality level. The same path controls paving, collision, retaining faces, curb returns and rails. In a full map, place an object of kind `section` with the operations below. Keep its local origin, scale and yaw. For an isolated test, copy a study into a fresh workspace.

## Read the terrain first

1. Mark the entrance and exit in local X, Y, Z. Pin the sill height and approach direction. Mark places where a turn must fit between walls, where a path actually branches, and where the substrate changes. Test the player, vehicle, camera and return trip.
2. Draw tangent guides in plan. Interior X and Z are controls for the curve, not mandatory sharp corners. The height at each guide belongs at the middle of its bend. A long straight needs only two guides. Give a reversal two corners with enough separation for two radii and both borders. For an exact through-point, use collinear approach and exit guides at that station.
3. Use a radius larger than half the full width. Keep the inside grade within the brief, including where a hairpin runs out of space. Lengthen adjacent runs or move unlocked interior guides if the solver rejects them. Preserve endpoints. Never conceal a shortfall with overlapping planks, a square landing, extra paving, a rock or a wider curb.
4. A requested landing is a level interval on the alignment. Specify an interior guide index starting at zero and a length. Reserve additional level approach at each threshold if the brief calls for it. Use one joined deck per uninterrupted run. Keep joints in stone courses shallow over the continuous base.
5. Place rails and ties along the route. Set the support rhythm from pier spacing. Close true ends only. For a T or plaza, cut the curb at measured stations and bring the other tread flush to that border. Inspect all corner returns and the underside. Check the actual swept footprint at the turn. Add separate turning space for long vehicles.

### Operation example

    {"type":"route","id":"GardenRamp","at":[0,0,0],"yaw":0,
     "params":{"points":[[-20,0,0],[0,2,0],[0,4,24]],
               "width":7,"radius":9,"landings":[[1,4]],"retain":-1,"maxGrade":0.32}}

`retain` is a local foundation elevation. `maxGrade` is rise divided by horizontal run. Omit radius for automatic fitting. `curbBreaks` takes arrays of side, distance from start and distance to end of opening. For travel along positive X, side 1 is positive Z. Example for a 40-stud main street and an eight-stud branch at the middle is `[[1,16,24]]`. `wet` changes the finish. `rail` adds a track and excludes the span from pedestrian probes. Use `water` with `continuous:true` for a descending channel, and separate true waterfalls and pools at their respective grades. Use `scree` with length, spread, count, scale and kind to blend the toe of rock, lava or mesa banks. Keep rough borders and loose stone outside usable clearances.

## Rebuild and inspect

    python scripts/workshop.py references/sections/03.json Pass --mode high --convert
    python scripts/route_review.py Pass
    blender --background --factory-startup --python scripts/section_views.py -- Pass
    blender --background --factory-startup --python scripts/route_walk.py -- Pass
    python scripts/section_review.py Pass
    python scripts/route_probe.py Pass Route9

Repeat with study 12 and Route4. Open World.glb for native geometry and Sections.glb for the workshop transfer. Import.glb is the generic converter diagnostic. Use the same cameras for the baseline and candidate. Inspect the tightest inside turn, low grazing angle, underside, shoulder and transition into the doorway. Watch Walk.mp4 for speed changes, exposed ends and contact errors. This is an eye-height view of the transferred geometry in Blender.

RouteReview.json records measured edge grades and vertical sampling on the serialized deck, including missing triangles, the two edges inset 0.05 studs, center, support error, and a geometric split and rejoin near peak turn. The probe command prints Luau for a disposable local Studio place. It checks just the selected collision boxes, restores half of them between passes and removes its temporary folder. Test the real imported model, actor motion, streaming and moving obstacles separately. Keep device performance and visual acceptance unverified until observed.

## Generalize each repair

- Run `python scripts/site_trials.py Sites` for the wet and dry canyon, road gate sweep, and empty versus furnished clearances. Compare the actual rig dimensions with the test envelope before using it on another site.
- Run `python scripts/finish_trials.py Board` then render Board with section_views.py. Compare base, wet, worn and repaired rows in neutral and directional light. Use the diagnostic marks to test response. A production repair must fit the damage, local drainage, grain or bond of each material.
- Run `python scripts/section_matrix.py Matrix` in a new folder for all 14 studies and eight modes. Inspect replay hashes, collision, navigation, cameras, post-transfer issues and the old general converter separately. The two route studies convert every variant. A new site needs its own evidence.
- Open **Environment workshop → Continuous routes** in the paired vault. The older studies there are retained for comparison. Record separate judgments for geometry, appearance, wayfinding, gameplay, actual import and device cost.

