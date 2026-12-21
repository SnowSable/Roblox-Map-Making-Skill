# Stud worlds, zone courses and rocky terrain

Choose the shortcut from the user's message. Use one tier for the whole request. Retain custom rigs, glass, authored UVs and moving components. Keep the device budget separate. Inspect the **Stud modes** note in Map Vault for the four-view comparison.

## Block maps and models

Use large stepped silhouettes, square trunks, overlapping crowns, bright edges and readable paths. Match the reference palette. For islands, stagger cliffs along the shore, build the deck at walking height and leave a clear approach. For simulator maps, break up large lawns with pads, fences, lamps and route markers. Use a few large shapes at a distance.

| Shortcut | Detail |
| --- | --- |
| `/studhigh` | Layered architecture, sculpted block crowns, root flares, masonry and cloud light |
| `/studmedium` | Lighter roofs, fewer secondary blocks, simpler windows and softer lighting |
| `/studlow` | Flush panels, plain streets, compact block crowns and a clear sky |
| `/studslop` | The same lightweight shapes with a vivid palette and bright sky |

From the toolkit root, choose fresh output folders.

```powershell
python -B scripts/world.py references/stud-market.json work/post --quality studmedium --render
python -B scripts/stud_world.py palm work/palm --quality /studhigh
python -B scripts/map_vault.py find "palm" --type recipe --quality studhigh
```

Use `garden`, `pine`, `orchard`, `palm`, `bush`, `cliff`, `fence`, `flowers`, `studSign`, `studLamp`, `studIsland` and `studDock`. Place an editable vault example as `{"id":"Palm","vaultRecipe":"vault:Stud worlds/palm_studhigh.json","x":16,"z":7}`. The current scene selects the tier. For a custom model provide a JSON file in place of the component name. Each base is local centre X, bottom Y, centre Z. Dimensions are positive and colours use RGB bytes.

```json
{"kind":"studBlocks","quality":"studmedium","blocks":[
  {"base":[0,0,0],"size":[4,1,4],"color":[53,94,184]},
  {"base":[0,1,0],"size":[3,0.5,3],"color":[123,194,68]}
]}
```

The GLB uses a repeating square tile, normal and roughness maps with vertex colour. Keep UVs and colours on import. World `studSpacing` or standalone `--spacing` sets the pitch in local studs from 0.25 to 8. No collider or mesh per stud. The editable RBXMX alternative uses native stud surfaces on all six sides. Appearance depends on Studio rendering and its native pitch is fixed. Inspect nearby top and side faces, distant shimmer and contact shadows. Compare against the reference at player height.

## Zone courses

Use [zone-run.json](zone-run.json) with `scripts/world.py`. The prompt can start with `/zone high`, `/zone /medium`, `/zone low`, `/zone slop` or any of the four stud tiers. Compact forms such as `/zonestudhigh` also work. Bare `/zone` defaults to Stud Medium unless the brief sets a quality. `/zone stud` selects Stud Medium. Explicit `--quality` wins. For custom briefs set the top-level `zone` object and `quality`. Write the user's biome names in order. Use explicit lengths when distances matter.

```json
{"zone":{"width":120,"interval":40,"length":160,"growth":40,
 "biomes":["meadow","desert",{"name":"Amethyst Hollow","theme":"crystal","length":320,
 "colors":["3B305A","27253E","8E67E1","79E2FC"]}]},"quality":"studhigh"}
```

Choose meadow, desert, jungle, cherry, taiga, crystal, volcanic, lagoon, autumn or tundra. Custom palettes list floor, cliff, canopy and accent in hex. Use the nearest plant profile, then add distinctive landmarks on the rim. Keep the centre 70% of the width clear for play. Place short accents only on the shoulders. The course runs along +Z, centred at zero. Use `course.json` or `MapData.course` for actual bounds, distances, names and colours. Width is 48–240 studs, marker spacing 10–500, individual stretches 48–4000. Split long worlds into manageable builds. Check the triangle report even when the layout passes. Review the start, joins and finish. The course supplies a level floor, replacing general terrain. Independent roads, water regions and heightmaps require a standard world. Leave game progression, HUD and scoring to the game.

## Rigged wildlife

