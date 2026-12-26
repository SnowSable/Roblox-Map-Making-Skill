"""One exterior opening schedule for ordinary facades, occupied rooms and their masonry."""

import math

import fanlight
import window_dressing
from construction import report
from interior_plan import chunks
from kit_geometry import tint
from pieces import WOOD, STONE


def regular(spec,w,d,sx,sy):
    """Convert a modular bay brief to the same centered wall lines as an interior plan."""
    floors,bays = spec.get("floors",2),spec.get("bays",3)
    style = spec.get("style","shop")
    sealed = bool(spec.get("facadeOnly") or (spec.get("interior") or {}).get("access")=="facade")
    walls=[]
    for floor in range(floors):
        for side,axis,datum in (("front","x",.5),("back","x",d-.5),
                                ("west","z",.5),("east","z",w-.5)):
            length = w if axis=="x" else d
            gaps=[]
            name = "L"+str(floor)+side
            def add(at,width,sill,height,kind="window",label=None):
                if min(width,height)<=0 or sill<0 or sill+height>11*sy-.45:
                    raise ValueError("invalid opening on "+name)
                gaps.append(dict(id=label or name+"_"+str(at),at=at,width=width,
                                 bottom=sill,height=height,kind=kind))
            if side=="front":
                for j in range(bays):
                    x = (j+.5)*8*sx
                    if not floor and j==bays//2:
                        add(x,5*sx,0,8.25*sy,"closed" if sealed else "door","entry")
                    elif style=="shop" and not floor:
                        add(x,6*sx,1.1*sy,6.9*sy)
                    else:
                        add(x,4.5*sx,3*sy,5*sy)
            elif name in spec.get("elevationWindows",{}):
                for at,width,sill,height in spec["elevationWindows"][name]:
                    add(at,width,sill,height)
            elif side not in spec.get("hiddenSides",[]) and spec.get("returnWindows",True):
                if axis=="z" and d>=11 and not (side=="east" and spec.get("stairs")):
                    # Keep the two corners and the drain shoe clear.
                    add(d*.47,min(4.1*sx,d*.36),3.33*sy,4.41*sy)
                elif side=="back" and bays>=3:
                    add(w*.5 if floor else w*.22,4.15*sx,4.2*sy,3.58*sy)
            if not floor and side=="back" and spec.get("serviceDoor"):
                add(w*.5,5*sx,0,8.25*sy,"closed" if sealed else "door","service")
            start = .5 if axis=="z" else 0
            walls.append(dict(id=name,axis=axis,x=start if axis=="x" else datum,
                              z=datum if axis=="x" else start,level=floor,
                              end=length-start,gaps=gaps,outer=True))
    return walls


