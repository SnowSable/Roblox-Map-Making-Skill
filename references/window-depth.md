# Arched windows, glass and room depth

Start with the aperture, crossbar height and room function in the reference. Inspect vault:Depth Studies/Fanlights.png and vault:Depth Studies/Arch detail.png. Compare outside, inside, side and night views. Ground floor storefronts should show displays. Keep sight windows on gameplay routes clear. Respect a plain open window.

## Build a true arch

Use kind arcade for a monumental gallery, gable for a pitched surround or dormer for a compact bay. For a normal building or a playable interior set window.shape to arch. Use an actual wall cutout. Never paste a complete second wall over an existing one. Match the upper curve, jambs, glass and trim to one centre and radius. Use the height where the vertical sides transition to the curve as the spring line. Keep the transom there. Terminate lower vertical bars there and run separate upper divisions right to the inner arc. Use a full-height room behind an inaccessible arch, including the semicircle. A ceiling stripe, exposed sky over a fake room, square corners showing through, disconnected bars or an off-centre apex fails review.

Choose fanlight fan for a restrained inner arc with five spokes, sunburst for nine finer rays, grid for dividers cut to the circle, or plain for uninterrupted glass. Use laceTrim only when requested. Keep curtain rods, slats and folded fabric below the transom. For an unusual pointed, elliptical or asymmetric reference, use custom Blender curves and cut a matching opening before fitting the glazing. Check both cap edges and the silhouette at an oblique angle. Preserve doors and their clearances.

```json
{"id":"Hotel","kind":"building","style":"town","x":0,"z":0,"floors":2,"facadeOnly":true,
 "window":{"shape":"arch","fanlight":"fan","use":"hotel","finish":"clear","treatment":"draped","open":0.45,"lit":true},
 "windowsByIndex":{"1":{"use":"office","treatment":"venetian","angle":31,"open":0.22,"lit":false}}}
```

Index windows left to right in construction order starting at zero, skipping doors. Override treatments per opening. Shape, glass finish and fanlight are shared within each building. Top-level window defaults can be overridden per instance. An explicit arch request in the concept selects arch for building openings. Use a clear pane with window.finish to retain depth. Legacy glass sky and night are opaque stand-ins. Glass open omits the sheet. Use a real door or portal for player passage.

## Choose depth by use

Use facadeOnly true for sealed buildings and standalone backed bays. This closes the ordinary building entrance. Use room shallow for side walls, ceiling, framing and furniture silhouettes or backdrop for a shorter recess. Use real playable interiors for enterable buildings. They keep the actual room and its collisions even if a shallow room was requested. Standalone bays placed in playable walls should stay unbacked. Use interior.windows to position openings and window to style them. Check the full height and width against the avatar roster.

Use treatment auto, none, linen, sheer, lace, velvet, draped, blackout, cafe, torn, noren, roman, venetian, vertical, wooden, roller, bamboo, industrial, security or damaged. Open ranges from 0 to 1. Angle is in degrees from -85 to 85. Optional side left or right changes the draw. Use a three-byte RGB color for fabric. Enable planter on a bay or planters on a building. Weathered adds edge patina. Use house, bedroom, office, bar, hotel, shop, bakery or laboratory as room cues. Use custom Blender furnishings when the reference needs detail beyond the display vignette.

Finish accepts clear, reflective, tinted, frosted, dirty, antique, stained, wired, cracked, broken, dusty, condensation, rain or patterned. Frosting and damage are visual approximations. A broken finish still blocks passage. Use time night or mood night for a night build. Explicit lit overrides the seeded light selection. Keep the same seed for comparisons. Inspect light limits, alpha sorting, clipping, shadow cost and transparency on device. The optional Motion module uses curtainMotion true for sheer panels or parts marked CurtainMotion. Avoid moving merged groups spanning unrelated openings.

Use high for full detail, medium for fewer folds and backdrops, low or slop for flat surfaces. For auto infer the intended detail from images and context. Distance tiers are chosen at build time. Keep far false on a showcase bay when the camera is distant.

```sh
python scripts/windows.py dormer study.glb --facade-only --fanlight fan --treatment venetian --finish clear
```
