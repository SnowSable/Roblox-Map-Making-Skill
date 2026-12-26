# KyronixStudiosMaps

Open **Design review** in Map Vault to choose a starting point. For a new layout, [compare routes](references/universal.md) before modeling. Use the [delivery checks](references/phase-three.md) to review exports, repairs and Studio evidence.

[High surfaces](references/high-surfaces.md) · Choose rock, timber and fabric finishes, apply weather locally and inspect the results from player height.

[Field lab](references/field-lab.md) · Shape riverbeds, build working quays, bank roads, connect level T junctions and test changes from fixed cameras.

[Curved paths and ramps](references/continuous-routes.md) · Build smooth switchbacks and test both edges. The vault includes matched views and two walkthroughs.

[Environment workshop](references/workshop.md) · Search by construction detail, build a measured section and check the exported result across eight modes.


## Designing a map

For **clock towers and mountains**, use the [construction guide](references/landmarks.md) and open **Tower and terrain guide** in Map Vault. Try `python scripts/fieldbook.py --brief "volcanic harbour with a time beacon, no bell or snow"`. The guide covers six editable studies and the quality checks.

For High and Stud High, start with the [physical construction guide](references/production.md). The paired vault includes a photo fieldbook, a finish viewer, ten editable studies and independent grass and route checks. Open **High environment guide** in Map Vault. Use `python scripts/fieldbook.py "awning corner"` to find real references. The gallery marks offline previews and outstanding Studio checks separately.

Start with the player's route. [Environment design](references/environment.md) explains physical surfaces in High, camera checks and six editable examples in the vault. Run `python scripts/check_environments.py` for the original six and `python scripts/check_production.py` for the ten High builds. Use `--release` on the latter for a strict Studio gate.

## When there is no preset

Describe the place, what players do there and any must-have features. Try `/studmedium Build a library suspended from the roots of a floating forest. Players climb between reading rooms on two separate loops.`

The [design workflow](references/universal.md) covers photographic studies, optional concept sheets, layout comparisons, original geometry and staged reviews. See **Universal design** in Map Vault for twelve editable studies.

## Paired skill and vault

Keep the complete **Map Vault** together. The embedded skill runs from `Assets/Toolkit` after `python Install.py`. A matching standalone toolkit can also sit beside Map Vault. Use the [pairing and search guide](references/map-vault.md) for overrides and diagnostics.

```powershell
python -B scripts/map_vault.py status
python -B scripts/map_vault.py find "japanese lantern" --type recipe
python -B scripts/world.py "vault:Toolkit/references/vault-example.json" ../PairTest --quality medium
python -B scripts/map_vault.py verify ../PairTest/vault-use.json
```

Use a fresh output folder outside the vault. The tiny [vault example](references/vault-example.json) exercises an editable lantern, shrub and window across the quality modes. It is a component test. Attach lamps and windows to suitable structures in final maps.

## Galaxy maps

Try `/galaxy high Build a moonlit kingdom on floating islands` or `/zone studmedium Race from the moon through a nebula to a black hole`. All eight visual modes work. Use **sky only** to keep an existing map intact.

See the [galaxy guide](references/galaxy.md) for reference images, local generation and Roblox sky uploads. Open **Galaxy environments** in Map Vault for five example worlds, editable models and quality comparisons.

## Portable vault and world studies

Open **Map Vault / Getting started** for the bundled installation. Use [World upgrades](references/world-upgrades.md) for environmental dressing, road modules, roofs, weathering, image matching, runtime ambience and game balance.

> /high Build an old shopping lane with golden sunlight along the cobblestones, warm reflections and cool shaded façades.

> /high Make a timber village in soft golden mountain sunlight with hazy ridges behind the roofs.

Use [goldenStreet](references/golden-street.json) or [sunlitValley](references/sunlit-valley.json) only when desired. Try [Waterfront](references/waterfront.json) across all five modes for a smaller demonstration. Visual search indexes reusable GLBs by colour and shape. The vault includes sound sources. Project-specific Roblox uploads remain separate.

## Doors, gates and lamps

> /high Build a cottage entrance with pale oak boards, a diamond window, a dark knob and matching warm wall lanterns.

> /high Build a prison wing with numbered sliding cells, a vented service door, a barred corridor gate and guarded ceiling lights. Leave the pockets clear.

> /high Light a Kyoto tea house with a blossom chōchin, red festival lanterns beneath the eaves, an andon by the shoji and a pagoda lamp in the garden.

See [Doors and lighting](references/doors-lighting.md) for design names, fitted entrances, optional controls, Japanese lettering and light budgets. Open **Doors and lighting** in Desktop/Map Vault for 98 models, rendered examples, material maps and five-mode comparisons. The standard quality shortcuts apply. Standalone Blender files include motion studies for moving doors. Rebuild recipes in a world to generate the Studio data.

## Bushes and windows

> /high Build a brick café with fan-shaped arched windows, half-drawn linen curtains and a warm display. Curve a clipped boxwood hedge around the courtyard and leave the gate clear.

Use the [bush guide](references/bushes.md) and [window guide](references/window-depth.md) for species, window treatments and examples. In Map Vault open **Vegetation and window depth** for the Blender models, references, five quality previews and costs. For a fresh study pack, run `python scripts/depth_library.py studies` and then `blender --background --factory-startup --python scripts/depth_preview.py -- studies` in the same directory. The first command needs a new output folder.

## Choose a map quality mode

Start your map request with one shortcut. For example, attach your reference images and write

> /high Build a Japanese mountain village from these three images.

