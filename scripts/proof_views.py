"""Run under background Blender. Fixed camera passes separate mass, finish and lighting."""
import bpy,math,json,sys,argparse
from mathutils import Vector
from pathlib import Path
if not bpy.app.background or '--factory-startup' not in sys.argv:raise RuntimeError('Use --background --factory-startup')
p=argparse.ArgumentParser()
p.add_argument('root',type=Path)
p.add_argument('sites',nargs='+')
p.add_argument('--width',type=int,default=800)
p.add_argument('--samples',type=int,default=3)
p.add_argument('--views',default='')
p.add_argument('--passes',default='neutral,clay,target')
a=p.parse_args(sys.argv[sys.argv.index('--')+1:])
def pos(pt):return Vector((pt[0],-pt[2],pt[1]))
def render(site):
    root=a.root/site
    d=root/'Build/pass_00'
    scene_file=d/'World.glb'
    manifest=json.loads((d/'manifest.json').read_text('utf8'))
    out=root/'Proof'
    out.mkdir(exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(scene_file),merge_vertices=False)
    scene=bpy.context.scene
    scene.render.engine='CYCLES'
    scene.cycles.samples=a.samples
    scene.cycles.use_denoising=True
    scene.cycles.max_bounces=2
    scene.cycles.transparent_max_bounces=12
    scene.view_settings.view_transform='AgX'
    scene.render.image_settings.file_format='PNG'
    scene.render.resolution_percentage=100
    scene.world=bpy.data.worlds.new('Day')
    scene.world.use_nodes=True
    bg=scene.world.node_tree.nodes.get('Background')
    bpy.ops.object.light_add(type='SUN')
    sun=bpy.context.object
    bpy.ops.object.camera_add()
    cam=scene.camera=bpy.context.object
    cam.data.clip_end=4000
    cam.data.sensor_fit='HORIZONTAL'
    clay=bpy.data.materials.new('Matte')
    clay.diffuse_color=(.57,.56,.54,1)
    sky=manifest['lighting']
    for lamp in sky.get('localLights',[]):
        bpy.ops.object.light_add(type="POINT",location=pos(lamp['at']))
        light=bpy.context.object.data
        light.energy=lamp['power']
        light.color=lamp['color']
        light.shadow_soft_size=lamp['radius']
    for name in a.passes.split(','):
        neutral=name!='target'
        bpy.context.view_layer.material_override=clay if name=='clay' else None
        sun.data.energy=3.5 if neutral else sky.get('sun',3)
        sun.data.color=(1,.96,.91) if neutral else sky.get('sunColor',[1,.89,.73])
        sun.data.angle=math.radians(5 if neutral else sky.get('softness',7))
        az,alt=(217,39) if neutral else (sky.get('azimuth',150),sky.get('altitude',25))
        sun.rotation_euler=(math.radians(90-alt),0,math.radians(az))
        bg.inputs[0].default_value=(.57,.71,.94,1) if neutral else (*sky['sky'],1)
        bg.inputs[1].default_value=.88 if neutral else sky['ambient']
        if not neutral and sky.get('fogDensity'):
            bpy.ops.mesh.primitive_cube_add(size=580)
            box=bpy.context.object
            mist=bpy.data.materials.new('Sea haze')
            box.data.materials.append(mist)
            mist.use_nodes=True
            nodes=mist.node_tree
            nodes.nodes.remove(nodes.nodes.get('Principled BSDF'))
            fog=nodes.nodes.new('ShaderNodeVolumeScatter')
            fog.inputs['Density'].default_value=sky['fogDensity']
            nodes.links.new(fog.outputs[0],nodes.nodes.get('Material Output').inputs['Volume'])
        for i,v in enumerate(manifest['views']):
            if a.views and v['id'] not in a.views.split(','):continue
            if not a.views and name!='neutral' and i>0:continue
            if not v['id'].replace('-','').replace('_','').isalnum():raise ValueError('camera name')
            cam.location=pos(v['eye'])
            cam.rotation_euler=(pos(v['target'])-cam.location).to_track_quat('-Z','Y').to_euler()
            cam.data.lens=cam.data.sensor_width/(2*math.tan(math.radians(v.get('fov',60))/2))
            scene.render.resolution_x=a.width
            scene.render.resolution_y=round(a.width/v.get('aspect',16/9))
            scene.render.filepath=str((out/(v['id']+'-'+name+'.png')).resolve())
            bpy.ops.render.render(write_still=True)
for s in a.sites:render(s)

