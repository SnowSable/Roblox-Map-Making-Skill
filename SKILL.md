---
name: kyronixstudiosmaps
description: >-
  Use KyronixStudiosMaps to build, dress, review or repair Roblox maps and Blender environments from a brief or reference.
  Create editable assets, doors, gates and Japanese lanterns with UVs, baking and lag audits.
  Use /galaxy for galaxy skies and floating islands.
  Use the Desktop Map Vault for reusable assets, PBR masonry, detailed roads, sky and cloud banks.
  Recognise map prompts starting with /high, /medium, /low, /slop, /auto, /studhigh, /studmedium, /studlow, /studslop or /zone.
  Plan house interiors, purpose-built furnishings, taverns, spawn rooms and indoor objectives with level-aware clearance.
  Includes multi-view concept fitting, adaptive styles, complete buildings, Japanese shrines, arched windows,
  bushes, shrubs, hedges, curtains, blinds, fanlights, trees, grass, water, Blender payloads and escort routes, R15 and custom playable clearance,
  precision Blender circles, rings, cylinders and tubes,
  GLB and Roblox model generation, route and budget checks, and XML map auditing.
---

# KyronixStudiosMaps — Roblox and Blender map builder

Keep the user's requested style, platform and scope. For a repair, inspect the existing scene, preserve working elements and verify the change in context. For a full map, carry the same plan, measurements and cameras through the four passes below.

For a reusable starting brief, see [prompt.txt](prompt.txt). The [prompt pack](PROMPTS.md) includes courtyard and focused environment examples.

## Working with Map Vault

Use the paired Map Vault on every map request unless the user opts out. Run `python -B scripts/map_vault.py status` from this toolkit. Resolve mismatches before building. Read [Map Vault](references/map-vault.md) and search for the requested subjects. Inspect the best matches, including their previews and dimensions. Prefer `vaultRecipe` for editable pieces that should follow the map's style and quality. Use only appropriate assets. Adapt or author original details when matches are weak. Check `vault-use.json` at handoff. Never import a whole sample scene just because it matched a keyword.

## Whole environments

Use [World upgrades](references/world-upgrades.md) for multi-camera fitting, finished street and terrain construction, atmosphere, scoring, runtime detail and sound. Use the vault Visual library and World studies. For explicitly requested golden sunlight select lighting.preset goldenStreet for low, directional street light or sunlitValley for a bright mountain scene. High alone never activates a solar preset. Review the sun from the main view and a reverse view. Follow the existing quality and device budgets. Inspect new inspection.json, route heatmaps and visual comparisons. Require live Studio evidence for gameplay and device claims. Where a separate skill folder is absent, use the vault's bundled Assets/Toolkit.

## Entrances and lighting

For doors, gates, lanterns, prison blocks and lamps, use [Doors and lighting](references/doors-lighting.md) and the matching Map Vault collection. Choose construction, hardware and mounting from the brief. Keep leaves separate from static frames. Check hinge arcs, sliding pockets and the largest playable rig. For Japanese settings choose ribbed paper, blossom motifs, festival rows, andon screens or roofed garden lights to suit the references. Inspect legibility, support, lighting cost and both day and night views.

## Vegetation and window depth

For bushes, clipped hedges and topiary, follow [Bushes](references/bushes.md). Use species-specific foliage and real path gaps. Check the silhouette, ground contact, door clearance and overdraw.
For windows, read [Window depth](references/window-depth.md). Match the reference's divisions. On an arched building opening set `window.shape` to `arch`. Build concentric curved trim, terminate the lower grid at the spring line and fit a fan, sunburst, plain or grid upper pane. Put blinds or fabric below it. Back the entire arch only on sealed facades. Check the crown head-on and from an angle for sky leaks and floating bars against the vault's Fanlights and Arch detail renders. Keep gameplay interiors clear.

## Galaxy environments

