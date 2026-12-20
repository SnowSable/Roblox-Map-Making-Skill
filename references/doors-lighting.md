# Doors, gates and architectural lighting

Start with the user's concept and quality. Inspect **Doors and lighting** in Desktop/Map Vault. Match opening shape, hinge side, glazing, construction, hardware, lighting direction and weathering. Choose the mechanism from the room's purpose. A barred sliding cell front needs a free pocket. A shop needs display glass and a recognizable pull. Leave a spawn exit open unless the brief calls for a working door.

## Choose a doorway

These are standalone entries for the world's `instances` list. Sizes are in studs. Use unique IDs. Local front faces negative Z. Place the bottom of the opening at floor level. Standalone widths and heights describe the opening before moving parts. Include extra space for the casing, track or fanlight.

```json
[
  {"kind":"entrance","id":"House","x":0,"z":0,"design":"arched","surround":true,"finish":"walnut","handle":"ring"},
  {"kind":"door","id":"Plant","x":18,"z":0,"design":"vented","finish":"steel","handle":"lever","wear":0.22},
  {"kind":"cellDoor","id":"Intake","x":30,"z":0,"design":"service","number":"C09","locked":true,"key":"staff"},
  {"kind":"gate","id":"Yard","x":48,"z":0,"design":"compound","width":13,"height":10,"double":true}
]
```

- Domestic and commercial designs include panel, fourPanel, hotel, geometric, diagonal, minimal, horizontal, modernGlass, vertical, premium, cottage, french, double, arched, barn, medieval, gothic, shoji, fantasy and shop.
- Metal and service designs include steel, vented, utility, fire, hospital, security, warehouse, lab, blast, bunker and roller.
- Custody designs include cell, observation, service, barred, slidingCell, cellFront, corridor and containment. Gate designs include compound, perimeter, doubleGate, gardenGate, ironGate and slidingGate.
- Finish choices are oak, walnut, mahogany, pine, paint, weathered, ebony, steel, blue, galvanized, iron, bronze and white. Set `wear` between 0 and 1 for edge wear on high. A `color` RGB triplet uses 0–255. Choose knob, lever, pull, ring, bar, reader or none for `handle`. Set `number` for an identification plate of up to eight characters.
- Set `motion` to swing, pivot, slide, lift, roll, fold, sealed or open. Sealed leaves stay fixed. Open omits the leaves. Use `hinge` left or right for single leaves, `double` for a pair, `angle` for swing, `seconds` for travel and `autoClose` for a delay in seconds. Use roll for stacked moving slats. The roller preset defaults to a lifting shutter.
- For an arched entry reserve the semicircle above a horizontal pair of leaves. Keep the fanlight and masonry fixed. Inspect arch joints at the spring line, inside and outside. Use `transom` and `surround` on freestanding doors with headroom. Treat the example surround as a component and fill surrounding wall space when integrating it in a facade.

## Fit the building

Use one assembly per opening. For a wall use `{"kind":"wall","id":"Kitchen","x":0,"z":0,"width":18,"height":11,"door":"open","opening":[6,9],"entry":{"design":"fourPanel","motion":"swing","finish":"oak"}}`. For a building use `entry` on its front opening or use `doorways` keyed by ground-level portal ID within the building instance for planned interiors. Example value for doorways is `{"StoreRoom":{"design":"steel","motion":"swing","locked":true}}`. Inspect the actual portal IDs in interior-plan.json. A closed facade defaults to a fixed door. Existing rectangular portals take fitted leaves without an extra surround.

Use `{"kind":"prisonCorridor","id":"WingA","x":0,"z":0,"cells":3,"first":101,"paired":true,"aisle":12,"pitch":11.6,"locked":true}` for repeated cell fronts, partitions and lights. Cells counts each side. Supply floors, ceilings, furnishings, yard access and route design for the project. For an independent sliding security gate use `kind` prisonGate. The service hatch is a visual detail. The standard collision proxy spans each leaf, including open bars. Decide gameplay sight, projectile and interaction rules separately.

## Choose a fixture

