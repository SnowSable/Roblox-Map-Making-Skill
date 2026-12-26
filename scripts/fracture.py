"""Replace a panel with a broken recess and set its exact cast down on the sampled bed."""
from math import sin,cos,hypot,dist
from random import Random
import numpy as np
from kit_geometry import tint
import ground_field

def _triangle(s,role,col,p):
    # Use the same cut shape for both sides, even on a twisted trapezoid.
    a,b,c=p
    v=np.subtract(b,a);w=np.subtract(c,a)
    length=np.linalg.norm(v)
    height=np.linalg.norm(np.cross(v,w))/length
    if min(height,length)<1e-7:raise ValueError('Collapsed fracture')
    uv=np.array([[0.,0.],[length,0.],[v@w/length,height]])/8
    uv+=.5-(uv.min(0)+uv.max(0))*.5
    s.k.face(role,col,*(tuple(map(float,q)) for q in p))
    s.k.uv[role].extend(map(tuple,uv))

def shed(s,role,quad,origin,c,depth,rng,field):
    p=np.array(quad,dtype=float)
    mid=p.mean(axis=0)
    radial=mid-np.asarray(origin);radial[1]=0
    radius=np.linalg.norm(radial)
    if radius<1.5:return False
    radial/=radius
    lens=np.linalg.norm(np.roll(p,-1,axis=0)-p,axis=1)
    if min(lens)<.48 or max(lens)>6.3:return False
    # The four boundary points of the old panel are never moved. The fracture is
    # piecewise planar. Lower and upper returns meet a single chipped inner facet.
    reach=min(.21*radius,max(.24,min(lens)*.54))
    q=p.copy()
    q[:,[0,2]]=np.asarray(origin)[[0,2]]+(p[:,[0,2]]-np.asarray(origin)[[0,2]])*np.array(
        [1-reach/radius*rng.uniform(.9,1.07) for _ in p])[:,None]
    # Keep both returns away from horizontal closures and adjacent strata. A
    # coplanar cut at the foot otherwise paints a second face across the base.
    step=min(.24,.20*min(lens[0],lens[2]),.44*reach)
    q[[0,3],1]+=step
    q[[1,2],1]-=step
    center=.17*q[0]+.29*q[1]+.32*q[2]+.22*q[3]
    center-=radial*reach*.28
    vertices=np.vstack([p,q,center])
    rings=[];scar=[]
    for i in range(4):
        j=(i+1)%4
        rings.extend([(i,j,j+4),(i,j+4,i+4)])
        scar.append((i+4,j+4,8))
    # A twisted outer panel can protrude through the broken face. Require both
    # shells to have positive local thickness across both original diagonals.
    for tri in ((0,1,2),(0,2,3)):
        a,b,e=p[list(tri)]
        n=np.cross(b-a,e-a)
        if n@radial<.04 or np.max((vertices[4:]-a)@n)>-.01*np.linalg.norm(n):return False
    tangent=np.cross(radial,[0,1,0])
    angle=rng.uniform(.79,1.23)
    delta=vertices-mid
    rotated=delta*cos(angle)+np.cross(tangent,delta)*sin(angle)+(delta@tangent)[:,None]*tangent*(1-cos(angle))
    radius2=max(np.linalg.norm(rotated[:,[0,2]],axis=1))
    anchor=mid+radial*(radius2+max(.77,depth+1.28))
    anchor[1]=origin[1]
    if not ground_field.clear(s.keep,anchor[0],anchor[2],radius2+.4):return False
    if any(dist(anchor[::2],a)<radius2+r for a,r in s.fall_zones):return False
    placed=rotated+anchor
    support=[]
    for x,y,z in placed:
        sample=field.sample(x,z)
        if field.pc and not sample:return False
        floor,source,up=sample or (origin[1],'local datum',1.)
        if up<.78 or abs(floor-origin[1])>3:return False
        support.append(floor-y)
    settle=max(support)
    placed[:,1]+=settle-.035
    # Preserve exact triangles and diagonals. Reverse only the faces shared by
    # the parent and cast. Never reverse the former exterior of the panel.
    for index,tri in enumerate(rings+scar):
        _triangle(s,role,tint(c,1.18 if index>7 else .89),vertices[list(tri)])
    import re
    fragment=re.sub('B[0-9]+$','',role)+'Fallen'
    for tri in rings+scar:
        _triangle(s,fragment,tint(c,1.09),placed[list(reversed(tri))])
    for tri in ((0,1,2),(0,2,3)):_triangle(s,fragment,c,placed[list(tri)])
    # Congruence check is independent of the rotation and translation used above.
    def lengths(a):return np.linalg.norm(a[:,None]-a[None,:],axis=2)
    error=float(np.abs(lengths(vertices)-lengths(placed)).max())
    s.fall_zones.append((anchor[::2],radius2))
    s.breaks.append(dict(owner=s.name,role=role,fragment=fragment,source=vertices.tolist(),fallen=placed.tolist(),
        contact=source,embed=.035,error=error,origin=anchor.tolist(),normal=radial.tolist(),radius=float(radius2)))
    return True

def chips(s,stone,base,record,seed):
    """Place an angular proximal apron and finer distal clusters. Keep the toe clear of routes."""
    from geology import formation
    c=np.asarray(record['origin'])
    v=np.asarray(record['normal']);u=np.cross(v,[0,1,0])
    rng=Random(seed+'/apron')
    field=ground_field.Ground(s.k)
    for j in range(11):
        f=(j+rng.uniform(.1,.9))/11
        r=(.54-.41*f)*rng.uniform(.75,1.28)
        point=c+v*(record['radius']+.31+f*2.7)+u*rng.uniform(-1,1)*(1.2+f*2.1)
        x,y,z=map(float,point)
        if not ground_field.clear(s.keep,x,z,r+.3):continue
        if any(hypot(x-a[0],z-a[1])<radius+r for a,radius in s.fall_zones):continue
        h=field.sample(x,z)
        if field.pc and not h:continue
        floor,_,up=h or (y,'local datum',1)
        if up<.74 or abs(y-floor)>3:continue
        rel=np.subtract((x,floor-.14*r,z),s.origin)
        pt=tuple(map(float,(rel[0]*s.c-rel[2]*s.s,rel[1],rel[0]*s.s+rel[2]*s.c)))
        formation(s,1.72*r,1.53*r,r,tint(base,rng.uniform(.78,1.1)),stone,pt,True)
        s.fall_zones.append(((x,z),.8*r))
        record.setdefault('apron',[]).append(dict(point=[x,floor,z],radius=r,fraction=f))

