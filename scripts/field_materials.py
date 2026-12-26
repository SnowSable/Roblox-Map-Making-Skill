"""Surface taxonomy and periodic fine structure. All dimensions are in studs.
Photos supply observations only. No external pixels are copied into maps.
"""
import math
import re
import numpy as np
from PIL import Image

SPAN = dict(glazing=6,canvas=2.4,sheer=1.6,rope=1.2,painted_steel=6,raw_steel=4,cast_iron=2.2,
            oak_end=2.5,oak=6,sash=3,rounded_stone=2.8,sidewalk=5,slate_face=3,
            glazed_clay=3,lead_sheet=4,wet_sand=8,river_gravel=5,wet_rock=4,
            flow=10,loam=10,hardstand=14,bark=4,ballast=5,canvas_wet=2.4,
            fabric=2.5,cobble=8,rice_paper=2.5)
import mineral
SPAN.update(mineral.SPAN)
ROLES=dict(Canvas="canvas",Sheer="sheer",Rope="rope",PaintedSteel="painted_steel",
    RawSteel="raw_steel",CastIron="cast_iron",OakEnd="oak_end",OakPlank="oak",
    SashWood="sash",CobbleFace="rounded_stone",MortarBed="mortar",Sidewalk="sidewalk",
    SlateFace="slate_face",GlazedClay="glazed_clay",ClayPan="clay",LeadSheet="lead_sheet",
    LanternPaper="rice_paper",WetBank="wet_sand",RiverBed="river_gravel",BarGravel="rounded_stone",WetRock="wet_rock")
METALLIC={"metal","bronze","raw_steel","painted_steel","cast_iron","lead_sheet","rust","band"}
INDUSTRIAL={"Form_frame":"raw_steel","Form_trim":"painted_steel","Form_shell":"painted_steel",
            "Form_accent":"paint","Reinforcement":"raw_steel","Vent":"cast_iron"}
HIGH=dict(ROLES,Glass="glazing",Pane="glazing",EntryGlass="glazing",LampGlass="glazing",IronDrain="cast_iron",Kerbstone="sidewalk",Setts="rounded_stone",Fold="canvas",
          Voile="sheer",Water="flow",Plank="oak",RootFlare="bark",BankRock="wet_rock")
def assign(kit,styles,kind,spec,brief):
    """Resolve the finish before static batching and retain the selection reason."""
    family=spec.get("finishFamily",brief.get("finishFamily"))
    label=" ".join(str(spec.get(k,"")) for k in ("label","use","substrate","assembly"))
    from binding_proof import override
    custom,locks=override(brief,spec)
    choices=dict(HIGH)
    if 'Talus' in kit.groups and 'Talus' not in styles:
        parent=spec.get('geology','granite' if kind=='terrain' else 'sandstone')
        choices['Talus']='geo_'+mineral.identify(parent if parent!='ochre' else 'sandstone')
    if family=="industrial" and kind=="form":
        choices.update(INDUSTRIAL)
        if re.search("platform|concrete|foundation|pier|abutment",label,re.I):
            choices["Form_shell"]="concrete"
    if kind=="terrain":
        if not brief.get("galaxy") and not brief.get("zone") and not brief.get("terrain",{}).get("canyonFloor"):
            choices["Ground"]="hardstand" if family=="industrial" else "loam"
    if kind in ('rockWall','cliff','canyonWall','butte','mesa','ridge'):
        geo=spec.get('geology','granite' if kind in ('rockWall','cliff') else 'sandstone')
        choices['Outcrop']='geo_'+('sandstone' if geo=='ochre' else mineral.identify(geo))
    if kind=="building":
        choices["Gutter"]="lead_sheet"
        if spec.get("covering","slate")=="slate": choices["Shingle"]="slate_face"
        if spec.get("covering")=="metal":choices.update(Shingle="lead_sheet",Roof="lead_sheet",Ridge="lead_sheet")
    if kind in ("pine","orchard","garden","woodland","golden","sakura"):choices["Wood"]="bark"
    if family=="plain" and kind=="form":choices={k:v for k,v in choices.items() if not k.startswith("Form_")}
    rules={}
    for role,faces in kit.groups.items():
        if not faces:continue
        if role in custom:rule="component" if role in spec.get("materials",{}) else "brief"
        elif role in kit.textures:rule="authored UV"
        elif role in choices:
            styles[role]=choices[role];rule="assembly" if role.startswith("Form_") else "substrate"
        else:rule="finish family" if role in styles else "role default"
        if role in custom:styles[role]=custom[role]
        if role in spec.get('heroRoles',brief.get('heroRoles',[])) and role in styles and not styles[role] and role not in kit.textures:
            raise ValueError("Unbound hero surface "+role)
        rules[role]=rule
    return rules