```json
[
  {"kind":"paperRow","id":"Eaves","x":0,"z":0,"y":9,"mounted":true,"count":5,"spacing":2.6,"art":"red","lettering":"祭","nightOnly":true},
  {"kind":"fixture","fixture":"sakuraPaper","id":"Blossom","x":11,"z":0,"y":8,"mounted":true},
  {"kind":"andon","id":"Screen","x":15,"z":0,"kelvin":2400},
  {"kind":"pagodaLamp","id":"Garden","x":20,"z":0,"brightness":1.25}
]
```

Generic lamp, lantern and fixture follow Japanese theme cues. Prefer an explicit type when the images specify a region, period or mounting. Keep other traditions distinct. Use original motifs or lettering approved for the location.

- Japanese lights include chochin, redPaper, sakuraPaper, festival, paperRow, andon, pagodaLamp and stoneGarden. Use ivory, amber, blossom or red for `art`. Use up to six vertical characters for `lettering` with a local CJK font. Check the glyphs and meaning. Paper rows take 1–30 lamps. Use at least 2 studs between centers. For hanging fixtures use the desired bottom height, set mounted true and align the cord top at 3.44 local studs or the row rail at 3.48 with a beam. Provide real supports.
- Other choices include oil, victorian, gas, wallLantern, streetLamp, tripleLamp, candle, torch, chandelier, cage, prisonLight, pendant, flood, fluorescent, bollard, sconce, strip, beacon, shopLight, crystal and cursed. Check wall plate contact, fixture height, shadow and light spill. Use `sconces` on detailed building entrances and `lanternStyle`, `lanternArt` and `lettering` on shrine hanging mounts.
- Use `lit`, `kelvin` from 1500 to 9000, optional `lightColor` RGB from 0 to 1, `power` for Blender and `range`, `brightness`, `shadows`, `priority`, `nightOnly` and `flicker` for runtime tuning. Night and flicker use the client pool and affect light emission into the room. The art on the shade remains visible. Compare daylight and night lighting without blowing out the motif.
- High uses bevels, hardware, relief, ribbing and fine screens. Medium reduces edge detail. Low and slop simplify construction and paper artwork. Auto follows the brief. Preserve readable openings, pivots, contact and access in every mode. Distant objects and mobile profiles may simplify detail further.

## Export and test

Generate the world with scripts/world.py. Inspect manifest.json, MapData.luau and the travel report. There are 16 sampled poses per moving leaf against solid objects outside its owner. Check furniture inside the same building, simultaneous movements, doors at both endpoints and the full playable roster separately. A route through a closed door can still report as blocked. Test both states before signing off.

Keep GLB node names, scale and world origin intact. After import, run studio/WorldSetup.luau on the server with the generated data and its normal dependencies. For static lighting use `require(WorldSetup)(world,data,true)`. To pool nearby lights use `require(WorldSetup)(world,data,true,true)` and run `local stopLights = require(FixtureLighting)(world,data)` once per client. The pool reserves room for permanent lights. Only its two closest ranked slots may cast shadows.

For interactive doors run `local stopDoors = require(DoorController)(world,data,authorize,onState)` once on the server after setup. The optional authorize(player,id,metadata) must return true for allowed requests. It owns all key and lock decisions if supplied. Without it, locked or keyed doors deny requests. Team restrictions still apply. State callback arguments are id, progress, blocked and interaction anchor. Call the returned cleanup functions on map unload. Test prompts, access, obstruction, replication and pooling in Studio with actual players. Never merge moving leaves into the wall or frame.

## Rebuild the study collection

From the active skill directory use a fresh destination and run these commands in order.

```
python scripts/entrance_library.py studies
blender --background --factory-startup --python-exit-code 1 --python scripts/entrance_preview.py -- studies
```

The collection includes GLBs, Blender sources, notes, textures, recipes and three small scenes in five modes. Single models use frames 1, 24 and 66 for closed, open and closed when movable. Galleries are static. Original user references are kept separately in the vault. Use the recipe to rebuild through the world pipeline for live controls. Standalone GLBs contain geometry and materials.

