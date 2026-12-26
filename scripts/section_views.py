"""Run from backgrounds only. Render directly from serialized GLB. No user file is opened."""
from pathlib import Path
import bpy,json,math,sys
from mathutils import Vector
if not bpy.app.background or '--factory-startup' not in sys.argv:raise RuntimeError('Run in a fresh background process')
def vec(p):return Vector((p[0],-p[2],p[1]))
def shoot(d):
    spec=json.loads((d/'Design.json').read_bytes())
    high=spec['quality'] in ('high','studhigh') or bool(spec.get('blindProof'))
    dest=d/'Views'
    dest.mkdir(exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    bpy.ops.import_scene.gltf(filepath=str(d/'World.glb'))
    scene.world=bpy.data.worlds.new('Sky')
    scene.world.use_nodes=True
    bg=scene.world.node_tree.nodes.get('Background')
    scene.render.engine='CYCLES'
    scene.cycles.samples=4 if high else 1
    scene.cycles.use_denoising=True
    scene.cycles.max_bounces=2
    scene.cycles.transparent_max_bounces=12
    scene.render.resolution_percentage=100
    scene.render.resolution_x=832 if high else 416
    scene.render.resolution_y=468 if high else 234
    scene.render.image_settings.file_format='PNG'
    bpy.ops.object.light_add(type='SUN')
    sun=bpy.context.object
    sun.data.angle=.15
    bpy.ops.object.camera_add()
    cam=scene.camera=bpy.context.object
    cam.data.sensor_fit='HORIZONTAL'
    scene.view_settings.exposure=.38
    clay=bpy.data.materials.new('Clay')
    clay.diffuse_color=(.65,.67,.69,1)
    light_path=d/'Lighting.json'
    lighting=json.loads(light_path.read_bytes()) if light_path.exists() else {}
    fills=[]
    # Interior fill belongs to the room and faces the threshold. Do not move it with the camera.
    for item in spec.get('operations',[]):
        if item['type']!='room' or not lighting.get('thresholdFill'):continue
        x,y,z=item.get('at',[0,0,0])
        w=item.get('params',{}).get('d',14)*.5
        a=math.radians(item.get('yaw',0))
        for off in (w-2.8,w+2.2):
            bpy.ops.object.light_add(type='POINT',location=vec([x+math.sin(a)*off,y+6.4,z+math.cos(a)*off]))
            bulb=bpy.context.object.data
            bulb.color=(1,.69,.43)
            bulb.shadow_soft_size=1.35
            fills.append(bulb)
    review=spec.get('inspection',{})
    if review.get('ao') is not None:
        # Read the imported glTF occlusion socket. Cycles ignores this socket by default.
        for mat in bpy.data.materials:
            if not mat.node_tree:continue
            nodes=mat.node_tree.nodes
            link=mat.node_tree.links.new
            src=next((n.inputs['Occlusion'] for n in nodes if 'Occlusion' in n.inputs and n.inputs['Occlusion'].is_linked),None)
            bs=next((n for n in nodes if n.type=='BSDF_PRINCIPLED'),None)
            ao=src.links[0].from_socket if src is not None else next((n.outputs['Red'] for n in nodes if n.type=='SEPARATE_COLOR' and any(l.to_socket.name=='Roughness' for l in n.outputs['Green'].links)),None)
            if ao is None or not bs:continue
            color=bs.inputs['Base Color']
            blend=nodes.new('ShaderNodeMixRGB')
            blend.blend_type='MULTIPLY'
            blend.inputs[0].default_value=review['ao']
            if color.is_linked:link(color.links[0].from_socket,blend.inputs[1])
            else:blend.inputs[1].default_value=color.default_value
            link(ao,blend.inputs[2])
            if review.get('passes')==2:
                repeat=nodes.new('ShaderNodeMixRGB')
                repeat.blend_type='MULTIPLY'
                repeat.inputs[0].default_value=1
                link(blend.outputs[0],repeat.inputs[1])
                link(ao,repeat.inputs[2])
                blend=repeat
            link(blend.outputs[0],color)
            print('AO socket',mat.name,flush=True)
    if review.get('lantern'):
        bpy.ops.object.light_add(type='POINT',location=vec(review['lantern']))
        lamp=bpy.context.object
        lamp.data.color=(1,.53,.2)
        lamp.data.energy=85
        for material in bpy.data.materials:
            if 'LanternPaper' in material.name and material.node_tree:
                for node in material.node_tree.nodes:
                    if node.type=='BSDF_PRINCIPLED':
                        node.inputs['Emission Color'].default_value=(1,.5,.14,1)
                        node.inputs['Emission Strength'].default_value=2.3
    if review.get('cards'):
        for p in review['cards']:
            for j,tone in enumerate((.18,.8)):
                bpy.ops.mesh.primitive_cube_add(size=1,location=vec([p[0]+j*.78,p[1],p[2]]))
                card=bpy.context.object
                card.scale=(.72,.05,.72)
                paint=bpy.data.materials.new('Grey' if j==0 else 'White')
                paint.use_nodes=True
                bs=paint.node_tree.nodes.get('Principled BSDF')
                bs.inputs['Base Color'].default_value=(tone,tone,tone,1)
                bs.inputs['Roughness'].default_value=1
                card.data.materials.append(paint)
    if (d/'Pockets.json').exists():
        for e in json.loads((d/'Pockets.json').read_bytes())['effects']:
            a=vec(e['at'])
            if e['kind']=='shaft':
                b=vec(e['end'])
                bpy.ops.mesh.primitive_cone_add(vertices=16,radius1=.4,radius2=.22,depth=(b-a).length,location=(a+b)/2)
                bpy.context.object.rotation_euler=(b-a).to_track_quat('Z','Y').to_euler()
            else:
                bpy.ops.mesh.primitive_uv_sphere_add(segments=16,ring_count=8,radius=e['radius'],location=a)
                bpy.context.object.scale.z=.32
            volume=bpy.data.materials.new('Local scatter')
            volume.use_nodes=True
            tree=volume.node_tree
            tree.nodes.clear()
            fog=tree.nodes.new('ShaderNodeVolumePrincipled')
            coords=tree.nodes.new('ShaderNodeTexCoord')
            dist=tree.nodes.new('ShaderNodeVectorMath')
            dist.operation='DISTANCE'
            dist.inputs[1].default_value=(.5,.5,.5)
            tree.links.new(coords.outputs['Generated'],dist.inputs[0])
            fade=tree.nodes.new('ShaderNodeMapRange')
            fade.inputs[1].default_value=.08
            fade.inputs[2].default_value=.53
            fade.inputs[3].default_value=.14
            fade.inputs[4].default_value=0
            tree.links.new(dist.outputs['Value'],fade.inputs[0])
            tree.links.new(fade.outputs[0],fog.inputs['Density'])
            tree.links.new(fade.outputs[0],fog.inputs['Emission Strength'])
            fog.inputs['Emission Strength'].default_value=.48 if e['kind']=='shaft' else .33
            fog.inputs['Emission Color'].default_value=(.95,.9,.81,1)
            tree.links.new(fog.outputs[0],tree.nodes.new('ShaderNodeOutputMaterial').inputs['Volume'])
            bpy.context.object.data.materials.append(volume)
    tracks=[]
    if spec.get('blindProof'):
        high=True
        scene.cycles.samples=2
        scene.render.resolution_percentage=80
    extra=['east','west'] if spec.get('raking') else []
    if review:
        scene.render.resolution_percentage=100
        scene.render.resolution_x,scene.render.resolution_y=review.get('display',[832,468])
        scene.cycles.samples=review.get('samples',4)
        scene.view_settings.exposure=review.get('exposure',.38)
    for mood in review.get('moods',(['neutral','clay','target']+extra if high else ['neutral'])):
        if spec.get('blindProof') and mood!='neutral':continue
        scene.view_layers[0].material_override=clay if mood=='clay' else None
        warm=mood=='target'
        bg.inputs[0].default_value=(.48,.68,1,1) if warm else (.66,.79,.96,1)
        bg.inputs[1].default_value=.76 if warm else 1
        sun.data.energy=4.1 if warm else 2.5
        sun.data.color=(1,.72,.47) if warm else (1,.95,.89)
        sun.rotation_euler=(1.05 if warm else .72,0,-.72)
        if mood in extra:
            sun.rotation_euler=(1.24,0,(1 if mood=='east' else -1)*1.18)
            bg.inputs[1].default_value=.55
        for bulb in fills:bulb.energy=410 if warm else 0
        if mood=='clay' and lighting.get('sideClay'):
            bg.inputs[1].default_value=.37
            sun.data.energy=4.2
            sun.rotation_euler=(1.01,0,-.94)
            clay.diffuse_color=(.35,.35,.35,1)
            if lighting.get('reverseKey'):
                bg.inputs[1].default_value=.22
                sun.data.energy=6.8
                sun.rotation_euler=(1.15,0,1.15)
        for view in spec['views']:
            if (not high and not review and view['name'] not in ('Approach','Reverse')) or (mood!='neutral' and view['name'] in ('Overview','Underside')):continue
            cam.location=vec(view['eye'])
            cam.rotation_euler=(vec(view['target'])-cam.location).to_track_quat('-Z','Y').to_euler()
            cam.data.angle=math.radians(view['fov'])
            out=dest/(view['name']+'-'+mood+'.png')
            scene.render.filepath=str(out)
            bpy.ops.render.render(write_still=True)
            tracks.append(dict(view,mood=mood,file=out.name,exposure=scene.view_settings.exposure,
                transform=scene.view_settings.view_transform,look=scene.view_settings.look,
                dimensions=[int(x*scene.render.resolution_percentage/100) for x in (scene.render.resolution_x,scene.render.resolution_y)],
                sun=list(sun.rotation_euler),energy=sun.data.energy,sky=list(bg.inputs[0].default_value),
                skyStrength=bg.inputs[1].default_value,samples=scene.cycles.samples))
    (dest/'Cameras.json').write_text(json.dumps(tracks,indent=1))
for f in sys.argv[sys.argv.index('--')+1:]:shoot(Path(f).resolve())
