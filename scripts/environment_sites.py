"""Six reproducible site plans and their component kits. No network or external models."""
import math
import json
from pathlib import Path

def block(x,y,z,w,h,d,role='shell',**kw):
    return dict(op='block',at=[x,y,z],size=[w,h,d],role=role,**kw)

def loft(rows,n=10,role='shell'):
    return dict(op='loft',sides=n,rings=rows,role=role)

def ring(x,y,z,r,t,angle=0,role='trim'):
    return dict(op='ring',at=[x,y,z],radius=r,thickness=t,rotate=[angle,0,0],role=role)

def pipe(path,r=.3,role='frame',**kw):
    return dict(op='sweep',path=path,radius=r,role=role,**kw)

def form(name,x,z,parts,**kw):
    return dict(id=name,x=x,z=z,kind='form',parts=parts,**kw)

def view(label,eye,aim,lens=63):
    return dict(id=label,eye=eye,target=aim,fov=lens)

def route(name,*pts):
    return dict(id=name,kind='walk',points=list(pts),width=5)

def house(name,x,z,yaw,floors=1,**kw):
    defaults=dict(style='town',roof='gable',bays=3,depth=16,floors=floors,facadeOnly=True,
        masonry='limestone',roofColor=[92,70,61],roofDetails=['chimney','gutter'])
    return dict(defaults,id=name,x=x,z=z,yaw=yaw,kind='building',**kw)

def field(x,z,u,v,rise,span=22,color=(93,106,103)):
    return dict(path=[[x,z],[u,v]],width=span,rise=rise,terraces=4,roughness=.08,color=list(color))

def garden(tag,x,z,h=13):
    return dict(id=tag,kind='tree',x=x,z=z,height=h,seed=round(x*7+z+800))

