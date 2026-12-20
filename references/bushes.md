# Shrubs, topiary and garden borders

Study the supplied silhouettes at player height. Search the Desktop Map Vault for "bush", "hedge" and the species, then inspect Depth Studies/Shrub gallery.png. Choose the closest branch habit, leaf size and density. Treat a clipped sphere differently from a naturally spreading shrub. Reference photos are for comparison only.

Use these instances in a world brief.

```json
[
  {"id":"Box","kind":"topiary","x":-9,"z":5,"height":2.2,"seed":13},
  {"id":"Bush","kind":"bush","species":"juniper","x":9,"z":5,"density":1.1},
  {"id":"Border","kind":"hedge","x":0,"z":0,"width":1.65,"height":2.4,"path":[[-12,0],[12,0],[12,6]],"gaps":[[8,16]],"solid":false}
]
```

Use bush or shrub with species woodland, broadleaf, conifer, boxwood, juniper, wild, rose, flowering, azalea, hydrangea, berry, tropical, desert, autumn, snow, dead, thorn, overgrown, fantasy or corrupted. Topiary and hedge default to boxwood. Use dead only on individual plants. Select species explicitly to override biome, season, theme and mood. For mixed planting, use scatter with kinds and options, several seed variants and ground buffers. For an entrance, try a garden story group. Never move a protected hero asset to repair a scatter.

Hedge path coordinates are local X,Z pairs before rotation and scale. Use length for a line or radius for a ring. Sample curves as polylines. Trace each maze wall separately. Gaps use start and end distances along the run, including bends. Leave margin for leaf tips and the widest playable character. Segments follow sampled terrain and use separate rotated proxies. Break sharp steps into independent runs. Use solid only for intentional barriers. Check actual ground, doors, sight routes and path clearance from player height. Avoid blanket scatter over roads.

High uses folded cutout sprays, woody forks, shaded infill and species-specific tips. Use hero true selectively. Medium reduces sprays and branches. Far reduces further, low and slop simplify the silhouette. Test the shape at a grazing angle and from overhead. Reject hollow centres, a visible rectangle behind the leaves, exposed seams, repeats, floating roots and obstructed objectives. Review alphaTriangles in the performance report. It measures geometry using transparency. Measure screen overdraw and frame cost in Studio on the target device.

The builder reads indexed Bushes/Textures atlases and can regenerate them offline. For direct GLB reuse use the adjacent JSON sidecar. Rebuild hedges from their recipe when fitting terrain. For a new species change the branching, silhouette and atlas together.
