"""Section-driven towers. Front = -Z, viewer's right = -X on the front face."""
import math
from environment_sites import block, loft, pipe, ring, form

FACES={'front':0,'right':90,'back':180,'left':270}
TYPES=('civic','gateway','station','turret','beacon','watch','bell','pavilion')
COLORS=dict(shell=[196,168,125],frame=[66,51,47],trim=[230,204,155],accent=[202,139,56],
            roof=[49,83,86],ink=[27,32,40],plate=[255,238,186],backlight=[253,225,159],door=[122,57,37])
FINISHES={'Form_'+k:v for k,v in dict(shell='limestone',frame='oak',trim='limestone',accent='bronze',
          roof='slate_face',ink='cast_iron',plate='painted_steel',backlight='glazing',door='boards').items()}

def angles(time):
    h,m=map(int,time.split(':'))
    if not 0<=m<60 or not 0<=h<24: raise ValueError('Time must be HH:MM')
    return (h%12)*30+m*.5,6*m

def build(name,x,z,opts=None,quality='high'):
    cfg=dict(opts or {})
    kind=cfg.get('type','civic')
    if kind not in TYPES: raise ValueError('Unsupported tower section '+kind)
    stud=quality.startswith('stud')
    level={'high':3,'medium':2,'low':1,'slop':0,'auto':2}[quality.removeprefix('stud')]
    high=level==3
    gateway=kind=='gateway'
    openbase=kind in ('station','pavilion')
    turret=kind=='turret'
    clock=cfg.get('clock',kind not in ('beacon','watch','bell'))
    bell=cfg.get('bell',kind in ('civic','gateway','bell'))
    w,d=cfg.get('footprint',[14,13] if not turret else [9,9])
    shaft=cfg.get('shaft',13 if not turret else 1)
    stage=cfg.get('clockHeight',12 if not turret else 8)
    bay=cfg.get('bay',8)
    cap=cfg.get('roofHeight',9 if kind not in ('station','pavilion') else 2)
    faces=cfg.get('faces',list(FACES)) if clock else []
    r=cfg.get('diameter',min(w,d,stage)*.67)/2
    if min(w,d)<7 or shaft<1 or stage<4 or cap<=0 or (bell and bay<6):raise ValueError('Check tower stage sizes')
    if len(set(faces))!=len(faces) or any(f not in FACES for f in faces) or (clock and not faces):
        raise ValueError('Choose unique exposed clock faces')
    if clock and (r<1.5 or 2*r+1.3>=min(stage,*[d if FACES[f]%180 else w for f in faces])):
        raise ValueError('Clock needs clear bearing edges')
    hd,md=angles(cfg.get('time','10:10'))
    parts=[]
    boxes=[]
    center=shaft+stage/2
    top=shaft+stage
    def add(label,p):
        p['part']=label
        parts.append(p)
    def box(label,*args,**kwargs):add(label,block(*args,**kwargs))
    def wall(f,label,p):
        yaw=FACES[f]
        X,Y,Z=p.get('at',[0,0,0])
        c,s=round(math.cos(math.radians(yaw))),round(math.sin(math.radians(yaw)))
        p.update(at=[c*X+s*Z,Y,c*Z-s*X],faceYaw=yaw)
        add(f+'.'+label,p)
    def post(label,X,Z,start,end,width,role):
        box(label,X,(start+end)/2,Z,width,end-start,width,role)
    def slab(label,y,h,extra,role):
        box(label,0,y,0,w+extra,h,d+extra,role)
    def collision(X,Z,y,W,H,D):
        boxes.append(dict(base=[X,y,Z],size=[W,H,D]))
    half=min(w,d)/2
    if gateway:
        opening=cfg.get('opening',min(8,w-3))
        a=opening/2
        spring=shaft-a-.6
        if a<2 or spring<7.5 or opening>w-2:raise ValueError('Insufficient gateway clearance')
        n=(6,10,16,24)[level]
        outline=[[-w/2,0],[-a,0]]+[[round(-a*math.cos(i*math.pi/n),8),spring+a*math.sin(i*math.pi/n)] for i in range(n+1)]+[[a,0],[w/2,0],[w/2,shaft],[-w/2,shaft]]
        add('arch',dict(op='profile',outline=outline,depth=d,role='shell'))
        for side in (-1,1):
            collision(side*(w+opening)/4,0,0,(w-opening)/2,shaft,d)
        collision(0,0,spring,opening,shaft-spring,d)
        for f in ('front','back'):
            for side in (-1,1):
                wall(f,'jamb',block(side*(a+.29),spring/2,-d/2,.58,spring,.72,'trim'))
            for i in range(n):
                path=[[rad*math.cos((i+t)*math.pi/n),spring+rad*math.sin((i+t)*math.pi/n)]
                      for rad,t in ((a,.025),(a,.975),(a+.6,.975),(a+.6,.025))]
                wall(f,'voussoir',dict(op='profile',outline=path,depth=.68,at=[0,0,-d/2],role='accent' if i in (n//2-1,n//2) else 'trim'))
    elif openbase:
        for a in (-1,1):
            for b in (-1,1):
                X,Z=a*(w/2-1),b*(d/2-1)
                post('pier',X,Z,0,shaft,1.25,'frame')
                box('shoe',X,.58,Z,1.95,1.16,1.95,'trim')
                collision(X,Z,0,2,shaft,2)
        if kind=='station':
            collision(0,d/2-.78,0,w-1,shaft,1.54)
            for i in range(1,4):
                box('tie',0,i*shaft/4,d/2-1,w-1,.55,.8,'roof')
            for side in (-1,1):
                post('rail',side*1.1,d/2-.36,0,shaft,.18,'ink')
            if level:box('rung',0,.6,d/2-.36,2.24,.13,.15,'ink',count=int(shaft),step=[0,1,0])
    else:
        slab('base',shaft/2,shaft,0,'shell')
        slab('plinth',.52,1.04,.55,'trim')
        collision(0,0,0,w+.55,shaft,d+.55)
        if shaft>=10 and not turret:
            box('closed-door',0,4.52,-d/2-.12,4.8,9,.25,'door')
            for sign in (-1,1):
                box('jamb',sign*2.66,4.6,-d/2-.21,.56,9.2,.73,'trim')
            box('lintel',0,9.55,-d/2-.22,6.52,.75,1.06,'trim')
            if level>1:
                for i in range(3):box('strap',0,1.4+i*3,-d/2-.31,4.8,.21,.16,'ink')
                box('stile',0,4.48,-d/2-.32,.17,8.95,.16,'frame')
                for f in ('back','right','left'):
                    V=(w if FACES[f]%180 else d)/2
                    for u in (-1.7,1.7):
                        wall(f,'vent',block(u,shaft*.55,-V,1.7,4.75,.18,'ink'))
                        wall(f,'sill',block(u,shaft*.55-2.48,-V,2.34,.37,.83,'trim'))
                        for j in range(7):wall(f,'louvre',block(u,shaft*.55-1.98+j*.66,-V-.16,1.68,.21,.43,'frame',rotate=[30,0,0]))
    if turret:
        slab('curb',.37,.74,1.15,'frame')
        slab('flashing',.73,.16,1.52,'roof')
    slab('seat',shaft,.55,1.48,'frame')
    slab('chamber',center+.06,stage-.12,0,'shell')
    for a in (-1,1):
        for b in (-1,1):
            bottom=shaft if openbase else 0
            post('corner',a*(w/2-.28),b*(d/2-.28),bottom,top,.91,'frame')
            if high:
                for i in range(int((top-bottom)/1.9)):
                    box('quoin',a*(w/2-.26),bottom+.53+i*1.9,b*(d/2-.26),1.21,1.02,1.21,'trim')
    if high:
        for f,yaw in FACES.items():
            W,V=(d,w) if yaw%180 else (w,d)
            for u in range(1,int(W/2)):
                wall(f,'corbel',block(2*u-W/2,top-.45,-V/2-.32,.52,.96,.99,'frame'))
    for f in faces:
        V=(w if FACES[f]%180 else d)/2
        def place(tag,p):wall(f,tag,p)
        n=(12,20,36,60)[level] if not stud else (12,16,24,36)[level]
        def disc(tag,depth,radius,thick,role):
            place(tag,dict(op='sweep',path=[[0,0,0],[0,0,-thick]],at=[0,center,-V-depth],sides=n,radius=radius,role=role))
        disc('drum',-.04,r+.33,.34,'ink')
        disc('dial',.29,r,.09,'backlight' if cfg.get('lit') else 'plate')
        if level:
            place('bezel',dict(ring(0,center,-V-.36,r,.17,0,'accent'),segments=n))
        if high:
            place('inside',dict(ring(0,center,-V-.399,r*.75,.027,0,'accent'),segments=n))
            for j in range(4):
                t=math.radians(45+90*j)
                place('anchor',dict(op='sweep',path=[[0,0,0],[0,0,-.155]],at=[r*.81*math.sin(t),center+r*.81*math.cos(t),-V-.31],sides=6,radius=r*.018,role='accent'))
        def radial(tag,angle,dist,length,width,depth,role='ink'):
            t=math.radians(angle)
            place(tag,block(-dist*math.sin(t),center+dist*math.cos(t),-V-depth,width,length,.062,role,rotate=[0,0,angle]))
        for i in range(12):
            if level==0 and i%3:continue
            radial('hour-mark',30*i,r*.855,r*(.165 if i%3 else .20),r*(.052 if i%3 else .085),.427)
        if high and not stud:
            for i in range(60):
                if i%5:radial('minute-mark',6*i,r*.916,r*.049,r*.019,.427)
        for label,deg,L,width,depth in [('hour',hd,.56,.112,.51),('minute',md,.79,.066,.601)]:
            radial(label,deg,r*(L-.13)/2,r*(L+.13),width*r,depth)
        disc('boss',.38,.106*r,.287,'accent')
        if high:disc('pin',.66,.051*r,.075,'ink')
    slab('cornice',top+.34,.74,1.97,'frame')
    slab('drip',top+.82,.28,2.31,'trim')
    eave=top+.96
    lantern=kind in ('watch','beacon') or bell
    if lantern:
        base=eave
        eave+=bay
        for a in (-1,1):
            for b in (-1,1):
                X,Z=a*(w/2-1.6),b*(d/2-1.6)
                post('belfry-post',X,Z,base,eave,1.12,'frame')
                for y in (base+.36,eave-.36):
                    box('capital',X,y,Z,1.58,.72,1.58,'trim')
        for f,yaw in FACES.items():
            W,V=(d,w) if yaw%180 else (w,d)
            u,v=W/2-1.6,V/2-1.6
            wall(f,'wall-plate',block(0,eave-.39,-v,u*2+.92,.78,1,'frame'))
            if level>0:
                for sign in (-1,1):
                    wall(f,'brace',pipe([[sign*u,eave-2.68,-v],[sign*(u-2.36),eave-.36,-v]],.26,role='frame',sides=6))
            if kind in ('beacon','watch'):
                wall(f,'guard',block(0,base+2.65,-v,2*u,.23,.24,'ink'))
                for j in range(1,7):wall(f,'rail',block(u*(j/3.5-1),base+1.3,-v,.15,2.6,.15,'ink'))
        if bell:
            R=min((half-2.28-.64)/1.70,bay*.30)
            if R<=0:raise ValueError('No room to swing bell')
            box('yoke',0,eave-1.21,0,w-2,.95,.78,'frame')
            post('hanger',0,0,eave-2.1,eave-1,.54,'ink')
            add('bell',loft([[eave-1.85-R*h,R*q,R*q] for h,q in [(1.58,1),(1.46,.99),(1.19,.76),(.52,.63),(.17,.52),(0,.19)]],(8,10,18,28)[level],'accent'))
            post('clapper',0,0,eave-2.25-R*1.58,eave-1.7,.46,'ink')
        elif kind=='beacon':
            post('signal',0,0,base+1,eave-1,3,'backlight')
            post('socket',0,0,base,base+1,3.6,'ink')
    span=max(w,d)/2+(.74 if lantern else 1.6)
    if kind=='pavilion':slab('shelter',shaft-.45,.42,6,'roof')
    box('eaves',0,eave+.14,0,2*span+.18,.36,2*span+.18,'roof')
    def roof(y,radius):
        return [eave+.32+y,radius*math.sqrt(2),radius*math.sqrt(2),0,0,45]
    tiers=(3,5,7,10)[level]
    if stud:
        for j in range(tiers):
            R=span*(1-j/tiers)
            box('roof-course',0,eave+.32+cap*(j+.5)/tiers,0,R*2,cap/tiers,R*2,'roof')
    else:
        add('roof',loft([roof(0,span),roof(.12*cap,span*.8),roof(cap,.32)],4,'roof'))
        if level>=2:
            for a in (-1,1):
                for b in (-1,1):
                    add('hip-seam',pipe([[a*q,eave+.32+y,b*q] for q,y in [(span,0),(.8*span,.12*cap),(.32,cap)]],.106,'accent',sides=6))
            if high:
                for j in range(1,8):
                    y=cap*(.12+.88*j/8)
                    q=.8*span*(1-j/8)+.32*j/8
                    add('flashing',loft([roof(y-.06,q+.125),roof(y+.04,q+.04)],4,'roof'))
    tip=eave+cap+.32
    post('finial',0,0,tip,tip+1.27,.39,'accent')
    collision(0,0,shaft,w,tip-shaft,d)
    return form(name,x,z,parts,assembly=kind+' tower',colors={**COLORS,**cfg.get('colors',{})},
        materials={**FINISHES,**cfg.get('materials',{})},colliders=boxes,section=dict(shaft=shaft,
        center=center,bay=bay if lantern else 0,top=tip,ratio=round(2*r/w,4) if clock else 0,
        sill=center-r if clock else None,diameter=2*r if clock else 0,width=w,roofHeight=cap,eaveThrow=[span-w/2,span-d/2],
        ratios={f:round(2*r/(d if FACES[f]%180 else w),4) for f in faces},
        faces=faces,time=cfg.get('time','10:10'),access='through' if gateway else 'sheltered' if openbase else 'closed',
        service='rear ladder' if kind=='station' else 'external'),tower=cfg)

def expand(brief):
    from discovery import interpret
    req=interpret(brief.get('concept') or '')
    deny=req['exclude']
    bound=brief.get('boundary')
    if isinstance(bound,dict) and bound.get('scene','mountain')=='mountain':
        if 'snow' in deny:bound['snow']=False
        for key,word in [('volcanic','volcan'),('plateau','mesa'),('plateau','plateau'),('rolling','rolling')]:
            if word in req['positive']:bound.setdefault('landform',key)
    for i,o in enumerate(brief.get('instances',[])):
        if 'tower' not in o:continue
        cfg=dict(o['tower'])
        if 'bell' in deny:cfg['bell']=False
        if 'spire' in deny:cfg['roofHeight']=min(1.25,cfg.get('roofHeight',1.25))
        if 'dial' in deny or 'clock' in deny:cfg['clock']=False
        spec=build(o['id'],o['x'],o['z'],cfg,brief.get('quality','auto'))
        brief['instances'][i]={**o,**spec}
    return brief
