# Stylized natural foliage

For trees with visible twigs, individual leaves, or loose flowers, use [botanical.py](../scripts/botanical.py) and the adjacent `kit_geometry.py`. Start with one at player scale. The generator builds tapered wood, folded sprays and original cutout textures. There are no opaque balls inside these crowns. Keep stem and leaves on a common transform. Use this approach where the concept calls for distinct leaves. For intentional round, faceted or stud crowns see [style selection](world.md). If the cutout texture is lost on import, repair the material before placing copies.

## Choose by the reference

| Preset | Appearance and starting use |
|---|---|
| `golden` | Slender leader, outward then rising branches, amber leaves and negative space. Aim side light through the canopy and preserve the twig silhouette. |
| `garden` | A thicker trunk splits into two high arms supporting broad overlapping green leaves. Use in front yards or as a pair framing a lawn. |
| `pine` | A slim central leader with tapered branches, layered needle sprays, drooping low limbs and an upright tip. |
| `woodland` | Tall trunk with uneven lateral branches and air between tiers. Mix several seeds, scales and heights in irregular groups. Keep clearings and gaps for the sky. |
| `sakura` | Youthful, angled trunk, dark divergent forks and sparse pink sprays. Keep the visible framework readable and use cool shadows behind the pale tips. |
| `orchard` | Thick root collar, heavy spreading limbs and a fuller pale pink canopy. Place staggered rows around a walk, alternating lean and spacing. Add small drifts of fallen petals only where they would collect. |
| `flowers` | A foreground twig with seven flowers, five individually cupped and notched petals per bloom, rose centers, fine filaments, gold tips and buds. Attach the stem to an existing branch near a close camera. |
| `meadow` | Bright, slender green blades with dark bases, sunny yellow-green patches and a shared lean, suitable for open hills. |
| `tuft` | Olive blades in dense, irregular fans, alternating upright spears with bent outer blades. Use in shaded ground, woodland edges or a close shot. |

```powershell
python scripts/botanical.py pine build/Pine.glb --height 34 --seed 5
python scripts/botanical.py golden build/Autumn.glb --height 29 --seed 7 --textures
python scripts/botanical.py garden build/Garden.glb --height 17 --seed 11
python scripts/botanical.py woodland build/Wood.glb --height 30 --seed 25 --far
python scripts/botanical.py sakura build/Spring.glb --height 19 --density 0.85
python scripts/botanical.py orchard build/OldCherry.glb --height 23 --textures
python scripts/botanical.py flowers build/Blossoms.glb --height 0.65
python scripts/botanical.py meadow build/Field.glb --width 12 --height 1.27 --density 1.4 --wind 18 --origin 0 0
python scripts/botanical.py tuft build/Shade.glb --width 12 --height 1.27 --density 1.4
```

All geometry uses studs, Y up. The tree pivot is at the soil line. The buried tips are intentional. Height targets the top of the tree's card bounds, defaults to 24 for trees and 1 for grass, and is a size multiplier for the flower twig. Density (0.15–2) controls the spray or blade count. Use the same seed to reproduce a shape with the same settings. `--far` reduces detail on trees and grass. For the foreground flower twig, omit density and distance flags. Tree GLBs embed wood and leaf PNGs. `--textures` additionally saves them as separate files for material repair.

## Check materials in the target

- Keep wood opaque. The canopy uses a cutout mask and two-sided folded cards. Check that leaf edges, undersides and gaps survive import. If rectangles appear, reconnect the matching `_Foliage.png` as a transparent color map, verify its alpha and enable both faces on the leaf mesh. Keep the bark texture separate. Inspect shadow cost and sort artifacts in a cluster.
- Use simple trunk collision where needed. Disable collision and unnecessary touch events on foliage, flowers and grass. Inspect two or more crown rotations and the shaded side. Keep large branches attached and do not bury a fork under the whole canopy. Use translucent-looking rims through lighting and lighter leaf tips. Avoid using a real light per flower.
- Preserve the footprint around roots and the upper crown separately. Use a clear route under low limbs even when leaves have collision disabled. The small bushy forked tree may need to sit farther from a door than the taller open woodland tree.

## Grass that follows the ground

Build visible blades over a subtler matching ground color. At player height, retain a few bent blades crossing the silhouette. Wind is a static lean in degrees from +X toward +Z. Use similar directions across adjoining tiles. `--origin X Z` samples the color field at the tile's intended world centre. Geometry remains local, so place the tile at those coordinates exactly once. Vary the seed per tile. Allow for blade and tuft overhang at edges.

For actual terrain, use the generator from a project script with the skill's scripts folder on the import path. Pass a function returning ground Y relative to the tile pivot or `None` to omit a blade. Derive the mask from the same path splines, water and foundation boundaries used to build the map. Leave clearance for leaning tips. This example creates a sloped bank with a gap down the middle.

```python
from botanical import grass
def sample(x, z):
    if abs(x - 12) < 3.4:
        return None
    return (z - 8) * 0.08

patch = grass("meadow", seed=43, height=0.9, density=1, far=False,
              width=12, wind=24, origin=(12, 8), surface=sample)
with open("bank.glb", "xb") as f:
    f.write(patch.glb())
```

The CLI alone generates blades on a level base. The denser examples above cost 15,120 and 19,150 triangles respectively. A default 12×12 near tile costs 10,800 triangles for meadow and 13,680 for tuft. Reserve dense geometric grass for the near camera. At middle distance use `--far` with fewer and wider blades. In High and Stud High keep actual raised clumps to the horizon. Use [grass domains](production.md) for world builds. Ground color alone never counts as coverage. Large patches are split into mesh groups, which does not reduce the total. Recount after scattering and test on the target device. Preview close to the surface using a dark temporary ground plane.

```powershell
blender -b --factory-startup --python-exit-code 1 --python scripts/preview_kit.py -- build/grass-review build/Field.glb --grass-ground --zoom 2.8 --angles 175 --elevation 23
```

Use [Bushes and hedges](bushes.md) for low branching plants, borders and clipped forms.
