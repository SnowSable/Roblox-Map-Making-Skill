"""Use the final triangulation to recover elevation and contact instead of the control polygon."""
from math import hypot, cos, sin, radians
import numpy as np

class Ground:
    def __init__(self,kit,roles=('EarthCut','Soil','Grass','WashBed','Sand','Ground'),up=.18):
        self.pc=[]
        for role in roles:
            faces=kit.groups.get(role,())
            if not faces:continue
            t=np.array([v for v,n,c in faces if n[1]>up],float)
            if not len(t):continue
            a,b,c=t.transpose(1,0,2)
            u=b-a;v=c-a
            n=np.cross(u,v)
            self.pc.append((role,a,u,v,n[:,1],n[:,1]/np.linalg.norm(n,axis=1),t.min(1),t.max(1)))

    def sample(self,x,z):
        found=[]
        for name,a,u,v,den,normal,lo,hi in self.pc:
            ids=np.flatnonzero((lo[:,0]<=x+1e-7)&(lo[:,2]<=z+1e-7)&(hi[:,0]>=x-1e-7)&(hi[:,2]>=z-1e-7))
            for i in ids:
                dx=x-a[i,0];dz=z-a[i,2]
                r=(dz*v[i,0]-dx*v[i,2])/den[i]
                t=(dx*u[i,2]-dz*u[i,0])/den[i]
                if min(r,t,1-r-t)<-1e-7:continue
                found.append((float(a[i,1]+r*u[i,1]+t*v[i,1]),name,float(normal[i])))
        return max(found) if found else None

def reservations(ops):
    """Conservative XZ strips exist before construction, even if the route is built last."""
    rows=[]
    for op in ops:
        par=op.get('params',{})
        x,y,z=op.get('at',(0,0,0))
        angle=radians(op.get('yaw',0));c=cos(angle);s=sin(angle)
        if op['type'] in ('route','span'):
            p=[(x+a*c+b*s,z-a*s+b*c) for a,_,b in par.get('points',[])]
            w=par.get('width',8)
            width=max(w) if isinstance(w,list) else w
            for a,b in zip(p,p[1:]):rows.append((a,b,width*.5+1.2))
        if op['type']=='tunnel':
            d=par.get('length',32)/2
            rows.append(((x-d*s,z-d*c),(x+d*s,z+d*c),par.get('width',16)/2+.43))
            continue
        if op.get('locked') or op['type'] in ('room','wing','beacon','tunnel','quay','awning','grove','crane','fittings'):
            w,h,d=par.get('sz',[par.get('w',8),0,par.get('d',8)])
            rows.append(((x,z),(x,z),hypot(w,d)*.5+.5))
    return rows

def clear(rows,x,z,radius):
    for (u,v),(a,b),r in rows:
        dx=a-u;dz=b-v
        k=min(1,max(0,((x-u)*dx+(z-v)*dz)/max(1e-10,dx*dx+dz*dz)))
        if hypot(x-u-k*dx,z-v-k*dz)<r+radius:return False
    return True

