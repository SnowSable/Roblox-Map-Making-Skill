# Walls, streets and sky from a brief

Use the world builder for these features. The legacy Part facades remain a simple option. Read [the vault guide](map-vault.md) before selecting assets. Mark which reference controls geometry, finish, age, weather and lighting. Review one representative frontage, a road bend and an open horizon before repeating them. Preserve low-poly, classic and mixed art styles.

Read [environment design](environment.md) for automatic High construction, fitted interior roofs and floorboards, paving, declared equipment panels and export verification.

## Masonry at player height

Use [the street study](street-relief.json) or [the aged entry](worn-tile.json). The building front is local -Z. This building has real openings and a limestone veneer.

```json
{"id":"House","kind":"building","style":"town","masonry":"limestone","wall":[211,191,158],"mortar":[119,108,94],"wear":0.45,"returns":true,"bays":3,"floors":2,"x":0,"z":0}
```

- Set `masonry` per instance or scene to `brick`, `block`, `limestone` or `tile`. A material word in `concept` supplies a hint for high and medium architecture. Explicit choices win. Use `masonry:false` on a building to preserve its previous treatment. Standalone `kind:"wall"` defaults to brick. Use a flat or stud style when the reference asks for it.
- Match unit length and course height in local studs with `unit:[1.28,0.51]`. Set `joint`, `projection` (up to 0.18), `wear` (0 to 1), `seed`, `wall` and `mortar`. Raised, beveled faces share a backing mesh. Window and door openings break the courses. Courses wrap onto solid side and back walls by default. Set `returns:false` for unseen backs. Recess reveals, lintels and shutters around the actual openings. Compare grazing light, perpendicular light and silhouettes at both ends.
- A freestanding wall accepts `width`, `height`, `depth`, `wainscot`, `plaster`, `pipes` and an optional `door`. For an open doorway, `door:"open"` fits the configured roster and `opening:[5,8.3]` sets the minimum. Use `"sealed"` for a stationary painted door that blocks travel. Build moving doors separately. Keep jambs, pipes and raised detail out of required clearance. Verify both faces in Studio.
- Far meshes and `relief:false` use normal-mapped courses. Low mobile defaults to that lighter treatment. Near geometry has 18 triangles per visible unit before clipping and no individual brick colliders. Use measurements, camera importance, profile limits and `lodDistance` to choose a tier. Review both versions for scale, pattern and material changes at the switch. This is a build-time choice.

## Roads

```json
{"type":"highway","finish":"asphalt","width":26,"lanes":3,"oneWay":true,"pavement":5,"points":[[-12,-65],[2,0],[0,60]],"crown":0.075,"drains":true,"repairs":true,"studs":true,"wear":0.54}
```

Use a shared spline for driving lanes, shoulders, sidewalks and grade. The crown is the extra center height in studs. Set `terrain.roadLevel` for flat grading. Asphalt uses worn paint, broken lane dividers, wheel wear, aggregate, roughness variation, optional repairs and road reflectors. `paint:false` hides lane paint. Markings stop at crossing roads. Check the resulting ends and supply stop lines and arrows for the actual traffic rules. Supply crossings as centerline distances. Inspect inner and outer bends for pinch points. Tight bends may cause offset curves to split. Use a larger radius or split the spline. Set `finish:"cobble"` for a traditional road. Existing paths keep their treatment unless directed by the concept or recipe. Treat roads as visual geometry, then test slopes, traction, wheel and player collision at speed.

PBR material keys include clay, limestone, concrete, mortar, glaze, plaster, peeling, rust, asphalt and paint. For custom scenes set `materials` by role. Inspect `surfaces.json` for the actual exported node and channel paths. The GLB contains color, tangent-space normals and packed roughness and metalness, with vertex tint. For Studio use the separate maps alongside it. Confirm vertex color retention, texture scale and normal direction at the final import size. If the importer drops a finish, provide a reviewed SurfaceAppearance in a folder named MapSurfaces beside WorldSetup, named exactly like the finish, for example clay. Setup fills missing appearances only. Inspect audit.missingSurfaces and every unique finish in Studio. Do not use the packed ORM as a roughness grayscale texture. See [Roblox PBR textures](https://create.roblox.com/docs/art/modeling/surface-appearance).

## Sky and weather

Use `clouds:"wind"` for a stretched deck, `"sunset"` for a golden horizon, `"fair"` for broken clouds, `"storm"` for a darker sky or `false` to omit the new sky treatment. Automatic choices follow the brief. An explicit preset is useful when matching photos. The bank preset is a sky color scheme. Position local volumes separately as in [the cloud study](cloud-bank.json).

```json
{"clouds":{"preset":"sunset","cover":0.54,"density":0.51,"wind":[8,0,2],"stretch":1.88,"seed":43,"banks":[{"center":[0,3,-10],"size":[90,14,18],"density":0.75}]}}
```

Blender uses a seamless procedural panorama with depth integration, shaded undersides and wisps. Wind defines orientation. These are static review frames. Local banks use noisy participating media with feathered edges and add render time. For sky matching inspect a long horizon, tonal variation, warm light direction, horizon haze, overhead breakup and the player's line of sight. Avoid repeated spheres.

In Studio, WorldSetup with its environment flag enabled reuses or creates one Clouds instance under Terrain. Cover, density and tint govern that layer. GlobalWind also affects other systems, so set `applyWind:false` to leave it unchanged. Use `lighting.clock` for the matching time of day. A sky panorama in Blender does not transfer as geometry. See [Roblox dynamic clouds](https://create.roblox.com/docs/environment/clouds).

For ground banks, supply the approved URI for `materials/CloudBank.png` as `cloudTexture` to AtmosphereFX on the client and call its stop method on teardown. The module uses a capped, distance-culled emitter approximation. Set `mobile=true` to lower the cap. Low effects skip banks. No URI means no local bank. Check visibility and overdraw with client profiling. Keep the native sky and the local bank separate.

