"""Render wrapped samples with moving oblique light. Left is the tile interior, right straddles both seams."""
from pathlib import Path
import json,sys,math,hashlib
from PIL import Image
import numpy as np

def render(folder,report,dest):
    dest.mkdir(parents=True,exist_ok=True)
    for row in json.loads(report.read_bytes()):
        if not row.get('flags'):continue
        name=row['material']
        size=row['resolution']
        channels={}
        for k,h in row['channels'].items():
            file=folder/str(size)/(name+'_'+k+'.png')
            if hashlib.sha256(file.read_bytes()).hexdigest()!=h:raise ValueError('Stale '+file.name)
            rgb=np.asarray(Image.open(file),dtype=np.float32)/255.
            if k=='color':rgb=np.where(rgb<=.04045,rgb/12.92,((rgb+.055)/1.055)**2.4)
            if k=='normal':rgb=rgb*2-1
            channels[k]=rgb
        frames=[]
        for level in range(max(f['mip'] for f in row['flags'])+1):
            if level:
                for k,v in channels.items():channels[k]=v.reshape(len(v)//2,2,-1,2,3).mean((1,3))
            n=channels['normal']
            n/=np.maximum(np.linalg.norm(n,axis=2,keepdims=True),1e-8)
            if not any(f['mip']==level for f in row['flags']):continue
            m=len(n)
            ys,xs=np.mgrid[:144,:144]-72
            scale=min(m/96.,1.)
            y=(ys*scale).astype(int)%m;x=(xs*scale).astype(int)%m
            def sample(k):
                v=channels[k]
                return np.concatenate((v[(y+m//2)%m,(x+m//2)%m],v[y,x]),1)
            base=sample('color');normal=sample('normal')
            ao,rough,metal=sample('orm').transpose(2,0,1)
            for j in range(10):
                a=j*math.pi/5
                light=np.array([.96*math.cos(a),.96*math.sin(a),.28])
                half=light+[0,0,1];half/=np.linalg.norm(half)
                diffuse=np.maximum(0,normal@light)
                spec=np.maximum(0,normal@half)**(2+80*(1-rough))
                rgb=base*(.1*ao+diffuse*.95)[...,None]+spec[...,None]*(.06+metal[...,None]*base)
                frame=Image.fromarray((np.minimum(1,rgb**(1/2.2))*255).astype('uint8'))
                if j==0:frame.save(dest/f'{name}-{size}-L{level}.png')
                frames.append(frame)
        frames[0].save(dest/f'{name}-{size}.webp',save_all=True,append_images=frames[1:],duration=125,loop=0,lossless=True)
if __name__=='__main__':render(*map(Path,sys.argv[1:]))