The shortcut applies to that request. Use `/auto` to let the skill choose the style from your references. If your chat app intercepts slash commands, type `$kyronixstudiosmaps /high Build a mountain village` or use `Map quality = High`. These shortcuts are read by the skill inside your prompt.

| Shortcut | Mode | What it builds |
| --- | --- | --- |
| `/high` | **High** | Projecting brickwork, layered window frames, detailed architecture, crowned asphalt streets with wear and drains, leafy trees, individual grass blades and realistic cloud skies. |
| `/medium` | **Medium** | Textured masonry with baked depth, simpler roofs and windows, lighter roads, fewer leaves and grass tufts. Keeps the main shapes and sky. |
| `/low` | **Low** | Flat walls and window panels, plain roads, rounded blob trees, solid green ground and a clear sky. No grass blades. |
| `/slop` | **Slop** | The same simple geometry as Low with extra-saturated colours, bright green ground, vivid trees and a bright blue sky. |
| `/studhigh` | Stud High | Block silhouettes, stepped roofs and continuous three-dimensional stud clumps on every grassy surface. |
| `/studmedium` | Stud Medium | Simpler trim, fewer foliage layers and softer light. |
| `/studlow` | Stud Low | Basic blocks, flush panels, solid ground and restrained colours. |
| `/studslop` | Stud Slop | Stud Low shapes with vivid colours and a bright sky. |
| `/auto` | **Auto** | Match the concept and images. This is the default when you leave the mode out. |

The original `Map quality = High` format still works. The mode applies to generated scenery. Imported models retain their authored geometry. Choose a device profile separately to set performance limits.

For JSON briefs, set `"quality": "high"` at the top level. The command-line option overrides the brief.

```powershell
python scripts/world.py references/quality-sample.json work/sample-medium --quality medium
```

Use the mode name without the slash in JSON. Run from the skill folder with a fresh output directory.

### Distance courses, animals and rocky terrain

- `/zone studslop Build a meadow, desert and cherry grove with markers every 40 studs.`
- `/zone high Build a rocky distance course with three progressively longer biomes.`
- `/studmedium Add palm trees and a fox beside the trading post.`
- `/high Build a canyon with rust-red rock walls, broad mesas and a winding path.`

`/zone` and `/zone stud` default to Stud Medium. Follow `/zone` with any regular or stud tier. The animal pack is optional for Low, Slop and all stud tiers. Rocky terrain works in every style. [Canyon floors](references/stud-modes.md#canyon-floors) add a shallow dry wash with blended sediment, loose stones and desert scrub at the appropriate detail level. See [Stud modes and terrain](references/stud-modes.md) for examples, Studio setup and the comparison panel.

Keep the paired **Map Vault** on your Desktop or set `MAP_VAULT` to its location.

[Interior planner and furniture](references/interiors.md) includes six runnable examples, floor plans, level-aware clearance, asset libraries and an offline gallery.

Build and audit playable Roblox maps from concept images, written briefs or existing scenes. Use Blender for custom buildings, terrain, foliage and moving escort objectives.

Use [Map Vault](references/map-vault.md) for Desktop assets and [surfaces and sky](references/surfaces.md) for physical masonry, worn interiors, road and weather studies.

## Building a map

Begin new assets with [concept construction](references/build-assets.md) and finish every model with [performance checks](references/performance.md).

Start with [world building](references/world.md), [architecture](references/windows.md), [custom characters](references/clearance.md) and [Blender escort vehicles](references/payload.md). Full scene and window commands require [Python packages](requirements.txt). The standalone audit and original kit remain usable separately.

Use [SKILL.md](SKILL.md) as the entry point. Use Python 3.10 or newer for the generators and offline checks. The circle builder and optional preview renderer use a separate Blender process. The examples use a command named `blender`. If it is outside PATH, substitute its full executable path. In PowerShell use `& "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"` if that is your installation.

- [Nature](references/nature.md) covers leafy trees, two cherry tree forms, modeled flowers and dense meadow or tuft grass.
- [Construction](references/kit.md) covers wall bays, inset windows, editable Roblox Parts and four-angle reviews.
- [Circular geometry](references/round.md) covers dimensioned Blender discs, rings, cylinders and hollow tubes.
- [Placement](references/layout.md) covers curved sidewalks, grounded buildings, sightlines, clearance checks and placed triangle costs.

## Map checks
- [SKILL.md](SKILL.md) covers reference matching, style, construction, lighting, playable character clearance and visual review.
- `scripts/map_auditor_lite.py` — Standalone Python 3 script (standard library only) that scans `.rbxlx` / `.rbxmx` files for:
  - Axis-aligned **and** oriented/rotated coplanar z-fighting (with non-destructive `--fix-zfight-out` XML auto-nudging)
  - Unanchored static parts
  - Invisible collider traps
  - Undersized R15 doors (`< 7s`) and portals (`< 12s`)
  - Light, shadowed light, emitter, and MeshPart counts

## Quick Setup
1. Install the folder as `kyronixstudiosmaps` in your agent’s skills directory. For Codex, the entry point is `~/.codex/skills/kyronixstudiosmaps/SKILL.md`.
2. Select **KyronixStudiosMaps** or type `$kyronixstudiosmaps`. Attach your references and paste [prompt.txt](prompt.txt). For more examples, see [PROMPTS.md](PROMPTS.md).
3. Run the auditor on any exported `.rbxlx` or `.rbxmx`:
   ```powershell
   python scripts/map_auditor_lite.py --rbxlx "MyMap.rbxlx" --fix-zfight-out "MyMap_Fixed.rbxlx"
   ```
or just give this shit to ur ai and tell it to install it into itself, should work with claude and codex.