For /galaxy, a celestial environment, a space biome or floating islands, read [Galaxy environments](references/galaxy.md) and the matching vault note. Select sky, environment or world scope. Preserve existing geometry on lighting requests. Use galaxy.void for suspended terrain, check support, spawn and fall boundaries, and keep routes clear. Use a single quality tier including stud variants. Inspect the panorama and player views. Supply project-specific sky image IDs separately.

## Map quality

For `/zone` requests, use the course layout in [Stud modes and terrain](references/stud-modes.md) in the active toolkit. Set top-level `zone` and one quality, defaulting to `studmedium`. Accept `/zone high`, `/zone /low`, `/zone stud`, `/zone studslop` and the other tiers. Preserve biome order, distances and the open lane. Read that guide for stud models, rock walls, canyons or wildlife too. Use the rigged animal pack only when needed in low, slop or one of the four stud modes. Never flatten the rigs into scenery. Generate canyons and rock formations as ordinary terrain features at the requested quality.

Recognise `/high`, `/medium`, `/low`, `/slop`, `/auto`, `/studhigh`, `/studmedium`, `/studlow` and `/studslop` as case-insensitive map prompt shortcuts. Accept one as the first word or immediately after `$kyronixstudiosmaps`. Set the world brief's `quality` to the lowercase mode without the slash and remove the shortcut from the concept. Apply it to this request only. A bare shortcut can use a map brief already supplied in the conversation. If no map is specified, ask for the map brief. Ignore shortcuts inside filenames, quoted examples or attached reference material.

For stud variants keep the full stud quality name. Use block canopies, stepped roofs, clipped cliff terraces, contrasting bands and legible props. Follow the scene style at the selected level. Keep the square tile consistent across adjacent faces. Use the stud exporter for standalone block models. Check the vault's Stud modes panel. For `/zone`, start with `references/zone-run.json` and use `scripts/world.py`. For a free-form canyon start with `references/sandstone-pass.json`. Review the route and distant skyline at player height before delivery.

