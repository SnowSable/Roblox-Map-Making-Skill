"""Shared world-space fields for accumulation and erosion. Never edit physics or route shapes."""
import numpy as np
from math import sin,cos,hypot

def unit(x):
    return x/np.maximum(1.e-8,np.linalg.norm(x,axis=-1,keepdims=True))
def smooth(x):
    t=np.clip(x,0,1)
    return t*t*(3.-2.*t)
def wind(state):
    v=np.array(state.get('windDirection',[1.,.32]),float)
    if v.shape!=(2,) or not np.isfinite(v).all() or np.linalg.norm(v)<.01:raise ValueError('Check wind direction')
    return unit(v)

def shelter(site,point,direction):
    # Fixed world fields include later-built occluders. Use actual pitched roof
    # frames and broaden the wind shadow downstream of a stone mass.
    result=np.zeros(len(point))
    for row in site.parts:
        if row['role'] not in ('Roof','Canvas','Awning','Lintel','Slab','Joist','ReturnRoof','Ceiling','Eave','Wharf'):continue
        center=np.array(row['center']);ext=np.array(row['size'])*.5
        if point[:,1].min()>center[1]+sum(ext) or max(ext)<.4:continue
        axes=np.array(row['axes'])
        k=np.argmin(ext)
        denom=axes[k,1]
        if abs(denom)<.35:continue
        delta=point-center
        rise=-(delta@axes[k])/denom
        offsets=np.abs(delta@axes.T+rise[:,None]*axes[:,1])
        margin=(ext-offsets)[:,[i for i in range(3) if i!=k]].min(1)
        result=np.maximum(result,smooth((margin+.22)/.65)*(rise>ext[k]/abs(denom)+.04)*(rise<45))
    for solid in site.landforms:
        x,y,z=solid['origin'];w,h,d=solid['dimensions']
        a,b=point[:,0]-x,point[:,2]-z
        along=(a*direction[0]+b*direction[1])
        shadow=smooth(along/max(h*.39,1))*smooth((h*1.38-along)/max(.45*h,1))
        side=smooth(1.4-np.abs(b*direction[0]-a*direction[1])/max(1,(w+d)*.28))
        result=np.maximum(result,.73*shadow*side*smooth((y+h+.16-point[:,1])/max(h*.45,1)))
    return result

def patches(state,xyz):
    mask=np.ones(len(xyz))
    for patch in state.get('repairs',[])+state.get('masks',[]):
        center=np.array(patch['center'],float)
        radius=float(patch['radius'])
        if radius<=0 or center.shape!=(3,) or not np.isfinite(center).all():raise ValueError('Invalid surface mask')
        mask*=smooth((np.linalg.norm(xyz-center,axis=1)-radius)/max(.12,.24*radius))
    return mask

