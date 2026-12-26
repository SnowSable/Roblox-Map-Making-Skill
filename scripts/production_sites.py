"""Occupied-scale rebuilds. Leave the original six smoke fixtures unchanged."""
import math
import environment_sites as base
from environment_sites import block,loft,ring,pipe,form,view,route,deck,site,field,garden

NAMES=('market','canyon','wash','station','archive','shipyard','observatory','alpine','tidal','tea')
STEEL=dict(Form_frame='raw_steel',Form_shell='painted_steel',Form_trim='cast_iron',Form_accent='painted_steel')
WOOD=dict(Form_frame='oak',Form_shell='boards',Form_trim='oak',Form_accent='sash')
STONE=dict(Form_frame='limestone',Form_shell='limestone',Form_trim='slate_face',Form_accent='bronze')

def market(*, original=False):
    b=base.market()
    items=b['instances']
    if original:
        # Reproduce the recessed dial, timber doors and braces in the first market study.
        belfry=items[0]
        belfry.update(assembly='Bell tower and recessed clock',
                      materials=dict(STONE,Form_frame='oak',Form_trim='oak'))
        parts=belfry['parts']
        parts[5:7]=[block(-.75,20.2,-7.45,.38,3.2,.42,'accent',rotate=[0,0,27]),
                    block(1.03,19,-7.42,2.55,.34,.32,'accent')]
        parts.extend([
            ring(0,19,-7.17,3.68,.15,role='frame'),ring(0,19,-7.46,.28,.15,role='accent'),
            block(-2.07,5,-7.04,.52,9.85,.22,'trim',count=9,step=[.52,0,0]),
            block(0,2.3,-7.2,4.85,.32,.29,'frame',count=2,step=[0,5.6,0]),
            block(0,5,-7.2,.17,9.86,.22,'frame'),block(.42,4.7,-7.4,.28,.45,.24,'accent'),
            block(-3,5,-6.95,.56,10,.81,count=2,step=[6,0,0]),
            block(0,10.44,-7,7.2,.88,.93,'frame'),block(0,11.1,-7,7.9,.47,1.53,'trim'),
            block(0,24,-6.88,12,.31,.8,'trim'),block(-5.24,30,-5.66,.42,6.88,.51,'frame',count=6,step=[2.1,0,0])])
        for side in (-1,1):
            for level in (-1,1):
                parts.append(pipe([[6*side,19+5*level,-6.94],[4.35*side,19+2.5*level,-6.94]],.18))
    else:
        import tower
        items[0]=tower.build("Belfry",8,61,dict(diameter=8,time="10:10"))
        items[0]["protected"]=True
        b["design"]["requirements"][0]["ops"]=["block","sweep"]
        b["boundary"].update(landform="rolling",riseScale=.86,snow=False)
        b["evidence"]={"Belfry":dict(photos=["T004","T013","T039"],method="selected",decision="Open bell chamber, independent plate and raised bezel. Side depths inferred.")}
    b['palette']['grass']=[137,114,82]
    items.append(form('ShopApron',13.75,0,[block(0,-.066,0,10.5,.33,6)],mounted=True,y=0,materials=STONE,
        colliders=[dict(base=[0,-.24,0],size=[10.5,.33,6],solid=False)]))
    items[1].update(roofDetails=['chimney','gutter'],covering='slate')
    for j,o in enumerate(items[6:9]):
        o['parts']=[o['parts'][i] for i in (0,2,4)]
        o.update(assembly='Bound sailcloth over a framed trade counter',materials=WOOD)
        o['parts'][1]['at'][1]=2.98
        o['parts'][1]['size'][1]=5.96
        o['facings'][0].update(span=4.72,rise=1.25,supports=True)
        o['parts'].extend([block(-2.76,2.45,-1.5,.16,.18,3,'frame',count=5,step=[1.38,0,0]),
            block(0,2.75,-1.54,6,.26,.2,'accent'),block(0,5.9,0,5.78,.18,.2,'frame')])
    b['roads'].append(dict(type='path',finish='cobble',points=[[8.5,0],[19,0]],width=6,pavement=0,dashes=False,walk=False))
    b['roads'][0].update(drains=True,drainStations=[48,79,101])
    b['roads'][1]['points']=[[-5.5,-12],[-42,-12],[-42,24],[0,24]]
    b['grass']=dict(regions=[dict(id='BookVerge',kind='verge',road=0,width=1.9,tier='near',height=.53)])
    b['views'] += [view('Underside',[-6,3.9,26],[-7,6.1,31],80),view('Dial',[6,18,32],[8,21,56])]
    b['views'] += [view('Counter',[23,5,0],[41,4,-12],74)]
    return b

