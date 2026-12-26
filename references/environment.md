# Environment design and physical surfaces

For High construction and sign-off read [physical construction](production.md). The six original smoke scenes record the previous baseline. The ten current examples live in **Production studies** in the vault.

Apply this alongside [universal design](universal.md) and [surface construction](surfaces.md) to original districts, world extensions and repairs. Use the same brief across quality levels. Begin with the activity, contact distances and silhouette. Keep the user's lighting choice. Golden light is opt-in.

## Design the walk

Keep the quality and the device budget independent. A low_mobile budget no longer forces architectural relief off in High. When that choice exceeds budget, show the measured conflict and simplify hidden duplication or distant secondary geometry first. Recheck the visible construction and record any remaining overrun.

1. Name the action at spawn, the first fork, the reveal, the destination and a reason to return. Estimate arrival time from actual speed. Pencil in the player, a door, a vehicle turn if relevant and the highest reachable camera. Identify accessible roofs, alleys and upper floors. Exclude intentional emptiness from dressing.
2. Compare route networks before placing architecture. In design, districts plus optional patterns can request spine, loop, hub, court, branch or braid. Branch works for hierarchical exploration, braid for redundant lanes, court for an open center. Use at least four districts for braid. Authored layouts take priority. Use design.py to compile the chosen graph before world.py. Supply XYZ walks for stacked levels and stairs. A projected crossing alone does not create an intersection.
3. Record evidence. A measured plan controls dimensions and locked positions. The user's references control visible identity and style. Label generated or inferred unseen surfaces and resolve contradictions. Inspect silhouettes as dark masses and compare fixed-camera renders to the brief. A successful topology test cannot prove the right shape.
4. Build one complete route section first. Design the near frame, the landmark beyond it, and a secondary cue on the way back. Check that each important choice is readable by shape or brightness with color removed. Alternate tight and open spaces with a purpose. Keep the edge of the map behind a connected skyline or a believable boundary. Verify joins in both directions.
5. Give structures a use. Lay out working depth, doors, service access and the equipment needed for that activity. Match external bays to rooms. Trace a delivery from vehicle to shelf. Let repairs, wear, loading damage, runoff and vegetation follow that activity. Avoid interchangeable frontage. Mark closed facades explicitly.
6. Validate circulation. For combat, compare travel time, opposing spawn sight lines, safe exits, cover and flanks. For traversal, measure takeoff, landing, drop recovery and camera sweep. For vehicles, sweep the real body and payload through bends. For cooperative spaces test several players simultaneously. For social spaces check queues, sitting positions, sight lines and exits. Validate NPC paths and moving gates in both states.

### Design controls

Use fields like these inside design. Remove example IDs and replace them with actual districts and instances. Distances are studs, speed is studs per second. travelBounds constrain shortest network distance. scaleAnchors constrain local mesh extents after scaling. Include overhangs in those extents.

```json
{
  "districts":["Depot","Court","Yard","Lift","Dock","Exit"],
  "patterns":["branch","court","braid","hub"],
  "lockedCenters":{"Depot":[-28,-46]},
  "travelBounds":[["Depot","Dock",40,250]],
  "avoidCrossings":true,
  "protectSpawns":true,
  "speed":16,
  "scaleAnchors":[{"source":"Measured front elevation","target":"Clock","axis":"y","studs":32,"tolerance":0.2}],
  "reviewWeights":{"silhouette":20,"function":20,"materials":15,"lighting":15,"pacing":10,"accessibility":10,"performance":10}
}
```

Use inferred true on a provisional anchor. It prompts review. Conflicting measured intervals must be resolved. Positive review weights must total 100. Never trade a failed technical check for a higher art score.

## High construction

Use real geometry wherever players can read the edges, joint, silhouette or contact shadow. Build recesses, caps, wall returns and thresholds before adding surface wear. Use material maps for fine grain, pores and scratches. Keep plaster, glass and smooth metal smooth where appropriate. Keep gameplay on plain collision slabs and ramps. Give a cornice or roof its own elevated collider when a single full-height box would block movement.

