"""Faceted scree and adjoining columnar joints. No stock boulder is instanced."""
from math import cos,sin,pi,tau,dist,hypot
from random import Random
from kit_geometry import tint
from ground_field import clear,Ground

def reserve(s,key,count):
    role=key;i=0
    while len(s.k.groups[role])+count>17400:
        i+=1;role=key+'B'+str(i)
    return role

def generate(s,w,d,h,base,name,centre,seed):
    # Low-order tilted prisms with an asymmetrical fracture plane and an
    # occasional shoulder. Select bed thickness independently of footprint.
    g=Random(seed+'/chip')
    x,y,z=centre
    rounded=name in ('coastal','glacial')
    n=g.randint(7,10) if rounded else g.choice((4,5,5,6,7))
    phase=g.random()*tau
    r=g.random()
    rock=(.48+.56*g.random())*(.48 if name=='slate' else .85 if name=='sandstone' else 1.)
    H=max(.08,h*rock)
    if h<.14:H=h*rock
    drift=g.uniform(-.14,.14)
    cut=g.uniform(-.33,.33)
    angle=g.random()*tau
    axis=g.uniform(.58,1.18)
    edge=g.uniform(.58,.97) if not rounded else g.uniform(.38,.7)
    waist=g.uniform(.24,.55)
    levels=[(0,.85),(waist,1.),(1,edge)] if not rounded else [(0,.79),(.39,1),(.78,.87),(1,edge)]
    role=reserve(s,'Crag'+name.capitalize()+'Chip',2*n*len(levels))
    col=tint(base,g.uniform(.88,1.12))
    def point(u,v,t):
        dx=w*(u+t*drift)
        dz=d*(v-.54*t*drift)*axis
        return s.point((x+dx*cos(phase)-dz*sin(phase),y+t*H,z+dx*sin(phase)+dz*cos(phase)))
    corners=[]
    for i in range(n):
        a=tau*(i+g.uniform(-.18,.18))/n
        radius=g.uniform(.415,.58)
        corners.append((cos(a)*radius,sin(a)*radius,g.uniform(-.054,.054),cut*cos(a-angle)))
    def emit(points,tone):
        # Use the face's own physical dimensions. This keeps the grain proportional
        # when a plate is long and thin, or when it has been set on one edge.
        s.k.face(role,tint(col,tone),*points)
        count=len(points)-2
        for tri,normal,_ in s.k.groups[role][-count:]:
            drop=max(range(3),key=lambda i:abs(normal[i]))
            u,v=(2,1) if drop==0 else (0,2) if drop==1 else (0,1)
            anchor=s.point(centre)
            s.k.uv[role].extend((.5+(p[u]-anchor[u])/8,.5-(p[v]-anchor[v])/8) for p in tri)
    for k,(t,l) in enumerate(levels):
        ring=[point(u*l,v*l,t*(1+delta+q)) for u,v,delta,q in corners]
        if k:
            for i in range(n):
                emit([prev[i-1],ring[i-1],ring[i],prev[i]],(.88+.13*t+g.uniform(-.06,.06)))
        if k==0 or k==len(levels)-1:
            middle=tuple(sum(p[i] for p in ring)/n for i in range(3))
            for j in range(n):
                a,b=(j,j-1) if k else (j-1,j)
                emit([middle,ring[a],ring[b]],1.13 if k else .71)
        prev=ring

def columns(s,w,d,h,base,centre,seed):
    """A ragged colonnade pinned to the same ground as its parent. Blank zones remain unornamented."""
    g=Random(seed+'/columns')
    x,y,z=centre
    R=min(1.66,.126*min(w,d))
    if R<.39:return
    rows=max(4,round(w/(1.75*R)))
    role=reserve(s,'CragBasaltFan',rows*2*140)
    floor=Ground(s.k)
    for sign in (-1,1):
        count=0
        tilt=g.uniform(-.04,.04)
        for j in range(rows):
            pulse=sin(5.1*j/rows+sign*.65)
            dx=(j-(rows-1)/2)*R*1.68
            if abs(dx)>.48*w:continue
            dz=sign*d*.493*(1-(abs(dx)/(.58*w))**2.7)**.48
            at=s.point((x+dx,y,z+dz))
            if not clear(s.keep,at[0],at[2],R*1.11):continue
            sample=floor.sample(at[0],at[2])
            dy=y if not sample else sample[0]-s.origin[1]
            dy-=g.uniform(.08,.24)
            H=min(h*.956,max(h*.28,h*(.598+.19*pulse+g.uniform(-.145,.19))))+y-dy
            if H<1:continue
            size=R*g.uniform(.86,1.03)
            color=tint(base,g.uniform(.78,1.15))
            shape=[(size*cos(i*pi/3+.49),size*sin(i*pi/3+.49),g.uniform(-.06,.06)) for i in range(6)]
            levels=sorted([0,g.uniform(.27,.6),.919,.971,1.]+[i*7/H for i in range(1,int(H/7)+1) if i*7/H<.82])
            levels=[u for i,u in enumerate(levels) if not i or u-levels[i-1]>.016 or u==1]
            def face(points,uv,col):
                s.k.face(role,col,*points)
                s.k.uv[role].extend(uv[i] for i in ([0,1,2] if len(points)==3 else [0,1,2,0,2,3]))
            for k,t in enumerate(levels):
                gain=.79 if t==1. else 1.05-.076*t
                ring=[s.point((x+dx+u*gain+tilt*t*H,dy+H*t+q*t*size,z+dz+v*gain)) for u,v,q in shape]
                ctr=s.point((x+dx+tilt*t*H,dy+H*t,z+dz))
                if k==0 or k==len(levels)-1:
                    for i in range(6):
                        a,b=(i,i-1) if k else (i-1,i)
                        pts=[ctr,ring[a],ring[b]]
                        face(pts,[(.5+(p[0]-ctr[0])/8,.5+(p[2]-ctr[2])/8) for p in pts],tint(color,1.23 if k else .7))
                if k:
                    for i in range(6):
                        a,b=dist(ring[i-1],ring[i])/8,(t-levels[k-1])*H/8
                        face([prev[i-1],ring[i-1],ring[i],prev[i]],[(0,b),(0,0),(a,0),(a,b)],tint(color,.86+t*.18))
                prev=ring
            count+=1
        s.landforms[-1].setdefault('columns',[]).append(count)