Only select the pack if wildlife fits the request and the quality is `low`, `slop` or one of the four stud tiers. Omit the pack on Auto, High and Medium. This applies to courses too. Search with the actual tier, such as `python -B scripts/map_vault.py find Fox --quality studmedium --type model`. Read `Assets/Rigged animals/Catalog.json` for exact species names, paths and clips. The pack needs the paired vault. Public bundles keep the original optional. See Rigged animals.md to add a licensed local copy.

Add a top-level `"animals":[{"species":"Fox","x":16,"z":-8,"yaw":45,"scale":0.8}]`. Give an explicit bottom `y` for raised shelves, flying or aquatic animals. Otherwise use the ground. Keep animals clear of routes. Import the original **Animal Pack Rigged.rbxm** into ServerStorage with **CatchingAnimalsPack** directly beneath it. Put **RiggedAnimals** beside **WorldSetup** as a ModuleScript. Run WorldSetup on a fresh import using the matching MapData. It places only the requested rigs in MapAnimals, anchors each Root and leaves joints intact. These are non-colliding Studio props. Clips remain editable. Publish or bind animations separately for gameplay. Verify mesh permissions, grounding, animation playback and runtime cost in Studio. Blender renders and GLB budgets exclude the rigs.

## Rock walls and canyons

Use [sandstone-pass.json](sandstone-pass.json) in any map style. Add regular instances with kind `canyonWall`, `rockWall`, `ridge`, `mesa` or `butte`. Set width along local X, depth along Z, height, yaw, seed and geology. The palettes are sandstone, ochre, basalt, granite and limestone. Override `color` with RGB bytes. Use `far:false` for hero outcrops. Broad rock shelves use simplified collision. Check the actual playable edges and add walkable paths or platforms separately where needed.

Follow the valley centreline with staggered wall segments outside the path. Change their width, direction, toe and rim elevation. Alternate wide benches with narrow bands. Use isolated towers and softer ridges to break the skyline. Place small stones and vegetation near cracks, shade and water. Match the surrounding ground material and use side light to reveal the layers. For stud maps choose stepped formations. For a valley with a river, use a standard map with water and a surveyed route. Inspect for gaps, floating bases, route obstruction and repeated contours from both directions.

### Canyon floors

A standard world with a `canyonWall` or a concept mentioning a canyon, badlands, dry wash or sandstone gorge activates the dry terrain treatment. Zone courses keep their own flat competition lane. Select `terrain.canyonFloor` explicitly for a valley built from mesas or other custom rocks. Set it to `false` to keep the ordinary surface. For a paved channel, snowfield or lush valley choose the floor that fits the concept.

```json
{
  "terrain": {
    "segments": 96,
    "canyonFloor": {
      "path": [[-2,-60], [4,-30], [-3,0], [2,30], [0,60]],
      "width": 13, "relief": 1, "density": 1, "scrub": true,
      "sand": [229,172,110], "soil": [177,101,66], "gravel": [127,73,55]
    }
  }
}
```

- Follow the low ground using XZ pairs. Without a path the first walking route guides the channel, with a winding centreline as fallback. Align the walk route with a traversable part of the wash, clear of colliders. A wash is visual terrain and does not add water or navigation points.
- Width is in studs. Floor relief ranges from 0 to 2, independent of the surrounding terrain's hills. Use density 0–3 to adjust stone and plant clusters. Disable scrub in barren areas. The seed fixes placements across camera changes. Use extra terrain segments where the wash is narrow. Check slopes against the roster after changing relief.
- High uses smooth ground normals, a sand material with wind ripples, silt cracks and embedded chips, loose stone clusters and sparse plants. Medium reduces relief and scatter. Low and Slop keep broad colour changes without individual scrub or stone clusters. Stud variants keep the square texture and block-shaped details. Low mobile caps the dressing tier at Medium.
- Leave `materials.Ground` unset for the default `wash_sand` finish. The 512-pixel maps are in Map Vault under `Assets/Finishes/512/wash_sand_*`. Retain the vertex colours, normals, UVs and ground material on import. Inspect the trail at player height, check the banks around outcrops, then verify route clearance, shadows and costs in Studio. Individual shale and sage details are decorative.
