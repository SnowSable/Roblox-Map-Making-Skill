"""Headless Cycles swatch proof and portable channel browser.

blender --factory-startup --background --python-exit-code 1 --python scripts/finish_lab.py -- ../Finishes ../FinishLab
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
import time


FAMILIES = ("painted_steel","oak","sidewalk","canvas")
CHANNELS = ("color","normal","roughness","metalness","orm")


def stage(bank, out, samples, families, sweep=0):
    import bpy
    from mathutils import Vector
    if not bpy.app.background or "--factory-startup" not in sys.argv:
        raise RuntimeError("Use a separate --factory-startup --background process")
    scene = bpy.context.scene
    for object_ in list(scene.objects):
        bpy.data.objects.remove(object_,do_unlink=True)
    scene.render.engine = "CYCLES"
    scene.cycles.samples = samples
    scene.cycles.max_bounces = 3
    scene.cycles.use_denoising = True
    scene.cycles.seed = 67
    scene.render.resolution_percentage = 100
    scene.render.resolution_x,scene.render.resolution_y = 1184,608
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.use_persistent_data = True
    scene.view_settings.view_transform = 'AgX'
    scene.world.use_nodes = True
    background = scene.world.node_tree.nodes.get("Background")
    background.inputs[0].default_value = (.74,.82,.96,1)

    def aim(obj,target):
        obj.rotation_euler = (Vector(target)-obj.location).to_track_quat('-Z','Y').to_euler()
    def light(location,power,size):
        bpy.ops.object.light_add(type='AREA',location=location)
        obj = bpy.context.object
        obj.data.energy = power
        obj.data.shape = 'RECTANGLE'
        obj.data.size,obj.data.size_y = size
        aim(obj,(0,0,1))
        return obj
    main = light((-2,-5,6),480,(6,4))
    rim = light((2,1.8,4.6),170,(5,.8))
    bpy.ops.object.light_add(type='SUN',location=(-8,-2.1,1.2))
    sun = bpy.context.object
    aim(sun,(0,0,0))
    sun.data.angle = .085
    bpy.ops.object.camera_add(location=(0,-13,6))
    scene.camera = bpy.context.object
    scene.camera.data.type = 'ORTHO'
    scene.camera.data.ortho_scale = 8.25
    aim(scene.camera,(0,0,1.48))
    dark = bpy.data.materials.new("Graphite")
    dark.diffuse_color = (.042,.054,.069,1)
    dark.use_nodes = True
    dark.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value = (.066,.075,.087,1)

    def finish(family, wet):
        name = 'canvas_wet' if wet and family=='canvas' else family
        path = bank/'1024'
        mat = bpy.data.materials.new(name+' wet' if wet else name)
        mat.use_nodes = True
        tree = mat.node_tree
        bsdf = tree.nodes.get("Principled BSDF")
        def image(channel):
            node = tree.nodes.new("ShaderNodeTexImage")
            node.image = bpy.data.images.load(str(path/f"{name}_{channel}.png"),check_existing=True)
            node.image.colorspace_settings.name = 'sRGB' if channel=='color' else 'Non-Color'
            return node.outputs['Color']
        def link(a,b):
            tree.links.new(a,b)
        n = tree.nodes.new('ShaderNodeNormalMap')
        n.space = 'TANGENT'
        link(image("normal"),n.inputs['Color'])
        link(n.outputs[0],bsdf.inputs["Normal"])
        link(image("metalness"),bsdf.inputs["Metallic"])
        color = image("color")
        roughness = image("roughness")
        if wet and family!='canvas':
            # Controlled optical study only. Keep the metal mask and tangent map unchanged.
            mix = tree.nodes.new("ShaderNodeVectorMath")
            mix.operation = 'SCALE'
            mix.inputs["Scale"].default_value = .68
            link(color,mix.inputs[0])
            color = mix.outputs[0]
            matte = tree.nodes.new("ShaderNodeMath")
            matte.operation = "MULTIPLY"
            matte.inputs[1].default_value = .47
            link(roughness,matte.inputs[0])
            roughness = matte.outputs[0]
            bsdf.inputs['Coat Weight'].default_value = .55
            bsdf.inputs['Coat IOR'].default_value = 1.33
            bsdf.inputs['Coat Roughness'].default_value = .095
        link(color,bsdf.inputs['Base Color'])
        link(roughness,bsdf.inputs['Roughness'])
        return mat

    def box(loc,size,bevel=0,repeat=1):
        bpy.ops.mesh.primitive_cube_add(location=loc)
        obj = bpy.context.object
        obj.scale = tuple(v/2 for v in size)
        bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
        uv = obj.data.uv_layers.active.data
        for poly in obj.data.polygons:
            axis = max(range(3),key=lambda j:abs(poly.normal[j]))
            a,b = [j for j in range(3) if j!=axis]
            for i in poly.loop_indices:
                p=obj.data.vertices[obj.data.loops[i].vertex_index].co
                uv[i].uv = (repeat*(p[a]/size[a]+.5),repeat*(p[b]/size[b]+.5))
        if bevel:
            mod=obj.modifiers.new("Rounded edge","BEVEL")
            mod.width,mod.segments,mod.harden_normals = bevel,5,True
            obj.modifiers.new("Face normals","WEIGHTED_NORMAL")
        obj.data.materials.append(dark)
        return obj
    box((0,0,-.18),(90,90,.19))
    groups = []
    for x in (-1.76,1.76):
        box((x,0,-.045),(3.4,3.22,.09),.04)
        plaque = box((x,.97,1.54),(3.08,.10,3.08),.018,3)
        cube = box((x-.72,-.48,.58),(1.21,1.22,1.16),.096)
        cube.rotation_euler.z = -.205
        bpy.ops.mesh.primitive_uv_sphere_add(segments=96,ring_count=64,radius=.671,location=(x+.72,-.52,.67))
        globe = bpy.context.object
        globe.data.materials.append(dark)
        for p in globe.data.polygons:
            p.use_smooth=True
        for u in globe.data.uv_layers.active.data:
            u.uv *= 2
        edge=box((x-1.43,.45,1.54),(.11,1.06,3.08),.01,3)
        # Curved quarter-round test section and a one-stud scale bar.
        import math
        verts=[]
        for i in range(17):
            t=i*math.pi/32
            for z in (0,.74):verts.append((x+.18+math.cos(t)*.69,-1.53+.28*math.sin(t),z))
        mesh=bpy.data.meshes.new("Arc")
        mesh.from_pydata(verts,[],[(i,i+2,i+3,i+1) for i in range(0,32,2)])
        mesh.update()
        uv=mesh.uv_layers.new()
        for loop in mesh.loops:
            k=loop.vertex_index
            uv.data[loop.index].uv=(k//2/16,k%2)
        wedge=bpy.data.objects.new("Corner return",mesh)
        scene.collection.objects.link(wedge)
        wedge.data.materials.append(dark)
        bar=box((x,-1.6,.042),(1,.08,.09))
        bar.name="One stud"
        bpy.ops.object.text_add(location=(x-.37,-1.646,.02),rotation=(math.pi/2,0,0))
        label=bpy.context.object
        label.data.body="1 STUD"
        label.data.size=.104
        groups.append((plaque,cube,globe,edge,wedge))
    # Identical diffuse witness patches for each direction and finish.
    for x,albedo in ((-3.18,.18),(-2.84,.80)):
        tile=box((x,.91,2.86),(.25,.08,.22))
        shade=bpy.data.materials.new("Reflectance "+str(albedo))
        shade.use_nodes=True
        shade.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value=(albedo,albedo,albedo,1)
        tile.data.materials[0]=shade
    fixed=scene.camera.location.copy()
    outputs = []
    for family in families:
        for i,objects in enumerate(groups):
            mat = finish(family,i==1)
            for obj in objects:
                obj.data.materials[0]=mat
        scene.camera.location=fixed
        aim(scene.camera,(0,0,1.48))
        main.location=(-2,-5,6)
        scene.render.resolution_percentage=100
        for light_name in ("neutral","grazing","reverse","back"):
            if light_name=="back":
                scene.camera.location=(4.6,12,5.3)
                aim(scene.camera,(0,0,1.48))
            main.location.x=abs(main.location.x)*(1 if light_name=="reverse" else -1)
            if light_name=='back':main.location.y=6
            aim(main,(0,0,1))
            low = light_name=="grazing"
            background.inputs[1].default_value = .13 if low else .46
            main.data.energy = 12 if low else 355
            rim.data.energy = 48 if low else 120
            sun.data.energy = 4.9 if low else 0
            file = f"{family}-{light_name}.png"
            scene.render.filepath = str(out/file)
            start = time.monotonic()
            bpy.ops.render.render(write_still=True)
            outputs.append(dict(family=family,lighting=light_name,file=file,seconds=round(time.monotonic()-start,2)))
        if sweep:
            if not 6<=sweep<=120:raise ValueError("Use 6 to 120 frames for a light sweep")
            scene.render.resolution_percentage=60
            main.data.energy=490
            rim.data.energy=54
            background.inputs[1].default_value=.255
            sun.data.energy=0
            for frame in range(sweep):
                t=frame*math.tau/sweep
                main.location=(6*math.sin(t),-3.6,3.2+2.2*math.cos(t))
                aim(main,(0,0,1))
                scene.camera.location=(5*math.cos(t),-12,4.8+1.5*math.sin(t))
                aim(scene.camera,(0,0,1.4))
                file=f"{family}-light{frame:03d}.png"
                scene.render.filepath=str(out/file)
                bpy.ops.render.render(write_still=True)
                outputs.append(dict(family=family,lighting='motion',file=file,
                                    camera=list(scene.camera.location),key=list(main.location),frame=frame))
    return dict(blender=bpy.app.version_string,renderer="Cycles",view="AgX",samples=samples,panels=outputs)


def browser(bank,out,data):
    report=json.loads((out/"stage.json").read_text(encoding="utf8"))
    for item in report["panels"]:
        if not (out/item["file"]).is_file():
            raise FileNotFoundError(item["file"])
    index = dict(rows=[{k:v for k,v in row.items() if k!="hashes"} for row in data],
                 bank=Path(os.path.relpath(bank,out)).as_posix(),stage=report)
    page="""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Finish laboratory · Kyronix</title>