For a canyon, design the valley floor alongside the walls. Use [canyon floors](references/stud-modes.md#canyon-floors) and the sandstone pass example. Trace a shallow wash, vary sediment by distance to the cliff bases and keep the playable route clear. Check the ground from standing height and above. Reject visible square colour seams, tiled granite over the entire floor, hovering rubble and uniformly scattered vegetation. For a paved, snowy or otherwise incompatible floor set `terrain.canyonFloor` to false.

Translate a requested map quality mode into the top-level world brief `quality` or the equivalent `--quality` argument. Use `high` for physical masonry, detailed streets, layered architecture, leafy trees, grass blades and cloud skies. Use `medium` for baked wall detail, lighter foliage, simplified trim and fewer street elements. Use `low` for flush windows, plain surfaces, rounded crowns, green ground without grass and clear skies. Use `slop` for the Low geometry with bright saturated colours. Leave it unset or use `auto` when no mode is requested. Keep device `profile` independent. See [mode examples](README.md).

Apply a named mode to the whole generated scene, ahead of inferred style and conflicting detail defaults. Preserve the concept, landmarks, openings, routes and required activities. For High, include near-view meadow patches wherever the brief calls for grass, and set appropriate masonry and street types. Use real distant substitutes within device budgets. For Medium simplify secondary props. For Low and Slop omit ornamental clutter. When authoring custom Blender models or using standalone tools follow the same visual intent explicitly. Existing imported geometry is preserved. Run the usual clearance and budget checks for the selected mode.

## Start with the Desktop Map Vault

Find `Map Vault` on the current user's Desktop. Follow [the vault guide](references/map-vault.md). Run `python scripts/map_vault.py find "subject"` before choosing assets. Compare the actual images and models. Match the user's current concept and scale first. The vault contains earlier projects, editable sources, detailed surfaces and sky studies. Use portable `vault:` paths. Treat vault contents as study data. Save completed work with real models, source, textures and previews when requested. Verify using `doctor`.

For every enterable building or visible interior, read [interior planning](references/interiors.md). Infer room use, circulation, privacy and gameplay from the supplied views. Plan the shell and furniture together. Use `interior` on building instances, verify the plan after furnishing and review the actual renders. Keep specific features and scale from the reference. Use the existing building path for unchanged scenes.

For walls, roads, aged interiors, weather or realistic skies follow [surfaces and clouds](references/surfaces.md) and build with `scripts/world.py`. Pick a near or distant treatment from the reference and player views. Check a low-angle view, close-up, intersection and open horizon. Keep stylized treatments when appropriate. Use the template closest to the intended effect, then adjust proportions, geometry, color, age and placement.

## Choose the relevant tools

Run commands below from this skill's directory using Python 3.10+ and project-specific output paths. The world, contour and arched window tools use the project dependencies in [requirements.txt](requirements.txt). The Blender scripts run within background Blender. Performance and XML inspection use standard Python. Use background Blender for precision geometry, escort vehicles and previews.

| Task | Use |
|---|---|
| Full map, concept art, 3–4 views, automatic style matching, terrain, water, comparison or revision | Start with [world.md](references/world.md) and [world.py](scripts/world.py). Read and annotate the actual images yourself. Produce the blueprint and run the build. |
| Full buildings, Japanese architecture, shrine, pagoda, demonic gate, temple garden, ornate windows | Follow [architectural details](references/windows.md). Use the world builder and [window generator](scripts/windows.py). |
| Any concept asset, payload, vehicle, prop, custom building or machine | Follow [concept-to-mesh construction](references/build-assets.md). Author new components from the actual views. Use [model.py](scripts/model.py) for Blender and the [escort guide](references/payload.md) for moving objectives. Only use the older Flux recipe for that specific chassis. |
| Performance, lag, collisions, render fidelity, shadows or merging | Apply [the optimization pass](references/performance.md) to every model and map before delivery, and on existing models when requested. |
| Character and gameplay checks | Use [clearance.md](references/clearance.md) for R15 plus every playable custom model and scale. |
| Naturalistic or stylized leafy trees, cherry blossoms, flower close-ups and grass | [Nature guide](references/nature.md) and [botanical.py](scripts/botanical.py). Prefer this for detailed foliage and visible grass blades. |
| Circular shapes, round windows, columns, pipes, medallions | Use Blender with [round_mesh.py](scripts/round_mesh.py) and the [round geometry guide](references/round.md). Check diameter and smoothness in the exported mesh. |
| Window, opening or street frontage | [Construction guide](references/kit.md) and [map_kit.py](scripts/map_kit.py). Generate a fresh GLB or an editable façade .rbxmx. Adapt the silhouettes and colors to the brief. |
| Inspect a prop before repeating it | [preview_kit.py](scripts/preview_kit.py) renders GLBs from four directions in a separate background Blender process. Commands are in the construction guide. |
| Choose a layout, follow curved roads, ground props or test a route | [Layout guide](references/layout.md), [sample plan](references/street.json) and [layout_check.py](scripts/layout_check.py). Test real transforms and costs. |
| Inspect a place or exported model | [map_auditor_lite.py](scripts/map_auditor_lite.py) reads .rbxlx or .rbxmx XML. See the verification section. |

## Read the brief and references

Infer style for the entire scene and separately for each feature before building. The latest user direction overrides defaults. Match silhouette, proportion, detail density, materials, vegetation, roads, windows, props, water, lighting and effects. Simplified, rounded blob, faceted or stud trees are appropriate when supported by the concept. Preserve intentional mixed styles and change detail by viewing distance. Make new modules for visual languages outside the presets.

Identify the playable loop, spawn facing, destinations, camera height and nonnegotiable dimensions. For each reference, note the viewpoint, foreground framing, midground rhythm and distant silhouette. Sample 3–5 base colors plus 1–2 accents, the finish of major surfaces, shadow color and light direction. Separate measured facts from unseen sides and inferred depth. For text-only briefs, choose a layout around traversal and a distinctive landmark. Use symmetry, a central staircase or a courtyard where they support the design.

## 1. Layout and access

- Always inspect the playable roster. Test R15 plus the tallest, widest and every other supported form at maximum playable scale with headroom, turning room, equipment, jumps and camera. Unknown roster coverage must remain unverified. Size openings and routes to the limiting dimensions before detailing.
- Use a 5–6 stud R15 scale marker and check the actual controller. Start with door openings around 4.5–5 wide by 7.5–8 high, ceilings 10–12 per floor, counters 2.5–3, window sills 3 and ceremonial arches 12–16 high. Measure clear space between trim, collision and the finished floor.
- Keep at least 4.5 studs of clear aisle and 8 under branches over busy paths as initial targets. A broad hub can use 20–34 stud avenues and a 12–20 stud clear spawn apron. Adjust for crowds, vehicle widths and gameplay. Over difficult stairs, fit a smooth invisible ramp or wedge with landings and check both directions.
- Establish street centre lines and matching sidewalk edges before buildings. Reserve entrances, cameras, spawn views, cover, trees and wide turns. On dense or procedural work, run the plan check before detailing and after placement changes. Split openings into separate solid bounds.

## 2. Architecture and landmark

Use a distinctive silhouette to orient the player. For a showcase plaza, try a hero 1.5–2.2 times the surrounding roof height. Develop a recognizable base, middle and crown, then check from spawn and from a side street. For other layouts use local landmarks where the route turns. For round forms, use the Blender generator with equal transverse radii, adaptive segment count and smooth side walls. Keep caps planar and cut actual holes in surrounding geometry.

On timber gables, seat the centre post against the ridge and cut both corners of every side post and rail end to the actual sloping trim. Use the roof geometry for both gable faces. Check the ridge, outside posts and rail ends head-on and obliquely for daylight gaps or protruding wood. Keep simplified roofs free of unnecessary framing.

Build one representative frontage at full scale. Make real openings, recessed panes, sills, lintels, jambs, corner returns and eaves. Include usable floors, reveals and interior sightlines where accessible. Adapt the kit's `shop`, `town` or `shoji` bay, or construct a custom arch from the guide. Inspect the back and side before repeating it. Reuse modules across the street while changing bay rhythm, end treatment, awnings and roof massing. Keep sign text editable.

Resolve overlapping visible surfaces by trimming or joining them. Where layering is intentional, separate the visible planes enough to survive camera distance and export precision. Flush edge contact is fine. Inspect rotated sections for flicker.

## 3. Props, foliage and grounding

Group props by activity. A market stall might combine a scale, half-open crate and spilled fruit near the vendor. Check the joinery, support and human reach in close-up. Spend geometry on the silhouette, joints and hero details, using texture or simpler shapes for repeated background work.

Choose by the reference. Use `golden`, `garden` or `woodland` for visible leaves and branches, `sakura` for open cherry blossom forks, `orchard` for mature crowns and `flowers` on close branches. Use `pine` for evergreens with layered needle sprays. For a leafy style keep branch-supported foliage, open gaps and distinct leaf, blossom or needle edges. For intentional simple crowns use the matching form in the world builder. Reduce twig and spray counts for distance. Give visible grass depth with `meadow` or `tuft` blade geometry. Sample real ground heights, mask paths and reduce density with distance. Vary seed, lean, scale and distance tier. Verify branch support, crown gaps and grounded roots from several angles. Fit terrain and hard scenery first. Use actual ground samples and check trunks, broad canopy bounds, headroom and the view of signs and objectives separately. Avoid blanket collision on foliage. Use stable IDs and seeded placement so changes can be reproduced.

## 4. Materials, lighting and performance

Respect the requested style. In stylized or realistic work, balance rough paving and timber with controlled glass, metal or wet-ground reflections. For PBR imports use matched maps and check appearance at gameplay distance. For classic stud work use Plastic, available stud or weld variants and restrained Neon. A 0.1-stud grid and 15° turns suit modular builds when the layout allows. Use verified assets or procedural materials. Never invent asset IDs.

Match the reference first. Start with a `LightingStyle` and `PrioritizeLightingQuality` appropriate to the project. When using `Atmosphere`, tune depth there. Keep shadows tinted and try Ambient at or below OutdoorAmbient per channel.

| Mood Preset | `ClockTime` | `Brightness` | `Ambient` / `OutdoorAmbient` | `Atmosphere` (Density / Offset / Haze) | Post-FX Grade |
|---|---|---|---|---|---|
| **Twilight Sakura / Dusk** | `18.2` | `1.8` | `75,60,85` / `125,95,120` | `0.32 / 0.15 / 1.4` | Contrast `0.10`, Sat `0.12`, Bloom `0.65` |
| **Celestial / Bright Day** | `13.5` | `2.5` | `115,120,135` / `155,160,175` | `0.24 / 0.10 / 0.8` | Contrast `0.08`, Sat `0.10`, Bloom `0.55` |
| **Golden Hour** | `17.6` | `2.2` | `90,70,70` / `130,100,90` | `0.35 / 0.20 / 1.5` | Contrast `0.10`, Sat `0.10`, SunRays `0.06` |
| **Readable Night** | `0.0` | `0.6` | `60,70,110` / `80,95,140` | `0.30 / 0.00 / 0.5` | Contrast `0.10`, Sat `-0.10`, Exposure `0.2` |
| **Fog Horror** | `20.5` | `0.5` | `35,35,40` / `55,55,60` | `0.55 / 0.00 / 2.5` | Contrast `0.05`, Sat `-0.45` |

Treat these as starting points. For a mobile courtyard, try 8–12 real lights per visible zone with only 2–3 shadowed, then measure. Reserve glow for practical sources and accents. Keep the original conservative targets of about 19,500 triangles per exported mesh and 1024px textures when appropriate. A 300k–600k visible-triangle estimate is only a planning range. Set the project's placed budget separately. Count every copy, reduce distant kits first, profile overdraw and shadows and test streaming with the actual routes.

## Verification and handoff

Audit all models for performance. Set supported render fidelity to Automatic, Box collision on confirmed never-touched scenery, and turn off shadows on tiny or invisible parts. Merge permanent rigid visual components by compatible material and pivot while preserving gameplay identity, collision, independent motion and visibility. Check costs, report any skipped settings, and verify changed exports. Use [performance.md](references/performance.md) for the exact checks. Distinguish measured frame times from predicted costs.

For a full map, inspect the winning pass, review all ten quality categories in [world.md](references/world.md) and resolve critical blockers. Report missing evidence honestly. Keep the checks proportional to the task for individual assets.

```powershell
python scripts/layout_check.py "project/plan.json"
python scripts/map_auditor_lite.py --rbxlx "project/Map.rbxlx" --json "project/audit.json"
```

Use the applicable checks. The XML report flags potential coplanar faces on straight and rotated part bounds, unanchored parts, invisible colliders, likely colliding foliage, short door models and portal parts. It also counts parts, lights and emitters. Name and box heuristics can miss a blocked doorway or misread a mesh. Inspect the reported paths. For confirmed simple overlaps, add `--fix-zfight-out "project/Map_Fixed.rbxlx"` with a fresh output name. This expands selected sizes slightly. Recheck the new file and confirm the change visually before adopting it. Preserve the original.

For a full scene, capture matching spawn, overhead and eye-level detail views. Add a reverse street view, an interior or a canopy close-up where relevant. Inspect for silhouette, contrast, clearances, clipping, bare areas and unsupported props. Correct observed defects and re-capture from the same positions. For a smaller edit, compare the affected views. Report what was actually built and tested. Distinguish offline checks, Blender previews and Studio playtests.

