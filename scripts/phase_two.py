"""High-mode regression scenes. All dimensions in studs, +Y up."""
import copy, json, math, random, sys
from pathlib import Path
import mineral, roof_return, surface_lab, surface_install, field_lab

def camera(name,eye,target,fov=64):
    return dict(name=name,eye=eye,target=target,fov=fov)

def inspect(spec,views,moods=('neutral',),**extra):
    spec.setdefault('rig',dict(width=3,height=7,grade=.35))
    spec.update(views=views,raking=True,inspection=dict(moods=list(moods),samples=4,display=[640,360],**extra))
    return spec

def recognition():
    keys=list(mineral.FAMILIES)
    random.Random(1719).shuffle(keys)
    for i,k in enumerate(keys):
        spec=surface_lab.plate(k)
        season={'granite':'snow','basalt':'wet','glacial':'snow','coastal':'wet','moss':'wet','alpine':'snow'}.get(k,'summer')
        spec.update(surfaces=dict(age='maintained',season=season,climate={'snow':'freezing','wet':'humid','summer':'dry'}[season]),
                    parentRock=mineral.FAMILIES[k][-1],exposureTag=season)
        yield 'Sample%02d'%(i+1),inspect(spec,[spec['views'][0],camera('Side',[22,5,5],[0,5,0])],('clay','neutral'))

def roofs():
    for cut in [False,True]:
        spec=roof_return.design(cut)
        views=spec['views']+[camera('End',[32,9,0],[16,9,0]),camera('Tie',[0,6,10],[0,10,18],91),
                camera('Outlet',[11,3,11],[6,5,6],89),camera('Under',[0,6,0],[2,14,2],107)]
        yield 'Cutaway' if cut else 'Closed',inspect(spec,views)

def plants():
    for kind,height,wind in [('oak',12,.06),('fir',14,.55),('palm',12,-.24),('scrub',3,.36)]:
        for variant in ('Young','Mature','Broken'):
            params=dict(species=kind,h=height,wind=wind,age='young' if variant=='Young' else 'adult',damage=.87 if variant=='Broken' else 0)
            ops=[dict(type='box',id='Ground',params=dict(p=[0,-.5,0],sz=[32,1,32],role='Soil',color=[162,145,118])),
                 dict(type='grove',id='Plant',params=params)]
            spec=dict(name=kind,quality='high',seed=153,profile='desktop',operations=ops)
            yield kind+variant,inspect(spec,[camera('Front',[height*.5,height*.55,height*2.05],[0,height*.49,0],57),
                  camera('Rear',[-height*1.75,height*.55,-height],[0,height*.49,0],57)],['clay','neutral'])

def tides():
    for name,y,level,angle,flip in [('Low',0,-3.8,0,1),('Mid',0,-3.1,0,1),('High',0,-2.35,0,1),
                   ('Shift',2,-1.1,0,1),('Turn',0,-3.1,38,1),('Mirror',0,-3.1,0,-1)]:
        d=field_lab.quay()
        d['surfaces']=dict(tide=level,splash=1.15,climate='salt')
        d.pop('sightlines')
        a=math.radians(angle)
        def point(p):
            x,b,z=p
            return [flip*x*math.cos(a)+z*math.sin(a),b+y,z*math.cos(a)-flip*x*math.sin(a)]
        for op in d['operations']:
            if flip<0 and op["type"]=="quay":op["mirrorX"]=True
            op.update(at=point(op.get('at',[0,0,0])),yaw=angle)
        for q in d['bearings']:q['at']=point(q['at'])
        cams=[('Toe',[12,-1.7,15],[7.45,-2.6,12]),('Grain',[12,9,15],[7.8,9,12]),('Reverse',[5,3,-10],[7,3,-7])]
        yield name,inspect(d,[camera(n,point(e),point(t),59) for n,e,t in cams],['neutral','east'])

def weather():
    for name,season,climate in [('Summer','summer','dry'),('Wet','wet','humid'),('Snow','snow','freezing')]:
        d=roof_return.design()
        d['operations']+=[dict(id='Approach',type='route',params=dict(points=[[0,0,31],[0,0,18.1]],width=4,curb=False)),
            dict(id='Tree',type='grove',at=[9,0,19],params=dict(species='fir',h=12,wind=.14)),
            dict(id='Drain',type='box',params=dict(p=[6.9,.03,6.65],sz=[1.2,.12,1],role='CastIron',color=[68,61,56])),
            dict(id='Protected',type='box',params=dict(p=[2.65,5,18.28],sz=[.4,.68,.1],role='RawSteel',color=[161,132,67]))]
        d['surfaces']=dict(roofShelter=True,age='maintained',season=season,climate=climate,protected=['Protected'])
        yield name,inspect(d,d['views'][:3]+[camera('Drain',[10,4,11],[6.6,1,6.5])])

