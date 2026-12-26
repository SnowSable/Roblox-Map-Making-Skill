"""Replay a design against paired terrain, service clearance and moving gates."""
import json,math,sys,copy
from pathlib import Path
import numpy as np
from shapely.geometry import Polygon
from shapely.ops import unary_union
from shapely.affinity import rotate,translate
from shapely.geometry import box
from alignment import Alignment
import sections,workshop

def access(points,width,body,barriers=(),gate=None,angle=0):
    """Plan-envelope check. Angles in degrees around a hinge. Use the actual rig dimensions."""
    a=Alignment(points,width)
    ribbon=Polygon([r.point(-width/2)[::2] for r in a.rows]+[r.point(width/2)[::2] for r in reversed(a.rows)])
    obstacles=[Polygon(c) for c in barriers]
    if gate:
        x,z,length,depth=gate
        obstacles.append(translate(rotate(box(0,-depth/2,length,depth/2),angle,origin=(0,0)),x,z))
    length,breadth=body
    if min(length,breadth)<=0:raise ValueError('Invalid vehicle envelope')
    # Extend the end planes beyond the vehicle margins during approach and exit.
    extensions=[]
    for r in [a.rows[0],a.rows[-1]]:
        extensions.append(translate(rotate(box(-length/2,-width/2,length/2,width/2),r.heading,origin=(0,0),use_radians=True),r.x,r.z))
    floor=unary_union([ribbon,*extensions]).buffer(.015)
    failures=[]
    for i in range(math.ceil(a.length*4)+1):
        r=a.at(i*.25)
        shape=translate(rotate(box(-length/2,-breadth/2,length/2,breadth/2),r.heading,origin=(0,0),use_radians=True),r.x,r.z)
        if not floor.covers(shape):failures.append([r.s,'overhang'])
        if any(shape.intersects(b) for b in obstacles):failures.append([r.s,'blocked'])
    return failures

def canyon(wet):
    ops=[dict(type='valley',id='Floor',params=dict(wet=wet)),
         dict(type='route',id='Trail',params=dict(points=[[-6,0,45],[-11,0,14],[-5,0,-9],[-9,0,-45]],width=7,wet=wet,curb=False,finish="earth"))]
    for side,profile in [(-1, [(-39,24,14),(-17,25,24),(4,21,15),(26,28,19),(45,16,9)]),
                         (1, [(-37,28,22),(-14,24,9),(9,27,17),(34,27,25),(49,12,10)])]:
        for j,(z,d,h) in enumerate(profile):
            ops.append(dict(type='bank',id=f'Cliff{side}x{j}',at=[side*(24+j%2),-.3,z],yaw=side*(j%3-1)*6,params=dict(w=13,d=d,h=h,kind='mesa')))
    for j,(x,z,w,h) in enumerate([(-17,-75,33,12),(6,-72,21,23),(15,-74,18,34),(33,-65,25,12),(0,77,31,15),(-23,68,22,21)]):
        ops.append(dict(type='bank',id='Butte'+str(j),at=[x,-6,z],params=dict(w=w,d=w,h=h,kind='mesa')))
    if wet:
        for i,(x,z,h) in enumerate([(1,30,9),(2,26,6),(14,16,12),(13.5,13,8),(1,-8,7),(14,-25,11),(2,-32,10)]):
            ops.append(dict(type='grove',id=f'Palm{i}',at=[x,-.38,z],params=dict(species='palm',h=h,wind=(-1)**i*.64)))
    return dict(seed=241,name='River' if wet else 'Dry wash',quality='high',profile='desktop',operations=ops,
        rig=dict(width=3.3,height=7.35,grade=.36),views=[
        dict(name='Approach',eye=[-6,5,43],target=[-4,3,0],fov=74),
        dict(name='Reverse',eye=[-9,5,-43],target=[-4,3,0],fov=74),
        dict(name='Overview',eye=[12,62,62],target=[0,1,4],fov=68)])

def run(folder):
    folder.mkdir(parents=True,exist_ok=False)
    record={}
    for wet in [True,False]:
        d=canyon(wet)
        report=workshop.build(d,folder/d['name'],'high',True)
        record[d['name']]={k:report[k] for k in ['collision','navigation','cameras','glb','routeFindings','clearanceFindings','geometryFindings']}
        record[d['name']]['transfer']=report['sectionTransfer']['issues']
    record['sameAnchors']=all(record['River'][k]==record['Dry wash'][k] for k in ['navigation','collision','cameras'])
    path=[[0,0,24],[0,0,0],[19,0,-14]]
    record['gate']={str(a):access(path,9,[6,3.8],gate=(-4.4,16,8.8,.16),angle=a)[:1] for a in range(0,91,10)}
    record['furnishings']={}
    for style in ['gable','glass','court']:
        for use in ['empty','books','bread']:
            assembly=sections.Section('high',81).build([dict(type='room',params=dict(style=style,use=use)),dict(type='route',params=dict(points=[[0,0,14],[0,0,0]],width=5,curb=False))])
            record['furnishings'][style+' '+use]=workshop.sweep(assembly,dict(width=3.3,height=7.35,grade=.36))
    workshop.save(folder/'Trials.json',record)
    if (not record['sameAnchors'] or record['gate']['90'] or not record['gate']['0'] or any(record['furnishings'].values()) or
        any(record[s][k] for s in ['River','Dry wash'] for k in ['routeFindings','transfer','clearanceFindings','geometryFindings'])):raise ValueError('Review Trials.json')
if __name__=='__main__':run(Path(sys.argv[1]))


