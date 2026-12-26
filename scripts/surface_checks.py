"""Offline review on exported buffers and owner masks. Visual hints never auto-approve work."""
from pathlib import Path
import json,math,hashlib
import numpy as np
from PIL import Image,ImageDraw
import field_review,performance,studio_mesh as sm,field_runtime
read=lambda p:json.loads(Path(p).read_bytes())

def roof(folder):
    data=read(folder/'Design.json')
    spec=next(x for x in data['operations'] if x['type']=='wing')
    par=spec['params']
    span=par.get('span',12)/2
    length=par.get('length',18)
    pitch=par.get('pitch',.54)
    height=par.get('height',10)
    ang=math.radians(spec.get('yaw',0))
    def world(p):
        x,y,z=p
        return np.array(spec.get('at',[0,0,0]))+[x*math.cos(ang)+z*math.sin(ang),y,z*math.cos(ang)-x*math.sin(ang)]
    out=dict(bearings=field_review.contacts(read(folder/'parts.json'),data['bearings']),exports={})
    for file in ('World.glb','Sections.glb'):
        doc,raw=performance.read(folder/file)
        tris=[]
        for mesh in doc['meshes']:
            for p in mesh['primitives']:
                if doc['materials'][p['material']]['name'].startswith(('Soil','Floor')):continue
                a=sm.attribute(doc,raw,p['attributes']['POSITION'])
                if 'indices' in p:a=a[sm.attribute(doc,raw,p['indices']).reshape(-1)]
                tris.append(a.reshape(-1,3,3))
        geo=np.concatenate(tris).astype(float)
        failures=[];count=0
        def check(label,start,end,closed=True):
            nonlocal count
            count+=1
            blocked=field_review.hit(world(start),world(end),geo)<1
            if closed!=blocked:failures.append(dict(label=label,fromPoint=start,toPoint=end))
        for u in np.linspace(-span+.13,span-.13,27):
            for z in [max(u+.08,.1),span+1,length-.28]:
                for i,(x,v) in enumerate([(u,z),(z,u)]):
                    check('Roof'+str(i),[x,4,v],[x,height+span+10,v])
            y=height+(span-abs(u))*pitch*.55
            check('Gable0',[u,y,length-2],[u,y,length+2])
            check('Gable1',[length-2,y,u],[length+2,y,u])
        for x in [-2.65,-2.53,2.53,2.65]:
            check('Jamb',[x,4,length-1],[x,4,length+2])
        check('Intended opening',[0,4,length-1],[0,4,length+2],False)
        check('Lintel',[0,8.1,length-1],[0,8.1,length+2])
        for sign in [-1,1]:
            check('Downpipe',[span+.12,4,span+.12+.4*sign],[span+.12,4,span+.12])
        out['exports'][file]=dict(probes=count,unexpected=failures)
    return out

def compare(frame,masks,order,designed=()):
    """Normalise per-owner outlines separately from mean-removed pigment."""
    regions={}
    for name in order:
        mask=masks[name]
        if mask.sum()<35:continue
        y,x=np.where(mask)
        box=[int(x.min()),int(y.min()),int(x.max()+1),int(y.max()+1)]
        patch=lambda arr:np.asarray(Image.fromarray(arr).crop(box).resize((48,48),Image.Resampling.NEAREST))
        shape=patch(mask)
        grey=patch(frame).mean(2)
        regions[name]=(box,shape,grey)
    hits=[]
    for left,right in zip(order,order[1:]):
        if left in designed or right in designed or left not in regions or right not in regions:continue
        a,u,f=regions[left];b,v,g=regions[right]
        inside=u&v
        if inside.sum()<64:continue
        x=f[inside];y=g[inside]
        corr=np.corrcoef(x,y)[0,1] if min(x.std(),y.std())>3 else 0.
        iou=inside.sum()/(u|v).sum()
        aspect=lambda q:(q[2]-q[0])/(q[3]-q[1])
        if iou>.94 and abs(math.log(aspect(a)/aspect(b)))<.085 or corr>.93:
            hits.append(dict(pair=[left,right],boxes=[a,b],shape=float(iou),pigment=float(corr)))
    return hits

def repetition(views,order,designed=()):
    if len(views)<2:raise ValueError('Need two angles')
    runs=[compare(rgb,masks,order,designed) for rgb,masks in views]
    pairs=set.intersection(*[{tuple(z['pair']) for z in hits} for hits in runs])
    return dict(advisory=True,views=runs,confirmed=sorted(pairs))

def cavity(a,b,passes=1):
    x,y=[np.array(Image.open(p).convert('RGB'),float) for p in (a,b)]
    if x.shape!=y.shape:raise ValueError('Mismatched views')
    delta=(x-y).mean(2)
    return dict(mean=float(delta.mean()),p99=float(np.quantile(delta,.99)),lost=float((delta>24).mean()),
        inspect=bool(passes>1 or (delta>24).mean()>.05 or delta.mean()>9))

