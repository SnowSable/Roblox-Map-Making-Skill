"""Own roof planes, cuts, coverings, flashing and runoff in one local coordinate system."""

import math
import random

import shapely as sh
from shapely.affinity import affine_transform
from construction import divisions, polygons, prism, report
from kit_geometry import tint
from pieces import WOOD, STONE, gable_frame, tube

# Width, exposure along the slope, overlap, butt joint phase, thickness.
COURSES = {
    "slate": (1.94, 1.58, .318, .5, .045),
    "clay": (1.39, 1.66, .255, 0., .056),
    "shake": (1.04, 1.37, .32, .37, .064),
    "cedar": (1.04, 1.37, .32, .37, .064),
    "metal": (2.4, 0., 0., 0., .035),
}
LEAD = (97, 107, 111)


def courses(k, col, area, point, style, rng):
    """One whole slope in true-length UV space. Cut the *lapped* unit, including its head."""
    if style not in COURSES:
        raise ValueError("unsupported roof covering " + str(style))
    pitch, exposure, lap, stagger, thick = COURSES[style]
    u0, v0, u1, v1 = area.bounds
    sh.prepare(area)
    count = cuts = rolls = 0
    if style == "metal":
        n = max(1, math.ceil((u1-u0) / pitch))
        for j in range(n):
            u = u0 + (j+.5)*(u1-u0)/n
            # Folded standing seams run down the fall line. Terminate at every penetration.
            for seam in sh.get_parts(area.intersection(sh.LineString([(u,v0), (u,v1)]))):
                if seam.length < .1:
                    continue
                a, b = seam.coords[0], seam.coords[-1]
                tube(k, "Ridge", tint(col, 1.18), point(*a,.046), point(*b,.046), .068, n=6)
                count += 1
        return dict(units=count, seams=count, headlap=0, rows=1, clipped=0)
    rows = max(1, round((v1-v0) / exposure))
    step = (v1-v0) / rows
    lap = min(lap, step*.3)
    for row in range(rows):
        lo = v0 + step * row
        hi = min(v1, lo + step + lap)
        for left, right in divisions(u0, u1, pitch, (row * stagger) % 1, .24, u0):
            rect = sh.box(left+.013, lo, right-.013, hi)
            if not area.intersects(rect):
                continue
            whole = area.covers(rect)
            poly = rect if whole else area.intersection(rect)
            # The butt sits on the previous head, which lies against the battens.
            # Tilt is constant by course, including a top row shortened at the cap.
            def lift(u, v, y):
                return point(u, v, y + thick*1.29 * (1 - (v-lo)/step) + .022)

            for piece in polygons(poly):
                if piece.area < .0008:
                    continue
                color = tint(col, rng.uniform(.87,1.12))
                role = "ClayPan" if style == "clay" else "Cladding" if style in ("shake","cedar") else "Shingle"
                prism(k, role, color, piece, lift, 0., thick)
                count += 1
                cuts += int(not whole)
                if style == "clay":
                    # Cover-roll returns into the pan. The uphill end tucks under its successor.
                    x = left + min(.115, (right-left)/2)
                    axis = sh.LineString([(x,lo), (x,min(v1,lo+step+.01))])
                    for roll in sh.get_parts(axis.intersection(piece)):
                        if roll.length > .12:
                            tube(k,"ClayPan",tint(color,1.07),lift(*roll.coords[0],thick),
                                 lift(*roll.coords[-1],thick),.117,.085,n=6)
                            rolls += 1
    return dict(units=count, rows=rows, clipped=cuts, headlap=lap, exposure=step,
                stagger=stagger, thickness=thick, rolls=rolls)


def patch(k, col, p, q, r, s, style, rng):
    """Cover an arbitrary tapered or curved kit strip, maintaining the same fall direction."""
    length = math.dist(p,s)
    height = (math.dist(p,q) + math.dist(s,r)) / 2
    if min(length, height, math.dist(q,r)) < .04:
        return

    def point(u,v,y):
        a, t = u/length, v/height
        return tuple((1-t)*((1-a)*p[j]+a*s[j])+t*((1-a)*q[j]+a*r[j])+(y if j==1 else 0)
                     for j in range(3))
    # A patch can run either way around the eave.
    if (s[0]-p[0])*(q[2]-p[2]) < (s[2]-p[2])*(q[0]-p[0]):
        p,q,r,s = s,r,q,p
    return courses(k, col, sh.box(0,0,length,height), point, style, rng)


