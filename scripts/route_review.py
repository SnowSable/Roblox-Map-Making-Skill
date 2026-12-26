"""Read actual GLB deck triangles and collision. Test three tracks and a reload seam."""
from pathlib import Path
import json,sys
import numpy as np
import performance,studio_mesh as sm

def extract(file,key):
    doc,raw=performance.read(file)
    parts=[]
    for m in doc['meshes']:
        if m['name'].split('_')[0]!=key:continue
        for p in m['primitives']:
            a=sm.attribute(doc,raw,p['attributes']['POSITION'])
            if 'indices' in p:a=a[sm.attribute(doc,raw,p['indices']).reshape(-1)]
            parts.append(a.reshape(-1,3,3))
    if not parts:raise ValueError('Missing '+key)
    tri=np.concatenate(parts).astype(float)
    topo=sm.topology(tri)
    normal=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
    return tri[normal[:,1]>1e-10],topo

def heights(p,t):
    # Cast vertically onto the deck only. An unrelated platform cannot mask a hole.
    a=t[:,0];b=t[:,1]-a;c=t[:,2]-a
    det=b[:,0]*c[:,2]-b[:,2]*c[:,0]
    out=[]
    for i in range(0,len(p),128):
        dx,y,dz=(p[i:i+128,None,:]-a).transpose(2,0,1)
        u=(dx*c[:,2]-dz*c[:,0])/det
        v=(dz*b[:,0]-dx*b[:,2])/det
        inside=(u>=-1e-5)&(v>=-1e-5)&(u+v<=1.00001)
        out.extend(np.max(np.where(inside,u*b[:,1]+v*c[:,1]-y,-np.inf),axis=1))
    return np.array(out)

def proxy(p,boxes):
    if not boxes:return np.full(len(p),-np.inf)
    axes=np.array([b['axes'] for b in boxes])
    centres=np.array([b['center'] for b in boxes])
    h=np.array([b['size'] for b in boxes])*.5
    out=[]
    for i in range(0,len(p),128):
        q=np.einsum('nki,kji->nkj',p[i:i+128,None,:]-centres,axes)
        lift=(h[:,1]-q[:,:,1])/axes[:,1,1]
        valid=np.all(abs(q+lift[:,:,None]*axes[:,:,1])<=h+.0001,axis=2)
        out.extend(np.max(np.where(valid,lift,-np.inf),axis=1))
    return np.array(out)

def extra_tracks(a,alignments,folder,asset,main,collisions):
    """Probe both diagonals of each branch opening and a swept four-corner vehicle."""
    r=a['rows']
    xyz=np.array([p[2] for p in r]);at=np.array([p[0] for p in r])
    def interp(x):
        return np.array([np.interp(x,at,xyz[:,i]) for i in range(3)])
    errors=[];crossings=[];vehicle=a.get('vehicle');track=None
    for offset,side,width,length in a.get('branches',[]):
        axis=interp(offset+.25)-interp(offset-.25)
        axis/=np.linalg.norm(axis)
        normal=side*np.array([-axis[2],0.,axis[0]])
        center=interp(offset)+normal*(a['width']/2)
        matches=[line for line in alignments if line['owner']==a['owner'] and line['mesh']!=a['mesh']
                 and np.linalg.norm(np.array(line['rows'][0][2])-center)<.002]
        if len(matches)!=1:
            errors.append('broken junction identity');continue
        other=matches[0]
        branch,_=extract(folder/(asset+'.glb'),other['mesh'])
        boxes=[b for b in collisions if b.get('deck') in (a['mesh'],other['mesh']) and b['owner']==a['owner']]
        samples=[]
        for sign in (-1,1):
            delta=axis*(sign*width*.415)+normal*min(length*.5,a['width']*.32)
            samples.extend(center+t*delta for t in np.linspace(-1,1,41))
        sp=np.asarray(samples)
        hit=np.stack([heights(sp,main),heights(sp,branch)]).max(0)
        collision=proxy(sp,boxes)
        missing=int(np.sum(~np.isfinite(hit)|~np.isfinite(collision)))
        if missing or np.max(abs(hit-.024))>.045 or np.max(abs(collision-.024))>.11:errors.append('branch crossing')
        crossings.append(dict(station=offset,branch=other['mesh'],samples=len(sp),misses=missing))
    if vehicle:
        w,l,h=[float(vehicle[k]) for k in ('width','length','height')]
        if min(w,l,h)<=0 or not np.isfinite([w,l,h]).all() or a['length']<=l:
            raise ValueError('Choose a finite positive footprint shorter than the route')
        probes=[]
        for offset in np.linspace(l/2+.01,a['length']-l/2-.01,max(3,int(a['length']*3))):
            center=interp(offset)
            axis=interp(offset+.1)-interp(offset-.1);axis[1]=0
            axis/=np.linalg.norm(axis)
            lateral=np.array([-axis[2],0.,axis[0]])
            for f in (-.5,0,.5):
                for side in (-.5,0,.5):
                    probes.append(center+lateral*w*side+axis*l*f)
        sp=np.array(probes)
        hit=heights(sp,main)
        boxes=[b for b in collisions if b.get('deck')==a['mesh'] and b['owner']==a['owner']]
        col=proxy(sp,boxes)
        misses=int((~np.isfinite(hit)|~np.isfinite(col)).sum())
        if misses or np.any(np.abs(hit[np.isfinite(hit)]-col[np.isfinite(hit)])>.11):errors.append('vehicle wheel support')
        clear_points=sp[np.isfinite(hit)].copy()
        clear_points[:,1]+=hit[np.isfinite(hit)]+h*.5+.08
        blocked=[]
        for b in collisions:
            if b['role'] in ('Road','WetRoad','Landing'):continue
            frame=np.asarray(b['axes']);half=np.asarray(b['size'])*.5
            ext=np.abs(frame)@np.array([.03,h*.5,.03])
            if np.any(np.all(abs((clear_points-b['center'])@frame.T)<half+ext,axis=1)):
                blocked.append([b['owner'],b['role']])
        if blocked:errors.append('vehicle clearance')
        track=dict(samples=len(sp),outline=[w,l,h],misses=misses,blocked=blocked[:20])
    return dict(crossings=crossings,vehicle=track),errors

