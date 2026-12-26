"""Produce an offline planning page without approving a layout or building anything."""
from html import escape
import json
from pathlib import Path

def write(brief, options, root):
    if not options:raise ValueError('Supply design.districts or design.layouts before comparing')
    d=brief['design']
    width,height=brief['terrain']['size']
    radius=d.get('routeWidth',6)/2+d.get('routeMargin',0)
    scale=360/max(width,height)
    def uv(x,z):return 210+x*scale,210+z*scale
    page=['''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Route studies</title>
<style>body{background:#f5f3ed;color:#183e3a;margin:4%;font:16px/1.5 system-ui}h1{letter-spacing:-.04em;margin:0}main{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(355px,100%),1fr));gap:18px}article{background:white;padding:1.2rem;border-top:5px solid #246958}article.bad{border-color:#b34627}svg{display:block;width:100%;max-height:450px}h2,p{margin:.4rem 0}strong{color:#98371d}text{font:600 13px system-ui;text-anchor:middle;fill:white}header{max-width:75ch;margin-bottom:2rem}small{letter-spacing:.1em}</style>
<header><small>KYRONIX STUDIOS / SITE PLANNING</small><h1>Route studies</h1>''']
    page.append(f'<p>{width:g} × {height:g} studs · {2*radius:g} studs across including margin · {d.get("speed",16):g} studs/s</p>')
    page.append('<p>Green marks starts, gold the objective and rings fixed positions. Hatched areas are reserved. Compare the first reveal, route choices and return view before selecting a plan. Travel assumes a flat site and straight links.</p></header><main>')
    for i,opt in enumerate(options):
        m=opt['metrics']
        state='bad' if m['conflicts'] else 'clear'
        name=escape(str(opt['name']))
        page.append(f'<article class="{state}"><small>{i+1:02} / {"REVISE" if m["conflicts"] else "PLAN OPTION"}</small><h2>{name}</h2>')
        x,y=uv(-width/2,-height/2)
        page.append(f'<svg viewBox="0 0 420 420" role="img" aria-label="{name} site layout"><defs><pattern id="r{i}" width="6" height="6" patternUnits="userSpaceOnUse"><path d="M0 6L6 0" stroke="#b44d33" stroke-width="2"/></pattern></defs><rect x="{x}" y="{y}" width="{width*scale}" height="{height*scale}" fill="#eef1e8" stroke="#a9bfb1"/>')
        for x0,z0,x1,z1 in d.get('reserved',[]):
            x,y=uv(min(x0,x1),min(z0,z1))
            page.append(f'<rect x="{x}" y="{y}" width="{abs(x1-x0)*scale}" height="{abs(z1-z0)*scale}" fill="url(#r{i})"/>')
        nodes=opt['nodes']
        for a,b in opt['links']:
            x,y=uv(*nodes[a])
            X,Y=uv(*nodes[b])
            page.append(f'<path d="M{x} {y}L{X} {Y}" stroke="#598887" stroke-opacity=".58" stroke-linecap="round" stroke-width="{2*radius*scale}"/>')
        for n,(k,pos) in enumerate(nodes.items(),1):
            x,y=uv(*pos)
            fill='#a3640d' if k==d.get('objective',list(nodes)[-1]) else '#16714f' if k in d.get('starts',[next(iter(nodes))]) else '#223944'
            if k in d.get('lockedCenters',{}):page.append(f'<circle cx="{x}" cy="{y}" r="16" stroke="#183e3a" fill="none"/>')
            page.append(f'<circle cx="{x}" cy="{y}" r="12" fill="{fill}"/><text x="{x}" y="{y+5}">{n}</text>')
        page.append('</svg><p>'+' · '.join(f'{n} {escape(k)}' for n,k in enumerate(nodes,1))+'</p>')
        page.append('<p>Arrival '+', '.join(f'{t:.1f}s' for t in m['travel'])+f' · {m["loops"]} loops · {len(m["deadEnds"])} dead ends · {m["longestLeg"]:.1f} studs longest link</p>')
        page.extend('<p><strong>'+escape(reason)+'</strong></p>' for reason in m['reasons'])
        page.append('</article>')
    root=Path(root)
    if any((root/k).exists() for k in ('Layouts.html','Layouts.json')):raise FileExistsError('Keep each comparison in a fresh working folder')
    with (root/'Layouts.json').open('x',encoding='utf8') as f:json.dump(options,f,allow_nan=False,indent=2)
    with (root/'Layouts.html').open('x',encoding='utf8') as f:f.write(''.join(page)+'</main></html>')

