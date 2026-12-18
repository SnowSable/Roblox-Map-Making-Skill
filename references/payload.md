# Build an escort objective from a turnaround

Read front, side, rear and three-quarter views separately. Mark the contact plane, pod clearance, overhangs, cargo axis, panel seams and lamps. Correct for perspective before inferring proportions. Fit large forms first. For a materially different vehicle, replace the panels or create new Blender modules from the concept and measure again.

For every new design start with [custom construction](build-assets.md). Use payload true, the ground pivot and a separate motion group per moving assembly. This exports the same route metadata with an additional motion envelope. The server Escort module uses [Mechanisms](../studio/Mechanisms.luau) beside it when motion groups are present. The game must preserve imported names. Independently verify rigs and motion during delivery. Use [performance checks](performance.md) before delivery.

## Optional legacy Flux chassis

Use this command only when the user specifically wants the original Flux design or one of its variations.

```sh
blender -b --factory-startup -t 8 --python-exit-code 1 --python scripts/payload.py -- project/hauler --design references/flux.json --render --width 1152 --samples 18
```

Copy [flux.json](flux.json) and vary `cargo` (flux, freight, beacon), `drive` (hover, wheels), `detail` (hero, game, simple), `length` (10–18), `scale` (.05–10), `hover` (.08–2 before scaling, automatic for wheels), and six-digit hex paint, accent, ceramic and armor. Start with game detail for normal play and profile at the target device budget.

- `Payload.blend` contains hidden Editable components with live bevels and weighted normals, a Preview only rig, and grouped meshes under Payload. Hide the combined copy when editing source parts. Prefer editing the recipe or generator to keep the export repeatable. Manual edits require re-export, measuring bounds and rerunning checks.
- `Payload.glb` contains only grouped vehicle parts. The origin is on the ground under the chassis. Y is up and front is −Z. Check `payload.json` for measured bounds, offset, batches and triangles. Reopen the export and compare front, side and both ends for detached fasteners, saturated lights and wheel contact.
- Preserve scene origin and scale on import. Compare the exact bounding box to metadata. Anchor the visual parts, disable their collision and add simplified collision if required. Keep the model separate from the map. Check untextured part colors and match emissive details with Neon or approved materials. Never invent IDs.

## Escort integration

Test the bundled vehicle on the [harbor approach](harbor.json) with the command below. The finish leaves space for the nose before the hall. The payload stays separate for Studio.

```sh
uv run --no-project --with-requirements requirements.txt python scripts/world.py references/harbor.json project/escort --payload project/hauler/payload.json --render
```

For a custom map, copy the brief into project and add this top-level field.

```json
"escort":{"metadata":"hauler/payload.json","route":"road0","margin":0.35,"headroom":0.4,"maxSlope":12,"escortSides":0,"checkpoints":[0,0.5,1]}
```

For a free-standing `arch` set `width` for the horizontal opening and `spring` for the height where the curve begins. Allow extra space at the projecting bases. Automatic gate sizing covers characters. Set explicit dimensions for the entire payload and any escort lanes, then check the sweep.

Use the [world builder](world.md). The metadata path is relative to the brief. A sibling Payload.glb appears in the Blender preview at the start. Inspect report.escort. The check sweeps the full padded footprint along the route, bounding rotation at corners. Checkpoints use fractions of total 3D length. Set `escortSides` to 2 for a full character lane on each side. Set `bob` to maximum vertical travel. Always test actual terrain, overhead props, spawn exits and cameras in Play mode. Proxy boxes and centerline support tests cannot establish wheel contact.

Call the [Escort module](../studio/Escort.luau) on the server with the Model, `MapData.escort`, studs per second, a checkpoint callback and delivery callback. From the game's server update call `controller:step(dt, attackersInRange, defendersInRange)` with server-verified counts. It pauses when contested or empty, fires checkpoints in order and delivers once. Keep team, spawn, UI, rollback and round transitions in the game's own controller. Disconnect at round end.

See [Blender weighted normals](https://docs.blender.org/manual/en/3.0/modeling/modifiers/modify/weighted_normal.html), [Studio importer](https://create.roblox.com/docs/studio/importer) and [model pivots](https://create.roblox.com/docs/studio/pivot-tools).