def check(folder,transfer=True):
    load=lambda f:json.loads((folder/f).read_bytes())
    collisions=load('collision.json')
    results=[]
    alignments=load('alignment.json')
    for a in alignments:
        findings=[]
        def fail(cond,detail):
            if cond:findings.append(detail)
        rows=np.array([r[1:] for r in a['rows']])
        across=rows[:,2]-rows[:,0]
        widths=np.linalg.norm(across,axis=1)
        expected=np.full(len(rows),float(a['width']))
        crossfall=np.zeros(len(rows))
        for (t,b,g),(T,B,G) in zip(a.get('sections',[]),a.get('sections',[])[1:]):
            q=np.array([v[0]/a['length'] for v in a['rows']])
            mask=(q>=t)&(q<=T)
            v=(q[mask]-t)/(T-t)
            u=v*v*(3-2*v)
            expected[mask]=b+(B-b)*u
            crossfall[mask]=g+(G-g)*u
        err=float(abs(np.hypot(across[:,0],across[:,2])-expected).max())
        fail(float(abs(across[:,1]-expected*crossfall).max())>1e-4,'crossfall')
        fail(err>1e-4,'width')
        for lo,hi,y in a['landings']:
            heightsAtStop=[v[2][1] for v in a['rows'] if lo-1e-6<=v[0]<=hi+1e-6]
            fail(len(heightsAtStop)<2 or np.ptp(heightsAtStop)>.0001,'unlevel landing')
        delta=np.diff(rows,axis=0)
        grade=float(np.max(abs(delta[:,:,1])/np.hypot(delta[:,:,0],delta[:,:,2])))
        fail(grade>a['maxGrade']+.001,'grade')
        turn=np.linalg.norm(np.diff(across,axis=0),axis=1)/widths[:-1]
        split=max(1,min(len(rows)-2,int(np.argmax(turn))+1))
        tracks=rows[:,1:2]+(rows-rows[:,1:2])*(1-.10/a['width'])
        q=np.concatenate([tracks[:-1]*(1-f)+tracks[1:]*f for f in (.02,.25,.5,.75,.98)]).reshape(-1,3)
        boxes=[x for x in collisions if x.get('deck',a['mesh'])==a['mesh'] and x['owner']==a['owner'] and x['role'] in ('Road','WetRoad')]
        height=proxy(q,boxes)
        fail(not np.isfinite(height).all(),'unsupported proxy')
        mx=float(abs(height[np.isfinite(height)]-.024).max(initial=0))
        fail(mx>.11,'proxy height')
        record={}
        for name in (['World','Sections'] if transfer else ['World']):
            t,topo=extract(folder/(name+'.glb'),a['mesh'])
            for k in ('boundaryEdges','nonManifoldEdges','windingErrors','degenerateTriangles','invertedSolid'):
                fail(topo[k],name+' '+k)
            # Divide into independent buffers along an actual ring, serialize and reload.
            i=split
            def side(v):return (v[:,0]-rows[i,1,0])*across[i,2]-(v[:,2]-rows[i,1,2])*across[i,0]
            def near(v):return np.linalg.norm(v-rows[i,1],axis=-1)<=widths[i]*.52
            patch=t[np.any(near(t),axis=1)]
            mask=side(patch.mean(1))<0
            halves=[np.frombuffer(chunk.astype('<f4').tobytes(),dtype='<f4').reshape(-1,3,3).astype(float) for chunk in (patch[mask],patch[~mask])]
            shared={tuple(v) for v in halves[0].reshape(-1,3)}&{tuple(v) for v in halves[1].reshape(-1,3)}
            seam=[p for p in shared if abs(side(np.array([p]))[0])<.00015 and near(np.array([p]))[0]]
            fail(len(seam)<2,name+' incomplete bend join')
            rev=heights(q[::-1],t[::-1])[::-1]
            forward=heights(q,t)
            fail(not np.isfinite(forward).all() or not np.array_equal(forward,rev),name+' surface gaps')
            mx2=float(abs(forward[np.isfinite(forward)]-.024).max(initial=0))
            fail(mx2>.045,name+' height discontinuity')
            extra,blocking=extra_tracks(a,alignments,folder,name,t,collisions)
            findings.extend(name+' '+e for e in blocking)
            record[name]=dict(**extra,triangles=len(t),missing=int((~np.isfinite(forward)).sum()),maxDeviation=mx2,sharedAtBend=len(seam))
        results.append(dict(owner=a['owner'],widthError=err,maxGrade=grade,length=a['length'],tracks=3,
            samplesPerDirection=len(q),proxyMisses=int((~np.isfinite(height)).sum()),proxyDeviation=mx,
            station=a['rows'][split][0],surfaces=record,findings=findings))
    return results
if __name__=='__main__':
    bad=False
    for x in sys.argv[1:]:
        d=Path(x)
        states=check(d)
        (d/'RouteReview.json').write_text(json.dumps(states,indent=1,allow_nan=False))
        print(d,[(s['owner'],s['findings']) for s in states])
        bad |= any(s['findings'] for s in states)
    raise SystemExit(int(bad))