def stack(k, hole, plane, top):
    """Single owner for the cut, lower apron, step flashings, saddle, cap and flues."""
    x0,z0,x1,z1 = hole.bounds
    x,z = (x0+x1)/2,(z0+z1)/2
    foot = min(plane(u,v) for u,v in hole.exterior.coords) - .22
    k.box("Chimney", (137,105,82), (x,(foot+top)/2,z), (x1-x0,top-foot,z1-z0))
    for y in (top-.47,top):
        k.box("Coping", STONE, (x,y,z), (x1-x0+.35,.21,z1-z0+.35))
    for sign in (-1,1):
        tube(k,"ClayPan",(117,69,52),(x+.415*sign,top,z),(x+.415*sign,top+.67,z),.29,.24,n=10)
        tube(k,"Coping",STONE,(x+.415*sign,top+.57,z),(x+.415*sign,top+.72,z),.32,n=10)
    # The chimney is on the east pitch, +x downhill.
    for side, (u,v) in enumerate(((x0-.44,x0+.018),(x1-.018,x1+.48))):
        prism(k,"LeadSheet",LEAD,sh.box(u,z0-.23,v,z1+.23),
              lambda x,z,h: (x,plane(x,z)+h,z),.134,.176)
        start = x1 if side else x0
        k.box("LeadSheet",LEAD,(start,plane(start,z)+.31,z),(.064,.51,z1-z0+.075))
    for v in (z0,z1):
        sign = -1 if v==z0 else 1
        for i,(a,b) in enumerate(divisions(x0,x1,(x1-x0)/4, origin=x0)):
            # Interleave the courses by placing the upper flashing over the lower.
            prism(k,"LeadSheet",tint(LEAD,1-i*.055),
                  sh.box(a-.012,min(v,v+.26*sign),b+.012,max(v,v+.26*sign)),
                  lambda x,z,h: (x,plane(x,z)+h,z), .14-i*.006, .187-i*.006)
            high,low = plane(a,v)+.52,plane(b,v)+.115
            k.box("LeadSheet",LEAD,((a+b)/2,(high+low)/2,v+.025*sign), (b-a+.017,high-low,.055))
    return dict(bounds=list(hole.bounds), apron=1, saddle=1, steps=8, flashedSides=4)


