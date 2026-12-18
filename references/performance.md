# Measure, optimize and retest

Run a cost audit before and after changes. Compare the same spawn, busiest route, enclosed interior and longest vista on each target device. Prefer measured frame times over asset counts. Never label a scene lag-free from static checks.

```sh
python scripts/performance.py project/Asset.glb --profile mobile --report project/cost.json
python scripts/performance.py project/World.glb --scene --profile desktop
python scripts/performance.py project/Map.rbxlx --report project/before.json
python scripts/performance.py project/Map.rbxlx --copy project/MapOptimized.rbxlx --report project/changes.json --tiny 0.5
```

On Windows, use `py -3` if `python` resolves to the Store alias.

## Default policy

- Set render fidelity Automatic where supported. Set collision fidelity Box for scenery players never touch. Use the design, actual game contacts and all interactive states to identify it. Anchored, noncolliding parts with touch and query both off are automatic offline candidates. For confirmed extra scenery repeat --decor with an exact XML path or referent. Repeat --protect with a path or referent to preserve collision fidelity for externally controlled parts, including doors that start open. Protection wins over --decor. Nested scripts, prompts, click detectors and touch transmitters also prevent automatic Box changes. In Studio mark MapNeverTouch true on that MeshPart or false to protect it. Unconfirmed contact is reported for review. Keep floors, walkable roofs, arches, doors, triggers, vehicles and blockers accurate. Keep CanCollide, CanTouch and CanQuery semantics on existing maps. Never turn an opening into a solid box.
- Turn CastShadow off on fully invisible parts and parts with all dimensions at most 0.5 studs by default. Use the gameplay camera to tune this threshold. Large thin surfaces can still be important shadow casters.
- Merge components that always move together by compatible material, surface, visibility, animation pivot and streaming region. Keep one editable source. The asset builder batches by atlas surface and motion. The world builder combines compatible roles within a reusable prototype. Preserve instanced copies, moving components, breakables, scripts, event targets, reference identity, collision proxies, doors and separately culled features. Use independent for special objects or set mergeStatic false on a world when inspecting the original separation. Do not join the entire map.
- Audit actual GLB triangles, repeats, material primitives, and estimated uncompressed RGBA texture memory including mip levels. Counts indicate pressure, not measured draw calls. Use low_mobile, mobile, desktop, high or cinematic. See [profile settings](../scripts/performance.py) for adjustable planning budgets. They are local heuristics, not platform limits. World profiles adjust optional scatter, distance, texture resolution, triangle budgets and local lights. Use strictProfile true to surface budget warnings as issues. For assets reduce invisible detail first, bake where useful and rerun --lod and --profile with an appropriate design. Inspect the changed version at gameplay distance.
- XML is for transparent offline review and fresh copies. Reopen that copy in Studio and confirm retained properties, scripts and object references. Keep the original. An XML token edit cannot validate the recalculated collision shape. The original spatial auditor includes performance recommendations in its JSON too.

## Studio

Put [Optimize](../studio/Optimize.luau) beside WorldSetup. In Studio edit mode run `local opt=require(path.To.Optimize)` then `local report=opt.audit(root,false)` for scope. Use `opt.audit(root,true)` on the authorized import or a staging copy and inspect report.failed. Writes are read back. If a property is restricted, correct it in Studio Properties and check again. WorldSetup automatically runs the pass for freshly imported world visuals. Run the pass separately for payloads and existing assets.

On an isolated visual-only model, set the same MapRigidGroup string on neighboring permanent blocks only after confirming no name, script, reference, texture or interaction depends on them. `local copy,count=opt.mergeBlocks(model)` returns an unparented copy. It joins only matching anchored rectangular blocks in exact face contact. Inspect its extents and compare in a staging folder. Never replace a live model automatically. Larger custom meshes belong in the source batching workflow.

From a LocalScript in Play use `opt.sample(20)` along a repeatable camera path. Log mean FPS, median, 95th and 99th percentile frame time, resolution, graphics level, client and device. Warm up loading first. Test multiple runs, simultaneous players, animated effects and worst-case camera motion. Check Studio's profiler for script, physics, render and memory bottlenecks. Use [Roblox performance guidance](https://create.roblox.com/docs/performance-optimization/improve), [CollisionFidelity](https://create.roblox.com/docs/reference/engine/enums/CollisionFidelity) and [RenderFidelity](https://create.roblox.com/docs/reference/engine/enums/RenderFidelity).
