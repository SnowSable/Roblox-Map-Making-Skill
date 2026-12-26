"""Data-only construction parts for maps with no matching object generator.
Local Y up, degrees, origin on the supporting surface. All dimensions in studs.
"""
import math
import random
import numpy as np
import shapely as sh
from kit_geometry import Kit, tint

OPS = {'block','panel','loft','sweep','truss','ring','profile','scatter','cutout'}
LEVEL = {'high':3,'medium':2,'low':1,'slop':1}
DEFAULT = {'shell':[91,116,134],'frame':[47,60,77],'trim':[217,155,72],'accent':[85,215,201]}


def mesh(spec, features, far=False):
    kit = Kit()
    rng = random.Random(spec.get('seed', 7))
    palette = {**DEFAULT, **spec.get('colors',{})}
    level = LEVEL.get(features.get('props'),2)
    if far:
        level = max(1, level-1)
    stud = features.get('studs',False)
    sides = (0,6,12,20)[level] if not stud else (0,4,6,8)[level]
    limit = 0
    for piece in spec['parts']:
        op = piece['op']
        if op not in OPS:
            raise ValueError('Unknown form operation '+op)
        if piece.get('detail',1)>level:
            continue
        role = piece.get('role','shell')
        color = palette[role]
        if len(color)!=3 or not all(0<=c<=255 for c in color):
            raise ValueError('Use RGB bytes for '+role)
        count = piece.get('count',1)
        limit += count
        if not 1<=count<=512 or limit>4096:
            raise ValueError('Split large assemblies into modules')
        for index in range(count):
            spin = math.radians(index*piece.get('turn',0))
            offset = np.array(piece.get('at',[0,0,0]))+index*np.array(piece.get('step',[0,0,0]))
            if 'orbit' in piece:
                offset = offset + piece['orbit']*np.array([math.cos(spin),0,-math.sin(spin)])
            a,b,c = map(math.radians,piece.get('rotate',[0,0,0]))
            b += spin
            def rotation(t):
                return np.array([[math.cos(t),-math.sin(t)],[math.sin(t),math.cos(t)]])
            transform = np.eye(3)
            for axes,t in [([1,2],a),([2,0],b),([0,1],c)]:
                transform[axes]=rotation(t)@transform[axes]
            # Rotate the finished wall-local assembly about its vertical axis.
            if 'faceYaw' in piece:
                transform[[2,0]]=rotation(math.radians(piece['faceYaw']))@transform[[2,0]]
            def face(*points):
                kit.face('Form_'+role,color,*(tuple(map(float,transform@p+offset)) for p in points))

            def block(center,size):
                if min(size)<=0:
                    raise ValueError('Positive block dimensions required')
                pts = [np.asarray(center)+np.asarray(size)*[(.5 if i&j else -.5) for j in (1,2,4)] for i in range(8)]
                for ids in ((0,2,3,1),(4,5,7,6),(0,4,6,2),(1,3,7,5),(0,1,5,4),(2,6,7,3)):
                    face(*(pts[i] for i in ids))

            def tube(path,radii,n,closed=False):
                if len(path)<2 or len(radii)!=len(path) or min(radii)<=0 or not 3<=n<=96:
                    raise ValueError('Check sweep points, positive radii and side count')
                across = np.array([1.,0.,0.])
                rings=[]
                for j,p in enumerate(path):
                    axis = np.subtract(path[(j+1)%len(path) if closed else min(j+1,len(path)-1)],
                                       path[j-1 if j or closed else 0])
                    if np.linalg.norm(axis)<1e-6:
                        raise ValueError('Duplicate points or reversing sweep')
                    axis=axis/np.linalg.norm(axis)
                    if abs(axis@across)>.98:
                        across=np.eye(3)[np.argmin(abs(axis))]
                    side=np.cross(axis,across)
                    side/=np.linalg.norm(side)
                    across=np.cross(side,axis)
                    rings.append([p+radii[j]*(math.cos(t)*across+math.sin(t)*side)
                                  for t in np.arange(n)*math.tau/n])
                if closed:
                    rings.append(rings[0])
                connect(rings,not closed)

            def connect(rings,cap):
                if cap:
                    face(*reversed(rings[0]))
                    face(*rings[-1])
                for lo,hi in zip(rings,rings[1:]):
                    for j in range(len(lo)):
                        face(lo[j-1],lo[j],hi[j],hi[j-1])

            if op=='block':
                block([0,0,0],piece['size'])
            elif op=='scatter':
                half=np.array(piece['spread'])/2
                size=np.array(piece['size'])*rng.uniform(.55,1.2)
                block([rng.uniform(-half[0],half[0]),size[1]/2,rng.uniform(-half[-1],half[-1])],size)
            elif op=='panel':
                w,h,d=piece['size']
                nx,ny=piece['grid']
                if not 0<nx*ny<=500 or min(nx,ny)<1:
                    raise ValueError('Invalid panel grid')
                block([0,0,0],[w,h,d])
                if level>1:
                    old=color
                    color=tint(color,1.16)
                    for u in range(nx):
                        for j in range(ny):
                            block([(u+.5)*w/nx-w/2,(j+.5)*h/ny-h/2,-d*.56],[w*.94/nx,h*.92/ny,d*.12])
                    color=old
            elif op=='loft':
                # [elevation, radii X/Z, center X/Z, twist]. Negative winding in XZ faces up.
                n=piece.get('sides',sides)
                if not 3<=n<=96 or len(piece['rings'])<2:
                    raise ValueError('Invalid loft sections')
                rings=[]
                prev=-math.inf
                for row in piece['rings']:
                    y,rx,rz,x,z,angle=(row+[0,0,0])[:6]
                    if min(rx,rz)<=0 or y<=prev:
                        raise ValueError('Loft sections must rise with positive radii')
                    prev=y
                    rings.append([[x+rx*math.cos(t),y,z-rz*math.sin(t)]
                                 for t in np.arange(n)*math.tau/n+math.radians(angle)])
                connect(rings,piece.get('caps',True))
            elif op=='sweep':
                points=piece['path']
                tube(points,piece.get('radii',[piece.get('radius',.25)]*len(points)),piece.get('sides',sides))
            elif op=='ring':
                r=piece['radius']
                n=piece.get('segments',sides*2)
                if not 3<=n<=192 or r<=piece['thickness']:
                    raise ValueError('Check ring radius and segments')
                tube([[r*math.cos(t),r*math.sin(t),0.] for t in np.arange(n)*math.tau/n],
                     [piece['thickness']]*n,max(4,sides//2),True)
            elif op=='truss':
                w,h,d=piece['size']
                cells=piece.get('cells',6)
                if not 1<=cells<=128 or min(w,h,d)<=0:
                    raise ValueError('Check truss size and cell count')
                r=piece.get('radius',.18)
                for z in (-d/2,d/2):
                    for y in (-h/2,h/2):
                        block([0,y,z],[w,2*r,2*r])
                    for j in range(cells):
                        x=-w/2+w*j/cells
                        y=(-1)**j*h/2
                        tube([[x,y,z],[x+w/cells,-y,z]],[r*.78]*2,min(sides,8))
                for x in (-w/2,w/2):
                    for y in (-h/2,h/2):
                        block([x,y,0],[2*r,2*r,d])
            else:
                # Extrude concave planar boundaries with true openings and return faces.
                polygon=sh.orient_polygons(sh.Polygon(piece['outline'],piece.get('holes',[])))
                z=piece['depth']/2
                if not polygon.is_valid or polygon.area<=0 or z<=0:
                    raise ValueError('Invalid profile or hole boundaries')
                for tri in sh.constrained_delaunay_triangles(polygon).geoms:
                    xy=list(sh.orient_polygons(tri).exterior.coords)[:-1]
                    face(*[(x,y,z) for x,y in xy])
                    face(*[(x,y,-z) for x,y in reversed(xy)])
                for ring in (polygon.exterior,*polygon.interiors):
                    for (x,y),(u,v) in zip(ring.coords,ring.coords[1:]):
                        face([x,y,-z],[u,v,-z],[u,v,z],[x,y,z])
    if not kit.groups:
        raise ValueError('A form needs a primary silhouette at every tier')
    return kit

