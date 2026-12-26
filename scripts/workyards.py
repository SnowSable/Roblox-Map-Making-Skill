"""Work surfaces, equipment supports and approaches for the three reference studies."""
from math import sin,cos,pi
from environment_sites import block as box, form, loft, pipe, ring


def beam(a,b,r=.12,role="frame"):
    return pipe([a,b],r,role,sides=6)


def shelter(x,y,z,w,d,h,role="frame"):
    parts=[box(x,y+h+.24,z,w+2,.48,d+2,role),
           box(x-w/2,y+h+.52,z,.13,.14,d+2,"trim",count=13,step=[w/12,0,0])]
    for s in (-1,1):
        px=x+s*w/2
        parts.append(box(px,y+h-.35,z,.52,.65,d+1,"frame"))
        for t in (-1,1):
            pz=z+t*d/2
            parts.extend([box(px,y+h*.5,pz,.52,h,.52,"frame"),
                          box(px,y+.41,pz,1,.82,1,"shell"),
                          beam([px,y+h-3,pz],[px-s*2.7,y+h-.43,pz],.19,"trim")])
        parts.append(dict(op="truss",at=[x,y+h-1,z+s*d/2],size=[w,1.5,.45],
                          cells=8,radius=.11,role="frame"))
    return parts


def deck_box(width,height,depth):
    return dict(base=[0,0,0],size=[width,height,depth])


def alpine(b,add):
    wheel,car=b["instances"][:2]
    p=wheel["parts"]
    p.extend(shelter(0,0,1,17,17,21))
    wheel["colliders"].extend(dict(base=[x,0,z],size=[1,21,1]) for x in (-8.5,8.5) for z in (-7.5,9.5))
    p.extend([box(0,16.83,0,5,.72,6,"frame"),box(0,17.74,0,3.2,1.2,3.3,"accent"),
              box(0,2.25,0,4.6,.5,5.7,"trim"),box(0,11.63,0,4.1,.81,4.5,"accent"),
              box(0,7,-1.58,2.36,7,.17,"trim"),
              box(0,5.2,-1.7,1.92,.15,.22,"frame",count=8,step=[0,.46,0]),
              box(0,18.41,0,2.8,.21,3.4,"trim")])
    for side in (-1,1):
        p.extend([beam([side*1.14,9.8,0],[side*4.51,12.63,0],.31),
                  box(side*3.85,12.78,0,1.96,.28,1.48,"frame"),
                  box(side*4.05,13.12,0,.38,.54,1.23,"trim"),
                  box(side*1.68,7.15,-1,.18,9.43,.18,"trim"),
                  box(side*1.68,7.15,1,.18,9.43,.18,"trim"),
                  box(side*1.68,3.07,0,.17,.13,2,"trim",count=11,step=[0,.81,0])])
    car["parts"] += [box(0,.35,0,6.22,.35,6.2,"trim"),box(0,3.27,0,6.12,.18,6.12,"shell"),
                   box(0,6.15,0,6.15,.24,6.15,"accent"),box(0,6.93,0,3,.52,3.4,"trim"),
                   box(0,13.46,0,.67,.67,2.05,"shell")]
    for side in (-1,1):
        car["parts"].extend([box(side*2.92,4.69,0,.19,2.9,.17,"accent"),
                box(side*2.9,4.69,2.89,.21,2.9,.21,"accent"),
                box(side*1.09,2.87,-3.06,.112,5.2,.09,"shell"),
                box(side*2.07,1.9,-3.07,1.41,.28,.095,"trim")])
    # Two queue rails flank the approach without narrowing the declared corridor.
    for i,x in enumerate((-10,5)):
        rail=[box(0,1.26,-9,.28,2.52,.28,"frame",count=7,step=[0,0,3])]
        for h in (.53,2.44):
            rail.append(box(0,h,0,.16,.16,18.22,"trim"))
        add("QueueRail"+str(i),x,-23,rail)
    add("TicketCabin",-10,12,shelter(0,0,0,10,9,10)+[
        box(0,2,0,9.6,4,8.61),box(0,5.93,0,9.42,3.84,8.39,"accent"),
        box(0,4,-4.72,9.9,.26,1.37,"trim"),
        box(-4.53,6,-4.34,.22,4.3,.21,"frame",count=5,step=[2.27,0,0])])
    for o in b["instances"]:
        if o["id"].startswith("Spruce"):
            o.update(kind="pine",far=True)