<style>
:root{color-scheme:dark;--text:#f4f1ed;--muted:#bac4ce;--line:#36434b;--ink:#10171c;--coral:#ffb080}
*{box-sizing:border-box}body{margin:0;background:var(--ink);color:var(--text);font:16px/1.55 system-ui,sans-serif}
main{max-width:1230px;margin:auto;padding:36px 30px 67px}header,.row,.controls{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
header,.row{justify-content:space-between}header{border-bottom:1px solid var(--line);padding-bottom:16px}
header span,h3{color:var(--coral);font:600 12px/1.6 ui-monospace,monospace;letter-spacing:1.8px;text-transform:uppercase}
h1{font:400 clamp(32px,4vw,54px)/1.2 Georgia,serif;margin:20px 0 8px}h2{margin:0;font:400 32px/1.2 Georgia,serif}
a{color:var(--coral);text-underline-offset:4px}p{max-width:920px;color:var(--muted);margin:10px 0 18px}
button,select{color:var(--text);font:inherit;padding:.4rem .86rem;border:1px solid #50616e;background:#1a262e;border-radius:5px;cursor:pointer}
button[aria-pressed=true]{background:#ffd6ad;color:#131d23;border-color:transparent}
button:hover,select:hover{border-color:var(--coral)}.controls{margin:18px 0}
figure{margin:0}figure img{width:100%;display:block;border-radius:6px}
figcaption{display:flex;justify-content:space-around;text-transform:uppercase;letter-spacing:1.5px;color:#d1d8df;font-size:12px;margin:8px}
section{margin-top:34px;border-top:1px solid var(--line);padding-top:30px}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:20px}.map{display:block;aspect-ratio:1;background-size:100%;border-radius:5px}
label{display:flex;gap:10px;align-items:center}.dim{color:var(--muted);font-size:14px}
@media(max-width:720px){main{padding:16px 14px 46px}.grid{grid-template-columns:1fr}.controls{gap:6px}button,select{font-size:14px}}
</style></head><body><main>
<header><span>Kyronix Studios  /  Field studies</span><a href="#bank">Inspect the maps ↓</a></header>
<h1>Finish laboratory</h1>
<p>Compare the same finish across a tiled backplate, a beveled block and a sphere. Switch the light to expose repeating wear, relief and reflection changes.</p>
<div class="row"><div class="controls" id="families" aria-label="Rendered finish"></div>
<div class="controls" id="lights" aria-label="Lighting"></div></div>
<figure><a id="full"><img id="proof" width="1184" style="height:auto" alt="Dry and wet finish samples"></a>
<figcaption><span>Dry</span><span id="condition">Wet study</span></figcaption></figure>
<p id="notes"></p><div id="render" class="dim"></div>
<section id="bank">
<div class="row"><h2>Texture bank</h2><a id="file">Open original PNG ↗</a></div>
<p>Inspect an individual map and its neighboring repeats. Spans and roughness measurements refer to the source tile before vertex tint or lighting.</p>
<div class="controls"><label>Finish <select id="material"></select></label><label>Pixels <select id="resolution"></select></label><label>Channel <select id="channel">
<option value="color">Base color</option><option value="normal">Tangent normal</option><option value="roughness">Roughness</option><option value="metalness">Metalness</option><option value="orm">Packed ORM</option>
</select></label></div>
<p id="facts" aria-live="polite"></p>
<div class="grid"><div><h3>Single tile</h3><a class="map" id="single" aria-label="Full tile image"></a></div><div><h3>3 × 3 repeat</h3><div class="map" id="tiles" style="background-size:33.333333%"></div></div></div>
<p class="dim">The packed map uses red for occlusion, green for roughness and blue for metalness. Black in a standalone metalness tile indicates a dielectric. The curved sample has a UV seam and pole distortion. Inspect the matching flat tile before attributing a mark to the material.</p>
</section></main>
<script>
const data=__DATA__, by=id=>document.getElementById(id),title=f=>f.replaceAll("_"," ").replace(/^./, c=>c.toUpperCase());
let family="painted_steel", lighting="grazing";
function controls(target, values, current, change) {
 const box=by(target); for(const v of values){const btn=document.createElement("button");btn.type="button";btn.textContent=title(v);
 btn.setAttribute("aria-pressed", v===current);btn.onclick=()=>{ for(const b of box.children)b.setAttribute("aria-pressed", b===btn);change(v); };box.append(btn)}
}
const select=by("material"),size=by("resolution");
for(const name of [...new Set(data.rows.map(x=>x.material))].sort())select.add(new Option(title(name),name));
function sizes(){let old=size.value; size.replaceChildren();for(const row of data.rows.filter(r=>r.material===select.value).sort((a,b)=>b.resolution-a.resolution))size.add(new Option(row.resolution,row.resolution));
 if([...size.options].some(o=>o.value===old))size.value=old; maps()}
function maps(){
 const row=data.rows.find(r=>r.material===select.value && r.resolution===Number(size.value));
 const src=data.bank+"/"+size.value+"/"+select.value+"_"+by("channel").value+".png";
 by("facts").textContent=row.span+" studs per tile   ·   "+Math.round(row.resolution/row.span)+" texels per stud   ·   Roughness P05 / median / P95   "+row.roughness.join(" / ")+"   ·   Mean metalness "+row.metal.toFixed(3);
 by("single").style.backgroundImage=by("tiles").style.backgroundImage='url("'+src+'")';by("single").href=by("file").href=src
}
function show(){
 const row=data.stage.panels.find(r=>r.family===family&&r.lighting===lighting);
 by("proof").src=by("full").href=row.file;
 by("proof").alt=title(family)+" under "+lighting+" light. Dry at left and wet at right.";
 by("condition").textContent=family==="canvas"?"Wet canvas":"Wet simulation";
 by("notes").textContent=(family==="canvas"?"The right sample uses the dedicated wet canvas maps.":"The right sample simulates a water film with a 0.68 linear color multiplier, 0.47 roughness multiplier and a dielectric coat. Its metal mask is unchanged.")+" Both plates show three repeats on each axis. The samples are normalized to one tile per block face.";
 by("render").textContent="Blender "+data.stage.blender+"   /   Cycles   /   AgX   /   "+data.stage.samples+" samples   /   1024 px maps   /   "+row.seconds+" s. Offline material study only.";
}
controls("families",[...new Set(data.stage.panels.map(p=>p.family))],family,f=>{family=f;show();select.value=f;sizes()});
controls("lights",["neutral","grazing"],lighting,x=>{lighting=x;show()});
select.value=family;select.onchange=sizes;size.onchange=by("channel").onchange=maps;sizes();show();
</script></body></html>"""
    (out/"index.html").write_text(page.replace('__DATA__',json.dumps(index).replace('<','\\u003c')),encoding="utf8")


def main():
    cli=argparse.ArgumentParser()
    cli.add_argument("bank",type=Path)
    cli.add_argument("out",type=Path)
    cli.add_argument("--samples",type=int,default=8)
    cli.add_argument("--browse-only",action='store_true')
    cli.add_argument("--families",nargs="+")
    cli.add_argument("--sweep",type=int,default=0)
    args = cli.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else None)
    bank,out = args.bank.resolve(),args.out.resolve()
    if args.families:
        if any(not name.replace('_','').isalnum() for name in args.families):raise ValueError('Invalid family')
        out.mkdir(exist_ok=False,parents=True)
        report=stage(bank,out,args.samples,args.families,args.sweep)
        (out/'stage.json').write_text(json.dumps(report,indent=1),encoding='utf8')
        return
    data=json.loads((bank/"Field measurements.json").read_text("utf-8-sig"))
    for row in data:
        for channel in CHANNELS:
            if not (bank/str(row["resolution"])/f"{row['material']}_{channel}.png").is_file():
                raise FileNotFoundError(f"Missing {channel} on {row['material']}")
    out.mkdir(parents=True,exist_ok=True)
    if not args.browse_only:
        report=stage(bank,out,args.samples,FAMILIES)
        (out/"stage.json").write_text(json.dumps(report,indent=2),encoding="utf8")
    browser(bank,out,data)


if __name__=="__main__":
    main()

