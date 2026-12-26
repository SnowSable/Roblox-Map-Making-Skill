"""Transfer studies. Same builders and camera convention for all four."""
import tower
from environment_sites import form, block, garden, house, route, view
NAMES=('depot','pass','lake','harbour')

def study(name):
    from production_sites import experiment, STEEL, WOOD
    title,kind,family,photos={
        'depot':('Rail depot with open concrete clock tower','station','rolling',['T042','T047','T046','M043','M058','M025']),
        'pass':('Red mesa pass market clock gate','gateway','plateau',['T022','T078','T031','M078','M083','M084']),
        'lake':('Forest lake roof turret clock','turret','alpine',['T048','T051','T039','M022','M066','M049']),
        'harbour':('Foggy volcanic harbour time beacon, no bell and no snow','beacon','volcanic',['T030','T053','T067','M038','M039','M040'])
    }[name]
    opts=dict(type=kind,time={'depot':'06:30','pass':'03:15','lake':'12:00','harbour':'10:10'}[name],bell=False)
    x,z=14,20
    extra={}
    colors=[[127,129,104],[174,147,112],[69,64,53],[207,189,151],[178,102,60]]
    if name=='depot':
        opts.update(shaft=17,footprint=[13,12],materials=dict(Form_frame='limestone',Form_shell='limestone',Form_roof='raw_steel'),
                    colors=dict(shell=[191,190,178],frame=[124,130,134],trim=[219,212,190]))
        rails=[block(0,.14,-75,13,.28,1,'frame',count=51,step=[0,0,3])]
        for a in [-1,1]:
            rails.extend([block(a*3,.47,0,.31,.48,152,'trim'),block(a*3,.75,0,.58,.15,152)])
        items=[form('Track',36,0,rails,materials=STEEL),house('DepotHall',-39,16,90,covering='metal',masonry='brick')]
        for i in range(3):
            items.append(form('Shelter'+str(i),21.25,-35+i*16,[block(0,10,0,15,.62,15),block(0,5,0,.89,10,1),
              block(0,8.5,0,10,.55,.55,'trim'),block(0,1,0,6,2,2,'accent')],materials=STEEL))
    elif name=='pass':
        x=0
        opts.update(shaft=16,opening=10,footprint=[18,14],faces=['front','back'],roofHeight=5,
                    colors=dict(shell=[183,95,60],trim=[236,183,121],roof=[94,57,48]))
        items=[]
        colors[0]=[173,116,78]
        for j,a in enumerate([-1,1]):
            items.append(house('Market'+str(j),a*33,z,90*a,masonry='brick',covering='slate'))
            items.append(form('Stall'+str(j),a*15,1,[block(0,1.6,0,5,3.2,11),block(0,8,0,8,.43,13,'accent'),
               block(0,4,-5,.38,8,.4,'frame',count=2,step=[0,0,10])],materials=dict(WOOD,Form_accent='canvas')))
    elif name=='lake':
        opts.update(roofHeight=5,faces=['front','right','back'],materials=dict(Form_frame='oak',Form_roof='slate_face'))
        # A framed boathouse. Each roof plane climbs to the timber spine at y=14.
        canopy=[block(0,10,0,22,.56,28,'frame'),block(0,13.7,0,1,1,29,'frame'),
                block(0,13,0,9,2,9,'frame')]
        for a in (-1,1):
            canopy += [block(6*a,12,0,12.65,.5,30,'trim',rotate=[0,0,-18.435*a]),
                block(10*a,5,-13,.95,10,1,'frame',count=5,step=[0,0,6.5]),
                block(4*a,12,0,.85,4,8,'frame')]
        for a in (-1,1):
            canopy.append(dict(op='profile',outline=[[-11,10],[11,10],[0,13.67]],at=[0,0,14*a],depth=.34,role='shell'))
            canopy.append(block(0,11.73,14.2*a,.34,3.6,.31,'frame'))
            for side in (-1,1):
                canopy += [block(8.65*side,8.5,13*a,.51,4,.55,'frame',rotate=[0,0,45*side]),
                    block(5.35*side,11.78,14.21*a,11.32,.32,.31,'frame',rotate=[0,0,-18.435*side])]
        items=[form('LakeHouse',x,z,canopy,materials=dict(WOOD,Form_trim='slate_face'),
               colliders=[dict(base=[a*10,0,0],size=[1,10,27]) for a in (-1,1)]+[dict(base=[0,10,0],size=[22,4,28])])]
        for j in range(12):
            items.append(garden('Fir'+str(j),-35-23*(j%2),-42+j*9,12+(j*13)%6))
        extra.update(water=[dict(points=[[60,-94],[60,94]],width=56,level=-.65,depth=3)],
                     grass=dict(regions=[dict(id='Trees',kind='under-canopy',bounds=[-51,-29,-25,38])]))
    else:
        opts.update(clock=True,shaft=16,lit=True,roofHeight=4,faces=['front','left','back'],colors=dict(shell=[157,161,162],frame=[71,72,75]))
        items=[form('Quay',32,0,[block(0,.22,0,6,.44,100),block(2,.95,-48,.91,2,.91,'trim',count=13,step=[0,0,8])],materials=STEEL),
               house('Store',-39,21,90,covering='metal',masonry='brick')]
        extra['water']=[dict(points=[[65,-94],[65,94]],width=62,level=-.65,depth=3)]
    signal=tower.build('Signal',x,z,opts)
    if name=='lake':signal.update(mounted=True,y=14)
    y=signal['section']['center']+signal.get('y',0)
    b=experiment(title,'Approach from the south and clear the landmark to the north',
       'Read the supported clock against a lower saddle', [signal]+items,colors,
       'industrial' if name in ('harbour','depot') else 'woodland' if name=='lake' else 'mineral',
       [x,y*.71,z],view('Dial',[x,y-1,z-24],[x,y,z],56),**extra)
    b['views'][0]=view('Arrival',[x-7,6,-39],[x,y*.82,z],70)
    if name=='depot':b['views'][0]=view('Arrival',[-4,6,-32],[10,15,z],69)
    b['views'][2:4]=[view('Reverse',[x-22,12,59],[x,y,z],74),view('Joint',[x+12,6,z-17],[x,y-4,z],78)]
    b['routes']=[route('Through',[0,-60],[0,61]),route('Return',[0,61],[-18,61],[-18,39])]
    b['roads']=[dict(type='path',finish='cobble' if name=='pass' else 'plain',points=[[0,-67],[0,67]],width=7,pavement=0,dashes=False,walk=False)]
    b['terrain'].update(roadLevel=0)
    b['boundary']=dict(scene='mountain',radius=149,riseScale=1.18 if name!='depot' else .68,landform=family,seed=31,
                       foothills=7,apron=[.48,.69],snow=name=='lake',bearing=9,outletBearing=0)
    b['evidence']=dict(Signal=dict(photos=photos[:3],method='selected',decision='Support and mount inferred for this route.'),
                       Landscape=dict(photos=photos[3:],method='selected',decision='Shared ridge section with inferred heights.'))
    if name=='harbour':
        b['lighting']=dict(sun=.63,ambient=.49,sky=[.34,.41,.55],altitude=11,azimuth=242,fogDensity=.005)
    return b