def tidal(b,add):
    winch,slip = b["instances"][:2]
    winch["parts"] += [box(0,1.35,0,9.8,.23,4.72,"frame"),
        box(-4.21,3,0,1,2.66,3.62,"accent"),box(4.34,3,0,1.3,2.4,3.07,"frame"),
        box(0,1.9,-2.52,4,.14,.21,"frame"),
        box(0,1.55,-11,5.5,.32,1.12,"shell"),box(0,.77,-11,3.48,1.54,.81,"frame"),
        beam([-2,2.4,-11],[2,2.4,-11],.32,"frame")]
    for s in (-1,1):
        winch["parts"] += [box(1.97*s,2.04,-11,.43,1.61,.8,"accent"),
            box(s*4.28,3.32,-1.91,.61,.18,.13,"shell",count=4,step=[0,.31,0])]
        slip["parts"] += [box(5*s,.91,0,.91,.08,30,"frame"),
            box(5*s,1.03,-14,.86,.09,.46,"trim",count=15,step=[0,0,2]),
            box(4.1*s,5,-6,1.45,.41,6.4,"shell",rotate=[0,0,-s*20]),
            beam([7.2*s,.68,-7.62],[4.27*s,3.7,-7.62],.21,"frame"),
            beam([7.2*s,.68,-4.38],[4.27*s,3.7,-4.38],.21,"frame")]
    # Open rib frames supported on keel blocks; stern faces the approach.
    ribs=[box(0,1.56,0,1.25,.77,17,"shell"),box(0,.95,-6,4,.55,1.26,"frame",count=4,step=[0,0,4])]
    for j in range(9):
        z=-8+2*j
        w=4.52-.029*z*z
        ribs.append(pipe([[-w,6.52,z],[-.82*w,3.85,z],[-.44*w,2.37,z],[0,1.86,z],
                          [.44*w,2.37,z],[.82*w,3.85,z],[w,6.52,z]],.21,"shell",sides=6))
    for sign in (-1,1):
        for h,f in ((6.46,1),(3.85,.82)):
            ribs.append(pipe([[sign*f*(4.52-.029*z*z),h,z] for z in range(-8,9,2)],.19,"trim",sides=6))
    slip["parts"]+=ribs
    slip["colliders"]=[deck_box(16,.7,30),dict(base=[0,.7,-2],size=[12,6,18])]
    add("ToolCanopy",-8,18,shelter(0,0,0,13,19,12)+[
        box(0,1.45,7,11.4,2.9,2.4,"shell"),box(0,3.02,7,12,.24,2.82,"trim"),
        box(0,5,9,12.8,.16,.45,"trim",count=4,step=[0,.99,0]),
        box(-6.45,5.5,0,.28,11,18.7,"shell")])
    quay=[box(0,.12,0,4.24,.41,65,"shell"),
          box(0,.38,-31,4.4,.19,1.9,"trim",count=32,step=[0,0,2])]
    add("QuayWalk",30,-2,quay,deck_box(4.4,.475,65))
    for j in range(3):
        add("SparRack"+str(j),-11,-34+j*9,[
            box(-4,.45,0,.72,.9,5,"shell",count=2,step=[8,0,0]),
            box(0,1.21,-1.82,10,.61,.69,"trim",count=5,step=[0,0,.89]),
            box(0,1.83,-1.82,10,.61,.69,"trim",count=5,step=[0,0,.89])])


