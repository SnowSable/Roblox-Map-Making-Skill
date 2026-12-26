"""World elevations, supported weather and fixed collision for quay piles."""
from copy import deepcopy
import math
import numpy as np

def water(ops,height):
    if not math.isfinite(height):raise ValueError('Tide must be finite')
    result=deepcopy(ops)
    for op in result:
        if op['type']=='box' and op['params'].get('role')=='Water':
            par=op['params']
            x,_,z=par['p']
            par['p']=[x,height-op.get('at',[0,0,0])[1]-par['sz'][1]/2,z]
    return result

def pile(s,x,z,bottom,top,w,color,solid):
    """Split only the visual post. Preserve its single full-height collider."""
    line=s.tide-s.origin[1]
    splash=float(s.state.get('splash',1.15))
    if not .1<=splash<=4:raise ValueError('Use a splash band between 0.1 and 4 studs')
    collar=min(top,line+splash)
    if collar<=bottom+.02:
        return s.box('Post',color,(x,(top+bottom)/2,z),(w,top-bottom,w),solid=solid)
    if top-collar<.02:collar=top
    s.box('Post',color,(x,(top+bottom)/2,z),(w,top-bottom,w),solid=solid)
    del s.k.groups['Post'][-12:]
    del s.k.uv['Post'][-36:]
    if collar<top:
        s.box('Post',color,(x,(top+collar)/2,z),(w,top-collar,w))
        s.parts.pop()
    elif not s.k.groups['Post']:
        del s.k.groups['Post']
    levels=[bottom]
    for j in range(6):
        y=line+splash*j/6
        if y>levels[-1]+.02 and y<collar-.02:levels.append(y)
    levels.append(collar)
    def ring(y):
        return [s.point((x+u*w/2,y,z+v*w/2)) for u,v in [(-1,-1),(-1,1),(1,1),(1,-1)]]
    def face(pts,uv):
        s.k.face('TideMark',color,*pts)
        s.k.uv['TideMark'].extend(uv[j] for j in (0,1,2,0,2,3))
    for y1,y2 in zip(levels,levels[1:]):
        a,b=ring(y1),ring(y2)
        low,high=[(y-bottom)/(collar-bottom) for y in (y1,y2)]
        for j in range(4):
            k=(j+1)%4
            face([a[j],a[k],b[k],b[j]],[(low,j/4),(low,(j+1)/4),(high,(j+1)/4),(high,j/4)])
    square=[(0,0),(1,0),(1,1),(0,1)]
    face(ring(bottom)[::-1],square)
    face(ring(collar),square)

def triangles(site,prefix=()):
    return np.asarray([tri for role,group in site.k.groups.items() if not prefix or role.startswith(prefix)
                       for tri,_,_ in group],float).reshape(-1,3,3)

def sheltered(site,pts):
    roofs=triangles(site,('ReturnRoof','Roof','Canvas','Ceiling'))
    result=np.zeros(len(pts),bool)
    if not len(roofs):return result
    for a,b,c in roofs:
        u,v=b-a,c-a
        det=u[0]*v[2]-u[2]*v[0]
        if abs(det)<1e-9:continue
        d=pts-a
        p=(d[:,0]*v[2]-d[:,2]*v[0])/det
        q=(u[0]*d[:,2]-u[2]*d[:,0])/det
        result|=(p>=-1e-7)&(q>=-1e-7)&(p+q<=1.0000001)&(p*u[1]+q*v[1]>d[:,1]+.35)
    return result