def tile(kind,n,encode,proof=None):
    """Bake periodic pigments and related response maps without lighting in albedo."""
    seed=2701+sum((i+1)*ord(c) for i,c in enumerate(kind))
    rng=np.random.default_rng(seed)
    y,x=np.mgrid[:n,:n].astype("f")/n
    def noise(w,h=None):
        a=rng.standard_normal((h or w,w),dtype='f')
        # Include wrapped samples in the bicubic footprint.
        padded=Image.fromarray(np.pad(a,2,mode='wrap'))
        return np.asarray(padded.resize((n,n),Image.Resampling.BICUBIC,box=(2,2,w+2,(h or w)+2)))
    a,b=x*math.tau,y*math.tau
    zones=noise(5)*.6+noise(11)*.32
    grain=noise(113)*.56+noise(221)*.44
    chips=noise(42)
    pit=np.clip((-grain-.97)*2,0,1)
    height=.05*chips+.026*grain-.12*pit
    value=217+11*zones+14*chips+12*grain-33*pit
    rough=.77+.046*chips+.07*pit
    metal=np.zeros_like(x)
    tint=zones*.02
    if kind in mineral.SPAN:
        value,height,rough,tint=mineral.field(kind,n,noise,x,y,grain,chips,zones)
        if kind in ('geo_basalt','geo_volcanic'):
            # Keep the centre of the periodic basalt crack off the wrap. Move the
            # complete material together, across all resolutions and response maps.
            value,height,rough,tint=(np.roll(v,n//16,axis=1) for v in (value,height,rough,tint))
    elif kind in ("canvas","fabric","canvas_wet","sheer","rope"):
        freq={"rope":16,"canvas":44,"sheer":80,"fabric":58,"canvas_wet":44}[kind]
        u=(a+(.47*np.sin(b)*.02))*freq
        v=(b+.006*np.sin(3*a))*freq
        warp=(1+np.cos(u))/2
        weft=(1+np.cos(v))/2
        over=.5+.48*np.sin(u/2+math.pi/2)*np.sin(v/2+math.pi/2)
        fiber=(warp*over+weft*(1-over))
        if kind=="rope":fiber=.5+.36*np.sin(9*a+17*b)+.14*np.sin(57*a+109*b)
        scale=.6 if kind=="sheer" else 1
        height=scale*(.24*fiber+.018*grain)
        wet=(.55+.3*np.tanh(zones)) if kind=="canvas_wet" else 0.
        value=207+34*fiber+5*zones+3*grain-43*wet
        rough=.89-.12*fiber+.038*grain-.39*wet
    elif kind in ("raw_steel","painted_steel","cast_iron","lead_sheet"):
        brush=noise(7,185)*.7+.3*noise(8,340)
        value=227+6*zones+5*brush
        rough=.29+.04*brush+.038*zones
        height=.009*brush
        metal[:]=1
        if kind=="lead_sheet":
            value-=18+7*chips;rough+=.29+.055*chips;height+=.022*chips
        if kind=="cast_iron":
            value-=15+16*pit;rough+=.28+.065*grain;height+=.032*grain-.044*pit
        if kind=="painted_steel":
            wear=zones+.36*chips+.12*grain
            loss=np.clip((wear-1.38)*13,0,1)
            metal=np.clip((wear-1.57)*18,0,1)
            rim=loss-metal
            height+=.008*grain-.065*loss
            rough=.47+.04*zones+.022*grain+.34*rim-.21*metal
            tint+=rim*.44;value-=59*rim+20*metal
    elif kind in ("oak","oak_end","sash","bark"):
        if kind=="oak_end":
            f=2*math.pi*13*np.hypot(np.sin(a*.5),.86*np.sin(b*.5))+.6*noise(7)
        else:
            f=38*b+4*np.sin(2*a+np.sin(b))+.3*noise(7,99)+np.sin(7*b)*2
        fiber=np.abs(np.sin(f))
        pore=noise(12,135)
        value=225-26*fiber+7*grain+9*pore
        height=.038*fiber+.022*pore
        rough=.58+.11*fiber-.065*pore
        tint+=.07*fiber
        if kind=="bark":
            split=np.exp(-6*np.abs(noise(28,4)+.12*chips))
            height=.071*chips+.04*grain-.27*split
            value-=63*split;rough+=.12
        if kind=="sash":rough-=.23;value+=12;height*=.4
    elif kind in ("rounded_stone","river_gravel","cobble","ballast"):
        # Periodic, jittered Voronoi pockets give rounded crowns rather than brick courses.
        num={"rounded_stone":15,"river_gravel":22,"cobble":9,"ballast":18}[kind]
        cells=rng.random((num,num,3),dtype="f")
        cx=x*num+.06*chips;cy=y*num+.06*zones
        u=np.floor(cx).astype(int);v=np.floor(cy).astype(int)
        d=np.full_like(x,10);e=d.copy();tone=d.copy()
        for i in (-1,0,1):
            for j in (-1,0,1):
                t=cells[(u+i)%num,(v+j)%num]
                dist=(cx-u-i-.15-.70*t[:,:,0])**2+(cy-v-j-.15-.7*t[:,:,1])**2
                tone=np.where(dist<d,t[:,:,2],tone)
                e=np.minimum(e,np.maximum(d,dist));d=np.minimum(d,dist)
        crown=np.tanh(6*(np.sqrt(e)-np.sqrt(d)))
        amp=.21 if kind=="rounded_stone" else 1
        height=.026*grain+amp*(.3*crown-.11*d)
        value=209+8*grain+amp*(42*tone-48*(1-crown)-12*d)
        rough=.84-.23*crown+.035*grain
        if kind=="river_gravel":value*=.85;rough-=.25
        if kind=="ballast":rough+=.14;height+=.06*chips
    elif kind=="rice_paper":
        fibre=noise(148,19)*.7+noise(33,133)*.3
        rim=np.maximum(0,np.cos(a))**480
        height=.017*fibre+.008*grain+.042*rim
        value=231+9*zones+7*fibre+3*grain-16*rim
        rough=.76+.08*fibre+.046*zones
        tint=.034*fibre+.028*zones
    elif kind=="glazing":
        height=.02*zones;value=242+4*zones-8*pit;rough=.14+.05*zones+.07*pit
    elif kind=="flow":
        ripples=noise(9,69)+.45*noise(15,98)
        value=238+3*grain+3*ripples
        height=.064*ripples+.019*noise(13,164)
        rough=.16+.025*ripples
    elif kind in ("wet_sand","wet_rock"):
        wet=.63+.35*np.tanh(zones+.25*chips)
        if kind=="wet_sand":height=.02*noise(19,111)+.011*grain
        value-=51*wet;rough-=.49*wet
    elif kind=="slate_face":
        split=noise(12,48)
        height=.053*split+.01*grain;value+=13*split;rough-=.19+.05*split
    elif kind=="sidewalk":
        broom=noise(205,8)
        height+=.02*broom;rough-=.045*broom;value+=5*broom
    elif kind=="glazed_clay":
        height=.012*grain-.04*pit;rough=.21+.05*zones+.16*pit;value=231+9*zones-12*pit
    elif kind=="loam":
        value-=18*pit+11*chips;rough+=.094;height+=.051*noise(70)
    elif kind=="hardstand":
        roller=noise(4,54)
        value+=9*roller-21*pit;rough-=.075+.041*roller;height+=.014*roller
    else:raise ValueError(kind)
    rgb=np.stack((value*(1+tint*.55),value,value*(1-tint)),2)
    scale=n/512
    normal=np.stack(((np.roll(height,1,1)-np.roll(height,-1,1))*scale,
        (np.roll(height,-1,0)-np.roll(height,1,0))*scale,np.ones_like(x)),2)
    normal/=np.linalg.norm(normal,axis=2,keepdims=True)
    cavity=np.ones_like(x)
    if kind in mineral.SPAN:
        radius=max(1,n//128)
        mid=sum(np.roll(height,t,axis) for axis in (0,1) for t in (-radius,radius))*.25
        cavity-=np.clip((mid-height)*.36,0,.12)
    if proof is not None:proof.update(height=height,cavity=cavity)
    return [encode(rgb),encode((normal+1)*127.5),encode(255*np.stack((cavity,np.clip(rough,.065,.98),metal),2))]

