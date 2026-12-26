"""Sewn, weighted panels. Pin the cloth to rails, preserve UVs on the undeformed cut."""

import math
from kit_geometry import Kit, add, tint
from construction import report
from pieces import tube, WOOD


def sheet(k, role, nu, nv, point, backing, uv, color, skip=None, flip=False, thickness=.034):
    """Double skin plus returns on free boundaries and cutwork, never coincident reverse faces."""
    outer, inner, coords = {}, {}, {}
    for j in range(nv+1):
        for i in range(nu+1):
            p = outer[i,j] = point(i,j)
            inner[i,j] = add(p,backing(i,j))
            coords[i,j] = uv(i,j)

    def quad(pts,tex,c):
        if flip:
            pts,tex = pts[::-1],tex[::-1]
        k.face(role,c,*pts)
        k.uv[role].extend(tex[q] for q in (0,1,2,0,2,3))

    edges = {}
    for i in range(nu):
        for j in range(nv):
            if skip and skip(i,j):
                continue
            loop = [(i,j),(i+1,j),(i+1,j+1),(i,j+1)]
            c = color(i,j)
            quad([outer[a] for a in loop],[coords[a] for a in loop],c)
            quad([inner[a] for a in reversed(loop)],[coords[a] for a in reversed(loop)],tint(c,.87))
            for a,b in zip(loop,loop[1:]+loop[:1]):
                if (b,a) in edges:
                    del edges[b,a]
                else:
                    edges[a,b] = c
    for (a,b),c in edges.items():
        length = math.dist(coords[a],coords[b])
        quad([outer[b],outer[a],inner[a],inner[b]],
             [(length,0),(0,0),(0,thickness),(length,thickness)],tint(c,.94))
    return outer