def process(site):
    from exposure import AGES
    if site.level!=3 or site.stage<4:return
    for item in site.owners:
        owner=item['owner'];role=item['role']
        state,op,origin=site.climates[owner]
        if state.get('locked') or role in state.get('protectedRoles',()):continue
        if role.startswith('ReturnRoofSnow'):continue
        if not (state.get('roofShelter') and role in ('Floor','Gutter','Ashlar')) and not role.startswith(('EarthCut','Crag','SweepTrail','SweepDeck','SweepPaver','SweepBoard','SweepCurb','Post','Beam',
                'Course','Wall','Roof','Plank','Stratum','Wharf','Cord','Canvas','Canopy','Wood','Brace','Steel','TideMark',
                'ReturnRoof','RawSteel','PaintedSteel','CastIron','LeadSheet','Drape','Rope','Bark','Soil','Tactile','Sand')):continue
        age=AGES[state.get('age','new')]
        season=state.get('season','summer')
        climate=state.get('climate','freezing' if season=='snow' else 'dry')
        bed=role=='EarthCut' and op['type']=='valley'
        shoreline=bed and op.get('params',{}).get('wet',True)
        if not (age or bed or season!='summer' or 'waterline' in state or role=='TideMark' or role.startswith('SweepTrail')):continue
        start=item['first'];end=start+item['count'];faces=site.k.groups[role][start:end]
        if not faces:continue
        verts=np.asarray([f[0] for f in faces]).reshape(-1,3)
        normals=np.repeat(np.asarray([f[1] for f in faces]),3,axis=0)
        colors=np.asarray([f[2] if isinstance(f[2][0],tuple) else (f[2],)*3 for f in faces],float).reshape(-1,3)
        pts,idx=np.unique(verts,axis=0,return_inverse=True)
        idx=idx.reshape(-1)
        def average(values):
            acc=np.zeros_like(pts)
            np.add.at(acc,idx,values)
            return acc/np.bincount(idx)[:,None]
        mean=average(normals)
        curve=1-np.linalg.norm(mean,axis=1)
        # Smooth the continuous bed material at shared stations. Keep true hard
        # stone facets separate. Reused positions get identical accumulation.
        if bed:colors=average(colors)[idx]
        up=np.clip(unit(mean)[:,1],0,1) if bed else np.clip(np.maximum(mean[:,1],0),0,1)
        x,y,z=pts.T
        direction=wind(state)
        cover=shelter(site,pts,direction) if season!='summer' or age else np.zeros(len(x))
        field=.5+.21*np.sin(.47*x+.24*z+.33*y)+.17*np.cos(.85*z-.34*x)+.12*np.sin(1.72*x+.6*z)
        slope=1.-up
        size=max(.22,min(4.5,float(np.ptp(pts,axis=0).max())*.31))
        width=np.maximum(.06,np.minimum(size,float(state.get('width',1.25))*(.77+.44*field)*(.61+.39*up)))
        unlocked=patches(state,pts)
        line=state.get('waterline',origin[1]-.42 if shoreline else origin[1]-3.10 if role=='TideMark' else -1e6)
        if role=='TideMark' and getattr(site,'tide',None) is not None:
            line=site.tide
            width=np.full_like(y,float(state.get('splash',1.15)))
        wet=smooth((line+width-y)/width)
        if season=='wet':
            wet=np.maximum(wet,(.30+.60*field)*(.27+.73*up)*(1-.88*cover))
        snow=(smooth((up-.32)*1.85)*(.63+.24*field+.23*cover)) if season=='snow' else np.zeros_like(x)
        if state.get('roofShelter'):
            # Check real upward intersections even on the triangular return wings.
            from surface_physics import sheltered
            hidden=sheltered(site,pts)
            snow[hidden]=0
            wet[hidden]*=.12
            if role in ('Gutter','LeadSheet') and season=='wet':wet=np.maximum(wet,.86)
        snow=np.clip(snow,0,1)*unlocked
        wet=wet*(1-snow)*unlocked
        if role=='TideMark':colors[:]=[137,92,61]
        # Deposits depend on the substrate, slope and disturbance. Resolve
        # competing layers once rather than applying independent overpaint.
        coating=age*(.17+.47*field+.24*curve+.12*cover)
        if bed:coating+=.29*field*up
        if role.startswith('SweepTrail'):coating+=.19*field
        coating=np.minimum(1,coating)*(1-np.maximum(wet,snow))*unlocked
        moss=coating*smooth(.72*up+.45*cover+.48*curve)*.62 if climate=='humid' else np.zeros_like(x)
        dust=(coating-moss)*(.46+.54*up) if climate=='dry' else np.zeros_like(x)
        salt=coating*(.46+.4*field)*smooth((y-line+.05)/.32) if climate=='salt' else np.zeros_like(x)
        patina=np.maximum(0,coating-moss-dust-salt)
        amounts=np.stack([snow,wet,moss,dust,salt,patina],axis=1)
        if amounts.sum(1).max()>1.0000001:raise ValueError('Conflicting deposits')
        weights=amounts[idx]*np.array([.94,.49,.65,.47,.53,.39])
        tones=np.array([[231,240,252],[42,51,51],[65,86,42],[196,137,89],[221,214,184],[102,94,78]])
        if role.startswith(('PaintedSteel','CastIron','RawSteel')):tones[5]=[122,66,32]
        blended=np.rint(np.clip(colors*(1-weights.sum(1)[:,None])+weights@tones,0,255)).astype(int).reshape(-1,3,3)
        altered=0
        for j,(tri,n,c) in enumerate(faces):
            paint=tuple(tuple(map(int,p)) for p in blended[j])
            if paint!=(c,)*3:
                site.k.groups[role][start+j]=(tri,n,paint);altered+=1
        if altered:
            labels=('snow','moisture','growth','dust','salt','patina')
            site.states.append(dict(owner=owner,role=role,altered=altered,peak=round(float(amounts.max()),4),
                age=state.get('age','new'),climate=climate,season=season,origin='world',basis='corners',
                shelter=round(float(cover.mean()),4),width=[round(float(width.min()),3),round(float(width.max()),3)],
                layers={k:round(float(a.max()),4) for k,a in zip(labels,amounts.T) if a.max()>0},
                fullyProtected=int((unlocked==0).sum())))


