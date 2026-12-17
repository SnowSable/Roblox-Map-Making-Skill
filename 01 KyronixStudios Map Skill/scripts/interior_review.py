"""Create an offline walkthrough of rendered passes and their actual local floor plans."""

import base64
import json
import argparse
from pathlib import Path

PAGE = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>KyronixStudiosMaps | Interiors</title>
<style>
*{box-sizing:border-box}body{background:#111718;color:#f7efdc;margin:0 auto;padding:3vw;max-width:1550px;font:15px/1.5 system-ui}h1{font:normal clamp(34px,4.8vw,70px) Georgia;margin:12px 0}header,footer{border-top:1px solid #586665;padding:16px 0;color:#b5c6bf}header{display:flex;justify-content:space-between;text-transform:uppercase;letter-spacing:.16em;font-size:12px}
button,select{font:inherit;background:#1d2829;color:#edeee3;border:1px solid #455858;border-radius:6px;padding:7px 12px;margin:0 5px 6px 0;cursor:pointer;max-width:100%}
button.on,button:hover{color:#122121;background:#a1e6c4}main{display:grid;grid-template-columns:1.55fr 1fr;gap:2.2vw;margin:17px 0}img,svg{display:block;width:100%;border-radius:9px;background:#202a2a;margin-bottom:14px}svg{max-height:470px}h2{font:normal 27px Georgia;margin:10px 0}p{color:#b7c9c4}strong{color:#f3d793}#legend{font-size:13px}footer{font-size:13px} @media(max-width:850px){main{display:block}header{font-size:10px}}
</style>
<header><b>KyronixStudiosMaps</b><span>Interior studies &nbsp; / &nbsp; Roblox + Blender</span></header>
<nav id="tabs"></nav><h1 id="heading"></h1><div id="facts"></div>
<main><section><img id="hero" alt="Blender render"><div id="shots"></div><p id="note"></p><h2>Furnishing groups</h2><p id="items"></p></section>
<section><div id="levels"></div><svg id="plan" xmlns="http://www.w3.org/2000/svg"></svg>
<select aria-label="Show route" id="routes"></select>
<div id="legend">Gold shows furniture. Mint marks the route on this floor. Striped steps link levels. Hover over a shape to identify it.</div><p id="distance"></p></section></main>
<footer>Offline geometry review. Routes use the declared character envelope. Verify actual movement, team permissions, gameplay sightlines, camera behavior and frame time in Studio.</footer>
<script>
const data=DATA_GOES_HERE,el=id=>document.getElementById(id);let p,index=0,level=0;
function buttons(id,labels,selected,fn){let host=el(id);host.replaceChildren();labels.forEach((label,i)=>{let b=document.createElement("button");b.textContent=label;b.className=selected===i?"on":"";b.onclick=()=>fn(i);host.append(b)})}
function draw(l){level=l;const [w,h,d]=p.size,svg=el("plan");svg.setAttribute("viewBox",[-2,-2,w+4,d+4].join(" "));svg.replaceChildren()
buttons("levels",p.levels.map((x,j)=>j?"Upper floor":"Ground floor"),l,draw)
function add(kind,attrs,title=""){let a=document.createElementNS(svg.namespaceURI,kind);Object.entries(attrs).forEach(([k,v])=>a.setAttribute(k,v));if(title){let t=document.createElementNS(svg.namespaceURI,"title");t.textContent=title;a.append(t)}svg.append(a);return a}
function rect([x,z,u,v],color,title){add("rect",{x,y:z,width:u-x,height:v-z,fill:color},title)}
for(let b of p.levels[l].slabs)rect(b,"#344845","floor")
for(let s of p.stairs){for(let j=0;j<s.count;j++)rect([s.x-4,s.start+j*s.run,s.x+4,s.start+(j+.76)*s.run],"#709e99",s.id)}
for(let [role,x,y,z,a,b,c] of p.collision){if(y>=l*h && y<l*h+1 && ["Wall","Pane","Door","Frame","Railing","Glass"].includes(role))rect([x-a/2,z-c/2,x+a/2,z+c/2],role==="Glass"?"#95dbf3":"#eee7cd",role)}
for(let s of p.stations)if(s.level===l)rect(s.bounds,"#d0a258",s.id+" / "+s.asset)
if(!l)for(let s of p.pads)add("circle",{cx:s.x,cy:s.z,r:1.9,fill:"#709eca"},s.id)
let r=p.routes?.[+el("routes").value];if(r){
for(let j=1;j<r.points.length;j++){let [x,y,z]=r.points[j-1],[u,v,q]=r.points[j];if(y!==l*h||v!==l*h)continue;add("line",{x1:x,y1:z,x2:u,y2:q,stroke:"#7dffc5","stroke-width":.48,"stroke-linecap":"round"})}
el("distance").textContent=(r.length*p.scale).toFixed(1)+" studs"+(r.via.length?" via "+r.via.join(", "):"")+"  /  "+(r.length*p.scale/(p.brief.walkSpeed||16)).toFixed(1)+" s at constant speed"}
for(let r of p.rooms)if(r.level===l){let [x,y,u,v]=r.bounds;let t=add("text",{x:(x+u)/2,y:(y+v)/2,fill:"white","text-anchor":"middle","font-family":"system-ui","font-size":1.45,"paint-order":"stroke",stroke:"#172224","stroke-width":.43});t.textContent=r.id}
}
function show(i){index=i;p=data[i];let c=p.brief;buttons("tabs",data.map(x=>x.title),i,show);el("heading").textContent=p.title;el("facts").textContent=p.rooms.length+" rooms and zones   /   "+p.stations.length+" groups   /   "+(p.routes||[]).length+" routes   /   "+p.cost.toLocaleString()+" scene triangles"
function shot(j){let keys=Object.keys(p.images);el("hero").hidden=!keys.length;if(keys.length)el("hero").src=p.images[keys[j]];buttons("shots",keys,j,shot)} shot(0)
el("note").textContent=p.description;el("items").textContent=[...new Set(p.stations.map(s=>s.asset))].join("   /   ")
let list=el("routes");list.replaceChildren();(p.routes||[]).forEach((r,k)=>list.add(new Option(r.id.replaceAll("_"," ").replace("use ",""),k)));list.onchange=()=>draw(level);list.hidden=!list.length;el("distance").textContent="";draw(0)}
show(0)
</script></html>"""
LABELS = {
    "inn": (
        "The timber inn",
        "Follow the public stair to three guest rooms. The kitchen connects to a rear delivery door. The taproom has five stools, brass foot rail, taps, mugs and stocked shelves.",
    ),
    "house": (
        "Family house",
        "Open living and dining share a hearth and kitchen. The private side has separate doors for sleeping and bathing.",
    ),
    "spawn": (
        "Sheltered team spawn",
        "Four marked pads face a shield wall. Take either edge to reach the two exits. The resupply station, lockers and console sit behind the pads.",
    ),
    "objective": (
        "Ceremonial arena",
        "Two stairs lead to the gallery. The central floor stays clear, with short cover to either side.",
    ),
    "bookshop": (
        "Mezzanine bookshop",
        "Browse the back shelves or take the stair to the reading table above the shop.",
    ),
    "cottage": (
        "Compact cottage",
        "A manually measured 36 by 30 stud footprint with fixed openings, a small galley, sitting area and separate bedroom.",
    ),
}


def gallery(folders, out):
    data = []
    for folder in folders:
        report = json.loads((folder / "report.json").read_bytes())
        for b in json.loads((folder / "interior-plan.json").read_bytes())["buildings"]:
            n = b["brief"]["use"]
            b["title"], b["description"] = LABELS.get(n, (n.title(), b["id"]))
            if not folder.parent.name.startswith("final-") or b.get("referenceNotes")==[]:
                b["title"], b["description"] = n.title(), b["id"]
            b["cost"] = report["placedTriangles"]
            b["images"] = {
                v["id"]: "data:image/png;base64," + base64.b64encode(f.read_bytes()).decode()
                for v in b["views"]
                if (f := folder / "renders" / (v["id"] + ".png")).exists()
            }
            data.append(b)
    if not data:
        raise ValueError("no interior passes")
    out.write_text(
        PAGE.replace("DATA_GOES_HERE", json.dumps(data).replace("<", r"\u003c")), encoding="utf8"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("passes", type=Path, nargs="+")
    args = parser.parse_args()
    gallery(args.passes, args.out)