def deck(tag,x,z,length,width,y,axis='z',stairs=True):
    # One unbroken collision slab. Individual treads and handrails stay local.
    parts=[block(0,y-.45,0,width,.9,length),block(0,y+.015,-length/2+.51,width,.05,.98,'trim',
        count=length,step=[0,0,1],detail=2)]
    boxes=[dict(base=[0,y-.9,0],size=[width,.9,length],walkable=True)]
    for sign in (-1,1):
        xx=sign*(width/2-.25)
        for zz in (-length/2+1,length/2-1):
            parts.append(block(xx,y/2,zz,.8,y,.8,'frame'))
            boxes.append(dict(base=[xx,0,zz],size=[.8,y,.8]))
        parts.extend([block(xx,y+1.25,-length/2+.5,.22,2.5,.22,'frame',count=length//4+1,
            step=[0,0,(length-1)/(length//4)]),block(xx,y+2.5,0,.3,.25,length,'accent')])
        boxes.append(dict(base=[xx,y,0],size=[.3,2.65,length]))
        if stairs:
            for i in range(16):
                h=y*(1-i/16)
                at=sign*(length/2+i*1.25+.625)
                parts.append(block(0,h/2,at,width,h,1.25,'frame'))
                boxes.append(dict(base=[0,0,at],size=[width,h,1.25],walkable=True))
    return form(tag,x,z,parts,yaw=90 if axis=='x' else 0,colliders=boxes,mounted=True,y=0)

def column(tag,x,z,h=12):
    return form(tag,x,z,[loft([[0,2.4,2.4],[1.4,2.4,2.4],[2,1.2,1.2],[h,1,1],[h+1,2,2]],8),
        ring(0,h,0,1.4,.24,90,'accent'),block(0,h+1.75,0,2,1.5,2,'accent')])

def site(title,loop,aim,objects,routes,shots,palette,*,family='masonry',forms=None,**kw):
    for o in objects:
        if o['kind']=='form':
            o.setdefault('colors',dict(zip(('shell','frame','trim','accent'),palette[1:])))
    hero=objects[0]
    hero['protected']=True
    features=[dict(name='Landmark',method='create',targets=[hero['id']],proof=aim,
                   kinds=['form'],ops=sorted({p['op'] for p in hero['parts'] if p.get('detail',1)==1})),
              dict(name='Function',method='combine',targets=[objects[1]['id']],proof=loop)]
    design=dict(request=title,loop=loop,hero=hero['id'],requirements=features,
        referenceException='Offline measured construction regression. Original site plan, no likeness request.',
        reviewViews=[c['id'] for c in shots],sections=[dict(id='Arrival',members=[hero['id'],objects[1]['id']],routes=[]),
        dict(id='District',members=[o['id'] for o in objects[2:]],after=['Arrival'])])
    design['reviewWeights']=dict(silhouette=18,composition=12,function=15,pacing=10,accessibility=10,materials=15,lighting=10,performance=10)
    base=dict(measureSurfaces=True,quality='high',profile='desktop',style=title,concept=title,seed=31,textureSize=256,
        finishFamily=family,roster=dict(complete=True,characters=[dict(id='StudyRig',width=3.3,height=7.35)]),
        design=design,artDirection=dict(basis='stylized',structure=aim,
            materials=family+' with contrasting edging and directional accents',light='Read the route before the horizon'),
        terrain=dict(size=[196,196],segments=48,relief=0,erosion=0,formations=forms or []),
        palette=dict(grass=palette[0],road=[115,106,101],paving=[185,169,148]),
        lighting=dict(sun=2.2,ambient=.68),clouds=False,instances=objects,routes=routes,views=shots)
    if "canyon" in title.lower():base["terrain"]["canyonFloor"]={"width":11,"relief":.24,"density":.55}
    base.update(kw)
    return base

def market():
    clock=form('Belfry',8,61,[block(0,13,0,14,26,13),block(0,26,0,17,1,16,'frame'),
        block(0,30,0,11,7,11,'trim'),loft([[33,12,12],[34,11,11],[45,.38,.38]],4,'frame'),
        ring(0,19,-6.7,4,.55),block(0,19,-6.9,.46,6,.5,'accent',rotate=[0,0,27]),
        block(1.35,19,-7,3,.42,.44,'accent'),block(0,25,-6.6,14,.5,.65,'trim')])
    for j in range(12):
        t=math.tau*j/12
        clock['parts'].append(block(math.sin(t)*3.3,19+math.cos(t)*3.3,-6.74,.26,.67,.32,'accent',rotate=[0,0,-30*j]))
    clock['parts'].extend([block(-6.55,13,-6.45,1.2,26,1.55,'frame',count=2,step=[13.1,0,0]),
         block(0,13,-6.6,14,.63,.7,'trim'),block(0,1,-6.6,14,2,1,'frame'),
         block(0,6,-6.7,5,10,.6,'frame'),block(-2.3,10,-7,.3,1,.4,'accent',count=5,step=[1.15,0,0]),
         block(-4,30,-5.5,1.5,5.6,.4,'frame',count=4,step=[2.65,0,0])])
    clock['colliders']=[dict(base=[0,0,0],size=[14.4,25,14.6]),
                        dict(base=[0,25,0],size=[24,20,24])]
    objects=[clock,dict(id='Books',kind='building',x=19,z=0,yaw=90,interior=dict(use='bookshop',style='coastal'),
        roof='gable',floorFinish='boards',wallFinish='stucco',roofColor=[99,65,58]),
        house('Bakery',-14,-29,-90,2,covering='clay',wallFinish='stucco',masonry=False),
        house('Repair',-14,5,-90,1,masonry='brick',returns=False),
        house('Inn',-14,43,-90,2,roof='hip'),
        house('Corner',18,-48,90,1,masonry='brick',returns=False)]
    for i,(x,z) in enumerate([(-7,31),(23,33),(-8,-45)]):
        parts=[block(0,1.35,0,6,2.7,3,'frame'),block(0,6.7,0,1.1,.26,5,'trim',count=6,step=[1.1,0,0],rotate=[14,0,0])]
        parts[1]['at'][0]=-2.75
        parts.extend([block(-2.7,3.3,0,.25,6.6,.25,'frame',count=2,step=[5.4,0,0]),
             block(-2.7,6.75,0,1.1,.32,5,'accent',count=3,step=[2.2,0,0],rotate=[14,0,0]),
             block(-2,3.1,0,.92,.9,2,'trim',count=4,step=[1.33,0,0])])
        objects.append(form('Stall'+str(i),x,z,parts,finishFamily='woodland',facings=[dict(type='canvas',at=[0,5.64,-2.36],size=[6.5,.68],color=([199,65,38] if i%2 else [243,183,68]))]))
    for i,(x,z) in enumerate([(-40,67),(40,60),(-50,-42),(56,-72),(-18,77)]):
        objects.append(garden('Elm'+str(i),x,z,18))
    return site('Golden Street market district','Cross the market, visit the bookseller and return by the delivery alley',
        'Pitched belfry above striped stalls with a legible round clock',objects,
        [route('Market',[0,-56],[0,8],[6,34],[8,43]),route('Alley',[0,-12],[-42,-12],[-42,24],[0,24]),
         route('Shop',[0,0],[16,0])],
        [view('Arrival',[-2,3.8,-36],[1,8,15],73),view('Overview',[-52,78,-63],[0,4,5],70),
         view('Reverse',[9,6,42],[0,5,-26]),view('Threshold',[11,5,0],[30,4,0]),view('Grazing',[-10,2,-7],[-13,4,8]),
         view('Exit',[29,5,0],[0,4,0]),view('Fork',[0,5,-17],[-18,5,-10],80),
         view('Foot',[-4,1,-35],[-7,1,-21],72),view('Boundary',[8,6,34],[7,17,66],75)],
        [[111,128,81],[208,162,106],[71,52,43],[174,62,34],[251,213,132]],
        roads=[dict(type='street',points=[[0,-82],[0,-10],[1,8],[8,36],[8,45]],width=11,pavement=3,paint=False),
               dict(type='path',finish='cobble',points=[[-46,-12],[0,-12]],width=5.6,pavement=0,walk=False,dashes=False)],
        habitat=dict(stone=.3),lighting=dict(preset='goldenStreet',altitude=12,azimuth=163),boundary=dict(scene='mountain',radius=150,riseScale=.54))


def station():
    objs=[form('Departure',-27,28,[block(0,13,0,9,26,8,'frame'),
          block(0,20,-4.6,15,6,1.5,'trim'),block(-5,21,-5.5,10,.43,.3,'accent',count=4,step=[0,-.95,0]),
          ring(0,30,0,6,.7,0,'accent'),block(0,30,0,.4,9,.45,'trim',rotate=[0,0,45])]),
          deck('Concourse',0,0,64,12,10,'x')]
    for sign in (-1,1):
        for j,z in enumerate([-40,-19,18,41]):
            x=sign*60
            objs.append(form(('West' if sign<0 else 'East')+str(j),x,z,[
                block(0,10,0,4,20,4,'frame'),block(0,1,0,6,2,6,'trim'),
                block(0,21,0,19,1,18),block(0,19,0,16,.4,.6,'accent'),
                block(0,6,0,5,.48,5,'accent')]))
    for i,z in enumerate([-36,33]):
        objs.append(form('Railcar'+str(i),26,z,[block(0,4,0,10,7.5,29),
            block(0,8,0,10.5,.65,30,'frame'),block(0,5,0,10.2,3,27,'frame'),
            block(0,5,-11,10.35,2.2,3,'accent',count=6,step=[0,0,4.35]),
            block(-4,1.2,-14.7,2,.7,.7,'trim',count=2,step=[8,0,0])],facings=[dict(type='vent',at=[0,2,-14.6],size=[4,1.6])]))
    for i,z in enumerate([-62,62]):
        objs.append(form('Tunnel'+str(i),0,z,[dict(op='profile',depth=10,outline=[[-15,0],[-15,12],[-9,18],[9,18],[15,12],[15,0]],
            holes=[[[-9,1],[-9,10],[-5,14],[5,14],[9,10],[9,1]]]),
            block(0,16,-5.2,12,.35,.4,'accent')]))
    return site('Flooded transit terminal','Evacuate the west platform, cross above the inundated tracks and return by the dry bypass',
        'Suspended clock and four-line amber departure board above the crossing',objs,
        [route('DryBypass',[-42,-48],[-42,-16],[-20,-16],[-20,14],[-42,14],[-42,48]),
         route('Upper',[-29,10,0],[29,10,0]),route('EastExit',[44,-46],[44,-14],[15,-14],[15,14],[44,14],[44,48])],
        [view('Arrival',[-43,6,-51],[-17,15,9],70),view('Deck',[24,14,0],[-27,16,3]),
         view('Overview',[66,74,-71],[0,3,0],69),view('Reverse',[-45,5,44],[-14,8,0])],
        [[65,81,91],[158,180,181],[37,64,82],[181,87,38],[255,197,83]],family='industrial',boundary=dict(scene='mountain',radius=156,riseScale=.39),
        water=[dict(points=[[0,-89],[0,89]],width=18,level=-.5,depth=4,shallow=[38,139,152],deep=[18,62,95])],
        forms=[field(x,-82,x,82,24,23) for x in (-84,84)])

def archive():
    def tree(tag,x,z,size):
        h=size
        parts=[loft([[0,7,6],[3,5,4],[h*.58,3,3,1,0],[h,2,2,-1,0]],11,'frame'),
            pipe([[0,6,0],[4,1.4,1],[10,0,2]],1.1,count=6,turn=60,radii=[2,1.3,.18]),
            pipe([[0,h*.45,0],[6,h*.75,1],[11,h*.9,2]],1.1,count=5,turn=72,radii=[1.8,1,.3]),
            loft([[h*.8,5,5],[h*.93,16,15],[h+3,12,12],[h+7,3,3]],12),
            ring(0,h*.68,0,6,.55,90),block(0,h*.65,0,1.4,2.5,1.4,'accent',orbit=6,count=6,turn=60)]
        if tag=='Rotunda':
            parts.extend([ring(0,11,0,11,1,90),block(0,14,0,4,5,.6,'trim',count=12,turn=30,orbit=10),
                block(0,17,0,5,.7,5,'frame',count=12,turn=30,orbit=10)])
        return form(tag,x,z,parts,materials={'Form_shell':'moss','Form_frame':'cedar'},
            colliders=[dict(base=[0,0,0],size=[13,h,13]),dict(base=[0,h*.8,0],size=[30,h*.2+7,30])])
    objs=[tree('Rotunda',0,4,39),deck('ReadingWalk',-24,4,52,10,10),deck('ReturnWalk',24,4,52,10,10)]
    for j,(x,z,h) in enumerate([(-56,4,31),(55,0,37),(-52,47,22),(48,51,33),(-55,-43,28),(55,-44,32),(0,65,30)]):
        objs.append(tree('Grove'+str(j),x,z,h))
    for j,z in enumerate([-24,32]):
        objs.append(form('Stacks'+str(j),0,z,[block(0,4,0,15,8,3,'frame'),
            block(0,1,0,16,.35,4,'trim',step=[0,2,0],count=4),
            block(-6,2,0,1.1,1.5,3.4,'accent',step=[1.65,0,0],count=8),
            block(-6,6,0,.65,1.6,3.3,'shell',step=[1,0,0],count=13)]))
    return site('Suspended botanical archive','Ascend the western reading walk, circle the seed library and descend through the eastern grove',
        'A gallery nested inside six branching root flares and a broad green canopy',objs,
        [route('WestReading',[-24,10,-18],[-24,10,26]),route('EastReading',[24,10,26],[24,10,-18]),
         route('NorthLink',[-24,53],[24,53]),route('SouthLink',[-24,-48],[24,-48]),
         route('Garden',[-40,-30],[-40,32])],
        [view('Arrival',[-14,6,-48],[0,15,4]),view('Above',[-24,14,-15],[0,14,5]),
         view('Reverse',[17,6,48],[0,13,5]),view('Overview',[63,87,-75],[0,5,1],72)],
        [[90,129,79],[59,136,90],[94,56,37],[206,154,70],[248,218,132]],family='woodland',habitat=dict(stone=.14,leaf=[61,138,83]),
        forms=[field(-82,z,82,z,20,23,[42,78,60]) for z in (-84,86)])

def shipyard():
    def crane(tag,x,z,side):
        return form(tag,x,z,[block(0,1,0,11,2,11,'frame'),
            block(0,15,0,2,29,2,'trim',count=4,orbit=4,turn=90,step=[0,0,0]),
            block(0,26,0,10,7,8,'trim'),block(0,27,0,10.3,3,8.3,'frame'),
            dict(op='truss',size=[47,4,5],at=[12,32,0],cells=12,radius=.41,role='trim'),
            block(-8,29,0,7,7,7,'frame'),pipe([[-9,34,0],[0,43,0],[35,34,0]],.33),
            block(0,37,0,1.4,12,1.4,'accent'),
            block(27,25,-1,.18,14,.18,'frame',count=2,step=[0,0,2]),
            block(27,17,0,6,2,4,'accent'),ring(27,15,0,1.3,.31,0,'trim')],
            yaw=side,colliders=[dict(base=[0,0,0],size=[14,35,12]),dict(base=[13,29,0],size=[48,5,6]),
             dict(base=[27,13,0],size=[6,18,4])])
    objs=[crane('MainCrane',-29,13,0),crane('Salvage',29,-21,180)]
    for j,z in enumerate([-50,-34,-18,-2,14,30,46]):
        objs.append(form('Hull'+str(j),0,z,[dict(op='profile',outline=[[-10,11],[-8,11],[-5,2],[5,2],[8,11],[10,11],[6,0],[-6,0]],depth=2),
            block(0,1,0,9,2,15,'frame'),block(-9,11,0,2,.55,2,'accent',step=[18,0,0],count=2)]))
    for j,(x,z) in enumerate([(-40,-38),(-42,-19),(43,10),(42,29),(-39,48)]):
        objs.append(form('Freight'+str(j),x,z,[dict(op='panel',at=[0,4,-5],size=[18,8,.5],grid=[12,1],role='trim'),
            block(0,4,0,18,8,9.8),block(-8.8,4,-5.4,.5,8,.4,'frame',count=5,step=[4.4,0,0])],facings=[dict(type='vent',at=[2,5,-5.35],size=[3,2])]))
    for j,x in enumerate([-62,62]):
        objs.append(form('Pipes'+str(j),x,0,[pipe([[0,0,-57],[0,7,-57],[0,9,-52],[0,9,52],[0,7,57],[0,0,57]],1.4,'trim'),
            block(0,4.5,-48,4,9,1,'frame',count=9,step=[0,0,12])]))
    return site('Cold industrial shipbreaker','Move cargo on parallel crane lanes, turn beyond the hull and return past salvage storage',
        'Long trussed crane boom and a suspended hook over exposed ship ribs',objs,
        [route('Haul',[-17,-66],[-17,62],[17,62],[17,-66]),route('Turn',[17,-66],[-17,-66])],
        [view('Approach',[-17,6,-68],[-12,22,12],67),view('Reverse',[17,8,58],[0,16,-4]),
         view('Overview',[65,86,-79],[0,6,0],75)],
        [[66,79,87],[84,114,130],[39,53,64],[196,91,31],[246,187,53]],family='industrial',boundary=dict(scene='mountain',radius=151,riseScale=.47),
        roads=[dict(points=[[x,-80],[x,80]],width=10,pavement=0,lanes=1,finish='asphalt',drains=False) for x in [-17,17]],
        forms=[field(x,-82,x,82,20,24) for x in (-86,86)])


def canyon():
    def stack(tag,x,z,r,h):
        return form(tag,x,z,[loft([[0,r,r*.8],[h*.12,r*.88,r*.72],[h*.17,r*.73,r*.63],[h*.7,r*.55,r*.47,1,-1],
            [h*.77,r*.62,r*.5,1,-1],[h*.96,r*.48,r*.4,2,0],[h,r*.42,r*.35,2,0]],9),
            *[loft([[h*f,r*s,r*.8*s],[h*f+1,r*s*1.035,r*.82*s]],9,'trim') for f,s in ((.18,.77),(.24,.74),(.72,.65),(.87,.59))],
            dict(op='scatter',size=[1.7,1,1.8],spread=[r*2.1,r*1.9],role='frame',count=35,detail=2)],mounted=True,y=-.25)
    objs=[stack('Sentinel',44,44,16,54),deck('Crossing',0,0,38,10,2.4,'x',False)]
    for sign in [-1,1]:
        side='E' if sign>0 else 'W'
        for j,z in enumerate([-59,-30,0,31,64]):
            x=sign*(78+4*(j%2))
            objs.append(stack(side+str(j),x,z,14,30+((j+sign)*7%26)))
        for j,z in enumerate([-12,12]):
            objs.append(form(side+'Pier'+str(j),sign*13,z,[block(0,2,0,1.5,4,1.5,'frame'),
                block(0,4,0,2,1,2,'trim')]))
        objs.append(form(side+'Approach',sign*19,0,[block(sign*(j+.5),1.2-.15*j,0,1,2.4-.3*j,10,'trim') for j in range(8)],
            mounted=True,y=0,colliders=[dict(base=[sign*(j+.5),0,0],size=[1,2.4-.3*j,10],walkable=True) for j in range(8)]))
    for j,z in enumerate([-41,-11,22,52]):
        objs.append(house('Dwelling'+str(j),-36,z,-90,1,roof='flat',masonry=False,wallFinish='stucco',roofColor=[140,66,36]))
    for j,(x,z) in enumerate([(39,-44),(41,-19),(32,16),(-14,35),(-16,-29)]):
        objs.append(garden('Cottonwood'+str(j),x,z,10))
    cross=objs[1]
    cross['parts'].extend([block(0,-1,i*12,9,6,1.25,'frame') for i in (-1,1)])
    return site('River canyon settlement','Follow the west bank to a low bridge, visit the rim and return through the village',
        'Stepped sediment layers, a narrow cap and angular scree at the foot of the butte',objs,
        [route('RiverRoad',[-30,-67],[-30,59]),route('OverWater',[-18,2.4,0],[18,2.4,0]),route('Rim',[30,-59],[31,8],[19,13],[19,37],[19,62])],
        [view('Arrival',[-27,6,-55],[14,11,20],70),view('Bridge',[-16,7,0],[36,10,4]),view('Overview',[-46,83,-72],[0,5,3],72),
         view('Reverse',[18,5,54],[-15,4,0])],
        [[194,133,80],[172,81,49],[126,74,44],[214,123,72],[255,196,114]],family='mineral',boundary=dict(scene='mountain',radius=151,riseScale=.56),habitat=dict(stone=.78,rock=[158,91,52],leaf=[138,133,76]),
        water=[dict(points=[[5,-92],[1,-40],[0,0],[-2,45],[2,92]],level=-.55,width=15,depth=3,shallow=[55,165,169],deep=[33,111,127])],
        forms=[field(x,-93,x,93,18,45,[145,75,48]) for x in (-84,84)]+[field(29,-60,34,-13,.6,14,[199,157,96])],
        roads=[dict(type='path',finish='plain',points=[[-30,-80],[-30,79]],width=6,pavement=0,dashes=False,walk=False)])
        
def observatory():
    obj=[form('Ephemeris',0,14,[loft([[0,15,15],[1,15,15],[1.8,11,11],[3,11,11],[4,7,7]],24),
        ring(0,18,0,14,.8),ring(0,18,0,12,.42,57,'accent'),ring(0,18,0,11,.58,113),
        loft([[12,1,1],[14,4.5,4.5],[18,6,6],[22,4.5,4.5],[24,1,1]],18,'frame'),
        block(0,18,0,.27,31,.27,'accent',rotate=[0,0,22])]),
        form('Aperture',0,-36,[dict(op='cutout',depth=2,outline=[[-16,0],[-5,0],[-5,12],[0,16],[5,12],[5,0],[16,0],[16,21],[-16,21]]),
            block(0,18,-1.25,25,.34,.5,'trim')],colliders=[dict(base=[x,0,0],size=[11,21,2]) for x in (-10.5,10.5)]+[dict(base=[0,12,0],size=[10,9,2])])]
    for i in range(12):
        t=math.tau*i/12
        if i==6:continue
        obj.append(column('Marker'+str(i),round(45*math.sin(t),3),round(14+45*math.cos(t),3),7+abs(i-6)*1.7))
    for j,(x,z,h) in enumerate([(-64,54,44),(-75,-21,23),(62,69,58),(73,8,30)]):
        obj.append(form('Needle'+str(j),x,z,[loft([[0,8,9],[h*.62,6,6,2,2,21],[h,.2,.2,7,2,42]],6,'frame')]))
    path=[[round(30*math.sin(i*math.tau/20),3),round(14+30*math.cos(i*math.tau/20),3)] for i in range(21)]
    return site('Abstract observatory','Frame the orbital instrument through the slit, walk a full circuit, then align with the northern marker',
        'Three tilted concentric bronze orbits enclosing a dark faceted sphere',obj,
        [route('Axis',[0,-69],[0,-16]),route('Circuit',*path)],
        [view('Arrival',[0,6,-60],[0,11,12],58),view('Instrument',[-20,6,-11],[0,17,14],71),view('Reverse',[21,8,44],[0,10,-12]),
         view('Overview',[-54,78,-69],[0,2,10],72)],
        [[105,115,138],[194,188,167],[37,50,88],[202,135,56],[118,233,225]],
        family='masonry',materials={'Ground':'granite'},forms=[field(-88,83,88,83,17,20,[65,79,124])])

SITES=dict(market=market,station=station,archive=archive,shipyard=shipyard,canyon=canyon,observatory=observatory)

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('site',choices=SITES)
    p.add_argument('out',type=Path)
    a=p.parse_args()
    with a.out.open('x',encoding='utf8') as target:
        json.dump(SITES[a.site](),target,indent=2)

