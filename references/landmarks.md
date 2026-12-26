# Clock towers, mountains and mixed briefs

Use this guide for tower silhouettes, gates, roof clocks, exposed time signals, watchtowers, lighthouses, ranges, cliffs, passes and unfamiliar combinations. The six example maps are tests. The assemblies work independently in ordinary world briefs.

## Begin with a view

1. Find the first route decision, the highest reachable point and the reverse sightline. Draw the foreground opening, the negative space around the focal object and a quiet sector behind it. Keep the skyline fixed in world space.
2. Run `python scripts/fieldbook.py --brief "volcanic harbour time beacon, no bell or snow"`. Also try `python scripts/fieldbook.py --id T046 --id M028 --id M025`. Inspect the actual images under Assets in Map Vault, or open the gallery from **Tower and terrain guide**. Pick a different view for silhouette, connection and material. Rank matches by function. Replace a weak candidate by ID and explain why. A missing JPEG, a missing ID or an offline metadata match cannot count as a viewed photograph.
3. Record visible evidence, dimensions inferred from near-front and oblique views, and the movement test separately. Do not project photographs onto game surfaces. Resolve words like “no bell”, “no snow”, “no clock” and “no interior” before choosing geometry. Skip an interior entirely unless players or cameras see it. A visible movement needs shafts, support, clearance and access designed for that particular request.
4. Assemble and review a playable section before repetition. Retain accepted work when repairing one part. Use the original route camera for revisions.

## Editable components

In a world brief, insert this object in `instances` and the mountain settings at the root. Change positions to suit the site. Keep the complete brief's design requirements, terrain, roster, light, routes and cameras.

```json
{
  "concept": "Market clock at a red mesa crossing, no bell, no snow",
  "quality": "high",
  "instances": [
    {"id":"Gate","kind":"form","x":0,"z":20,"yaw":0,
     "tower":{"type":"gateway","footprint":[18,14],"shaft":16,"opening":10,
              "clockHeight":12,"diameter":8,"time":"03:15","faces":["front","back"],
              "bell":false,"roofHeight":5}}
  ],
  "boundary":{"scene":"mountain","radius":149,"origin":[0,0],"bearing":9,
              "landform":"plateau","seed":31,"riseScale":1.18,"foothills":7,
              "apron":[0.48,0.69],"outletBearing":0,"snow":false}
}
```

The tower dictionary is authoritative. Editing its generated parts directly will be lost on the next expansion. To hand-edit the expanded parts, remove the tower key first. Use stable part names and inspect the generated section and colliders. The shaft height ends at the chamber floor. Clock height is the height of the chamber. All linear dimensions are studs. Front points along local −Z, with −X on the observer's right. Right, back and left turn the assembly in 90° increments. Omit hidden faces. Geometry shows a fixed time, including fractional movement of the hour hand. Set lit to true to illuminate the plate. An optional live clock needs separate runtime bindings.

| Section | Construction and check |
|---|---|
| civic, bell | Check plinth, corner bearings, clear bell volume, yoke, plate and eave from below. Use T004 and T018. |
| gateway | T022 and T078. Measure jambs at the road surface and reserve a rectangular passage below the spring line. Verify the tallest rig and both directions of travel. |
| station, pavilion | T042 and T047. Set the canopy above players. Keep ties and service ladder out of the path. The ladder is visual unless gameplay access is built separately. |
| turret | T048 and T051. Mount at the measured roof ridge with mounted true and y set to the curb elevation. Include a carrier frame in the host roof. Check the rear junction. |
| watch, beacon | Use a guarded lookout or luminous signal. Enable clock explicitly for a time beacon. Check the seaward approach. |

Set clock, bell, bay, roofHeight, footprint, colors and materials individually. The stock crown is hipped or stepped. For alternate profiles use a bespoke loft and verify the supports. Do not invent clockwork inside a closed box. Keep the opening and both hands in simplified builds. Review 10:10, noon, 06:30 and 03:15. Try the same approach with 6, 8 and 9.6 stud dials across a 14 stud shaft. At a distance check recognition, then read the time at the intended stopping point. Avoid a silhouette of evenly spaced trim with no bearing face.

## Build the valley with the skyline

Use alpine for horns and saddles, volcanic for a broad skirt and cut rim, plateau for roughly common beds, rolling for overlapping wooded shoulders. Pick one dominant family, then modify the foreground from local evidence. M022, M050 and M066 show occupied shelves and overlapping relief. M038 and M039 inform the cone. M078 and M083 inform interrupted ledges. A far skyline is scenic. Use solid graded ground and authored rock meshes wherever players can reach it.

- Bearing is degrees from +Z toward +X. Optional crests are triples of relative bearing, relative height and positive width in degrees. Use an irregular sequence and keep an intentional pass. The seed controls minor divisions. Set legacyPeaks true only to reproduce an old study.
- Radius controls the ring scale. Match it to the site's half extent, check the toe against the boundary and keep the visible range outside playable limits. Foothills sets apron relief. Apron start and end are fractions of radius. The outlet defaults to the pass bearing. Move it to the downstream edge. Keep a common frame, seed, origin, grid and elevation on both sides of a zone join. Use one horizon for a continuous course and join the ground before cutting chunks.
- Preserve bench heights with terrain.roadLevel, foundations and continuity probes. Check the rendered floor under the scree. Keep 3D grass across eligible High and Stud High surfaces. Exclude water, paved routes, scree, ice and bare rock. Use snowLine as a relative threshold and snow false for bare rock. Verify water with the hydrology report. Grid spill depths locate potential trapped pools. Review any depression before calling it a drainage route.
- Compare the skyline against the T149 outcrop and M138 shelf arrangements. Change the height and approach while holding the landmark fixed. On an unfamiliar subject, identify load paths, voids, service needs, use and landscape first. Derive a new combination. Never force the study's settlement layout or golden light.

## Reproduce and verify

```text
python scripts/produce.py Studies market alpine depot pass lake harbour --size 512 --replay
python scripts/check_landmarks.py --out Matrix.json
python scripts/landmark_trials.py Trials
blender --background --factory-startup --disable-autoexec --python scripts/proof_views.py -- Studies market alpine depot pass lake harbour --width 960 --samples 4
blender --background --factory-startup --disable-autoexec --python scripts/proof_views.py -- Trials standard compact large half quarter noon summit shelf --passes neutral
python scripts/landmark_export.py Studies/pass/Build/pass_00 Export Horizon Signal
```

Choose fresh output folders. Use Horizon alone for alpine and Horizon Belfry for market. The last command emits an isolated study with fitted UVs for Studio and records the change in repeat density. Keep World.glb for full material scale. The isolated asset omits host buildings, terrain and collision. Import in a test copy, restore the host and explicit colliders, inspect normals, hand contrast and grass, then walk both ways. A clean isolated check does not clear a map import. Measure actual frame times, draw calls, texture residency and streaming on target hardware before signing off. Keep offline estimates and live results separate.
