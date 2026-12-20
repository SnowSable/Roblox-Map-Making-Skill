# Building a finished environment

Use these controls with the standard world brief. Start with the purpose of the space. Keep explicitly simple artwork simple and gameplay routes usable. Inspect the corresponding **World studies** and **Visual library** in Map Vault.

## From concept to a playable composition

1. Review every image. Record which view controls layout, mood, material and detail. Inventory landmarks, silhouettes, openings, foreground, background and intentional empty space. Set camera pins, named regions, swatches and scale anchors using [the world guide](world.md). Document guesses under `assumptions`. A cropped façade cannot resolve its hidden side.
2. Build a quick first pass with modest texture sizes. Inspect `Massing.glb`, `reference-plan.json` and `fit.json`. The first file estimates positioned objects as boxes. Roads, hidden walls, road-relative objects and terrain are resolved separately. Fix perspective and scale before decorating.
3. For matched views, name a region after its editable instance ID and set `autoRefine` true. Supply the starting rise, height, width or scale explicitly. Run `--render --rounds 4`. Automatic fitting tests small changes within 11 percent of that initial value. Existing `optimize` settings take precedence. Protect intentional exceptions with `protected`. Without shape controls remaining iterations use exposure. Inspect each Match HTML page, red colour differences, green edge differences and the largest named errors. Review missing objects and silhouette decisions visually. Image statistics do not recognize building functions.
4. For Studio comparison, supply `studioViews` as a mapping from view ID to screenshot path relative to the brief. Use identical camera transforms, aspect and field of view. Inspect Studio HTML comparisons for exposure, shadow, surface and silhouette differences. Compare behind the building, from spawn and at camera height. Repeat after correcting the detected cause.

## Optional golden sunlight

Use only on a direct lighting request or a reference chosen by the user for its lighting. A quality shortcut, gold ornament or a Japanese theme alone never selects a solar preset.

| Request | Lighting value | Aim |
|---|---|---|
| Low warm sun shining along a lane | `{"preset":"goldenStreet"}` | Long cast shadows, bright rims, warm reflection, cooler shaded brick |
| Glowing mountain village | `{"preset":"sunlitValley"}` | Luminous sky, pale mist, readable treetops, layered ridges |
| Neutral, moonlit or ominous | Leave the preset unset | Match the existing brief and lighting |

Use [Golden street](golden-street.json) or [Sunlit valley](sunlit-valley.json). The sun defaults near the first camera's forward direction. Adjust `azimuth` and `altitude` in degrees to clear a roof or shine through an opening. A camera facing negative Z looks towards azimuth 180. In Blender High adds bounded scattering. Dial `mist` toward zero for clear air. Medium reduces the halo and removes volume. Low and Slop retain simplified colour and directional light. Auto follows inferred effects. Low-mobile skips volume. The explicit preset sets Studio clock and atmosphere when running WorldSetup with environment enabled. Orient the street to the actual sun in Studio and check both directions. Blender angles and Studio clock time are separate controls.

For window shafts leave the actual opening free of opaque backing, aim the sun across mullions, add soft local lights on the lit side for reflected wall colour and use a little haze. Check readability with and without bloom. For emergency or horror lighting use local fixtures, flicker, existing light zones and atmosphere. Protect player silhouettes.

## Terrain, architecture and street life

- In `terrain`, `heightmap` accepts a local grayscale image or vault URI. Black is low, white is high and the top row maps to negative Z. Use `amplitude` in studs. Add `ridges` as [x,z,halfLength,halfWidth,rise,degrees] and `gullies` as [x,z,radius,depth] arrays. Roads and foundations are graded afterward. Layer ledges, erosion, snow line and hand-placed exposed rock. Reserve a safe route at cliffs, water and tunnels.
- Use top-level `boundary` with a scene of mountain, city or forest, a radius beyond the playable area and optional riseScale. Distant scenery has no solid barrier. Provide separately tested gameplay boundaries. Add staggered streets continuing beyond corners, skyline gaps, islands, boats or tucked-away service entrances as appropriate.
- For roofed modular buildings set `covering` to slate, shingle or metal. High fits physical lips and returns to the roof slope. Use `roofDetails` with chimney or gutter. Add dormers, skylights, ridge caps, flashing, balcony supports, pipes and roof access where appropriate. Check drainage, corners, all elevations and undersides. Use custom models for unique vents and nonstandard roof construction.
- Top-level or per-instance `patina` from 0 to 1 varies surface colour with height, runoff and material. Leave new work clean. Use original PBR materials and wear maps. Locate moss in damp shade, rain tracks below drainage, cracks near worn seams, scuffs by handles and tyre/oil marks in wheel paths. Supply separate authored decals or meshes for features that must be identifiable from close up. Inspect UV direction, roughness and repetition.
- Environment kinds include strata, rockArch, bank, waterfall, awning, roofPlant, serviceRun, fireEscape, wires, shelter, signal, railway, barrier, overpass, roadTunnel, parking, drain, pedestrianBridge, bikeLane and streetGraphic. Use explicit length, width and height as appropriate. Centre modules on surveyed road sections. Place signal posts at crossings, use the road tangent, grade bridge approaches and test underpasses. Bridge and tunnel decks need connected landings. Reserve rail clearance separately. Model retaining walls, overpasses, stations, parking and ramps as connected assemblies.
- For directional graphics use `{"kind":"streetGraphic","id":"ExitSign","x":4,"z":8,"text":"EAST EXIT","mountHeight":6,"post":true}`. The editable string lives in the recipe. Check language coverage and legibility. For decals, painted murals, crests and stained glass author a distinct graphic with the matching UV orientation.
- For surface effects, fit each waterfall between an upstream rock shelf and a downstream water region. Place bank modules at water level and rotate toward the shore. Adjust water depth, shallow colour and flow. Use ripples and spray where appropriate. Use custom surfaces for ice, marshes, layered rapids and underwater lighting.
- Use a dressing instance with `use` kitchen, bathroom, bedroom, office, bar, prison, workshop, restaurant, tatami, hospital, military, market, shrine, library, bakery, hotel or abandoned. For example `{"kind":"dressing","id":"Tea","use":"tatami","x":4,"z":12}`. Combine with the existing [furnishing planner](interiors.md) without blocking reserved space. Place each on a supporting surface with correct floor height. Group details by activity, reach and occupancy. Vary states, such as abandoned papers, a fresh serving or a closed workstation. Avoid duplicating the exact same staging.