def canyon(dry=False):
    import landforms
    b=landforms.canyon(base.canyon(),dry)
    if not dry:
        banks=[[[10,-43],[20,-38],[17,-17],[11,-14],[10,-24]],
            [[-18,18],[-12,16],[-12,27],[-16,36],[-21,33]],
            [[-18,-53],[-13,-49],[-12,-38],[-16,-35],[-21,-42]]]
        b['grass']=dict(regions=[dict(id=f'Bank{i}',kind='bank',tier='near',height=.59,polygon=p) for i,p in enumerate(banks)])
    return b

def archive():
    b=base.archive()
    for side,o in zip((1,-1),b['instances'][1:3]):
        x=side*4.75
        o['parts']=[p for p in o['parts'] if not(p['at'][0]==x and p['at'][1]>10)]
        o['colliders']=[p for p in o['colliders'] if not(p['base'][0]==x and p['base'][1]>=10)]
        for z,l in [(-22,8),(0,20),(22,8)]:
            o['parts'].extend([block(x,12.5,z,.32,.25,l,'accent'),
             block(x,11.25,z-l/2,.27,2.5,.27,'frame',count=l//4+1,step=[0,0,4])])
            o['colliders'].append(dict(base=[x,10,z],size=[.32,2.65,l]))
    for tag,z in [('SouthGallery',-10),('NorthGallery',18)]:
        o=deck(tag,0,z,38,8,10,'x',False)
        o.update(colors=b['instances'][1]['colors'],materials=WOOD,assembly='Joining bridge with stringers')
        o['parts'].append(block(-3,9,0,.65,1.25,38,'frame',count=2,step=[6,0,0]))
        b['instances'].append(o)
        b['routes'].append(route(tag+'Route',[-24,10,z],[24,10,z]))
    b['grass']=dict(regions=[dict(id='Grove'+str(i),kind='under-canopy',center=[x,z],radius=13)
                  for i,(x,z) in enumerate([(-56,4),(55,0),(0,65),(-52,47),(48,51)])])
    b['views'].append(view('Gallery',[-24,14,-10],[18,11,-10]))
    return b

def station():
    b=base.station()
    b['water'][0]['substrate']='concrete'
    b['views'][-1]=view('Reverse',[-35,6,40],[-7,9,0])
    for o in b['instances']:
        if o['id'].startswith('Railcar'):
            o.update(structuralGroup="Track",assembly='Coated carriage, wheelset and bogie',materials=STEEL,mounted=True,y=0)
            for part in o['parts']:part['at'][1]+=1.65
            for z in (-9,9):
                o['parts'] += [block(0,1.63,z,8,.55,6,'trim')]
                for d in (-1.85,1.85):
                    o['parts'].append(pipe([[-4,1.15,z+d],[4,1.15,z+d]],.24))
                    for x in (-3.4,3.4):
                        o['parts'].append(dict(ring(x,1.15,z+d,.58,.21),rotate=[0,90,0]))
    parts=[block(0,.11,-79,9,.22,.72,'shell',count=80,step=[0,0,2])]
    for x in (-3.4,3.4):
        parts.extend([block(x,.29,0,.45,.14,160,'trim'),block(x,.4,0,.24,.16,160,'frame'),
            block(x+.28,.26,-79,.23,.13,.41,'frame',count=80,step=[0,0,2])])
    b['instances'] += [form('Railbed',26,0,parts,structuralGroup='Track',materials=dict(STEEL,Form_shell='oak'),y=0,mounted=True,
        colliders=[dict(base=[0,0,0],size=[9,.48,160],solid=False)]),
        form('Platform',36,41,[block(0,.75,0,8,1.5,39),block(-3.52,1.54,0,.92,.08,39,'accent'),
        block(-3.3,1.6,-18,.55,.04,.17,'trim',count=37,step=[0,0,1])],
        materials=dict(STEEL,Form_shell='concrete'),y=0,mounted=True,
        colliders=[dict(base=[0,0,0],size=[8,1.5,39],walkable=True)])]
    for z,h in [(-21.3,.5),(-20.1,1)]:
        b['instances'][-1]['parts'].append(block(0,h/2,z,8,h,1.2))
        b['instances'][-1]['colliders'].append(dict(base=[0,0,z],size=[8,h,1.2],walkable=True))
    b['views'].append(view('Bogie',[32,1.6,14],[29,1.6,24],65))
    return b

def shipyard():
    b=base.shipyard()
    for o in b['instances']:
        o.update(materials=STEEL)
        if o['id'] in ('MainCrane','Salvage'):
            o['parts'].pop()
            o['parts'] += [pipe([[27,16,0],[27,14,0],[27.8,13.3,0],[28.5,13.6,0],[28.7,14.45,0]],.31,'accent'),
                block(27,30,0,5,1.7,6,'trim'),block(-1.25,11.4,-1.2,.18,22.8,.18,'trim',count=2,step=[2.5,0,0]),
                block(0,.6,-1.25,2.6,.14,.14,'accent',count=23,step=[0,1,0])]
            for x in [-4,4]:
                o['parts'].append(block(x,.15,0,.57,.3,120,'frame'))
                for z in [-4,4]:o['parts'].append(dict(ring(x,.88,z,.5,.2),rotate=[0,90,0]))
        if o['id'].startswith('Freight'):
            o['parts'] += [block(-8.2,4,5,.3,7.8,.48,'trim',count=22,step=[.78,0,0]),
                block(-8.5,4,-5.38,.23,7.6,.28,'frame',count=4,step=[5.65,0,0])]
            for x in [-8.75,8.75]:
                for z in [-5,5]:o['parts'].append(block(x,.35,z,.85,.7,.85,'trim',count=2,step=[0,7.3,0]))
        if o['id'].startswith('Hull'):o['structuralGroup']='ConnectedHull'
        if o['id']=='Hull3':
            o['colliders']=[dict(base=[0,0,0],size=[20,11,2]),dict(base=[0,0,0],size=[20,11,98],solid=False)]
            for x in [-1,1]:
                o['parts'] += [block(x*9,10.45,0,.74,.87,98,'frame'),block(x*7.1,5.4,0,.55,.89,98,'trim'),
                               block(x*4,.44,0,1.35,.88,98,'frame')]
    b['views'].append(view('Rigging',[-16,11,-6],[-2,18,13]))
    return b

def observatory():
    b=base.observatory()
    instrument,mask=b['instances'][:2]
    for x in (-14,14):
        instrument['parts'] += [block(x,8.7,0,1.3,17.4,3,'frame'),block(x,1,0,5,2,6),
            pipe([[x*.84,18,0],[x*1.1,18,0]],.83,'trim'),dict(ring(x*1.08,18,0,1.1,.28),rotate=[0,90,0])]
    instrument['parts'].append(ring(0,.36,0,15,.32,90))
    instrument['materials']=dict(STEEL,Form_shell='slate_face')
    for x in (-10.4,10.4):
        mask['parts'] += [block(x,.5,-1.24,10.6,1,.7,'trim'),block(x,2,-1.08,10.5,.095,.23,'frame',count=6,step=[0,3,0]),
                          block(x,10,-1.09,.18,20,.3,'frame')]
    b['views'].append(view('OffAxis',[14,6,-60],[0,11,12],58))
    return b


def build(name,size=1024,*,original=False):
    """Use original only when reproducing the archived production suite."""
    import landmark_sites
    if original and name=='market':b=market(original=True)
    elif name in landmark_sites.NAMES:b=landmark_sites.study(name)
    elif name in NAMES:b=canyon(True) if name=='wash' else globals()[name]()
    else:raise ValueError(name)
    b.update(production=True,textureSize=size,measureSurfaces=True)
    b['texturePlan']={'screenWidth':1600,'targetPixelsPerStud':128,'priority':{
        'market':['slate_face','limestone','sidewalk','rounded_stone','oak','stucco','cobble','canvas'],
        'archive':['oak','boards','bark','loam','sash'],'station':['painted_steel','hardstand','raw_steel','flow'],
        'shipyard':['raw_steel','painted_steel','cast_iron','hardstand','asphalt'],
        'alpine':['glazing','painted_steel','cast_iron','lead_sheet'],'tidal':['rope','oak','raw_steel','wet_rock','flow'],
        'tea':['oak','canvas','loam','limestone'],'observatory':['limestone','slate_face','raw_steel','painted_steel']
        }.get(name,['wet_sand','wet_rock','flow','river_gravel','wash_sand','limestone'])}
    b['requiredAssembly']={k['id']:[p['op'] for p in k.get('parts',[])] for k in b['instances'][:2]}
    if name in landmark_sites.NAMES:
        b['requiredAssembly']['Signal']=b['design']['requirements'][0]['ops']=['block','sweep']+(['profile'] if name=='pass' else [])
    b['intentNotes']={'alpine':'Inspect E001 for the wheel and spoke seats. Cabin suspension and wire sag inferred.',
        'tea':'Inspect E003 for the drying trough edges. Post height and brace spacing inferred.',
        'tidal':'Inspect E002 for the timber berth and hull props. Submerged rail geometry inferred.'}.get(name,'Conceptual assembly. Confirm unseen joints and gameplay scale.')
    b['terrain'].setdefault('cover','soil')
    sections=b['design']['sections']
    members={k for s in sections for k in s['members']}
    for o in b['instances']:
        if o['id'] not in members:sections[-1]['members'].append(o['id'])
        if o['kind']=='form':
            o.setdefault('assembly',o['id'])
            if 'colors' not in o: o['colors']=b['instances'][0].get('colors',{})
            o.setdefault('materials',{'woodland':WOOD,'industrial':STEEL}.get(b['finishFamily'],STONE))
    if name in ('alpine','tidal','tea'):
        import workyards
        workyards.dress(name,b)
        photo={'alpine':'E001','tidal':'E002','tea':'E003'}[name]
        b['evidence']={b['design']['hero']:dict(photos=[photo],method='observed',decision=b['intentNotes'])}
    if name=='market' and not original:
        b['requiredAssembly']['Belfry']=['block','sweep']
        b['views'] += [view('Side',[47,10,52],[8,19,61],70),view('Rear',[-20,10,89],[8,18,61],73)]
    if name=='alpine' and not original:
        b['boundary'].update(landform='alpine',bearing=9,seed=b['seed'],foothills=10,apron=[.49,.72],outletBearing=0)
        b['terrain'].update(roadLevel=0)
        b['views'].append(view('Pass',[22,12,42],[42,29,166],78))
        b['evidence']['Landscape']=dict(photos=['M022','M050','M066'],method='selected',decision='Layered ridges and offset shoulders. Relief inferred.')
    b['design']['reviewViews']=[c['id'] for c in b['views']]
    return b

def experiment(title,loop,proof,items,palette,family,aim,extra=None,**kw):
    shots=[view('Arrival',[0,5,-55],aim),view('Overview',[49,55,-66],[0,4,1],67),
           view('Reverse',[-17,6,38],aim),view('Joint',[0,6,-10],aim,68)]
    b=site(title,loop,proof,items,[route('Entry',[0,-65],[0,-4],[-20,-4],[-20,40]),
        route('Return',[-20,40],[0,40],[0,60])],shots,palette,family=family,**kw)
    if extra:b['views'].append(extra)
    b['design']['constraints']=['New assembly from physical functions. Hidden engineering inferred. No live machinery.']
    return b

def alpine():
    # Guide the rope over a return wheel. An open bay offsets the queue from the carrier.
    parts=[block(0,1,0,8,2,10),block(0,8.5,0,2.7,15,3,'frame'),block(0,16,0,10,1,9,'trim'),
        ring(0,14,0,5,.57,90,'accent'),pipe([[0,12,0],[0,17,0]],.82,'trim')]
    for j in range(6):parts.append(block(0,14,0,9.9,.4,.45,'frame',rotate=[0,j*30,0]))
    for x in (-5,5):
        parts += [pipe([[x,14,0],[x,13.5,16],[x,17,43],[x,25,75]],.13),
             block(x,15.75,43,.45,2.8,.52,'frame'),ring(x,16.45,43,.46,.16)]
    parts += [block(0,13.8,43,13,.9,2,'accent'),block(0,6.9,43,2,13.8,2,'frame')]
    items=[form('Bullwheel',12,11,parts,materials=STEEL,colliders=[
        dict(base=[0,0,0],size=[10,17,10]),dict(base=[0,0,43],size=[2,17,2])]),
        form('Gondola',7,27,[block(0,1.8,0,6,3,6,'accent'),block(0,4.8,0,5.82,3,5.82,'frame'),
            block(0,6.4,0,6.25,.48,6.25),pipe([[0,6.4,0],[1.7,8,0],[1.7,12,0],[0,13.5,0]],.23),
            block(-2.84,4.8,-2.9,.22,3,.22,'accent',count=3,step=[2.84,0,0])],
            mounted=True,y=0,materials=dict(STEEL,Form_frame='glazing')),
        base.house('QueueShelter',-41,7,90,1,covering='metal',masonry=None)]
    for sign in (-1,1):
        for j in range(5):items.append(dict(kind='tree',id=f'Spruce{sign+2}{j}',x=sign*(51+j*3),z=j*20-42,height=19+j,seed=150+j))
    return experiment('Alpine cable station','Queue to the west and follow the departing carrier',
        'Return wheel with radial spokes, rope and suspended cabin',items,
        [[158,166,158],[80,89,92],[63,80,92],[220,181,79],[202,56,34]],'industrial',[10,11,12],
        view('RopeSeat',[3,13,19],[7,14,11]),forms=[field(-77,-78,-77,79,32),field(76,-62,76,80,26)])

def tidal():
    # A winch and inclined cradle share a dry service spine. Water at one edge only.
    parts=[block(0,.62,0,10,1.24,6),pipe([[-4,3,0],[4,3,0]],1.35,'frame')]
    for x in (-3.6,3.6):
        parts += [dict(ring(x,3,0,2,.35),rotate=[0,90,0]),block(x,1.94,0,.63,3,3,'accent')]
    for i in range(16):parts.append(dict(ring(i*.38-2.85,3,0,1.47,.17,0,'trim'),rotate=[0,90,0]))
    parts.append(pipe([[0,4.2,0],[0,1.6,-14],[0,1.1,-30]],.15,'trim'))
    items=[form('Windlass',17,28,parts,materials=dict(STEEL,Form_trim='rope'),
          colliders=[dict(base=[0,0,0],size=[10,6,6])])]
    frame=[block(0,.35,-14,16,.7,1,'shell',count=15,step=[0,0,2])]
    for x in (-5,5):
        frame += [block(x,.82,0,.52,.35,30,'frame'),block(x,1.52,-6,1.1,1.1,8,'accent'),
            block(x*.77,3.1,-6,1,4,6,'trim',rotate=[0,0,-x*4])]
    items += [form('Cradle',17,-5,frame,materials=dict(STEEL,Form_shell='oak')),
        base.house('Chandlery',-40,9,90,covering='metal',masonry='brick')]
    for i in range(5):items.append(form(f'Fender{i}',34,i*13-27,[block(0,2,0,1.8,5,1.8),
        ring(0,3,0,1.1,.22,90),ring(0,2.45,0,1.1,.22,90)],materials=dict(WOOD,Form_trim='rope')))
    return experiment('Tidal repair yard','Move between winch apron and open slipping cradle',
        'Spool, wrapped cable, twin slip rails and angled supports',items,
        [[129,119,103],[134,95,50],[49,60,69],[174,137,91],[194,92,38]],'industrial',[16,3,1],
        view('Winch',[12,6,20],[17,3,28]),water=[dict(points=[[51,-93],[51,93]],width=31,level=-.7,depth=3)])

def tea():
    parts=[block(0,.75,0,18,1.5,30),block(0,13.5,0,23,.55,35,'frame',rotate=[0,0,6])]
    for sign in (-1,1):
        h=13.3+sign*.84
        parts += [block(sign*8,h/2, -14,.74,h,.8,'frame',count=5,step=[0,0,7]),
            block(sign*8,h-.36,0,.8,.7,30,'trim'),block(sign*8,8.2,0,.32,.25,28,'trim',
            count=7,step=[0,.6,0],rotate=[0,0,28]),block(sign*8,2.5,0,.5,2,28,'accent')]
    parts += [block(0,13,-15,22,.45,.54,'trim',count=11,step=[0,0,3],rotate=[0,0,6])]
    items=[form('VentilatedHouse',16,15,parts,materials=WOOD,colliders=[dict(base=[0,0,0],size=[18,1.5,30],walkable=True),
        dict(base=[-8,1.5,0],size=[.8,11,29]),dict(base=[8,1.5,0],size=[.8,12,29])])]
    for j,x in enumerate([11,21]):
        p=[block(0,3,0,4,.46,20,'frame'),block(0,3.3,0,3.6,.18,19.8,'accent'),
            block(-1.87,3.5,0,.25,.62,20,'trim',count=2,step=[3.74,0,0])]
        for side in (-1,1):p.append(block(side*1.7,1.5,-9,.42,3,.52,'frame',count=4,step=[0,0,6]))
        p.append(block(0,3.5,-10,4,.46,.23,'shell',count=6,step=[0,0,4]))
        items.append(form(f'Trough{j}',x,15,p,mounted=True,y=1.5,materials=dict(WOOD,Form_accent='canvas')))
    for i in range(4):
        x=-37-i*10
        items.append(form(f'Terrace{i}',x,12,[block(0,(i+1),0,10,2*(i+1),66),block(0,2*(i+1)+.75,-30,6,1.5,3,
            'accent',count=13,step=[0,0,5])],materials=dict(STONE,Form_accent='loam'),
            colors=dict(shell=[124,96,61],accent=[60,118,46])))
    b=experiment('Terraced tea drying house','Collect leaves and move through shaded withering troughs',
        'Deep overhang, slotted walls, cross bracing and open drying channels',items,
        [[116,139,62],[158,105,60],[66,64,50],[210,158,97],[95,139,58]],'woodland',[14,7,8],
        view('Withering',[16,7,3],[14,5,17]),
        grass=dict(regions=[dict(id='OrchardStrip',bounds=[-31,-21,-23,46],kind='meadow')]))
    b['instances'][0]['parts'].extend([block(0,.26,-16.5,8,.52,1),block(0,.51,-15.5,8,1.02,1)])
    b['instances'][0]['colliders'] += [dict(base=[0,0,z],size=[8,h,1],walkable=True) for z,h in [(-16.5,.52),(-15.5,1.02)]]
    b['routes'].append(route('Sorting',[16,1.5,1],[16,1.5,29]))
    return b
