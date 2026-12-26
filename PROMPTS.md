# KyronixStudiosMaps — Prompt pack

## High construction

- /high Build a riverside bindery in a former dye works. Study a working sluice, cloth take-up, timber trusses and the wet paving edge independently. Use the real photo fieldbook. Test the threshold from both directions and inspect below the overhang. Carry dimensional grass through every planted bank.
- /studhigh Build a terraced orchard station with a cable return wheel. Fit the wheel and carrier before repeating. Keep the queue clear and stepped grass on every planted ledge, including the distant rim.

## Beyond the example library

/high Build a storm-powered archive inside a cracked glacier. Follow a meltwater channel to a turbine hall, then return over a transparent bridge. Keep both floors playable. Show how the structure is suspended.

/studlow Design a traveling market on a giant walking loom. Leave a wide trading deck and two routes between the cloth rolls. Make it readable from the ground and from the upper walkway.

Use [the design workflow](references/universal.md) for both requests.

## Map quality

/high Build a small town. Keep the same layout, cameras and gameplay routes when switching to Medium, Low or Slop. Only generate the mode I request. See [quality modes](README.md).

## Stud worlds and distance courses

/studhigh Build a coastal village with square studs, layered palms, stepped roofs and a wooden dock.

/zone studmedium Build a meadow, a cactus desert and a snowy taiga. Keep the launch path open and put a fox on the meadow shoulder.

/medium Make a canyon trail with an eroded sandstone rim, distinct buttes, a readable skyline and clear walking routes.

## Purpose-built interiors

Use $kyronixstudiosmaps to plan this building from the attached views. Preserve my protected openings and tell me what you inferred. Establish the rooms, service paths, gameplay routes, stair openings and ceiling plan before furnishing. Build the actual equipment for this venue, including useful surfaces, storage, tools and small supported props. Match its style and mood. Check R15 and the game's tallest and widest playable forms after furnishing. Show me the room plan, eye-level views, route checks and device tests still needed.

## Adaptive map brief

Copy [prompt.txt](prompt.txt) for a full build or use this shorter brief.

Use KyronixStudiosMaps ($kyronixstudiosmaps) with my images and description to infer the art direction of the whole scene and individual assets. Reconstruct a shared layout, note uncertain dimensions, and build at gameplay scale. Match the reference detail at the player's camera. Fit R15 and all supported custom playable forms, including maximum scale. If the mode uses an escort, construct its payload in Blender from the supplied views and check turns and delivery clearance. Compare matching renders, keep the strongest passing version, and identify anything still untested. Use [world building](references/world.md) as the workflow.

The prompts below describe a particular showcase courtyard. Use them only for a matching composition.

## 1. AI Image Generator Prompt (Create Buildable Map Reference Concepts)

Use this in Midjourney, Flux, Ideogram, Imagen, or GPT Image to generate clean, symmetrical, high-impact **game map reference images** in the exact style of the showcase courtyards (clear 3-plane depth, flanking 2-story shop arcades, center floor medallion, grand central staircase to a towering hero landmark, framing trees, and crisp lighting—no characters or UI).

### Reusable Template
```text
Wide-angle 3D game environment concept art of a symmetrical [THEME] courtyard plaza designed as a walkable hub map for a high-end stylized 3D game (Blender Cycles / Unreal / Roblox Showcase style), slightly elevated 1-point perspective looking straight down the central axis.
Foreground: ornate circular [FLOOR_MEDALLION] inlaid into [GROUND_MATERIAL] plaza tiles.
Midground: symmetrical two-story [ARCHITECTURE_STYLE] market arcades flanking both the left and right sides with recessed glowing windows, warm hanging lanterns, wooden balconies, railings, projecting roofs, and richly detailed merchant stalls filled with [STORY_PROPS].
Background: a grand central stone staircase ascending to a towering, unmistakable [HERO_LANDMARK] silhouetted cleanly against a [SKY_AND_TIME_OF_DAY] sky, with distant [DISTANT_SILHOUETTE] peeking over the horizon.
Foliage: overhanging [TREE_TYPE] branches framing the top left and right corners without blocking the central landmark.
Lighting & Materials: strong warm-vs-cool contrast, crisp PBR material readability, subtle atmospheric depth haze, clean architectural geometry with distinct silhouettes, 16:9 composition, ultra-crisp 3D render, no characters, no people, no text, no UI, no watermarks.
```

