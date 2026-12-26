# Environment workshop

Use the [field lab](field-lab.md) for combined sites, material transitions, physical supports, sightlines and legacy transfer repairs.

Start [continuous routes](continuous-routes.md) for a path or ramp, including trail, rail, retaining and shoreline details.

Use this workflow when a brief combines unfamiliar systems, has a difficult junction or needs a controlled repair. Build an editable section first. Integrate it into the complete environment once the approach, load path, threshold, material scale and gameplay work together.

## Start in the skill directory

    python scripts/fieldbook.py --plan "Highland monastery over an underground aqueduct, no bells, keep the western stair"
    python scripts/fieldbook.py "underground aqueduct" --limit 5
    python scripts/fieldbook.py --id P0327 --offline
    python scripts/workshop.py references/sections/03.json MyPass --mode high --convert
    blender --background --factory-startup --python scripts/section_views.py -- MyPass
    python scripts/section_review.py MyPass
    python scripts/section_probe.py MyPass/probe.json

Replace MyPass in these commands with a new output directory outside both installations. Workshop Auto resolves mobile profiles to Low and other profiles to Medium. Full world Auto uses the world planner. Last command prints a Luau test for Studio. Run the printed code in an empty edit-mode test place. It creates an isolated WorldModel and measures support under the path with CFrame box intersections before disposal. A zero sample count is untested. Check the real imported terrain, doors, triggers, occlusion and character movement separately. Never upload externally as a side effect of a check.

## Read only what the job needs

- [Brief analysis and photo selection](brief-analysis.md) covers scopes, exceptions and evidence. Check each candidate image before treating it as an observation. Source IDs starting P identify the pilot. Keep them out of texture slots. Missing images require a gap note.
- [Junctions and routes](junctions.md) covers architecture, roof returns, work areas, crossing supports, transport, collision and UVs.
- [Biomes](biomes.md) covers continuous terrain, drainage, multi-level caves, climate, planted edges and dimensional grass.
- [Materials and wear](materials-and-wear.md) covers relief, calibrated repeats, surface state, activity and lighting. The target render uses warm diagnostic side light. Choose the map's actual mood from the brief.
- [Visual review](visual-review.md) covers matched camera repair, quality and device measurement. Internal thresholds are estimates.

## Build from measurements

Start from a copy of a JSON file in the sections folder, for example [section 01](sections/01.json). Use studs in Y-up coordinates. Save a name, seed, rig width, height and maximum grade, device profile, named horizontal-FOV cameras, evidence IDs and a specific failure to prevent. Each operation has a unique id, type, local at point, yaw in degrees and params. Inspect the matching method in scripts/sections.py for allowed arguments. Reuse the operations array in an assembly of kind section when the surrounding world supports this layout. Keep lighting, external doors, spawn points and gameplay in the host map.

| Recipe | Start here for | Inspect first |
|---|---|---|
| 01, 05 | Market street or vaulted bazaar | Shop access, upper silhouette, fixture spacing, drainage |
| 02, 11, 14 | Forest, terraces or connected zones | Toe of bank, rooted grass, transition and reverse view |
| 03, 06, 10 | Pass, castle or glacier | Bearings, crossing grade, return route and landing |
| 04, 12 | Industrial shore or volcanic coast | Wet edge, service clearances, cliff contact |
| 07, 08 | Court or glazed district | Step contacts, eave underside, reflections and entry |
| 09, 13 | Aqueduct or cathedral workshop | Channel outlet, lining, tracery, backlighting and scale |

Select components by function. Use room, wheel, beacon, awning and crane for built sections. Route follows a measured path. Span takes arch, suspension, truss or beam supports. Water needs ordered points. Bank, tunnel, grove and meadow frame the landscape. Box, beam and post support bespoke joins. Use stable IDs to preserve variation across local edits. Add walkProbes as six coordinates per line for discrete stair treads. Save measured exceptions separately. A custom request can need additional geometry beyond these studies.

## Inspect and repair

World.glb holds the editable native result. Sections.glb is the workshop-specific transfer candidate. Preserve Sections.json, collision.json and routes.json alongside it. Import.glb is a diagnostic run of the general converter and can fail. Keep its findings visible. Scripts/section_export.py expects intact workshop solids. Do not apply it to arbitrary meshes. Check UV density and tangent seams after import.

Optional measurements in Design.json are an array of objects with object and view identifiers and fields consumed by scripts/acceptance.py. For example, record both ends of a measured connection as {"object":"Bay03","view":"Reverse","joints":{"lintel":[[0,5,0],[0,5.2,0]]}}. Record real measurements only. A missing field has no test result. When making a local repair, rebuild in a new folder, rerender and run python scripts/section_review.py New --before Old --edit Bay03. Review the named view, adjacent views and the return. Correct framing before judging appearance.

For regression work run python scripts/section_matrix.py NewMatrix, then render the outputs separately. Run python scripts/retrieval_check.py for lexical scores. Use python scripts/photo_review.py with the paired Environmental evidence directory to check metadata and file integrity. Log independent review separately. No gallery score or single geometry pass approves a release.


## Lighting diagnostics

If a clay pass hides the surface profile, put {"sideClay":true} in Lighting.json beside the output Design.json and rerender. Set reverseKey to true alongside sideClay for a stronger light from the opposite side. For a dark covered entrance, use {"thresholdFill":true}. The latter adds two fixed diagnostic lights at the door for the warm preview only. Preserve the initial images, match cameras, and check adjacent spaces. Reproduce any accepted lighting choices in the actual map with appropriate fixtures. This sidecar changes Blender review lighting only.
