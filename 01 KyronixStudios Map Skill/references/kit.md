# Trees, shopfronts and window construction

Use the included geometry where its style fits. The presets are editable examples for a larger build. Match a supplied reference's proportions, silhouettes and palette before filling a scene. From the skill root, use Python 3.10+ and fresh paths inside the project. No downloads or asset IDs are needed.

```powershell
python scripts/map_kit.py oak build/Oak07.glb --height 26 --seed 7
python scripts/map_kit.py blossom build/Cherry12.glb --seed 12 --height 21
python scripts/map_kit.py pine build/RidgeFir.glb --height 34 --far
python scripts/map_kit.py shop build/Shop.rbxmx --bays 3 --floors 2
python scripts/map_kit.py town build/Town.glb --bays 5 --floors 3
python scripts/map_kit.py shoji build/Inn.glb --bays 3 --floors 2
```

All presets support `--far`. Use `--height` (2–500, default 24) and `--seed` for trees. Walls take odd bay counts 1–9 and 1–8 floors. Each run prints per-group triangle counts and a part count. The XML count uses 12 triangles per box as a planning estimate. Read actual performance in the target scene. The writer refuses to overwrite existing files.

## Trees use the botanical generator

The tree commands above use the [same botanical generator](nature.md) at every distance. `oak` uses the forked garden tree, `blossom` uses the open sakura and `pine` uses needle sprays. Both generators require the adjacent `kit_geometry.py`. Adjust foliage density via `botanical.py`. If mesh import is unavailable, preserve the fork structure and build small tapered leaf or needle sprays along twigs from available geometry. Keep gaps through the crown. When working close, blend visible wood intersections and check the roots from both sides of the slope.

## Build a façade from the voids

The wall kit faces local −Z. X runs along the street, Y is up. The front wall plane is Z=0, back Z=1. The origin is the doorway threshold. Each storey is 11 studs high and each bay 8 wide. The eave extends 0.3 beyond each end. The central ground opening is 5 wide by 8.25 high. A single-bay, single-storey wall is only an entrance. A façade is one wall, so finish the sides, roof, returns, floor and destination behind a playable doorway.

1. Mark the clear dimensions before laying masonry. Split wall spans at both jambs. Put a header above each opening and a lower panel only beneath windows. Carry cuts through decorations, back walls, liners and collision proxies. Check the aperture with a view from inside.
2. For windows, preserve an inside return. The kit puts the pane face 0.45 studs behind the wall, narrow bars between glass and street and a projecting sill below. Vary the inset to fit the thickness. In an arch, terminate the jambs at the spring line, fit radial stones and a fanlight along a shared curve, and fill the two corners above the curve. Check from a grazing angle for light leaks.
3. `shop` includes sloped fabric stripes, lighter transoms and an empty signboard. `town` uses shutter pairs and restrained ties. `shoji` uses a warm paper grid with projecting rafter ends. Match the module rhythm to actual room bounds. Extend the end posts around corners. Vary rooflines and shop widths as a group. Keep neighbouring eaves from cutting through one another.
4. Panes are opaque by design. For interiors, remove or replace `Pane`, keep the frame, build the visible depth, then add one glazing layer if needed. For dusk, light selected rooms in groups with dimmer panes above. Recheck the street after bloom. For a pass-through window, remove glass, bars and all blocking proxies in that opening.
5. In Studio, the XML version provides editable anchored Parts and separate collision for walls and panes. For GLB, use individual invisible boxes for the side piers and header so the door stays open. Disable collision on the decorative mesh, fabric, trim and leaves. Avoid a single enclosing hull around an opening. Use a modest trunk proxy where a solid tree matters.

## Inspect before repetition

Use a separate Blender process for any compatible GLB, with a unique output directory and distinct file stems. Substitute the Blender executable path when needed.

```powershell
blender -b --factory-startup --python-exit-code 1 --python scripts/preview_kit.py -- build/review build/Oak07.glb build/Inn.glb --angles -24 66 156 246 --pixels 640
```

This writes orthographic PNGs with neutral lighting. After checking the close-ups, look again at player height under the actual map lighting. In Studio verify up, facing, origin, scale against a 5-stud marker, vertex colors, foliage backfaces, shadows and collisions on one import before repeating it. Keep the components on one transform. Use the same test for a re-export. A Blender preview cannot establish Studio parity.
