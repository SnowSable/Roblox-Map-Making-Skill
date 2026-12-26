# High environment construction

For clock towers, time signals, ridgelines and passes, follow [tower and terrain construction](landmarks.md). Use the paired Map Vault's Tower and terrain guide for 300 extra photographs, editable scenes and comparison views.

Use this workflow for High and Stud High, including a High zone, island or repair. A brief can specify a single object. Keep the investigation proportional to its scale. The scripts run from either the standalone skill or the vault's Assets/Toolkit folder with requirements installed.

## Resolve an unfamiliar place

1. Write the setting, era, climate, purpose, construction, maintenance, player action, rig dimensions, nearest view, horizon, style and device budget. Pick the functions that must work. A cable station guides a moving rope, separates the queue and supports a carrier. A tea house admits air above its beds and keeps rain off them.
2. Run `python scripts/design.py start Work "/high Alpine cable station" --subjects "bullwheel" "chairlift" "roof" "platform"`. Inspect Discovery.json and Photo candidates.json. Search each missing item with `python scripts/fieldbook.py "rail track sleeper"`. Open the actual photographs in Map Vault using their paths relative to Assets. Read artist, terms and source. The offline index contains metadata. For real-world research, use genuine photographs only. Never project images from the fieldbook onto a game mesh.
3. Select a setting, a joint and a material detail. Record what each proves. Obtain a fresh photograph for a defining mechanism absent from the collection. The E001, E002 and E003 records in Equipment show examples. Keep user measurements authoritative. Measure ratios from a shared plane, use one known dimension and explicitly identify inferred depth. Reject contradictory scale. Store source photos and provenance in the vault, separate from previews and production maps.
4. Fill out Design.json. Set `production` to true for the assembly registry, connectivity and visibility checks. Set the roster to the real playable characters. Provide approach, reverse, overview, grazing, threshold and activity cameras. Use optional design.heroViews only for shots that should clearly show the landmark. The default minimum is 12 visible samples in an 80 × 45 depth proxy. Set design.minHeroPixels for a stricter target. Study silhouettes in full renders.
5. Build and test a complete corner. Establish volumes, supports, roof planes and openings. Continue with roof bearing and runoff, threshold, glazing, raised seams and the ground contact. Require real geometric depth wherever the outline, contact shadow, gap, occlusion or highlight changes. Rebuild a failed part before repeating it. Choose the sky and lighting after this pass. Golden light remains opt-in.

An excerpt for a High street follows. The evidence keys refer to instance identifiers. Landscape owns the roads. Use only actual role names and finishes listed by your surface review.

~~~json
{
  "production": true,
  "textureSize": 1024,
  "texturePlan": {"screenWidth":1600,"distance":8,"fov":65,"priority":["slate_face","oak","sidewalk"]},
  "requiredAssembly":{"Belfry":["ring","loft","block"]},
  "requiredSurfaces":{"Landscape":{"CastIron":"cast_iron"},"Books":{"Shingle":"slate_face"}},
  "evidence":{"Landscape":{"photos":["R110","R233"],"method":"selected","decision":"Trace the fall from the curved curb to a recessed inlet","anchor":"measured sidewalk","inferred":"outlet depth","joints":["curb","grate"],"wear":["wheel track","splash"],"views":["Foot"]}},
  "grass":{"regions":[{"id":"BookVerge","kind":"verge","road":0,"width":1.9,"tier":"near"}]}
}
~~~

## Build by surface

- **Walls and roofs.** Give window and door cuts a reveal, head, sill and jamb. Inspect side and rear elevations. Keep masonry courses continuous at corners. Use clipped tile courses and laps with one ridge and eave assembly, seated chimney and gutters. Check clipped edges and coverage in the construction records. For roofs outside the supported envelope model the missing intersection explicitly. The current cross-gable supports a single west intersection.
- **Cloth and furnishing.** Hang a canvas from high and low battens. Give a canvas facing a span, rise and supports. Model tension folds, valance edge, seams and bindings. Use a separate weave finish for fine fibers. Inspect the underside. Check toe clearance at counters, the backs of shelves and contact at every leg.
- **Ground and water.** Fit one road section to a graded line. Build crown, sidewalk, kerb, pavement courses and metal grate with a recessed outlet. Check curved and intersecting runs at ankle height. Reserve a continuous route for the largest rig. For a canyon use tributaries, deposits under cliffs, coherent beds, wet contact, banks and bridge approaches. Inspect hydrology in manifest.json. Run a dry variant too. These are modeled drainage paths with static water. No fluid simulation is assumed.
- **Finish.** Start with a component materials override. Use substrate and coating, environment and role defaults where appropriate. Declare the purpose of custom shell, trim and frame surfaces. Check the selected rule and actual bindings. A painted steel chip exposes conducting metal only at the chip. Glazing and water stay dielectric. Test color, roughness, relief and edge scale under neutral lighting before grading. Use the FinishLab viewer to inspect repeated tiles and wet response. Keep grain, seams, flow and blade UVs oriented. UV areas and tangent signs in the registry are measured after export. Check extreme variation, collapsed areas and mirrored seams by eye.
- **Scale.** The texture plan estimates pixels per stud from horizontal field of view, screen width and distance. Alternatively set targetPixelsPerStud. Give priority to close materials. The remaining finishes use up to 512 pixels unless a specific sizes entry overrides them. Profile and source ceilings still apply. Read actual exported pxPerStud and texture memory. Split surfaces or change repeat lengths if a close-up undersamples. Check recognizable repetition across large areas.
- **Access.** Supply ordered XYZ routes for elevated walks. Declare walkable proxies for every landing and step. Access checks link only reachable runs. Use navigation.connectors for explicit approaches. Keep the off-route approaches in the inspection record distinct from actual declared paths. Check upper and lower routes separately, then walk them in Studio.
- **Contact groups.** Set structuralGroup only for deliberately connected pieces such as track and bogie or ribs and keel. Internal overlaps within that group are permitted. Inspect the join manually and retain external collision checks.