| System | Authoring and verification |
|---|---|
| Masonry | Pick brick, limestone or tile to match the bond. Check cuts at openings, corner returns, a grazing view and an accessible rear. Use wallFinish for a continuous finish, masonry false for no unit construction. |
| Roof | High pitched roofs resolve slate, metal or clay. Set covering explicitly for mixed styles. Inspect lips, tapered slopes, crest seams, flashing, drainage, beams reaching the ridge and weather-facing returns. Enterable buildings need an explicit gable or hip for the fitted roof. |
| Floor and street | floorFinish boards, tile or stone adds fitted courses to eligible slabs. Use plain to suppress. Set road finish cobble, stone or flagstone on suitable paths. Keep asphalt continuous. Verify road bends, bevels, curb openings, drain height and flush door approaches. |
| Fabric and equipment | On a form, set finishFamily to industrial, masonry, woodland, plaster, mineral or plain. Override individual Form_shell, Form_frame, Form_trim and Form_accent bindings in materials. Declare facings only on actual backing panels. Place at a local -Z face. Inspect brackets and clearance. |
| Vegetation and geology | Match strata across faces. Vary ledges, talus, scree and sediment at the foot. Group plants by exposure, slope and water. Set habitat only in places that support these clusters. Reserve the walk, vehicle lane, foundations and water. Roots must meet soil. |
| Water | Trace source, fall, deep channel and outlet. Vary shallow edge color, foam, wet bank and turbulence at obstacles. Check the view at water level, both bridge approaches and the space beneath spans. |

Example form patches and top-level controls follow. Split the fields between the instance and the brief.

```json
{
  "finishFamily":"industrial",
  "facings":[{"type":"vent","at":[1,4,-5.2],"size":[3,2],"color":[106,118,125]}]
}
```

Other facing types are boards, sheet, joint and canvas. They project from local -Z. Rotate the whole module to orient the treatment.

```json
{
  "surfaceDetail":{"heightPx":900,"fov":65,"fullAbove":2,"bakeBelow":1,"pavingTriangles":42000},
  "measureSurfaces":true,
  "habitat":{"clusters":90,"stone":0.36,"treeLine":18,"leaf":[76,123,61],"rock":[131,111,87]},
  "balance":{"cameraDistance":6,"cameraDiameter":0.45,"speed":16}
}
```

The size estimate uses vertical FOV, frame height, horizontal proximity to observers and the instance separation in studs, default 0.12. The one and two pixel cutoffs are tuning estimates. World render views use horizontal FOV. Check both a grazing approach and a retreat, including upper floors. Use explicit protected heroes or far settings to correct the approximation. Surface selection is made at build time. It does not introduce live swapping. High uses full relief near play, Medium simplifies, Low and Slop keep mass and cues. Stud variants retain their stud treatment. low_mobile conserves geometry. surfaceDetail false turns off new automatic construction detail. Choose a lighter tier for the whole style.

Keep full returns in free exploration. Use hiddenSides or surfaceDetail.routeBound only after checking inaccessible faces and alternative sight lines. Use far finishes matching unit scale and orientation. Check seams and tile phase in the actual import. An estimate, normal map or screenshot cannot guarantee continuity.

## Evidence and optimization

- Read surface-review.json for source triangles, merged targets, chunk names, final finish, UV and tangent state, sidedness, transparency, simplified sides and exceptions. Fix errors at construction or material binding. Inspect repeated UVs in Studio. Never rely on renderer displacement alone.
- measureSurfaces enables an 80 by 45 depth sample of exported triangles. Smaller High scenes sample automatically. Inspect visiblePixels, routeCost and sampledPixels alongside inspection.json. These are opaque projections. Thin features, alpha and near-plane crossings need human checks. A zero count alone never authorizes removal.
- Use inspection.json to identify costly cameras, blocked forward and reverse boom positions, objective reveals and long legs. Try a shorter camera through a narrow corridor before changing the architecture. Recheck corners, vertical transitions and doorway framing on narrow screens. Keep signs readable with bloom disabled.
- Render neutral and requested lighting with identical cameras. Check the first fork, shallow wall angle, pavement, threshold, looking out, landmark, reverse route and boundary. Compare surface and silhouette separately. For optional wind, weather, mechanisms, ambient zones or wildlife test the map with each layer disabled, then stress activation, streaming and cleanup. Use only approved local assets.
- Keep render intent, offline geometry, live traversal and hardware evidence separate. For design briefs, --strict or design.requireProof requires a matching review buildId and accepted studioCapture. Use studio/WorldTest.luau on the server with the real roster, CaptureReview.luau on the client and a representative device. Bind the run to the imported build. Check worst positions, frame-time distribution, streaming, simultaneous movement and low graphics. Repeat after a change. Store the strongest verified revision and list untested conditions.

## Reproduce or adapt

Run from the skill directory with its requirements installed. Use new output paths outside both packages.

```text
python scripts/map_vault.py find "truss hook" --type recipe --connection floor --max-triangles 15000 --broaden
python scripts/environment_sites.py market ../Market.json
python scripts/world.py ../Market.json ../MarketBuild --offline
python scripts/check_environments.py --rebuild
```

Matching a connection or width only narrows candidates. Check the actual mounting face and surrounding envelope. Keep component-only matches separate from complete solutions. If dimensions, function or silhouette fail, design an original part. See **Environmental design** in Map Vault for the six editable studies and the visual comparison.