def trough(k, a, b, height, inset, center, ground):
    """Slotted folded channel, downhill collector, jointed return and shoe on a splash block."""
    span = math.dist(a,b)
    tx,tz = (b[0]-a[0])/span,(b[1]-a[1])/span
    nx,nz = tz,-tx
    if (a[0]-center[0])*nx+(a[1]-center[1])*nz < 0:
        nx,nz = -nx,-nz

    def p(s,n,y):
        return a[0]+tx*s+nx*n,y,a[1]+tz*s+nz*n

    outlet = min(span*.5, inset+1.55)
    foot = height - .315

    def bed(s):
        return foot + abs(s-outlet)*min(.006,.12/span)

    def board(left,right,low,high,start=0,stop=span,role="Gutter"):
        # local handedness may differ at a reversed eave
        if tx*nz-tz*nx < 0:
            point = lambda u,v,h: p(u,-v,bed(u)+h)
            left,right = -right,-left
        else:
            point = lambda u,v,h: p(u,v,bed(u)+h)
        prism(k,role,LEAD,sh.box(start,left,stop,right),point,low,high)

    for lo,hi in ((0,outlet-.12),(outlet+.12,span)):
        board(-.075,.36,0,.055,lo,hi)
    for lo,hi in ((-.075,.027),(.265,.36)):
        board(lo,hi,0,.055,outlet-.12,outlet+.12)
    for lo,hi in ((0,outlet),(outlet,span)):
        for x in (-.075,.313):
            board(x,x+.047,.05,.244,lo,hi)
            tube(k,"Gutter",tint(LEAD,1.28),p(lo,x+.023,bed(lo)+.24),
                 p(hi,x+.023,bed(hi)+.24),.035,n=6)
    for s in (0,span-.05):
        board(-.075,.36,.05,.243,s,s+.05)
    clips = max(2, math.ceil(span/4.8))
    for i in range(clips):
        s = (i+.5)*span/clips
        board(-.33,.36,-.052,.01,s-.047,s+.047,"Iron")
    wall = .39-inset
    path = [p(outlet,.146,foot+.013),p(outlet,.146,foot-.45),
            p(outlet,wall,foot-1.13),p(outlet,wall,ground+.57),
            p(outlet,wall+.42,ground+.236),p(outlet,wall+.42,ground+.095)]
    # Transport one pipe along the bends, without overlapping caps or gaps.
    from kit_geometry import Kit
    tmp = Kit()
    tmp.branch(path,[.162,.146,.135,.135,.135,.155],8,LEAD,random.Random(42))
    k.groups["Gutter"].extend(tmp.groups["Wood"])
    for y in range(1, int(foot-1.2), 5):
        tube(k,"Iron",LEAD,p(outlet,wall,y),p(outlet,wall,y+.095),.175,n=8)
        tube(k,"Iron",LEAD,p(outlet,wall-.1,y+.046),p(outlet,-inset-.06,y+.046),.082,n=6)
    x,y,z = path[-1]
    k.box("Stone",(111,103,89),(x,ground+.025,z),(.78,.14,.78))
    return dict(run=round(span,4), outlet=list(path[0]), shoe=[x,y,z], receiverY=ground+.095,
                fall=min(.006,.12/span), brackets=clips)


