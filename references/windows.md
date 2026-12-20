# Architectural detail at player scale

Inspect a front, grazing corner, back, interior and roofline view. Fit primary masses and roof pitch first. Draw floor lines and clear openings. Build structural divisions, inset surfaces, frame returns, projecting trim and characteristic details. Omit features the target style simplifies.

```sh
uv run --no-project --with-requirements requirements.txt python scripts/windows.py arcade project/gallery.glb --bays 3 --glass clear
uv run --no-project --with-requirements requirements.txt python scripts/windows.py gable project/peak.glb --glass sky
uv run --no-project --with-requirements requirements.txt python scripts/windows.py dormer project/loft.glb --glass night
```

Arcade is an 11-stud repeat with deep reveals, radial bars, grid, molded pilasters and seat. Gable and dormer are 12-stud repeats with white arched framing and pitched trim. Set `--depth` for wall thickness, `--no-seat` for a clear sill or `--far` for simpler bays. Choose `--glass open` for a real view without a pane. Put a lit interior behind transparent glass. Replace the corresponding wall span, align jambs and collision and check from both sides.

In [the world builder](world.md), `kind: building` accepts `style` town, shop or shoji, odd `bays` from 1 to 9, 1–8 `floors`, `depth`, `roof` hip, gable, flat, dome, pagoda or spire, `rise`, `balcony`, `stairs`, `lit`, `planters` and RGB `wall`, `roofColor`, `wood`, `stone` and `accent`. Allow stair landing depth for the largest controller. Standard rear and side panels are solid. For openings split the walls and replace panels with actual bays, then replace the matching collision. Combine stepped wings, porches and roof breaks when the image needs them. Use bespoke Blender modules for an unfamiliar landmark.

Start a Japanese district from [shrine.json](shrine.json). Frame the approach with torii, woodBridge, stoneLantern and paperLantern. Use a zen gravel garden off the walk, pavilion, temple and pagoda with 1–7 tiers. Set opening and clearHeight for gates and temples, width and depth for halls, length and width for woodBridge. Check the interlocking bracket arms, tile caps, portico crest, trim, gridded shoji, veranda rails, column collars and lantern support. Keep the waterline below the deck. Choose mood twilight or evil to suit the brief. Use oniGate for one monstrous gate. The evil setting adds horns, fangs, heavy side supports, ember light and darker colors. Retain blossoms with `seasonal:false`. Keep the tallest character below the decorative edge.

Check grain on posts, continuous trim, stone joint scale and highlights under two light angles. Override per role with `"materials":{"Wall":"stucco","Roof":"slate","Pillar":"cedar","Molding":"band"}`. Additional finishes include lacquer, boards, ashlar, bronze, granite, brick, tiles, cobble, metal and fabric. The GLB combines vertex tints with neutral textures, OpenGL normals, tangents and packed ORM. Use separate roughness and metalness PNGs for Studio. Confirm orientation, tints, glass and lighting after import.

See [Roblox modular assembly](https://create.roblox.com/docs/tutorials/use-case-tutorials/modeling/assemble-modular-environments), [shared trim sheets](https://create.roblox.com/docs/resources/beyond-the-dark/building-architecture), [SurfaceAppearance](https://create.roblox.com/docs/reference/engine/classes/SurfaceAppearance) and [Japanese bracket construction](https://www.aisf.or.jp/~jaanus/deta/d/daibutsuyoukumimono.htm).

Use [Window depth and arched openings](window-depth.md) for the current generator, room backing and fitting rules.