def build(k,spec,w,d,H,walls,wall,wood=WOOD,stone=STONE,indoor=None):
    """All values in studs, center X at the front threshold. Only structural pieces collide."""
    openings = report(k)["openings"] = []
    elevations = report(k)["elevations"] = []
    tier = spec.get("_tier","high")
    style = spec.get("style","shop")
    real = bool(indoor) or not (spec.get("facadeOnly") or
           (spec.get("interior") or {}).get("access")=="facade")
    t = .76 if indoor else 1.
    wall_height = H-.48 if indoor else H
    outer = t/2
    idx = 0
    for line in walls:
        if not line["outer"]:
            continue
        axis = line["axis"]
        xdir = axis=="x"
        front = line["z"]<d/2 if xdir else line["x"]<w/2
        side = ("front" if front else "back") if xdir else ("left" if front else "right")
        sign = 1 if front else -1
        normal = line["z"] if xdir else line["x"]-w/2
        datum = line["level"]*H
        extent = w if xdir else d
        offsets = (-outer if xdir else outer) if indoor else (0 if xdir else .5)
        openings_here = []
        elevations.append(dict(id=line["id"],side=side,axis=axis,base=datum,top=datum+wall_height,
             origin=normal-outer*sign,sign=sign,min=-outer if indoor else 0,
             max=extent+(outer if indoor else 0),openings=openings_here))

        def center(u,depth=0):
            return (u-w/2,normal+sign*depth) if xdir else (normal+sign*depth,u)

        def band(role,c,u,y,length,h,thick,depth=0,solid=False):
            x,z = center(u,depth)
            size = (length,h,thick) if xdir else (thick,h,length)
            if min(size)<=0:
                raise ValueError("invalid "+role+" bearing on "+line["id"])
            k.box(role,c,(x,datum+y+h/2,z),size)
            if indoor and solid:
                indoor["collision"].append([role,x+w/2,datum+y,z,*size])

        for a,b,gap in chunks(line):
            if not gap:
                if a==line[axis]:
                    a=offsets
                if b==line["end"]:
                    b=extent-offsets
            m,width=(a+b)*.5,b-a
            if not gap:
                band("Wall",wall,m,0,width,wall_height,t,solid=True)
                if indoor:
                    band("Panel",wood,m,.36,width,2.37,.088,outer+.033)
                    band("Base",tint(wood,.66),m,0,width,.36,.16,outer+.067)
                    band("Trim",stone,m,2.73,width,.14,.15,outer+.064)
                    band("Beam",wood,m,wall_height-.72,width,.72,.2,outer+.082)
                    if width>3:
                        count=math.ceil(width/7.2)
                        for j in range(count):
                            u=a+(j+.5)*width/count
                            band("Post",wood,u,0,.37,wall_height,.154,outer+.124)
                            band("Joinery",stone,u,wall_height-1.1,.67,.38,.25,outer+.12)
                if width>.21:
                    band("Foundation",stone,m,-.16,width,.49,.22,-outer-.092)
                    band("Coping",stone,m,.33,width,.088,.276,-outer-.11)
                continue
            sill,h = gap["bottom"],gap["height"]
            head = sill+h
            px,pz = center(m)
            is_window = gap["kind"]=="window"
            arched = is_window and spec.get("window",{}).get("shape")=="arch" and spec.get("glass","clear")=="clear"
            opening = dict(id=gap["id"],side=side,kind=gap["kind"],arch=arched,
                           axis=axis,level=line["level"],u=m,cut=[a,b,datum+sill,datum+head],
                           at=[px,datum+sill,pz],depth=t,clearWidth=width,clearHeight=h)
            openings_here.append(len(openings))
            openings.append(opening)
            band("Wall",wall,m,head,width,wall_height-head,t,solid=True)
            if sill:
                band("Wall",wall,m,0,width,sill,t,solid=True)
                band("Coping",stone,m,sill-.197,width+.64,.19,t+.79,-.16)
                band("SashWood",wood,m,sill-.051,width,.051,t+.23,.06)
            else:
                # The tread spans the full wall and meets both the landing and the finished floor.
                band("Coping",stone,m,-.086,width+.23,.137,t+.92,-.18)
                band("Inlay",(190,145,69),m,.051,width,.021,.084,-outer-.26)
                opening["clearHeight"] -= .072
            jamb_height = h-width/2 if arched else h
            for boundary,direction in ((a,-1),(b,1)):
                u = boundary+direction*.134
                band("Jamb",wood,u,sill,.268,jamb_height,t+.13)
                band("Joinery",stone,u,sill,.29,jamb_height,.224,-outer-.108)
                band("SashWood",wood,u,sill,.308,jamb_height,.119,outer+.085)
                if not sill:
                    band("Coping",stone,u,0,.308,.5,.37,-outer-.132)
                if not arched:
                    band("Seal",(60,45,33),u,sill,.056,jamb_height,.036,-outer-.231)
            if not arched:
                band("Coping",stone,m,head,width+.96,.344,t+.55,-.11)
                band("Joinery",wood,m,head+.344,width+1.02,.085,.43,-outer-.201)
            if not is_window:
                fitted = (gap["kind"]=="closed" or gap["id"] in spec.get("doorways",{})
                          or gap["id"]=="entry" and spec.get("entry"))
                if fitted:
                    from entrances import fit
                    cfg=spec.get("doorways",{}).get(gap["id"],spec.get("entry",{}))
                    yaw = (0 if sign>0 else 180) if xdir else (90 if sign>0 else -90)
                    default = ("steel" if indoor and indoor["brief"]["style"]=="industrial" else
                               "panel" if indoor else {"shop":"shop","shoji":"shoji"}.get(style,"fourPanel"))
                    tag = "Entry" if gap["id"]=="entry" and not indoor else "Entry"+str(len(getattr(k,"entries",[])))
                    fit(k,dict(entry=cfg),(width,h),(px,datum,pz),tier,default,yaw,tag,gap["kind"]=="closed")
                continue
            if spec.get("glass")=="open":
                continue
            display = side=="front" and not line["level"] and style=="shop"
            use = (indoor["brief"]["use"] if indoor else
                   "shop" if display else "shoji" if style=="shoji" else "house")
            if arched:
                fanlight.insert(k,spec,idx,px,datum+sill,pz,width,h,tier,use,real,axis,sign,t)
            else:
                role = {"sky":"Pane","night":"Glow"}.get(spec.get("glass"),"Glass")
                color = (255,192,100) if role=="Glow" else (158,197,220)
                def vertex(u,v):
                    x,z = center(u)
                    return x,datum+v,z
                pane = [vertex(a,sill),vertex(a,head),vertex(b,head),vertex(b,sill)]
                k.face(role,color,*(pane if (sign==1)==xdir else pane[::-1]))
                cols,rows = ((5,5) if style=="shoji" else (3 if display else 2,2))
                for j in range(cols+1):
                    band("SashWood",wood,a+width*j/cols,sill,.117,h,.165,-.07)
                for j in range(rows+1):
                    v = sill+(.714 if j==1 and rows==2 else j/rows)*h
                    band("SashWood",wood,m,v-.056,width,.112,.184,-.082)
                window_dressing.dress(k,spec,idx,px,datum+sill,pz,width,h,tier,use,real,axis,sign)
            size = (width,h,.075) if xdir else (.075,h,width)
            if indoor:
                indoor["collision"].append(["Glass",px+w/2,datum+sill,pz,*size])
            else:
                k.blocks.append(("GlazingBarrier",stone,(px,datum+sill+h/2,pz),size,0))
            if display and not indoor and spec.get("awning",True):
                from fabric_build import canopy
                canopy(k,dict(at=[px,datum+head-.52,-2.79],size=[width+.78,.42],span=2.73,
                              rise=.92,fabric="awning",panels=9,color=spec.get("accent",(35,106,115))))
            idx+=1
        band("Coping",stone,extent/2,wall_height-.33,extent,.29,.24,-outer-.105)
        if indoor:
            # The slab stops at the wall centerline. Close the exterior band below each storey.
            band("Foundation",stone,extent/2,wall_height,extent,.48,outer+.155,-outer*.5-.066)
    if indoor:
        indoor["openings"] = openings

