# Repair the path from source geometry to Roblox

**Do this before increasing detail across whole maps.** The first question is where a defect appears. Running a global weld or filling every open boundary can close arches, join moving objects and destroy foliage.

## Trace a defect through the build

1. Select a failing object and one passing control. Preserve its object ID, local transform, seed, materials, UV islands, expected openings and camera. Save the smallest recipe that reproduces the fault.
2. Test raw generator triangles, the library asset, placed native world, converted mesh before repair, and repaired candidate separately. Reconstruct transforms before comparing positions. Report unique prototype costs and placed costs separately.
3. Give each surface an intended type. Closed solids require outward faces and continuous edges. Deliberately open sheets need an expected perimeter, sidedness, thickness policy and collision intent. Terrain patch edges need a matching neighbour or a deliberate boundary. An aperture through a thick wall needs connected returns.
4. Mark the first failing stage and the owning source. Check zero-area faces, duplicate faces, winding, edges with more than two incident faces, interrupted seams, inverted shells, disconnected slivers, invalid normals and UV degeneracy. Emit a coloured overlay and a short explanation per component.
5. Compare the repaired candidate to its source using silhouette, opening width, contact positions, normal continuity, texture density and UV scale. Archive rejected output separately. Reject any repair that changes a protected opening, visual identity or interaction.

## First repair queue

| Reproducer | Suspected mechanism to isolate | Repair and decisive check |
|---|---|---|
| Single fir, spruce or elm | Intended leaf planes mixed with winding or duplicated seam problems | Separate leaves, branches and trunk. Audit each surface class. Rotate the light, inspect both sides and check the trunk alone as a solid. |
| Landscape at paving and water | Independent clipping, different split points or missing transitions | Derive both borders from one resampled path. Carry shared vertex IDs across chunks. Probe from underneath, at grazing angles and after neighbouring chunks unload. |
| Market masonry and dial | Repeating UV cuts, trim intersections, material split count | Compare native tiling, current clipper and a baked or explicitly fitted alternative at the same camera. Retain the readable dial and brick scale. |
| Old observatory | The initial audit has 535 boundary flags and no counted degenerates | Identify which loops are intended openings. Test the repaired ring separately from the floor and host. Use this as a small diagnostic before the street. |
| Doors, windows and hanging fabric | Motion pivots, intentional free hems, thin returns | Sweep each hinge or cloth envelope. Preserve open edges where intended and double-check the collision proxy in both states. |

## UVs, normals and chunk boundaries

For each material, record the world-space repeat, texels per stud, distortion and visible seams before conversion. Log the number of new triangles created by each UV split. Where repeated clipping is expensive, test a local atlas or reused tile module. Add padding for smaller mip levels, keep colour and surface channels aligned, reconstruct tangents after the last split and preserve hard edges. Fitting an entire long wall into one tile is a deliberate change in density. Require an equal-distance comparison before accepting it.

Keep a separate collision assembly for walkable surfaces, blockers, doors and triggers. Group only compatible static pieces with common ownership, material, streaming region and movement. Preserve query and touch flags, animated attachments, separate movable objects and named event targets. Create a test-place import manifest that maps every converted piece back to its source.

# Design the walk and the composition together

## Make decisions at player height

1. Describe the initial action, first useful landmark, first choice, destination, reward and return. Identify who moves through the map, their actual speed, view height, follow-camera offset and largest turning envelope.
2. For an unlocked map, sketch three genuinely different route graphs. Example alternatives are a direct street with a service return, a courtyard loop with diagonal views, and a stepped hillside route with a lower bypass. Do not move locked objectives to improve a score.
3. Draw the shortest path and plausible alternatives. Measure time along each, maximum grade, likely bottlenecks, exposure to long sightlines and the cost of doubling back. A crossing at different heights needs a stair, ramp or lift to become connected.
4. Block primary silhouettes with plain masses. Set foreground framing, middle-distance activity and background landmarks separately. Reserve quiet space where the player needs to understand a turn. Keep the dominant landmark clear during decisions and allow occlusion during an intentional reveal.
5. Define a view contract at each decision. State what must be visible, what can obscure it briefly, when the player should see it again and which competing object would be distracting. A market clock can be visible over roofs before its time can be read.
6. Test continuous travel in both directions. Include a sprint, a slow turn with the camera against a wall, a short rig, a tall rig, a narrow display and the standard framing. Record the first moment a player could have understood the turn.
7. Compare the three layouts using hard constraints first. Then rank navigation, composition, identity, pacing, cost and editability. Save the selected graph and the actual reasons for rejecting the other two.