def tea(b,add):
    p=b["instances"][0]["parts"]
    p.extend([box(-10.6,12.72,0,.17,.18,35,"trim",count=22,step=[1.01,.106,0]),
              box(-8.67,1.51,0, .49,.078,29.85,"trim",count=36,step=[.494,0,0])])
    for s in (-1,1):
        p+= [box(s*11.4,13.5+s*1.19,0,.31,.72,35.3,"shell"),
             box(s*8,4.91,0,.32,.39,29,"trim")]
        for z in (-14,0,14):
            p.append(beam([s*8,9.18+s*.76,z],[s*4.15,13+s*.42,z],.21,"trim"))
        p.append(beam([s*8,3.58,-13.7],[s*8,8.1,-7.2],.16))
    for obj in b["instances"][1:3]:
        obj["colors"]["accent"]=[104,134,52]
        obj["parts"] += [dict(op="scatter",at=[0,3.39,0],spread=[3.2,0,19.1],size=[.35,.129,.46],
                              count=105,role="accent"),box(-1.8,2.21,-8,.21,.23,16,"trim",count=1)]
    for row in range(3):
        x=36+row*11
        top=1.7+row*1.7
        garden=[box(0,top/2,0,11,top,83,"shell")]
        for j in range(11):
            garden.append(dict(loft([[0,4.1,2.45],[1.53,4.55,2.73],[2.47,3.67,1.96],[2.86,2.1,.91]],9,"accent"),
                               at=[.49*sin(j),top,-36+j*7]))
        add("TeaRows"+str(row),x,4,garden,colors=dict(shell=[152,112,77],accent=[62,120,58]))
    for j,x in enumerate((-12,35)):
        z=-21 if j==0 else 56
        add("LeafStore"+str(j),x,z,shelter(0,0,0,10,12,9,"shell")+[
             box(0,1.2,4,9,2.4,2.85,"shell"),
             box(-3.5,3.69,4,1.56,2.54,2.23,"trim",count=4,step=[2.31,0,0]),
             box(-4.9,4.5,-5,.22,8.9,.32,"frame",count=10,step=[0,0,1.1])])
    for j,x in enumerate((22,27)):
        baskets=[]
        for z in (-2,1.4):
            baskets += [dict(loft([[0,1.15,1.15],[2.15,1.43,1.43],[2.28,1.49,1.49]],12,"shell"),at=[0,0,z]),
                        ring(0,1.79,z,1.37,.081,90,"trim"),ring(0,.44,z,1.21,.087,90,"trim"),
                        dict(loft([[2.28,1.37,1.35],[2.57,.92,.81],[2.64,.28,.31]],9,"accent"),at=[0,0,z])]
        add("HarvestBaskets"+str(j),x,-8,baskets)


def dress(name,b):
    if name not in ("tea","alpine","tidal"):
        return b
    from production_sites import WOOD,STEEL
    items=b["instances"]
    def add(id,x,z,parts,proxy=None,colors=None):
        o=form(id,x,z,parts,assembly=id,materials=WOOD if name=="tea" else STEEL,
               colors=colors or dict(items[0]["colors"]))
        if proxy:o["colliders"]=[proxy]
        items.append(o)
        b["design"]["sections"][-1]["members"].append(id)
    b["boundary"]=dict(scene="mountain",radius=157,riseScale={"alpine":1.18,"tea":.59,"tidal":.32}[name],
                       snow=name=="alpine")
    b["palette"]["grass"]={"tea":[143,124,79],"alpine":[138,145,146],"tidal":[126,117,107]}[name]
    b["terrain"]["wear"]=2.7
    b["roads"]=[dict(type="path",finish="stone" if name=="tea" else "asphalt",width=6.8,
                    points=[[0,-90],[0,-42],[0,-7],[-4,-4],[-17,-4],[-20,0],[-20,51]],
                    lanes=1,pavement=.62,paint=False,drains=False,repairs=False,dashes=False,walk=False)]
    {"tea":tea,"alpine":alpine,"tidal":tidal}[name](b,add)
    spots = [(-27,-43),(-31,47),(27,-37),(34,39),(52,71)]
    if name=="tea":
        spots=[(-30,-36),(-39,62),(33,-48),(62,-53),(59,57),(12,62),(-14,72)]
    if name=="tidal":
        spots=[(-35,-29),(-30,37),(-47,61),(-13,67),(26,68),(78,4),(73,-43),(79,33)]
    for j,(x,z) in enumerate(spots):
        id="Windbreak"+str(j)
        items.append(dict(id=id,kind="pine" if name=="alpine" else "tree",x=x,z=z,
                          height=(17 if name=="alpine" else 13)+j%4*2,seed=411+j,far=True))
        b["design"]["sections"][-1]["members"].append(id)
    return b

