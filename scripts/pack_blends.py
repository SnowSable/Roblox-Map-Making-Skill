"""Repack generated sources in a distribution copy. Never point this at the working vault."""

import bpy, sys
from pathlib import Path

root = Path(sys.argv[-1]).resolve()
if (
    not bpy.app.background
    or "--disable-autoexec" not in sys.argv
    or not (root / ".distribution-stage").exists()
):
    raise ValueError("requires a fresh distribution stage")
files = list(root.rglob("*.blend"))
for p in files:
    bpy.ops.wm.open_mainfile(filepath=str(p), load_ui=False, use_scripts=False)
    if bpy.data.libraries or bpy.data.texts:
        raise ValueError("review linked or scripted source " + str(p))
    bpy.context.preferences.filepaths.save_version = 0
    for s in bpy.data.scenes:
        s.render.filepath = "//renders/"
        s.render.use_stamp = False
    for im in bpy.data.images:
        if im.source == "FILE":
            if not im.packed_file:
                raise ValueError("unpacked " + p.name + " " + im.name)
            im.filepath = "//textures/" + Path(im.name).name
            for pack in im.packed_files:
                pack.filepath = im.filepath
    bpy.ops.wm.save_as_mainfile(filepath=str(p), relative_remap=False, compress=True)
for p in files:
    bpy.ops.wm.open_mainfile(filepath=str(p), load_ui=False, use_scripts=False)
    assert any(o.type == "MESH" for o in bpy.context.scene.objects), p
    assert not any(i.source == "FILE" and not i.packed_file for i in bpy.data.images), p
    assert not any(
        Path(s).is_absolute() and not s.startswith("//")
        for s in bpy.utils.blend_paths(absolute=False, packed=True)
    ), p
print("REOPENED", len(files), "BLENDS")