### Filled Example A (Twilight Sakura Market Courtyard)
```text
Wide-angle 3D game environment concept art of a symmetrical Japanese twilight sakura market courtyard designed as a walkable hub map for a high-end stylized 3D game (Blender Cycles / Roblox Showcase style), slightly elevated 1-point perspective looking straight down the central axis. Foreground: ornate raised bronze and gold sakura emblem medallion inlaid into rain-slick wet dark slate plaza tiles reflecting warm lantern light and pink sky. Midground: symmetrical two-story dark timber and glowing shoji-screen shop arcades flanking both left and right sides with tiled eaves, wooden balconies, warm amber paper lanterns, ceramic vases, folded fans, and colorful paper parasols. Background: a wide stone staircase ascending to a towering vermilion Torii gate with a giant hanging bronze temple bell silhouetted against a soft pastel pink-peach sunset sky and distant misty pagoda. Overhanging cherry blossom tree branches framing the upper corners. Crisp PBR material readability, atmospheric depth haze, clean modular architectural geometry, 16:9, ultra-crisp 3D render, no characters, no people, no text, no UI.
```

### Filled Example B (Celestial Sky-Island Bazaar)
```text
Wide-angle 3D game environment concept art of a symmetrical celestial sky-island marble bazaar courtyard designed as a walkable hub map for a high-end stylized 3D game (Blender Cycles / Roblox Showcase style), elevated 3/4 isometric-perspective overview. Foreground: ornate carved white marble compass rose medallion inlaid into bright sunlit plaza stone. Midground: symmetrical two-story white marble and gold arched shop galleries flanking both sides with blue-and-white striped awnings, glowing golden arched windows, and ribbed cyan-blue domed roofs. Background: a grand marble staircase leading up to a towering celestial sun-and-moon astrolabe ring portal framed by twin white obelisks against a luminous pastel sky, floating white clouds, and a distant sky airship. Blooming purple wisteria trees framing the courtyard edges. Crisp bright daylight with soft golden rim bounce, clean readable geometry, 16:9, ultra-crisp 3D render, no characters, no people, no text, no UI.
```

---

## 2. Courtyard builder prompt

Attach the main courtyard view, an elevated overview and any close-ups of materials or foliage. Paste the following brief into Codex.

```text
Use KyronixStudiosMaps ($kyronixstudiosmaps) to build a playable Roblox courtyard from the attached views. Model custom geometry in Blender and match the supplied camera angles.

Execute strictly in this order—do not skip steps:
1. REFERENCE FORENSICS FIRST: Inspect the attached image(s) and write a concise Build Blueprint locking:
   - Exact 3-plane layout (Foreground medallion + plaza -> Midground flanking 2-story arcades & stalls -> Background grand staircase + towering Hero Landmark).
   - Exact color script (3–5 base architectural hex codes + 1–2 warm/cool accent hexes) and lighting/Atmosphere mood preset.
   - R15 5-stud human-scale dimensions (drop a 5-stud R15 scale dummy at Spawn; doors >= 4.5x8s, ceiling 10–12s/storey, walkways >= 20s wide, Hero Landmark >= 1.5x–2x taller than flanking roofs).
2. PASS 1 (01_Layout Blockout): Build the full symmetrical/courtyard footprint, elevation tiers, grand staircase with smooth invisible WedgePart WalkColliders, and Hero Landmark silhouette massing. Verify R15 walkability before detailing.
3. PASS 2 (02_Primary Architecture & Hero Setpiece): Build the bespoke Hero Landmark with layered silhouette detail (never basic cubes), recessed glowing windows/shoji/arches (0.1–0.3s embedded frames), projecting roofs/eaves/domes, railings, and the inlaid center plaza floor medallion. Build the circular inlay in Blender using round_mesh.py. Resolve overlapping visible faces without moving shared edge joints. Cut real openings through the walls and inspect the window returns.
4. PASS 3 (03_Medium Storytelling & Framing Foliage): Choose a crown and grass preset from references/nature.md. Populate both flanking arcades with at least 3 distinct merchant/storytelling prop clusters (ceramics, parasols, stalls, lanterns, banners) and overhanging framing trees at the upper corners with >= 8s player head clearance and grounded roots/curbs.
5. PASS 4 (04_Detail Lighting & Material Contrast): Configure current Studio `LightingStyle` + `Atmosphere` + `ColorCorrection`/`Bloom` (never deprecated `Lighting.Technology`) to match the exact warm-vs-cool contrast and floor reflectivity (e.g., wet specular slate or bright sunlit marble) of the reference. Keep real shadowed lights <= 3 for mobile performance; use Neon/emissive accents for secondary lantern/window glow. Never invent fake `rbxassetid://` IDs.
6. MANDATORY AUDIT & 2-PASS VISUAL CRITIQUE:
   - Run `scripts/map_auditor_lite.py --rbxlx <file> --fix-zfight-out <fixed_file>` to review likely coplanar surfaces, unanchored parts, leaf collision, hidden blockers and scale. Check real clearances separately.
   - Capture 3+ views (Spawn Hero Match matching the reference camera angle, Elevated 3/4 Overview, Eye-Level Detail), inspect them directly, identify concrete differences vs. the reference image, fix them in Pass 2, and re-capture to prove the improvement.
