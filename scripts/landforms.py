"""Signed fields for basin, terrace, seam, scarp and alluvial transitions."""
import numpy as np

def apply(spec, y, xx, zz):
    bands=[]
    for row in spec.get('formations',[]):
        path=row['path']
        radius=row['width']/2
        if not path or radius<=0:
            raise ValueError('Supply a path and a positive full formation width')
        distance=np.full(xx.shape,np.inf)
        for (x,z),(u,v) in zip(path,path[1:] or path):
            dx,dz=u-x,v-z
            t=np.clip(((xx-x)*dx+(zz-z)*dz)/max(dx*dx+dz*dz,1e-8),0,1)
            distance=np.minimum(distance,np.hypot(xx-x-t*dx,zz-z-t*dz))
        rough=row.get('roughness',0)
        d=distance/radius+rough*(np.sin(xx*.41+zz*.27)+.38*np.cos(zz*.73-xx*.19))
        a=np.clip(1-d,0,1)
        blend=a*a*(3-2*a)
        steps=row.get('terraces',0)
        if steps:
            blend=.8*np.round(blend*steps)/steps+.2*blend
        y+=blend*row.get('rise',0)
        if 'color' in row:
            bands.append((blend,row['color']))
        if 'rim' in row:
            bands.append((np.clip(1-abs(d-.84)*6,0,1),row['rim']))
    return bands


def shade(bands, u, v, base):
    color=np.asarray(base,dtype=float)
    for weights,tone in bands:
        color+=(np.array(tone)-color)*weights[v,u]
    return tuple(int(n) for n in np.clip(color,0,255))


def approaches(spec,y,xx,zz):
    """Grade an approach into the local field with a bearing shelf under its far end."""
    for item in spec.get("approaches",[]):
        (x,z),(u,v) = item['path']
        length = np.hypot(u-x,v-z)
        width = item['width']
        shelf = item.get("shelf",2)
        side = item.get("shoulder",3)
        if min(length,width,side)<=0 or shelf<0:
            raise ValueError("Check approach extent, width, shelf and shoulder")
        s = ((xx-x)*(u-x)+(zz-z)*(v-z))/length
        cross = ((zz-z)*(u-x)-(xx-x)*(v-z))/length
        t = np.clip(s/length,0,1)
        height = item.get("start",0)*(1-t)+item["level"]*t
        end = np.maximum(-s,s-length-shelf)
        blend = np.clip(1-np.maximum(end,abs(cross)-width/2)/side,0,1)
        y += (height-y)*blend*blend*(3-2*blend)


CANYON_BANKS = [[[10,-43],[20,-38],[17,-17],[11,-14],[10,-24]],
                [[-18,18],[-12,16],[-12,27],[-16,36],[-21,33]],
                [[-18,-53],[-13,-49],[-12,-38],[-16,-35],[-21,-42]]]


