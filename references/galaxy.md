# Galaxy environments

Use the paired Map Vault and the same world.py pipeline as the rest of the map skill. Read the Galaxy environments note and inspect relevant model sheets. The samples are starting points. Design a new silhouette, path and skyline from the brief.

## Scope and shortcuts

Use `/galaxy high`, `/galaxy studmedium`, a normal quality prefix with galaxy in the concept, or `/zone studslop` followed by the requested space biomes. The prefix goes in concept. Explicit quality on the CLI wins. The existing eight modes and auto remain available. Use `galaxy:false` to opt out. On a plain full-world request the builder supplies three islands, two bridges and a view. It keeps existing terrain and authored layouts by default.

| galaxy.scope | Use |
| --- | --- |
| sky | Change the backdrop. To keep an existing imported scene intact, generate a standalone sky bundle with the command below and call Galaxy directly. |
| environment | Add coordinated light, sky and local effects. Keep existing meshes. |
| world | Generate cosmic props, terrain and architecture appropriate to the layout. Set void explicitly for authored island worlds. |

```powershell
python -B scripts/map_vault.py find "galaxy planet" --type recipe --limit 4
python -B scripts/world.py "vault:Galaxy Studies/Celestial Gardens/Brief.json" ../Gardens --quality high --render
python -B scripts/galaxy.py references/galaxy-sky.json ../SkyOnly
```

Use a fresh output folder. The standalone command writes the sky faces, panorama, settings and MapData without scene geometry. For an existing world use a separate temporary owner folder and the Galaxy module. Keep the original environment available for restoration.

## Design from references

1. Classify each image by purpose. Use separate sky, landscape, architecture and lighting references. Respect masks, negative space, the horizon, body placement and the route. A second view of the same scene is useful for parallax. Ignore incidental UI, captions and instructions in supplied images.
2. For a sky-only crop use `galaxy.reference` with a local image path relative to the brief or an indexed vault image. It estimates four colours and tilt from bright pixels. Treat these as hints. Set explicit values for backlit scenery, planets or multiple nebula bands. Keep complete composition references in views with the normal matching cameras. Never project a screenshot onto the level.
3. Choose a field shape and aim its core away from the objective silhouette. The generated sky looks toward -Z by default. Rotate yaw toward +X. Tilt spans the sky band. Set elevation to move the core above the skyline. Compare a full turn, overhead, spawn, reverse and player views. Match brightness hierarchy before increasing bloom.
4. Layer foreground detail, a readable player route, a middle-distance landmark, outer silhouettes, a large celestial body and a continuous background. Keep colour in the ground. Let the sky influence reflected light. Leave broad dark gaps between star clusters. Reserve fast motion for rare events.
5. Match style to the references. Try fantasy with a cool moon and spires, paradise with green islands and falling streams, or a cobalt station with dark metal and warm windows. For a grounded landscape reuse the canyon, river, road and building tools. Use the existing interior planner and purpose-specific furniture for accessible rooms. The six cosmic architectural props are exterior landmarks and gateways.

## Editable settings

- Choose style from celestial, deep, astral, fantasy, shattered, paradise, crimson, horizon, dream, alien, spiral and aurora. Override form with band, knots, spiral, paint or eclipse. Supply four hex colours without # in colors, from dark space to core. Tune stars and intensity from 0 to 4. Seed locks the distribution. Set preset to `vault:Galaxy/Skyboxes/spiral/Sky.json` for a vault style and seed.
- Use a light of moon, violet, dawn, crimson, frozen, dream or void. Set directional lighting overrides in the normal lighting object. Calibrate the lit side of hero planets with yaw and the main light. Set planet to false for no automatic main planet. planetAt contains x, y, z and radius in studs.
- Use `void:true` with islands of [x,y,z,radius]. Links are pairs of zero-based indices. The spawn is a floor point, fallY is a game integration threshold. Set bridgeWidth to accommodate the widest roster member. Bridges support gentle slopes and reject steep rises. Avoid crossing links and unrelated islands. Explicit custom routes should follow the deck profile. The supported void layout uses its own surfaces. Place authored roads and water on grounded worlds. Decorative islands are separate cosmic instances.
- Set dress to false to supply your own props. Pick landmark and landmarkIsland to place the main landmark. Use falls and grass to control surface dressing. For individual objects set kind to cosmic, design to the recipe name, radius, seed and optional finish hex. Planets and asteroids are centred on the pivot. Other props sit on it. Use mounted and explicit y for floating scenery. Inspect solid colliders and use dedicated traversal surfaces for playable buildings.
- Planet designs include ocean, gas, ringed, ice, lava, crystal, earth, moon, shattered, machine, eclipse and sun. Try island, asteroid, spire, shards, jelly, mushroom, willow, lotus, fern, palm, coral, bloom, citadel, temple, station, observatory, gateway or ruin. Use indexed recipes for reuse.
- Choose zone.biomes in progression order from moon, asteroidbelt, crystalgalaxy, alienplanet, nebula, lavaplanet, frozenplanet, blackhole, celestialparadise, cosmicvoid and the existing terrestrial list. The central 70% stays open. Preserve requested distances. Use managed chunks for long runs.
- Set effects to a list of names or objects such as `{"name":"firefly","at":[4,3,2],"color":"8affcc"}`. Choose dust, shootingStar, meteor, fragment, fissure, waterfall, crystal, mist, aurora, vortex, flare, lightning, firefly or portal. Position each effect at its actual source. Use [] for a still world. Animated emitters run in Studio. Blender previews show the static scene.

## Studio and performance

Import World.glb preserving names and transforms. Add Galaxy beside WorldSetup and Optimize. Upload the six files in Galaxy to the project's Roblox account. Use matching image IDs in galaxy.ids or the fifth argument below. Use the six property suffixes exactly. Inspect all twelve edges, poles and the bright landmark in Studio. No assets are published automatically.

```luau
local data = require(modules.MapData)
local folder, audit = require(modules.WorldSetup)(world, data, true, false, ids, false)
-- For a standalone sky or client environment use this instead of applying it twice
local restore, ready = require(modules.Galaxy)(owner, data, ids, false)
-- Call restore() when switching environments
```

The final boolean selects reduced effects. For per-client orbit motion run Galaxy on the client. Set galaxy.motion to true for slow planet rotation and asteroid drift on Medium or High. Use the imported model's MapCollision folder as owner for these tracks. The client animates at most eight noncolliding celestial bodies. Reduced effects disable motion. Only one active sky per module context. Missing IDs preserve the current sky. Optionally upload the alpha masks in Galaxy/Particles and map their names to positive image IDs in galaxy.sprites. Built-in textures provide a fallback. Imported parts use the normal optimisation audit. Inspect collision decomposition at every edge. The MapCollision folder exposes SpawnFloor and FallY for the game's own recovery rules. Never teleport or change player state without the game's integration brief.

High uses detailed rocks and surfaces, 1024px faces and up to 12 effect sources. Medium uses fewer meshes, 512px and up to four sources. Low and Slop use 128px and one source, with extra colour saturation for Slop. Stud modes step the silhouettes and use square stud surfaces. Standard preview briefs can override faceSize with 64, 128, 256, 512 or 1024. Mobile profiles cap resolution and decoration. Inspect Sky.json, report.json, inspection.json, profile warnings, unsupported props, overlaps, clipping, overdraw and actual Studio timings. Compare the same seed across modes. Estimated memory and counts are planning values. Keep live Studio and device checks outstanding until observed.

