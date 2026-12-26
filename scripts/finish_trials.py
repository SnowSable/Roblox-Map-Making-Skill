"""Rebuildable material witness boards. One panel per substrate and treatment."""
import sys,json,hashlib
from pathlib import Path
from io import BytesIO
import numpy as np
from PIL import Image
import materials,sections,workshop,field_materials
def sample(pbr,state):
    if state=='base':return pbr
    c,n,o=[np.asarray(Image.open(BytesIO(p)).convert('RGB'),dtype=float) for p in pbr]
    y,x=(np.indices(c.shape[:2])+.5)/c.shape[0]
    if state=='wet':
        patch=np.clip(1.1+.24*np.cos(2*np.pi*x)+.34*np.sin(4*np.pi*y),0,1)
        c*=1-.19*patch[:,:,None]*(1-o[:,:,2:3]/255)
        o[:,:,1]*=1-.68*patch
    else:
        seam=.48+.022*np.sin(2*np.pi*x)+.014*np.cos(10*np.pi*x)
        if state=='repair':
            profile=np.clip((.048-abs(y-seam))*170,0,1)
            c+=(np.array([188,165,132])-c)*profile[:,:,None]*.56
            o[:,:,1]=o[:,:,1]*(1-profile)+190*profile
            o[:,:,2]*=1-profile
        elif state=='wear':
            profile=np.clip((.095-np.minimum(x,1-x))*11*(1+.35*np.sin(18*np.pi*y)),0,1)
            c+=(238-c)*profile[:,:,None]*.36
            o[:,:,1]*=1-profile*.39
        else:raise ValueError(state)
        v=n/127.5-1
        dy,dx=np.gradient(profile)
        v[:,:,0]-=dx*.9
        v[:,:,1]+=dy*.9
        n=(1+v/np.maximum(.0001,np.linalg.norm(v,axis=2,keepdims=True)))*127.5
    return [materials.encode(t) for t in (c,n,o)]
def board(out):
    out.mkdir(parents=True)
    k=sections.Section('high',29)
    bank={};styles={};details=[]
    names=['cobble','ashlar','slate_face','oak','raw_steel','canvas','wet_rock','loam']
    for i,name in enumerate(names):
        base=materials.bake(name,256)
        for j,state in enumerate(('base','wet','wear','repair')):
            key=name+'-'+state
            role='Sample'+str(i)+'x'+str(j)
            styles[role]=key
            bank[key]=sample(base,state)
            k.box(role,(219,209,190),((i-3.5)*4.3,(1.5-j)*4.3,0),(4,4,.35))
            for f in range(6):k.k.uv[role].extend([(0,1),(0,0),(1,0),(0,1),(1,0),(1,1)])
            details.append(dict(role=role,substrate=name,state=state,repeat=materials.repeat_span(name),
                hashes=[hashlib.sha256(p).hexdigest() for p in bank[key]],
                roughness=float(np.asarray(Image.open(BytesIO(bank[key][2])))[:,:,1].mean()/255)))
    (out/'World.glb').write_bytes(materials.export(k.k,out,bank,styles))
    workshop.save(out/'Finishes.json',details)
    workshop.save(out/'Design.json',dict(quality='high',views=[dict(name='Board',eye=[0,0,32],target=[0,0,0],fov=61)]))
if __name__=='__main__':board(Path(sys.argv[1]))

