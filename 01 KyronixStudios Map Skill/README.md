# KyronixStudiosMaps

Place the Map Vault folder onto your desktop!!!!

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