```

## 3. Focused environment prompts

Start any of these briefs with `Use $kyronixstudiosmaps`.

- Build a playable orchard from the supplied reference. Use mature cherry trees and a few sparse young trees, visible forks and close-up flower sprays beside the path. Keep at least 8 studs of headroom. Scatter dark grass in shade and sunlit meadow blades along the verge, sampling the final ground and keeping the walkway clear. Check the view from both approaches.
- Generate a three-bay, two-storey shop façade with a true walk-through doorway and recessed transom windows. Fit it to the street tangent. Check the corners, threshold and interior view. Include an editable Roblox model and a GLB.
- Build a circular plaza with a flush ring inlay and hollow columns using the Blender geometry script. Use joined, concentric bands with shared segment counts. Report radii, maximum chord error, face count and measured export scale.
- Audit this map for displaced props, overlapping buildings, blocked approaches, sightlines and ungrounded trees. Record the tested paths and sampled supports. Distinguish plan findings from what you confirmed in Studio.

## Surface and sky studies

Use the Desktop Map Vault and review the original examples. Build a street with limestone returns, worn brick, asphalt and a wind-stretched sky, or a sunset field with low rolling clouds. Compare material scale, wear and visibility at player height. Follow the surface guide and the vault guide in the package references folder. Use the included street-relief.json, worn-tile.json and cloud-bank.json as starting points.

## Garden street

> /high Build a bakery and office around a courtyard. Give the bakery a round-headed fanlight, café curtains and a warm display. Fit tilted Venetian blinds in the office. Add junipers, boxwood spheres and a curved hedge with an eight-stud entrance. Check the window crowns and the entrance at player height.

## Entrances and light fixtures

> /high Build a cottage entrance with pale oak boards, a diamond window, a dark knob and matching warm wall lanterns.

> /high Build a prison wing with numbered sliding cells, a vented service door, a barred corridor gate and guarded ceiling lights. Leave the pockets clear.

> /high Light a Kyoto tea house with a blossom chōchin, red festival lanterns beneath the eaves, an andon by the shoji and a pagoda lamp in the garden.

Read [Doors and lighting](references/doors-lighting.md). Match the reference hardware, motion, fixtures and exposure. Test the open and closed routes.

## Whole environments

> /high Create a river town in low golden sunlight. Use a real waterfall, banks, shingled roofs, gutters, a sheltered bus stop and a localised street sign. Compare two flank routes and show the sunset from player height.

> /medium Create a rainy industrial bridge with a service tunnel, emergency signals and machinery ambience. Keep the neutral grey light. Match all three references.

> /low Create a simple port with clean flat walls and rounded trees. Keep the roads, building openings and skyline readable.

See [world upgrades](references/world-upgrades.md).

## Galaxy studies

- /galaxy high Build a cliff citadel above a cobalt nebula. Place the main moon opposite the towers and leave the central route open.
- /studmedium Make a galaxy lobby with a ringed planet and two stepped floating gardens.
- /zone studslop Build a galaxy course with moon, asteroid belt, nebula and black hole stages.
- /medium Replace the sky only with a violet spiral galaxy. Preserve my buildings and lighting.
