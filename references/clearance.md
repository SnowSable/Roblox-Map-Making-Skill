# Fit every playable character

Use the game's actual character selector, rigs, custom controllers, transformation states, equipment, maximum scaling and collision groups. Include R15 as a baseline even on custom games. Measure the tallest and widest separately. Test moving poses and the camera. Use a confirmed envelope for wings, held items or invisible custom collision. Do not infer a complete roster from a single avatar, NPC folder or current session.

```sh
python scripts/clearance.py project/playables.rbxmx --out project/measured.json
python scripts/layout_check.py project/plan.json --roster project/roster.json --require-roster
python scripts/map_auditor_lite.py --rbxlx project/Map.rbxlx --plan project/plan.json --roster project/roster.json --json project/audit.json
```

Use repeated `--model` full hierarchy paths on a single XML file for explicit selection. Otherwise the tool recognizes PlayableCharacters, PlayableRigs, StarterCharacter or standalone .rbxmx models. It includes accessories and excludes Tool descendants. In Studio import [PlayableClearance](../studio/PlayableClearance.luau) as a ModuleScript and call it with an array of assembled upright Models, a confirmation boolean and optional table of remaining scale factors keyed by Model. Save its returned JSON. Example input for a deliberately incomplete roster follows.

```json
{"complete":false,"margin":[0.25,0.5],"characters":[{"id":"Giant","width":5,"depth":4,"height":10,"turnDiameter":6.5,"maxScale":1.2}]}
```

Change complete to true only after confirming every playable form. Use maxScale 1 on a measured maximum rig. Margin is per side and overhead. A conservative turning diameter accounts for protrusions relative to the pivot. The baseline body is 4×6 studs. The walker also checks the route's declared dimensions. Read report.clearance.tests by character and segment. A detour does not clear a blocked designated route. Missing roster means unverified. Check walk paths at thresholds, under signs and across bridges. Use sight paths for cameras and clear paths for non-solid obstacles too.

The world brief supports navigation.spawns with id and XYZ base, jumps with id, from, to, range and rise, turns with id, three XZ points and minimumRadius, plus abreast, grid, maxNodes and step. These are geometric screens. Verify jumping physics and vehicle handling in Play.

## Studio integration

1. Import the generated World.glb at original origin, axes and stud scale into a test copy. Preserve node names. Verify landscape mesh collision decomposition, especially near slopes and water. Use accurate floor proxies for complex meshes. Import generated MapData.luau and the relevant studio files as ModuleScripts.
2. Install [Optimize](../studio/Optimize.luau) beside WorldSetup. On a fresh import, [WorldSetup](../studio/WorldSetup.luau) takes the world Model, required MapData table and an optional true flag to also change global lighting. It anchors the import, changes part collision and adds invisible proxies. Check placement before use. Use [Motion](../studio/Motion.luau) from a LocalScript with that model, data and an approved precipitation texture. Call its returned cleanup function at unload.
3. In a server Play test, call [WorldTest](../studio/WorldTest.luau) with MapData, a list of character Models to ignore and the controller collision group. Check each group. Review bounds candidates, casts, floors and navigation. Large mesh bounds may report false positives. Follow with actual controller and camera traversal, every spawn, jumps, crowded turns and objective states. See [pathfinding](https://create.roblox.com/docs/characters/pathfinding) and [world queries](https://create.roblox.com/docs/reference/engine/classes/WorldRoot). State which tests actually ran.