def canyon(brief, dry=False):
    """Production variation of the measured river study, preserving the original views and IDs."""
    from environment_sites import block,view
    terrain = brief['terrain']
    # Match the shelf, abutment and path stations to a two-stud grading grid.
    terrain.update(segments=98, erosion=1, relief=.16, roadLevel=0,
                   approaches=[dict(path=[[side*28,0],[side*22,0]],width=10,
                                    level=2.38,shelf=3,shoulder=3) for side in (-1,1)])
    channel = [[5,-108],[-3,-70],[.5,-42],[-3,-24],[0,0],[2,23],[-3,47],[3,73],[2,108]]
    floor = dict(width=15,relief=.86,density=.8,sand=[215,163,111],soil=[180,112,69],gravel=[130,76,56])
    terrain["canyonFloor"] = floor
    terrain["formations"] = terrain["formations"][:2] + [
        dict(path=path,width=14,rise=.82,roughness=.052,color=[136,131,79]) for path in
        ([[14,-36],[13,-19]],[[-16,22],[-17,31]],[[-16,-47],[-16,-40]])]
    brief["boundary"].update(snow=False)
    brief["palette"].update(sand=[215,163,111],road=[191,145,94])
    brief["grass"]=[dict(id=f"Bank{i}",kind="bank",polygon=p,height=.47,
                         color=[145,153,68] if dry else [123,155,81]) for i,p in enumerate(CANYON_BANKS)]
    if dry:
        brief['water']=[]
        floor.update(path=channel,fall=.98)
    else:
        brief['water'][0].update(points=channel,level=-.33,endLevel=-1.34,substrate='sand',
                                 obstacles=[[-1,-71,.86],[1,-38,1.2],[-3,-19,.95],
                                            [3,26,1.18],[-5,44,.85],[1,61,1.4]])
    objs = brief['instances']
    hero = dict(id="Sentinel",kind="butte",protected=True,x=44,z=44,height=54,width=32,depth=26,
                seed=330,geology="sandstone",color=[178,89,50],bedPitch=6.25)
    objs[0] = hero
    brief["design"]["requirements"][0].update(kinds=['butte'],ops=[],minimum=[22,49,17])
    for i,o in enumerate(objs):
        key = o["id"]
        if len(key)==2 and key[0] in "WE" and key[1].isdigit():
            j = int(key[1])
            side = 1 if key[0]=="E" else -1
            kind = ("cliff","ridge","canyonWall","rockWall","cliff")[(j+side)%5]
            objs[i] = dict(id=key,kind=kind,x=side*(79+2*((j+side)%3)),z=(j-2)*36,
                           y=0,mounted=True,yaw=90,width=37.6,depth=32+(j*3)%7,
                           height=32+(j*11+side*6)%27,geology="sandstone",seed=451+i*7)
        if key.startswith("Cottonwood"):
            j=int(key[-1])
            o.update(height=[14,12,16,11,9][j],density=[.87,.69,.85,.74,.59][j])
        if key=="Crossing":
            # Span, abutments, visible timber bearers and intermittent cross-bracing.
            o['parts'].extend([block(u,1.28,0,.65,.44,35,'frame') for u in (-3.25,0,3.25)])
            for sign in (-1,1):
                o['parts'].extend([block(0,.56,sign*17.7,9.6,1.88,1.45,'frame'),
                                   block(0,1.41,sign*17.7,9.8,.18,1.76,'accent')])
            o.update(materials={"Form_shell":"boards","Form_trim":"cedar","Form_frame":"cedar"})
        if key.endswith("Approach"):
            # The soil carries foot traffic. Retaining walls sit outside the usable deck.
            sign = -1 if key.startswith("W") else 1
            o.update(x=sign*24,parts=[],colliders=[],materials={"Form_trim":"limestone"})
            for side in (-1,1):
                for j in range(7):
                    x = sign*(j+.5-4)
                    h = min(2.38,2.38*(7.5-j)/6)
                    o["parts"].append(block(x,h*.5-.12,side*5.34,1,h+.71,.63,'trim'))
                    o["colliders"].append(dict(base=[x,-.475,side*5.34],size=[1,h+.71,.63]))
        if "Pier" in key:
            # Keep the marker plinths just outside the floodplain.
            o["x"] = 15*(1 if key.startswith("E") else -1)
            o.update(pad=[2.1,2.1],y=0,materials={"Form_frame":"limestone","Form_trim":"limestone"})
    routes = brief["routes"]
    routes[0]["points"] = [[-30,-67],[-30,0],[-30,59]]
    routes[1]["points"] = [[-30,.095,0],[-28,.095,0],[-22,2.4,0],[22,2.4,0],[28,0,0],[30,0,0]]
    routes[2]["points"] = [[30,-59],[30,0],[30,10],[19,13],[19,37],[19,62]]
    shots = [view("ShoreWest",[-10,1.2,-15],[2,1,5],76),
             view("ShoreEast",[11,1.3,25],[-5,0,43],74),
             view("CliffToe",[23,2.8,39],[43,5,35]),
             view("RimHigh",[65,63,10],[2,8,32],73),
             view("Grazing",[-1,1,-66],[3,2,7],61)]
    brief["views"].extend(shots)
    brief["design"]["reviewViews"].extend(v["id"] for v in shots)
    return brief