def controls():
    for k,source in [('desert','sandstone'),('coastal','limestone')]:
        spec=surface_lab.plate(source)
        spec['surfaces']=dict(age='maintained',season='wet' if k=='coastal' else 'summer',
             climate='salt' if k=='coastal' else 'dry',weathering=k)
        if k=='coastal':spec['surfaces']['waterline']=1.45
        yield k,inspect(spec,[spec['views'][0],camera('Side',[22,5,5],[0,5,0])],('clay','neutral'))
    for fault in ['stud','tie',None]:
        spec=roof_return.design()
        if fault:spec['operations'][1]['params']['probeFault']=fault
        yield fault or 'Fixed',inspect(spec,[camera('Joint',[0,10,27],[0,10.5,18],62),camera('Entry',[0,5,8],[0,7,18],75),
             camera('Side',[26,10,0],[18,10.5,0]),camera('Over',[11,22,11],[4,9,4]),camera('Under',[1,3,2],[4,10,4],100)])
    for label,strength in [('NoAO',0.),('Cavity',1.),('Double',1.)]:
        spec=roof_return.design()
        views=[camera('Seat',[2,8,24],[1,10,18]),camera('Boot',[3,1,22],[3,0,18]),
               camera('Corner',[9,6,10],[6.3,5,6.4]),camera('Flat',[3,5,25],[4,5,18])]
        spec["cavity"]=strength
        yield label,inspect(spec,views,ao=strength,passes=2 if label=='Double' else 1)
    for lit in (False,True):
        spec=surface_install.sample()
        views=[*spec['views'][:2],camera('Edge',[8,5,2],[2.7,5.8,1],61),
          camera('Lamp',[4,4,5],[2.25,4.5,3],56),camera('Fixing',[4.6,7,1.7],[3,6.4,.41],64)]
        yield 'Lit' if lit else 'Mounted',inspect(spec,views,['neutral'] if lit else ['neutral','east','west'],lantern=[2.25,4.5,3.55] if lit else None)
    for l,z in [('Open',22),('Threshold',18),('Inside',12)]:
        spec=roof_return.design()
        yield l,inspect(spec,[camera(l,[0,4,z+3],[0,4,z],60)],cards=[[-.4,4,z]])

def installations():
    finishes=['cast_iron','painted_steel','raw_steel','glazing','lead_sheet','rope','canvas','rice_paper','oak_end',
              'oak','salt_oak','dry_sand','cut_trail','frost_stone','tidal_silt']+['geo_'+k for k in mineral.FAMILIES]
    for n in range(0,len(finishes),3):
        ops=[];bindings={}
        for i,tile in enumerate(finishes[n:n+3]):
            x=(i-1)*4
            role='Panel'+str(i)
            bindings[role]=tile
            for label,p,sz in [('Face',[x,2,0],[3,4,.15]),('Fold',[x+1.43,2,-.77],[.14,4,1.43])]:
                ops.append(dict(type='box',id=label+str(i),params=dict(role=role,color=[214,212,207],p=p,sz=sz)))
            ops.append(dict(type='box',id='Clip'+str(i),params=dict(role='RawSteel',color=[86,90,97],p=[x,3.6,-.15],sz=[2.5,.25,.2])))
        spec=dict(name='Corners',seed=394,operations=ops,materials=bindings,quality='high',profile='desktop')
        yield 'Board%02d'%n,inspect(spec,[camera('Face',[4,4,10],[0,2,0],70),camera('Rear',[5,4,-10],[0,2,0],73)],['neutral','east','west'])
    _,bed=next((key,data) for key,data in tides() if key=='Mid')
    bed['materials']={'Mud':'tidal_silt'}
    bed['operations'].append(dict(type='box',id='Bed',params=dict(role='Mud',color=[115,97,77],sz=[5,1,5],p=[10.6,-3.45,12])))
    yield 'Foreshore',bed
    for n in ('OpenGap','Roofed','Off'):
        spec=roof_return.design()
        spec['operations'].append(dict(type='grove',id='Tree',at=[-10,0,10],params=dict(h=11)))
        if n=='Roofed':
            spec['operations'].append(dict(type='box',id='Cover',params=dict(role='Roof',color=[110,100,90],p=[-10,6,16],sz=[9,.45,8])))
        for i,z in enumerate((15.9,20.1)):
            spec['operations'].append(dict(id='Lip'+str(i),type='box',params=dict(role='Soil',color=[136,115,90],p=[-10,-.12,z],sz=[7,.64,1.5])))
        if n!='Off':
            spec['pockets']=dict(direction=[-.06,1,.05],limit=4,keep=[[0,18,3],[0,22,3]],
                cells=[dict(id='UnderRoof',at=[0,1,0],aperture=True),dict(id='Door',at=[0,.6,18],low=True),
                       dict(id='Break',at=[-10,.4,16],aperture=True),
                       *[dict(id='Basin'+str(i),at=[-12+2*i,.25,18],low=True) for i in range(3)]])
        yield n,inspect(spec,[camera('Approach',[-14,5,27],[-6,4,14],74)])


if __name__=='__main__':
    import argparse,workshop
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('group',choices=['recognition','roofs','plants','tides','weather','controls','installations'])
    parser.add_argument('destination',type=Path)
    args=parser.parse_args()
    root=args.destination/args.group
    root.mkdir(parents=True,exist_ok=False)
    for case,spec in globals()[args.group]():
        result=workshop.build(spec,root/case,'high',True)
        warnings=field_lab.issues(result)
        print(case,result['triangles'],warnings)
        if warnings and case not in ('stud','tie'):
            raise SystemExit('Review failed checks for '+case)