def snow_cap(s):
    """Follow the actual star-shaped top fan. A thin closed shell buries its lip on each crest."""
    import math
    shape=s.landforms[-1]
    if shape['owner']!=s.name:raise ValueError('Snow needs the matching crest')
    mid=np.array(shape['origin'],float);mid[1]+=shape['dimensions'][1]
    crest=np.array(shape['crest'])
    direction=wind(s.state)
    spoke=crest-mid
    lean=unit(spoke[:,[0,2]])@direction
    slope=np.arctan2(np.abs(spoke[:,1]),np.linalg.norm(spoke[:,[0,2]],axis=1))
    freeze=smooth((.99-slope)/.69)
    lee=.5+.5*lean
    height=np.minimum(.65,.16+.022*shape['dimensions'][1])
    # Narrow upwind scouring and wider, softer deposits on the lee of the ridge.
    cover=freeze*(.3+.7*lee)*(.86+.14*np.sin(.45*crest[:,0]+.45*crest[:,2]))
    n=len(crest)
    def face(points,brightness=1.):
        from kit_geometry import tint
        pts=[tuple(map(float,p)) for p in points]
        s.k.face('SnowBed',tint((230,237,250),brightness),*pts)
        for tri,normal,_ in s.k.groups['SnowBed'][-(len(pts)-2):]:
            drop=max(range(3),key=lambda k:abs(normal[k]))
            a,b=(0,2) if drop==1 else (2,1) if drop==0 else (0,1)
            s.k.uv['SnowBed'].extend((.17+p[a]/6,.53+p[b]/6) for p in tri)
    top=mid+[0,.85*height,0]
    below=mid-[0,.12,0]
    limit=np.clip(.71+.29*cover+.032*np.sin(.8*crest[:,2]),.43,.99)
    for t in (.38,.74,.925,1.):
        ring=mid+spoke*(t*limit[:,None])
        ring[:,1]+=height*(.45+.72*cover)*(1 if t<.925 else .64 if t<1 else .10)
        under=mid+spoke*(t*limit[:,None])-[0,.12,0]
        for j in range(n):
            i=j-1
            if t==.38:
                face([top,ring[j],ring[i]])
                face([below,under[i],under[j]],.79)
            else:
                face([last[i],last[j],ring[j],ring[i]])
                face([bottom[i],under[i],under[j],bottom[j]],.79)
            if t==1:face([under[i],ring[i],ring[j],under[j]],.89)
        last=ring;bottom=under
    s.drift.append(dict(owner=s.name,role='SnowBed',crestVertices=n,wind=direction.tolist(),
        leeThickness=float(np.mean(height*(.45+.72*cover[lean>0]))),exposedThickness=float(np.mean(height*(.45+.72*cover[lean<0]))),
        support='terrain top triangles',buriedLip=.12))