def canopy(k, cfg):
    """at is the center of the front valance. Positive span runs back to the high batten."""
    x,y,z = cfg["at"]
    width,hem = cfg["size"]
    span = cfg.get("span", 0)
    rise = cfg.get("rise",span*.28)
    mode = cfg.get("fabric","tarp" if span else "curtain")
    tension = cfg.get("tension", {"awning":.038,"tarp":.082,"curtain":.015,"hammock":.25}.get(mode,.065))
    if not (0 < width and 0 < hem and span >= 0 and 0 <= tension < .5 and rise >= 0):
        raise ValueError("check fabric span, hem and tension")
    panels = int(cfg.get("panels",max(2,round(width/.82))))
    if not 1 <= panels <= 96:
        raise ValueError("fabric needs 1 to 96 panels")
    colors = [cfg.get("color",(155,63,45)),cfg.get("stripe",(242,212,151))]
    if not span and "stripe" not in cfg:
        colors[1] = tint(colors[0],.94)
    top = y+hem*.5
    nu,nv = panels*4, 8 if span else 0
    length = math.hypot(span,rise)
    sag = length*tension
    thickness = min(.038,hem*.12,width*.035)
    def point(i,j):
        u = i/nu
        offset = x+width*(u-.5)
        wave = math.sin(math.pi*i/4)**2
        if j >= nv:
            t = (j-nv)/3
            pleat = math.cos(i*math.pi/2 + t*.15)
            turn = .032*math.sin(math.pi*t)
            return (offset,top-t*hem*(.78+.25*wave),
                    z-turn-t*(.036+.045*pleat)*min(1,hem))
        t = j/nv
        # Gravity loads the center most. Waves run away from each pinned corner.
        envelope = 4*t*(1-t)
        corner = math.exp(-7*min(u,1-u))
        fold = .087*math.sin(25*min(u,1-u)+t*8)*corner + .018*wave
        drop = sag*(.78+.22*math.sin(math.pi*u)) + fold
        return offset,top+rise*(1-t)-drop*envelope,z+span*(1-t)

    def back(i,j):
        down = min(1,max(0,nv+1-j))
        return (0,-thickness*down,thickness*min(1,max(0,j-nv+1)))

    def tex(i,j):
        return (width*i/nu/2.4,(length*min(j,nv)/max(1,nv)+hem*max(0,j-nv)/3)/2.4)

    cloth = sheet(k,"Canvas",nu,nv+3,point,back,tex,
                  lambda i,j:tint(colors[(i//4)%2],.83 if j==nv+2 else 1),
                  thickness=thickness/2.4)
    # Hem binding and raised seams use the same deformed vertices as the skin.
    def seam(path,r):
        holder = Kit()
        import random
        holder.branch(path,[r]*len(path),4,(215,180,124),random.Random(14))
        k.groups["Rope"].extend(holder.groups["Wood"])

    seam([cloth[i,nv+3] for i in range(nu+1)],.024)
    if nv:
        for i in range(0,nu+1,4):
            seam([cloth[i,j] for j in range(nv+1)],.022)
    material = "OakPlank" if mode=="tarp" else "PaintedSteel"
    a,b = x-width/2+.07,x+width/2-.07
    pins = []
    for j in ([0,nv] if nv else [0]):
        _,h,d = cloth[0,j]
        p,q = (a,h-.087,d+.086),(b,h-.087,d+.086)
        tube(k,material,WOOD,p,q,.092,n=8)
        for i,at in ((0,p),(nu,q)):
            corner = cloth[i,j]
            pins.append(list(corner))
            side = 1 if i==0 else -1
            seam([corner,add(at,(.07*side,.028,-.088)),add(at,(.12*side,-.09,0)),
                  add(at,(.13*side,-.125,.13)),add(at,(.17*side,-.39,.1))],.034)
            if mode=="awning" and j==nv:
                tube(k,"PaintedSteel",(70,75,76),at,(at[0],h-.85,z+span),.083,n=7)
        if cfg.get("supports") and span:
            # Opposed braces seat the rails below the sag envelope, not through the cloth.
            post = cfg.get("postHalfWidth",width/2-.55)
            seat = cfg.get("postSeat",top-.18)
            if not 0<post<width/2:
                raise ValueError("canopy posts outside the span")
            for sign in (-1,1):
                cx,cz=x+sign*post,z+span*.5
                tip=(cx,h-.151,d+.086)
                tube(k,"OakPlank",WOOD,(cx,seat,cz),tip,.084,n=6)
                socket=(cx,seat+.76*(tip[1]-seat),cz+.76*(tip[2]-cz))
                tube(k,"OakPlank",WOOD,(cx,seat-1.15,cz),socket,.082,n=6)
                tube(k,"Iron",(101,90,76),(cx-.066,tip[1]+.048,tip[2]),
                     (cx+.066,tip[1]+.048,tip[2]),.113,n=8)
    report(k).setdefault("canopy",[]).append(dict(type=mode,panels=panels,sag=sag,
        pins=pins,span=span,thickness=thickness,hem=hem,warpStuds=length+hem,
        sideArms=4 if cfg.get("supports") and span else 0))
    return pins


def stall(k,spec,rng,level):
    """Rail-supported tarp above fitted produce trays, a bakery display or stacked bindings."""
    color = spec.get("color",(194,73,49))
    use = spec.get("use","produce")
    for s in (-1,1):
        x = 2.28*s
        k.box("Frame",WOOD,(x,3.67,.78),(.24,7.34,.24))
        # Side arms support both battens. Diagonal braces seat on the posts.
        tube(k,"OakPlank",WOOD,(x,6.68,-1.68),(x,7.49,1.86),.086,n=6)
        for y,z in ((7.095,-1.68),(7.91,1.86)):
            tube(k,"OakPlank",WOOD,(x,y-.42,z),(x,y,z),.092,n=6)
        tube(k,"OakPlank",WOOD,(x,5.66,.78),(x,6.74,-1.44),.094,n=6)
    canopy(k,dict(at=[0,6.91,-1.77],size=[6.3,.55],span=3.54,rise=.81,color=color,
                   stripe=spec.get("stripe",(254,226,167)),panels=9,fabric="tarp"))
    for j in range(3):
        x = (j-1)*1.59
        for s in (-1,1):
            k.box("OakPlank",WOOD,(x,level+.13,s*.86),(1.5,.26,.07))
            k.box("OakPlank",WOOD,(x+s*.716,level+.13,0),(.068,.26,1.66))
        if use in ("books","bookshop"):
            for row in (-.39,.39):
                for i in range(3+j):
                    y = level+.069+i*.138
                    q = x+rng.uniform(-.071,.071)
                    cover = rng.choice([(84,112,100),(151,55,47),(55,74,108)])
                    k.box("BookPages",(234,211,172),(q,y,row),(1.03,.097,.58))
                    for side in (-1,1):
                        k.box("Fabric",cover,(q,y+side*.059,row),(1.08,.021,.65))
                    k.box("Fabric",cover,(q,y,row-.302),(1.08,.108,.05))
        elif use in ("bread","bakery"):
            for i in range(3):
                q = x+(i-1)*.446
                tube(k,"Produce",(211,138,64),(q,level+.19,-.74),(q,level+.19,.74),.19,.208,n=9)
                for z in (-.48,-.16,.16,.48):
                    tube(k,"Produce",(245,193,114),(q-.08,level+.365,z-.032),
                         (q+.08,level+.365,z+.032),.027,n=5)
        else:
            for i in range(3):
                for t in range(4):
                    q = x+(i-1)*.434
                    z = (t-1.5)*.387
                    c = tint(((206,65,45),(229,163,51),(117,165,67))[j],rng.uniform(.84,1.1))
                    tube(k,"Produce",c,(q,level,z),(q,level+.31,z),.147,.193,n=7)
                    tube(k,"Stem",(87,111,59),(q,level+.31,z),(q+.04,level+.4,z),.032,n=4)
    report(k)["merchandise"] = use

