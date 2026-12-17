# From playable routes to final placement

## Pick the organizing feature

| Brief | Block out first | Verify from the ground |
|---|---|---|
| Courtyard or hub | A clear spawn apron with radiating choices and visible destinations | Test the return route and the edges of the plaza. Use framing in pairs with small differences. |
| Town or village | One through street, a loop of side streets, shop thresholds and service alleys | Every usable door reaches a sidewalk. Check the inside corner of every bend. |
| Forest, cavern or coast | The ridgeline, water level, connected shelves and a landmark visible through gaps | Give junctions distinct silhouettes. Cover the horizon without blocking the camera. Blend cliff feet into banks. |
| Arena or objective route | Spawn exits, objective footprints, heights, cover lanes and alternate approaches | Compare both teams' travel and sightlines. Recheck each objective state the brief specifies. |
| Plots or progression | A repeatable playable unit, paths between units and gates visible from their approaches | Check the outermost plot, turning space, reset points and the return journey. |

Derive the roads, curbs and pavement from one sampled path. Offset each cross-section by the local horizontal perpendicular. Join consecutive rows using the same vertices. Trim acute bends with a bevel or round corner where a miter would spike. Merge intersections and close the inside seam before placing lamps. Sample at regular distance for repeated detail and more closely where the direction changes. Place the door first, orient its front toward the pavement, then offset the building pivot by the rotated door-to-pivot vector. Reserve its full footprint including eaves, awnings, balconies and steps.

For water, check a continuous bed, shoreline coverage, the waterfall lip and the receiving pool. Avoid a walk collider across a swimming area. For slopes, probe the final terrain and structural meshes under corners, feet and the centre. A foundation can fill a shallow gap. Grade a pad or use stepped supports where the height spread is large. Probe again after rocks and terraces change. Keep deliberate hanging props off the support test.

## Check a plan before building copies

Start from [street.json](street.json), a synthetic test with two shops, a tree and a bench. It includes a route through a real doorway. Write the actual plan from the same transforms used to place the map. Test the shipped example with `python scripts/layout_check.py references/street.json`. Then run the command against the project plan. Exit 0 means no reported issues, 1 means review the issues, 2 means malformed input.

- `objects` is a nonempty list. Each object needs a unique `id`, `base` (bottom centre in world X,Y,Z) and positive `size` (local width, height, depth). `yaw` is in degrees about +Y, so +90 turns local −Z toward −X. Use world-space positions for each separate proxy. Represent an open arch with two jambs and a header. Put only intentionally intersecting pieces in the same nonempty `group`. This exempts mutual box overlap alone.
- Set `solid` false on a noncolliding object, `visible` false on invisible geometry. Both default true. The footprint check still examines decorative objects. Inspect organic overlaps before changing the plan. Nearby corners can produce conservative warnings.
- Supply `supportY` as actual sampled world surface heights under the base. `float` reports the largest unsupported gap, `buried` the deepest penetration. `supportTolerance` defaults to 0.25 studs. Without samples the checker makes no grounding claim. Compare `supportChecked` with the number of ground-bearing objects.
- Supply `triangles` per placed instance, splitting a kit's cost across proxies just once. Include even zero-cost proxies. Set `triangleBudget` to the project's target to flag overages and missing costs. The example numbers illustrate accounting. Use measured costs in a production plan. Inspect `largest` and aggregate repeated props when tuning.
- Each optional `routes` item needs a unique `id`, `kind` and at least two world-space `points`. `walk` sweeps a corridor over foot positions against solid boxes. `clear` reserves space against all boxes, including leaf canopy. Both default to 4.5 width and 8 height. `sight` checks a line between eye and target against visible boxes, default width and height zero. End the ray just short of the target face. The last number in a route finding is the zero-based segment index.
- The script clips straight segments against padded yawed boxes. Each pad extends half the route width past the ends. Curves need intermediate points. It cannot infer slope limits, floor continuity, collision groups, mesh holes, visibility through cutouts or pathfinding. Test a playable avatar and camera in Studio whenever available.

## Review the finished scene

1. In plan view inspect every footprint, road join, boundary, path network and camera position. Use routes to place a few intentional story clusters, such as a loading platform, a cart and a stack of matching produce. Leave breathing room between them.
2. At player height, check the first decision, a transition through each relevant zone, and the return view. Crop close to roots, glass, footings, rail joints and roof ridges. Keep a small palette per district and check that the hero silhouettes and navigation survive in grayscale.
3. Keep a placement table with a stable instance ID, kit variant, zone, transform, collision role, triangle cost and reproducible seed. Rebuild only generated objects marked with that ownership. Preserve hand edits and test a second run for duplicate instances. Mark interaction anchors independently of visual meshes.
4. Recheck the imported scale and doors, ramps, stair landings, foliage, lighting and camera movement with the actual controller. Review high-density views at target quality. Record the exact views and checks completed and any untested assumptions.

## Make doorway bounds directly from a generated façade

In project Python with the skill's scripts directory on the import path, this example reserves all solid shop pieces. It checks an approach along +Z with the wall facing −Z. Use your actual instance transform to rotate and translate each centre, then set its yaw. Use separate visual bounds for awnings, trim and other overhangs where sight or camera clearance matters. Account for each kit cost once when applying a budget.

```python
from map_kit import facade
from layout_check import check

shop = facade("shop", bays=3, floors=2)
objects = []
for index, (role, color, center, size, pitch) in enumerate(shop.blocks):
    if role not in ("Wall", "Pane"):
        continue
    assert pitch == 0
    x, y, z = center
    objects.append(dict(id=f"ShopA_{index}", base=[x, y-size[1]/2, z], size=size))
approach = dict(id="entry", kind="walk", points=[[0,0,-12], [0,0,5]], width=4.5, height=8)
print(check(dict(objects=objects, routes=[approach]))["issues"])
```