def measure_frame(file,boxes):
    rgb=np.asarray(Image.open(file).convert('RGB'),float)
    out={}
    for k,(x,y,r,b) in boxes.items():
        if not (0<=x<r<=rgb.shape[1] and 0<=y<b<=rgb.shape[0]):raise ValueError('Invalid card bounds')
        region=rgb[y:b,x:r]
        luma=region@np.array([.2126,.7152,.0722])
        out[k]=dict(rgb=region.mean((0,1)).tolist(),luma=float(luma.mean()),contrast=float(luma.std()))
    return out

def parity(reference,studio,boxes,materialsVerified=False):
    if not materialsVerified:return dict(status='Check imported materials first')
    if not Path(studio).is_file():return dict(status='Missing Studio capture')
    with Image.open(reference) as x,Image.open(studio) as y:
        if x.size!=y.size:raise ValueError('Framing mismatch')
    a,b=[measure_frame(path,boxes) for path in (reference,studio)]
    out={}
    for k,v in a.items():
        delta=b[k]['luma']-v['luma']
        hue=max(abs(np.subtract(b[k]['rgb'],v['rgb'])-delta))
        contrast=abs(b[k]['contrast']-v['contrast'])
        out[k]=dict(brightness=delta,chroma=float(hue),contrast=contrast,review=bool(abs(delta)>8 or hue>6 or contrast>6))
    return dict(status='Inspect shadow direction and landmark visibility',regions=out)

def mark_repeats(views,ids,output,designed=()):
    result=repetition(views,ids,designed)
    output=Path(output)
    output.mkdir(parents=True,exist_ok=True)
    for i,((rgb,_),hits) in enumerate(zip(views,result['views'])):
        frame=Image.fromarray(rgb)
        draw=ImageDraw.Draw(frame)
        for row in hits:
            for box in row['boxes']:draw.rectangle(box,outline='#ef8851',width=2)
        frame.save(output/f'Angle{i}.png')
    (output/'Review.json').write_text(json.dumps(result,indent=1))
    return result

def grain(folder,file):
    """Reconstruct local U from actual triangle gradients and compare with the long edge."""
    doc,raw=performance.read(folder/file)
    mats={x['name']:x['tile'] for x in read(folder/'materials.json')}
    tally={}
    for mesh in doc['meshes']:
        for prim in mesh['primitives']:
            name=doc['materials'][prim['material']]['name']
            if name not in ['Beam','OakEnd','TideMark','Cord','Post']:continue
            data=prim['attributes']
            coords=sm.attribute(doc,raw,data['POSITION'])
            uv=sm.attribute(doc,raw,data['TEXCOORD_0'])
            if 'indices' in prim:
                ids=sm.attribute(doc,raw,prim['indices']).reshape(-1)
                coords=coords[ids];uv=uv[ids]
            tris=coords.reshape(-1,3,3)
            uv=uv.reshape(-1,3,2)
            row=tally.setdefault(name,dict(tile=mats[name],faces=0,longFaces=0,errors=0))
            row['faces']+=len(tris)
            if name not in ('Post','Beam','TideMark'):continue
            side=np.roll(tris,-1,axis=1)-tris
            duv=np.roll(uv,-1,axis=1)-uv
            # Axis-aligned chart edges only. Ignore the diagonal and square cuts.
            length=np.linalg.norm(side,axis=2)
            u=np.where(abs(duv[:,:,1])<1e-5,length,0).max(1)
            v=np.where(abs(duv[:,:,0])<1e-5,length,0).max(1)
            use=(np.maximum(u,v)>1.25*np.minimum(u,v))&(np.minimum(u,v)>.01)
            if name=='TideMark':
                use=np.abs(side[:,:,1]).max(1)>.01
                wrong=np.where(abs(duv[:,:,0])<1e-5,abs(side[:,:,1]),0).max(1)>.01
            else:wrong=u<v
            row['longFaces']+=int(use.sum())
            row['errors']+=int((use&wrong).sum())
    return tally

def validate_cards(root,studio,verified=False):
    boxes=dict(grey=(210,140,280,220),white=(355,140,425,220),surround=(24,56,160,308))
    return {k:parity(root/k/'Views'/(k+'-neutral.png'),studio/(k+'.png'),boxes,verified)
            for k in ('Open','Threshold','Inside')}

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument('study',type=Path)
    p.add_argument('--studio',type=Path)
    p.add_argument('--materials-verified',action='store_true')
    a=p.parse_args()
    print(json.dumps(validate_cards(a.study,a.studio,a.materials_verified) if a.studio else roof(a.study),indent=2))

