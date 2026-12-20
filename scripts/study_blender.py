"""Pack standalone environment assets into editable Blender files."""

import bpy, sys
from pathlib import Path

for p in Path(sys.argv[-1]).glob("*.glb"):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.import_scene.gltf(filepath=str(p))
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(p.with_suffix(".blend")), compress=True)
