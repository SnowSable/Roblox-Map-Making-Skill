# Terrain, structure and sightlines

Use this alongside [continuous routes](continuous-routes.md) and the [environment workshop](workshop.md). The paired vault's **Environment workshop → Field lab** contains source recipes, real photo links, the camera comparisons and evidence from offline and Studio checks. Start from the reference and the hardest junction in the request. The eight example briefs are regression cases. Invent a new assembly whenever the brief needs it.

## Design in passes

1. Mark nonnegotiable endpoints, walking clearances, required vistas, scale, activity and exclusions. Identify a landform, a human use and a physical junction. Search each separately with fieldbook.py. Inspect the pictures before borrowing construction logic. Record what the photograph actually shows. For example a wharf view can inform piling spacing but says little about knot construction.
2. Draw a section through the land and mark the lowest flow line, high water, scour side, sediment shelf, dry terrace and rock toe. Continue drainage into the next section. Join materials at grade. For a wet canyon, inset the water into a carved bed. In the dry version keep the bed, stones and terrace, then change vegetation according to water availability. Break repeated walls with unequal bays, smaller rock fans, recesses and a second skyline. Keep crossings and long views open.
3. Trace a load path from roof skin through purlins, trusses, braces, posts and bearings to ground. Check the reverse and underside. Where appropriate add staggered tile starts, ridge and verge returns, eave drainage, post straps, tide marks or a dry base. Use a bearing witness at every critical contact. Each names two or more owner and role pairs whose oriented boxes must reach the same world point within the specified tolerance. Add contacts at both ends of a long beam. This is a geometric test only.
4. Work out where goods enter, where a worker stands, what gets handled, and where waste or water exits. Create one related group per work area, with a clear handoff and a way back. For a quay, put wet nets on a drying rail, freight under cover and a clear carry lane between them. For a market face the counters inward and keep exits and corner reveals free. Place wear on contact surfaces, grime below outlets and local wetness in shade. Keep staging appropriate to the requested period and use.
5. In High and Stud High give exposed silhouettes and repeated near surfaces physical thickness. Inspect course edges, siding corners, fasteners, joins, plank ends, cloth hems and planted roots from player height. Give every designated grass surface 3D coverage. Use mineral surfaces, scrub or reeds where appropriate to the site. Retain bearing locations, landform, collision and sightlines as quality changes. Remove hidden repeats and minor hardware first. Avoid a material or lighting change to hide a geometry defect.

## Editable operations

Use Workshop coordinates in studs, Y up. All anchors are local to their operation.

- **valley** takes wet, habitat, length (24–150) and meander (0–3). It spans X −29 to 29 and is centred on Z. Keep a trail on the terrace between X −16 and −1. The wet and dry variants share the same inset bed and proxy layout. Roots sample the ground triangles. Outlying bed proxies are steps and require a separate play test for swimming or climbing. Adapt the profile for other spans.
- **quay** takes bays (2–7), pitch (0.25–0.8) and activity (nets, freight or empty). The deck is 18 wide and 8 × bays + 2 long. Match the waterline, access and backdrop to the location. Inspect the structure without cargo first.
- **route** accepts finish paved, earth or timber. For a changing profile set width to the maximum horizontal envelope. Set sections to ordered triples of normalized distance, horizontal width and signed crossfall. For example [ [0,7,0], [0.32,9,0.045], [0.65,10,-0.035], [1,7,0] ] needs width 10. Positive crossfall raises the positive local offset. Keep landings level, stretch changes over distance and inspect both edges. Retaining bases stay level. Keep rail gauge and channel profiles separate.
- **branches** on a constant width route accepts [distance in studs, side ±1, mouth width, length] per junction. The builder cuts a matching curb opening and starts a perpendicular run flush with the edge. Reserve a level straight throat on the entire opening. Use a separately designed junction patch for sloping, skewed, curved or multiway crossings. Check traffic turning clearance independently.
- **sightlines** takes a list of records with id, view and targets. Aim rays at points in the clear opening or just in front of the landmark. The check uses 16 by 9 horizontal framing and the nearest opaque triangle in the local workshop GLB. Translucent surfaces, off-centre framing, visibility between samples and artistic composition require inspection. See Quay/Design.json for examples of sightlines and bearings.

## Prove a repair

Run from the skill root with the existing workshop Python environment and fresh output directories.

    python scripts/field_lab.py studies
    blender --background --factory-startup --python-exit-code 1 --python scripts/section_views.py -- studies/River studies/Wash studies/Quay studies/Ridge
    python scripts/section_review.py studies/Quay
    python scripts/field_matrix.py combinations
    python scripts/section_matrix.py controls
    python scripts/field_probe.py studies/Ridge

The last command prints a disposable Studio Edit check for three tracks on each isolated road. Run only in a scratch place. A proxy pass leaves full art import, live humanoid movement, streaming and target device budget open.

For prop occlusion, copy Freight/Design.json and Freight/Spots.json from the vault and run the following command with an absolute Blender executable path.

    python scripts/field_review.py alternatives --design Design.json --plan Spots.json --blender BLENDER_PATH

Name one unlocked box, awning, grove or crane and up to four approved xyz locations. Use only plausible supported locations. The original stays in trial 0. The test renders fixed views from every candidate and stops once the target is clear. A recommendation must clear additional sightlines, preserve existing ones, pass geometry, support, camera and clearance checks, add no flagged frames and keep transferred triangle growth within 5 percent. Inspect the recommendation for collisions with other props, floating feet, repetitive spacing and plausible use before adoption. Reject any visible regression. Keep an unresolved case in the failure library with the failed view, evidence and next edit.

## Older transfers

Use Sections.glb for workshop studies. For older static, expanded GLBs already converted for Studio, run the following on a copy.

    python scripts/transfer_recovery.py Converted.glb Candidate.glb

This tries collapsed triangles and unambiguous connected winding repairs. An explicit --foundation permits a skirt and cap only for an eligible rectangular Landscape perimeter. Inspect intentional openings first. The tool writes a new candidate and recovery report, exits nonzero on remaining defects and rejects an existing output. Keep the source. Repair residual holes, nonmanifold joins or ambiguous shells at their source. Check shadows, UVs and import cost again. Never ship a failing candidate.