def pitched(k,spec,w,d,base,col,overhang=1.6):
    """Generate gable/hip slopes and an optional intersecting cross gable on the west pitch."""
    kind = spec.get("roof","hip")
    rise = float(spec.get("rise",min(w,d)*.34))
    if rise <= 0 or min(w,d) < 2:
        raise ValueError("pitched roof requires a positive rise and a usable footprint")
    a,cap = w/2+overhang,.13
    z0,z1 = -overhang,d+overhang
    delta = min(a*.72,(z1-z0)*.31) if kind=="hip" else 0
    low, high = z0+delta,z1-delta
    top = base+rise
    style = spec.get("covering")
    cover = style if spec.get("_depth","built")=="built" else False
    rng = random.Random(spec.get("seed",7))
    details = spec.get("roofDetails",[])
    chimney = "chimney" in details
    gutter = "gutter" in details or spec.get("drainage", spec.get("style","shop")!="shoji")
    data = report(k)["roof"] = dict(type=kind,covering=cover,planes=[],hips=0,valleys=0,
                                     troughs=[],stacks=[],ridge=[[0,top,low],[0,top,high]])
    planes = []
    rim = [(-a,z0),(a,z0),(a,z1),(-a,z1)]
    crest = [(-cap,low),(cap,low),(cap,high),(-cap,high)]
    for i in range(4):
        p,q,r,s = rim[i-1],crest[i-1],crest[i],rim[i]
        if not delta and i in (1,3):
            z = p[1]
            # The closure, both rakes and all timber cuts share a single datum.
            gable = sh.Polygon([(-a,base),(-cap,top),(cap,top),(a,base)])
            prism(k,"Gable",spec.get("wall",(192,163,123)),gable,lambda x,y,t:(x,y,z-t),-.049,.049)
            for sign in (-1,1):
                tube(k,"Barge",WOOD,(a*sign,base,z),(cap*sign,top,z),.21,n=8)
            gable_frame(k,(a,base,z),(cap,top,z))
            continue
        if delta:
            tube(k,"Ridge",tint(col,1.18),(p[0],base+.117,p[1]),(q[0],top+.117,q[1]),.198,n=8)
            data["hips"]+=1
        planes.append([sh.Polygon([p,q,r,s]),p,s,delta if i in (1,3) else a-cap,rise])
        tube(k,"Eave",WOOD,(p[0],base-.07,p[1]),(s[0],base-.07,s[1]),.135,n=6)
        n = max(1,round(math.dist(p,s)/2.2))
        ux,uz = (s[0]-p[0])/n,(s[1]-p[1])/n
        for j in range(n):
            x,z = p[0]+(j+.5)*ux,p[1]+(j+.5)*uz
            k.box("Bracket",WOOD,(x-(.63 if uz>0 else -.63 if uz else 0),base-.23,
                                    z+(.63 if ux>0 else -.63 if ux else 0)),
                  (1.4 if uz else .19,.25,1.4 if ux else .19))
        if gutter:
            data["troughs"].append(trough(k,p,s,base,overhang,(0,d/2),spec.get("drainGrade",0)))
    if spec.get("crossGable"):
        if delta:
            raise ValueError("crossGable requires a gable main roof")
        cfg = spec["crossGable"]
        z,half = cfg.get("center",d/2), cfg.get("width",d*.38)/2
        subrise = cfg.get("rise",rise*.62)
        if not (0 < subrise < rise and z0 < z-half < z+half < z1):
            raise ValueError("cross gable exceeds host plane")
        apex = (-a+subrise*(a-cap)/rise,z)
        basepts = [(-a,z-half),(-a,z+half)]
        wedge = sh.Polygon([*basepts,apex])
        planes[0][0] = planes[0][0].difference(wedge)
        for j,p in enumerate(basepts):
            end = (-a,z)
            u,v = ((p[0],p[1]),(apex[0],p[1]))
            planes.append([sh.Polygon([p,end,apex]),*( (u,v) if j==0 else (v,u) ),half,subrise])
            # A folded valley spans the joint below trimmed courses.
            tube(k,"LeadSheet",LEAD,(p[0],base+.075,p[1]),(apex[0],base+subrise+.075,z),.134,n=8)
            tube(k,"Barge",WOOD,(p[0],base,p[1]),(-a,base+subrise,z),.14,n=8)
        prism(k,"Gable",spec.get("wall",STONE),sh.Polygon([(z-half,base),(z+half,base),(z,base+subrise)]),
              lambda z,y,t:(-a+t,y,z),-.045,.045)
        tube(k,"Ridge",col,(-a,base+subrise+.112,z),(apex[0],base+subrise+.112,z),.185,n=8)
        data["valleys"] = 2
    for index,(domain,p,s,run,lift) in enumerate(planes):
        span = math.dist(p,s)
        tx,tz = (s[0]-p[0])/span,(s[1]-p[1])/span
        factor = math.hypot(run,lift)/run
        def height(x,z):
            return base + ((z-p[1])*tx - (x-p[0])*tz) * lift/run
        if chimney and index == (2 if delta else 1):
            x,z = a*.55,d*.55
            hole = sh.box(x-.925,z-.86,x+.925,z+.86)
            if not domain.covers(hole.buffer(.27)):
                raise ValueError("chimney does not fit east pitch")
            domain = domain.difference(hole)
            data["stacks"].append(stack(k,hole,height,top+.76))
        prism(k,"Roof",col,domain,lambda x,z,h:(x,height(x,z)+h,z),-.09,0)
        plane = dict(area=domain.area,run=run,rise=lift,units=0)
        if cover:
            local = affine_transform(domain,[tx,tz,-tz*factor,tx*factor,
                                              -tx*p[0]-tz*p[1],factor*(tz*p[0]-tx*p[1])])
            def point(u,v,y):
                return (p[0]+u*tx-v*tz/factor,base+v*lift/(run*factor)+y,
                        p[1]+u*tz+v*tx/factor)
            plane.update(courses(k,col,local,point,cover,rng))
        data["planes"].append(plane)
    k.box("Ridge",tint(col,1.17),(0,top+.055,d/2),(.49,.32,high-low+.31))
    data["units"] = sum(p["units"] for p in data["planes"])

