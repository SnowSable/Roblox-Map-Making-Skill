# Terrain, caves, rivers and shorelines

## A shared terrain model

Use the same world coordinates and seed for height, slope, curvature, exposed rock, water level, drainage, soil, wear and plant eligibility. Preserve original heights and a history of grading operations. Each road, foundation, river, cave or cliff declares what it cuts, fills or protects. Recompute downstream masks after a change so foliage and wetness follow the final ground.

1. Block catchments, dominant divides and quiet saddles. Check the low point from the route. Vary shoulder length, prominence and distance. Keep broad mountains legible before adding fractures.
2. Define valley floors and outlets before applying erosion. Track minimum spill height. Mark a basin as a lake, marsh, deliberate depression or error. Do not cut a stream merely to reduce an audit count.
3. Create continuity in the major rock beds across neighbouring faces. Vary exposure with local slope and fracture direction. Interrupt selected beds at faults, gullies, changes of rock and buried toes. Avoid wrapping the same horizontal trim around every pillar.
4. Build close cliff geometry on top of the regional field. Use explicit closed rock shells for undercuts, traversable caves, eroded arches and overhangs. Give caves a real entrance transition, ceiling, floor, branching space and identifiable return route. Check the player camera against the roof at turns.
5. Place debris from a plausible source. Use larger broken blocks at the release zone and finer fans downslope where appropriate. Grade roads and foundations into this surface, then place soil, sediment, worn paths and vegetation.
6. For snow, combine elevation with exposure, aspect, shelter and local slope. Retain exposed ribs and thicker deposits in pockets. For volcanic areas distinguish the rim, a possible breach, channels, solid flows and the spreading skirt. Keep bare regions out of the grass mask.
7. Compare adjoining zone crops from the same source field. Share edge vertices or constrain both to the same border samples. Test coarse and dense neighbours, loads in both orders and a reverse traversal. Keep the skyline independent of the camera.

## Water must have a source and somewhere to go

Start at the upstream control and trace every junction to a terminal basin, ocean, source-defined exit or intentional dry reach. Store bed, water level, width, bank height, flow direction and surface treatment along the channel. Check continuity, exposed edges and unintended uphill sections. Model a culvert or crossing wherever the route cuts the flow.

| Environment | Physical details | Failure test |
|---|---|---|
| River bend | Steeper outer bank, deposited inner shelf, locally exposed roots, changing width | Walk both banks. Reject repeated identical bends and wet textures above dry retaining walls. |
| Waterfall | Lip, accelerating sheet, interrupted strands, rock contact, plunge pool, downstream release | View sideways and from behind where accessible. Reject a floating curtain or disconnected water levels. |
| Lake and shore | Waterline, shallow shelf, mixed edge materials, dark damp band and occasional reeds | Circle the shore at low camera height. Inspect corners and LOD changes for daylight gaps. |
| Coast and tidal reach | Dry sand, damp sand, wrack or rock line, tidal exposure and protected inlets | Compare two water states if animated. Keep beach access and foundations stable. |
| Marsh, swamp and rice terraces | Shallow cells, drainage routes, berms, emergent plants, crossings and overflow points | Flood one connected cell in the test. Confirm a closed berm does not leak into its neighbour. |

# Vegetation, forests and dimensional grass

## Grow a stand from site conditions

Choose the biome and moisture range before picking trees. Build six first-pass plant families from observed structure. Include a layered conifer, spreading broadleaf, upright young tree, wind-shaped coastal tree, palm and wetland clump. For each define trunk taper, characteristic branch angle, branch order, crown outline, typical gaps, bark direction and root behaviour. Give the same family a young, mature and weather-damaged version without merely scaling the original.

Create a planting plan for canopy, subcanopy, shrubs, ground cover and dead material. Group related ages and species, leave regeneration gaps, vary spacing at drainage lines and forest edges, and keep a clear route to the objective. Give branches a connected parent. Reject detached trunks, exposed roots suspended above grade, identical skyline rhythms and repeated rotations obvious from the road. Allow intentional canopy overlap while keeping trunks and navigable spaces clear.

At close range use root flares, major bark breaks, selected branch collars, layered leaf clusters, realistic branch termination and understory contact. At middle range preserve crown volume and negative space with fewer clusters. At distance retain silhouette variety and depth. Use the actual viewing distance and lighting to choose the changeover. Check transition popping with motion and measure transparent overdraw before multiplying leaf planes.

## Preserve the user's grass rule

High and Stud High must retain **three-dimensional grass on every surface intended to carry grass**. Determine eligibility from land use before placing blades. Include small verges, banks, islands, roofs designed as planted areas, and patches beneath allowed canopies. Exclude actual paving, water, bare rock, scree, worn earth, snow and explicit bare areas. Each exclusion needs a visible reason and area accounting.

Track total requested grass area, subtracted area per reason, remaining eligible area, coverage by rooted geometry and unaccounted fragments. A zero eligible total is valid only for an intentionally grassless brief. A green surface without planted geometry fails when grass was requested. Use batched blade clusters, coarse 3D tufts and streaming to reduce cost. Keep rooted volume at distance. Never pass the check by painting an unplanted patch green or silently shrinking the eligible mask.