## Game balance and inspection

See [Waterfront](waterfront.json). Use `balance.threats` and `balance.objective` as XYZ eye-level points. Compare named walk routes using `compare` pairs, `timeTolerance` in seconds and `speed` or `speeds` keyed by rig. Inspect RouteHeat.png and inspection.json. Compare spawn exposure, cover, camera obstructions, timing, shared chokepoints and high-ground advantages. Route times assume continuous motion. Sample multiple flanks and reverse direction, then test actual mobility, moving doors, crowd flow, respawns and payload turns. Add threat points above and beside each objective. No claim of balance follows from equal travel time alone.

Review the busiest estimated cameras and 64-stud cells. Inspect repeated structures, empty zones, dense dressing, support, missing textures, UV collapse or distortion, reversed normals, coplanar faces, gaps and unfinished boundaries. Texel scale differences on tapering trees or tiny hardware may be intentional. Rebuild the source for real errors. Use `repair` for movable props, keep protected transforms fixed and confirm the same views afterward. Never automatically delete unknown user geometry. Device frame measurements and offline estimates answer different questions.

## Runtime, audio and optional effects

Use WorldSetup and Optimize in a fresh map as in the [world guide](world.md). See [fixtures](doors-lighting.md) for optional light pooling and doors. With `life.lod` true the builder can export Far.glb and switch eligible vegetation and dressing. Import that optional model at the same pivot, separate from World.glb. Anchor and disable collision, query, touch and shadows for all of its parts before play. Keep names intact. Use the client call below and call stop on unload. Without an imported distant substitute the near model remains visible. Verify streaming in Studio.
 
```lua
local stop = require(LivingWorld)(world, data, approvedClipIds, farModel)
```

- Set `life.wind`, `breeze` and optional `motion` entries with id, world pivot and degrees for separate stationary visual props. Keep moving doors and colliders out of this list. Use `interiors` with id, at and radius for optional visibility of decorative groups only. Do not hide structural walls.
- Add `emitters` using kind, at, radius, rate and an optional texture key. Available kinds are steam, smoke, dust, firefly, pollen, spray, rain, snow, petal, leaf and fall. Flat modes omit optional particles. For special animated cloth, background vehicles, birds or custom waterfall textures use dedicated animation assets. `python scripts/effect_reference.py "water splash"` searches the optional VFX Vault read-only. Set VFX_VAULT for a custom location. Use verified, licensed resources. Never run embedded scripts from a study.
- Add `audio` entries with at, clip, radius, volume and optional reverb. Supply `steps` keyed by actual floor material. Use the local WAV sources under World studies/Audio or user-owned sounds. Upload them through the project's normal asset workflow, then map names to approved numeric IDs in approvedClipIds. No network upload happens in the generator. Check room transitions and avoid duplicating the default footstep system.
- Run WorldTest on the server. Pass its actual result to CaptureReview on the test client and call `require(CaptureReview)(data,deviceName,routeResult,20)` while traversing the most demanding views. Save the returned JSON outside the vault. Set `studioCapture` to that path and `requireCapture` true to reject missing, mismatched or slow measurements. The check compares the world mesh digest, frame count, traversal and `targetMs` (default 33.34). Recollect for lighting-only changes too. Use --strict with reviewed evidence for release decisions. No Studio measurement is inferred from a Blender image.

## Local library

Run `python scripts/visual_catalog.py find example.png --filter "Doors"`. The index uses projected geometry, colour distributions and edges. Results are candidates to inspect. Check GLBs and material references for exact detail. After changing assets rebuild the normal index, then the visual index and run doctor. The library deduplicates previews by file content. Keep new projects outside the toolkit and preserve original sources.