## Replace indiscriminate filling with planned activity

Mark every region as travel, interaction, work, rest, storage, service, ecological transition, landmark or intentional open space. Assign props only when the activity explains them. Specify a maximum occupancy envelope around doors, player starts, target markers, seating, vehicle turns, roofs and camera paths. At a market, keep the main path open, cluster stock behind the counter, reserve a delivery approach and vary how stalls face the flow.

# Architecture, engineering and usable interiors

## Build from a section and a bay

Establish a dimensioned section through ground, foundation, floor, wall, opening, roof and water discharge. Build one complete structural bay including the back, side return and underside. Add the same bay at a corner, slope and entrance. Only repeat it after all four cases pass. Each connector records its position, axis, contact width, compatible neighbour, tolerance and space for motion.

**Roofs.** Construct the supporting wall plates and ridge graph first. Intersect roof planes to obtain valleys and hips. Derive rafters, gable studs, battens and covering boundaries from those planes. At each gable beam, solve the actual contact against the underside at its position, trim to the pitch and check it from inside. Re-run the earlier short-beam failure on shallow, steep, asymmetrical and intersecting roofs. Continue the water path through flashing, drip edges, gutter outlets and a plausible discharge point.

**Walls and openings.** Lay out structural piers and real voids before courses and trim. Return thickness around reveals. Align masonry around corners and setbacks. Give lintels visible bearing, sills fall and doors swing clearance. Use the interior floor elevation to derive thresholds. Inspect from the reverse side and verify that the player cannot see through a false corner.

**Interiors.** Match windows and room divisions. Reserve circulation before furniture. Give counters, storage, stairs and back-of-house activity believable connections. Check cupboards opening into aisles, stair headroom, carpets clipping thresholds, blocked door arcs, dark entrances and occupied upper floors with no access. A deliberately inaccessible facade can use simplified depth. Do not imply an interactive entrance without a usable space behind it.

## Construction families to teach

| Family | Required construction decisions | Scene that exposes a bad solution |
|---|---|---|
| Gothic and monastic | Bay rhythm, buttress location, arch springing, vault ribs, tracery depth, cloister drainage | Oblique view through a cloister to a backlit window, then under the aisle vault |
| Castle and medieval settlement | Retained ground, wall walk, gate passage, defended turn, roof hierarchy and service yard | Approach across uneven ground and follow the wall walk through a tower |
| Japanese timber and courtyard | Post grid, beam hierarchy, brackets, eave curvature, ridge endings, screens and raised thresholds | Side view under an eave, then a sheltered courtyard in rain. Choose documented regional references. |
| Victorian and European street | Party walls, bay projections, cornice returns, shopfronts, chimneys, alleys and roof drainage | A corner shop on a grade with visible front, side and upstairs rooms |
| Modern and high-rise | Structural floor rhythm, mullions, slab edges, parapets, setbacks, services and entrance scale | Street reflection, inhabited lobby, roof plant and a distant skyline |
| Industrial and abandoned | Main load path, bracing, hoists, maintenance route, utility runs and believable failure history | Walk below a crane to a work platform. Inspect the hook, drum, fasteners and cable routing. |
| Dome, turret and complex roof | Support ring, transition from square to round, ribs, curb, overlapping roof surfaces and flashing | Rear three-quarter view across the host roof, then directly underneath |

## Bridges, viaducts and roads

Design each crossing from its service and span. Define approach levels, allowed pier locations, channel width, deck thickness, clear opening, bearings and end conditions. An arch needs abutments and a continuous intrados. A truss needs aligned chords and joints. A suspension bridge needs connected anchorages, saddles, main cables and hangers ending on the deck. A viaduct must carry the actual alignment around grade changes. This is visual game construction, with no structural engineering certification.

Generate road, sidewalk, curb, drains and barrier edges from one stationing curve with a shared cross-section. Increase sampling at sharp bends, constrain offsets on tight inside turns and trim real intersections. Keep paving joints oriented along the individual surface. Fit the bridge approach to the same deck elevation. At a switchback, cut the uphill bench, retain the outer edge, carry runoff through the bend and place landings where a player turns. Check the path from above and below for floating corners or unwanted shortcuts.
