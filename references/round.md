# Circular geometry in Blender

Use [round_mesh.py](../scripts/round_mesh.py) for round medallions, window surrounds, columns, pipes, rims, wells and circular platforms. Work from the skill root in a separate background process. Run Blender directly, using its installed path if needed. Use a fresh output stem for each asset. Example commands in PowerShell follow.

```powershell
$blender = "blender"
& $blender -b --factory-startup --python-exit-code 1 --python scripts/round_mesh.py -- circle build/Disc --radius 6
& $blender -b --factory-startup --python-exit-code 1 --python scripts/round_mesh.py -- cylinder build/Pillar --radius 2 --height 14
& $blender -b --factory-startup --python-exit-code 1 --python scripts/round_mesh.py -- ring build/Rim --radius 6 --inner 5.6
& $blender -b --factory-startup --python-exit-code 1 --python scripts/round_mesh.py -- tube build/Well --radius 6 --inner 5.2 --height 3 --error 0.001
```

Each command writes an editable .blend and a Y-up .glb. The mesh is centered at X=Y=0 in Blender, with its base at Z=0. The axis becomes +Y in the GLB. Use `circle` for a filled planar disc or `ring` for a planar band with an open center. Use `cylinder` or `tube` for actual thickness. Use half the specified diameter as radius. For a vertical circular window rotate the complete assembly 90° around a horizontal axis. A ring does not cut the host wall. Cut the wall opening to match and preserve the passage in collision.

- All vertices on a rim are sampled at equal angular intervals on one mathematical circle. A finite exported polygon has straight edges. At radius R and n segments the maximum inward deviation is `R × (1 − cos(π/n))`. The builder uses at least 64 segments by default, rounds up to a multiple of four for exact cardinal extents and targets at most 0.002 studs of chord deviation. Tighten `--error` for extreme close-ups. Check projected silhouette at the closest gameplay camera.
- For stacked bands or joined modules, match axis, center, radii, angular phase and `--segments`. Choose a multiple of four meeting the largest radius's tolerance. Do not stretch a circular mesh with unequal transverse scale. Transform the entire assembly once. Smooth only walls, preserving the crisp planar caps. Avoid overlapping a coplanar disc and cap.
- The builder checks dimensions, winding and closed edges on solids and reports measured vertex deviation, chord deviation and triangles. A 19,500 triangle planning ceiling is used per generated mesh. Inspect the top view orthographically to distinguish a real ellipse from perspective foreshortening. Match the view to the object's axis. Confirm the exported height, diameter, central hole, collision and cap shading after import. For a walk-through ring or tube, use several simple colliders around the perimeter so the opening remains usable.
- When composing directly in Blender Python, import `build(kind, radius, height, inner, error, segments=None)` from the script. It returns the new object and measurements in the current collection. The CLI's scene reset is separate and requires factory startup in background mode.