## Grass from the ground up

Classify every grass area first. Use grass.whole for a whole meadow or grass.regions with an id, kind and one of bounds [x0,z0,x1,z1], polygon, center with radius or a road index with width. Use support, role and level on elevated decks or roofs. Set height and wind per region. A patch of exposed soil or concrete is a separate surface. Check that all intended areas appear in grass-domains.json. Never declare a smaller area just to pass the check.

The ground mask subtracts physical objects, paving and water. A walking route alone shortens the grass. Ground and prop surfaces have separate height sampling. High uses blades and closed clusters, Stud High uses stepped clumps. The other tiers retain their own rules. The audit reads back the combined GLB and checks root support and peaks. Coverage reports eligible fragments, not the percentage of opaque green pixels. Inspect front, rear, uphill, downhill and distant silhouettes.

Run `python scripts/grass_stream.py Result/pass_00 Streaming --region BookVerge` to construct and independently verify near, middle and far sets. Keep a verified parent until the entire replacement cell is ready. The stress test simulates delayed loads and movement. It does not measure live device streaming. Split oversized neighborhoods instead of replacing distant grass with a flat surface.

## Build and prove

~~~sh
python scripts/produce.py Studies market canyon --replay
python scripts/world.py Studies/market/Design.json Review --offline
blender --background --factory-startup --disable-autoexec --python-exit-code 1 --python scripts/proof_views.py -- Studies market canyon
python scripts/studio_mesh.py Review/pass_00/World.glb Review/Studio.glb
python scripts/studio_repair.py Review/Studio.glb Review/Repaired.glb
python scripts/verify_matrix.py Regression --jobs 4
python scripts/check_production.py
python -m unittest discover -s tests
~~~

Run check_production.py with the paired vault to validate all ten studies and source links. Add --release to fail on outstanding Studio and device checks. Use fresh output directories. In the paired vault, omit --offline for verified local inputs. Standalone material builds are reproducible without the vault. The script produce.py always builds offline. The ten named examples are market, canyon, wash, station, archive, shipyard, observatory, alpine, tidal and tea. Compare the new output to the same camera in the gallery. The clay and target passes default to the first camera. Choose specific views with --views Arrival,Reverse. Target uses direct lights and a sky approximation. Use render_world.py for the richer Blender light rig.

Set studioExport to true to emit a separate import candidate during a production build. Repeating UVs are clipped at tile boundaries before remapping. Inspect unresolved boundary edges, winding, degenerates and nonmanifold edges. The repair command preserves source geometry and rejects regressions. Both commands return a failing exit status if problems remain. For a rejected sheet, return to its generator, add thickness and close the perimeter, then rebuild. For touching shells inspect the original component and eliminate coincident internal faces. Preserve authored UVs and normals. Recheck after conversion.

Use reviewed SurfaceAppearance templates named by finish inside MapSurfaces, or give materialIds by finish with color, normal, roughness and metalness asset IDs. Use separate grayscale channels and OpenGL tangent normals. Check WorldSetup audit.missingSurfaces, unverifiedSurfaceIds and orientation in raking light. Move a light across the relief and confirm its direction. Check tint, both sides, texture scale, collision, moving grass, and frame time at normal and fast traversal speeds in a clean place. Never publish for testing. Only set studioBuildId and bindingsVerified in the review after matching that exact build. Geometry, actual device evidence, visual review and final approval are separate gates.



## Reproducing saved studies

For the ten original designs in `Assets/Production studies`, use `production_sites.build(name, original=True)` at the original 1024 resolution. The market has a recessed clock and timber doors. The original alpine scene predates the pass view. For their newer counterparts in `Assets/Landmark studies`, use `production_sites.build(name, 512)`. New work uses the revised designs by default. Run `scripts/check_production.py` to compare both generations with their own saved designs.
