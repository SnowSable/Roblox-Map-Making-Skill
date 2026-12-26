"""Render a continuous eye-height path from the actual exported study in background Blender."""
import sys,math,json,bisect
from pathlib import Path
import bpy
from mathutils import Vector
def point(v):return Vector((v[0],-v[2],v[1]))
def shoot(folder):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    track=max((a for a in json.loads((folder/'alignment.json').read_bytes()) if not a['rail']),key=lambda a:a['length'])
    rows=track['rows']
    distances=[r[0] for r in rows]
    def pos(s):
        i=min(len(rows)-1,max(1,bisect.bisect_right(distances,s)))
        t=(s-distances[i-1])/(distances[i]-distances[i-1])
        return point(rows[i-1][2]).lerp(point(rows[i][2]),t)
    bpy.ops.import_scene.gltf(filepath=str(folder/'Sections.glb'))
    scene.world=bpy.data.worlds.new('Outdoor')
    scene.world.use_nodes=True
    bg=scene.world.node_tree.nodes.get('Background')
    bg.inputs[0].default_value=(.54,.72,.94,1)
    bg.inputs[1].default_value=.97
    bpy.ops.object.light_add(type='SUN',rotation=(.82,0,-.67))
    bpy.context.object.data.energy=3.15
    bpy.context.object.data.angle=.14
    bpy.ops.object.camera_add()
    cam=scene.camera=bpy.context.object
    cam.data.angle=math.radians(88)
    cam.rotation_mode='QUATERNION'
    scene.render.engine='CYCLES'
    scene.cycles.samples=2
    scene.cycles.use_denoising=True
    scene.cycles.max_bounces=1
    scene.render.use_persistent_data=True
    scene.render.resolution_percentage=100
    scene.render.resolution_x=640
    scene.render.resolution_y=360
    scene.render.fps=24
    if hasattr(scene.render.image_settings,'media_type'):scene.render.image_settings.media_type='VIDEO'
    scene.render.image_settings.file_format='FFMPEG'
    scene.render.ffmpeg.format='MPEG4'
    scene.render.ffmpeg.codec='H264'
    scene.render.ffmpeg.constant_rate_factor='HIGH'
    scene.render.filepath=str(folder/'Walk.mp4')
    scene.frame_end=max(96,math.ceil(track['length']/16*24))
    for frame in range(1,scene.frame_end+1):
        s=track['length']*(frame-1)/(scene.frame_end-1)
        p=pos(s)
        direction=(pos(s+4.4)-pos(s-1.5)).normalized()
        cam.location=p+Vector((0,0,5.2))
        cam.rotation_quaternion=(direction-Vector((0,0,.22))).to_track_quat('-Z','Y')
        cam.keyframe_insert(data_path='location',frame=frame)
        cam.keyframe_insert(data_path='rotation_quaternion',frame=frame)
    bpy.ops.render.render(animation=True)
if not bpy.app.background or '--factory-startup' not in sys.argv:raise RuntimeError('Use a clean background Blender')
for folder in sys.argv[sys.argv.index('--')+1:]:shoot(Path(folder).resolve())


