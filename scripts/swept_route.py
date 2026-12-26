"""One station grid for finish, structure, track, walk surface and collision."""
from math import hypot,ceil,dist,sin,cos,tan,pi
from kit_geometry import unit,cross,add,mul,tint
from alignment import Alignment

def build(self,points,width=8,curb=True,wet=False,rail=False,retain=None,
          radius=None,landings=(),maxGrade=.36,ease=True,curbBreaks=(),channel=False,sections=(),finish="paved",branches=(),service=None,vehicle=None):
    import wear_course
    service=service or {}
    traffic=service.get('traffic','walking')
    if traffic not in ('walking','wheels','unused'):raise ValueError('Choose walking, wheels or unused traffic')
    if (service.get('drainage') or service.get('tactile')) and (finish!='paved' or rail or channel or width<5):
        raise ValueError('Gutter and crossing strips need a paved street of at least five studs')
    fitting=[]
    detailed=self.level==3 and not self.stud and self.stage>=4 and not self.state.get('locked')
    # Normalized distance, horizontal width, signed crossfall per horizontal stud.
    from math import isfinite
    if finish not in ('paved','earth','timber'):raise ValueError('Unknown wearing surface')
    if sections:
        if rail or channel:raise ValueError("Keep gauge and hydraulic sections constant")
        if len(sections)<2 or sections[0][0]!=0 or sections[-1][0]!=1:raise ValueError('Cover 0 to 1')
        for t,b,g in sections:
            if not all(map(isfinite,(t,b,g))) or not 2<=b<=width or abs(g)>.10:
                raise ValueError('Section exceeds envelope or crossfall')
        if any(v[0]<=u[0] for u,v in zip(sections,sections[1:])):raise ValueError("Unordered profile")
    r=Alignment(points,width,radius,landings,maxGrade,ease)
    if rail and width<5:raise ValueError("Track needs at least five studs")
    if retain is not None and min(p[1] for p in points)<retain+.43:
        raise ValueError("Retaining foundation must be below the deck")
    # Build flush T mouths only where the entire opening lies on one flat tangent.
    turns=[]
    if branches:
        if rail or channel or sections:raise ValueError("Use a flat constant-width junction throat")
        curbBreaks=list(curbBreaks)
        for branch in branches:
            offset,side,b,length=branch
            if side not in (-1,1) or not all(map(isfinite,branch)) or min(b,length)<2:
                raise ValueError("Invalid T junction")
            lo=offset-b/2
            hi=offset+b/2
            if not 0<lo<hi<r.length:raise ValueError('Opening outside parent')
            if any(s==side and a<hi and z>lo for s,a,z in curbBreaks):raise ValueError('Overlapping openings')
            A,B=r.at(lo),r.at(hi)
            if abs(dist(A.point(),B.point())-b)>1e-6 or any(abs(a.y-A.y)>1e-6 or abs(a.heading-A.heading)>1e-6
                for a in [B]+[q for q in r.rows if lo<q.s<hi]):
                raise ValueError("Give junction a straight level landing")
            curbBreaks.append((side,lo,hi))
            turns.append(([r.at(offset).point(side*v) for v in (width/2,width/2+length)],b))
    suffix=str(len(self.alignments))
    k=self.k
    w=width*.5
    def profile(a):
        if not sections:return width,0
        q=min(1.,a.s/r.length)
        for (t,b,g),(T,B,G) in zip(sections,sections[1:]):
            if q<=T:
                v=(q-t)/(T-t)
                u=v*v*(3-2*v)
                return b+(B-b)*u,g+(G-g)*u
    if sections:
        for (t,b,g),(T,B,G) in zip(sections,sections[1:]):
            if (T-t)*r.length<max(4,abs(B-b)*3,abs(G-g)*width*6):raise ValueError("Lengthen transition")
            if (g or G) and any(t*r.length<hi and T*r.length>lo for lo,hi,y in r.landings):
                raise ValueError("Crossfall through landing")
    def point(a,x,h=0,base=False):
        b,g=profile(a)
        offset=x*b/width
        return a.point(offset,h if base else h+g*offset)
    body=(137,138,135) if wet else (162,142,117)
    if finish=='timber':body=(126,84,59)
    if finish=='earth':body=(188,136,93)
    def strip(name,col,left,right,top,base,start=0,end=r.length,span=8):
        role='Sweep'+name+suffix
        if self.level==3 and not self.stud and name in ('Trail','Board','BoardTop'):span=6
        if self.stud:span=8
        # Tile only at complete cross sections. Intermediate joins share positions.
        d=[start]+[i*span for i in range(1,ceil(end/span)) if start+.001<i*span<end-.001]+[end]
        d+= [a.s for a in r.rows if start+.003<a.s<end-.003 and abs(a.s-round(a.s/span)*span)>.002]
        d.sort()
        def ring(s):
            a=r.at(s)
            bottom=base if base is not None else retain-a.y
            return [self.point(point(a,x,h,base is None and h==bottom)) for x,h in ((left,top),(right,top),(right,bottom),(left,bottom))]
        if name=='Trail' and detailed and traffic!='unused':
            return wear_course.wearing(k,role,d,ring,col,width,span,traffic,wet)
        def quad(ps,tex):
            k.face(role,col,*ps)
            k.uv[role].extend(tex[i] for i in (0,1,2,0,2,3))
        a=ring(start)
        u0=(left+w)/(span if self.stud else max(width,span))
        u1=(right+w)/(span if self.stud else max(width,span))
        if not self.stud and self.level==3 and right-left<width-.01:
            u0=0.
            u1=(right-left)/max(right-left,span)
        def cap(a,flip):
            h=min(1,dist(a[0],a[3])/span)
            uv=[(u0,0),(u1,0),(u1,h),(u0,h)]
            quad(a[::-1] if flip else a,uv[::-1] if flip else uv)
        cap(a,True)
        for s,t in zip(d,d[1:]):
            b=ring(t)
            tile=int((s+t)*.5/span)
            x=max(0.,s/span-tile);y=min(1.,t/span-tile)
            for i in range(4):
                j=(i+1)%4
                l,h=(u0,u1) if i==0 else (u1,u0) if i==2 else (0,min(1,dist(a[0],a[3])/span))
                h2=h if i%2==0 else min(1,dist(b[0],b[3])/span)
                if i==3:l,h,h2=1,1-h,1-h2
                quad([a[i],a[j],b[j],b[i]],[(x,l),(x,h),(y,h2),(y,l)])
            a=b
        cap(a,False)
    if channel:
        strip('Flow',(66,147,177),-w,w,.02,-.25)
        for side in (-1,1):
            o=side*(w-.3)
            strip('Bank',(143,102,74),o-.38,o+.38,.15,-.48)
        return
    deck={'timber':'Board','earth':'Trail','paved':'Deck'}[finish]
    strip(deck,body,-w,w,.024,-.42)
    if self.level==3 and not self.stud and finish=='earth' and self.stage==4 and not self.state.get('locked') and retain is None and not branches:
        from random import Random
        from outcrop import rock
        rand=Random(f'{self.seed}/{self.name}/verge/{suffix}')
        for j in range(int(r.length/2)):
            side=rand.choice((-1,1))
            if sin(.47*j)+cos(1.5*j)<-.2:continue
            patch=min(r.length,2*j+rand.random()*2)
            distance=rand.uniform(-.42,.81)
            for l in range(rand.randint(4,10)):
                a=r.at(max(0,min(r.length,patch+rand.gauss(0,.52))))
                size=rand.uniform(.11,.43) if not l else .068+.17*rand.random()**2
                x,y,z=point(a,side*(w-distance+rand.gauss(0,.26)),.018-.10*size)
                if abs(y)>.09:continue
                rock(self,size*1.1,size,size*.46,tint((175,109,73),rand.uniform(.84,1.22)),'mesa',(x,y,z),True)
    if retain is not None:strip('Wall',(190,161,125),-w+.24,w-.24,-.39,None,span=9)
    for sign in (-1,1):
        if curb:
            o=sign*(w-.17)
            position=0.
            for side,lo,hi in sorted(curbBreaks,key=lambda b:b[1]):
                if side not in (-1,1) or not 0<=lo<hi<=r.length:raise ValueError('Invalid curb break')
                if side!=sign:continue
                if lo<position:raise ValueError('Overlapping curb openings')
                if lo>position:strip('Curb',(229,207,170),o-.19,o+.19,.195,-.12,position,lo)
                position=hi
            if position<r.length:strip('Curb',(229,207,170),o-.19,o+.19,.195,-.12,position,r.length)
        if rail:
            o=sign*1.65
            strip('Rail',(66,65,62),o-.09,o+.09,.34,.135)
    if rail:
        count=ceil(r.length/1.1)
        for i in range(count):
            a=r.at((i+.5)*r.length/count)
            self.beam('Sleeper',(111,68,45),a.point(-2.35,.085),a.point(2.35,.085),.42,.15)
    elif self.level==3 and finish=='timber':
        count=max(1,round(r.length))
        for i in range(count):
            strip('BoardTop',tint(body,self.r.uniform(.83,1.21)),-w+.025,w-.025,.057,-.014,
                  i*r.length/count+.014,(i+1)*r.length/count-.014)
    elif self.level==3 and finish=='paved':
        inset=.405 if curb else .02
        if detailed:
            if service.get('drainage'):inset+=.36
            fitting=wear_course.fittings(strip,r,w,inset,service,curbBreaks)
        lane=(width-inset*2)/4
        step=r.length/max(1,round(r.length/2.25))
        for i in range(4):
            x=-w+inset+i*lane
            if not self.stud:
                # Equal measured length per lane. Inside and outside stones share the swept deck.
                import bisect
                track=[0.]
                o=x+lane/2
                for a,b in zip(r.rows,r.rows[1:]):track.append(track[-1]+dist(point(a,o),point(b,o)))
                def station(l):
                    k=bisect.bisect_left(track,l)
                    u=(l-track[k-1])/(track[k]-track[k-1])
                    return r.rows[k-1].s*(1-u)+r.rows[k].s*u
                count=max(1,round(track[-1]/2.25))
                seams=[0]+[station((j-.5*(i%2))*track[-1]/count) for j in range(1,count+i%2)]+[r.length]
                # A cut on the inside border can shrink much faster than the
                # centre course. Merge it into its neighbour before generating faces.
                while len(seams)>2:
                    narrow=next((j for j,(a,b) in enumerate(zip(seams,seams[1:]))
                        if min(dist(point(r.at(a),u),point(r.at(b),u)) for u in (x,x+lane))<.47),None)
                    if narrow is None:break
                    del seams[narrow if narrow==len(seams)-2 else narrow+1]
            else:seams=[0]+[(j+.5*(i%2))*step for j in range(ceil(r.length/step)) if .2<(j+.5*(i%2))*step<r.length-.2]+[r.length]
            for a,b in zip(seams,seams[1:]):
                fade=self.r.uniform(.94,1.05)
                if detailed and traffic!='unused':
                    high=profile(r.at((a+b)*.5))[1]
                    exposure=(.074 if i in (1,2) else -.016) if traffic=='walking' else (.054 if i in (0,3) else -.054)
                    drain=wet and ((i==0 and high>0) or (i==3 and high<=0))
                    fade*=1.+exposure+.028*cos(.41*(a+b)+i)-(.12 if drain else 0)
                strip('Wet' if wet else 'Paver',tint((171,173,169) if wet else (210,187,153),fade),
                      x+.016,x+lane-.016,.058,-.018,a+.018,b-.018,4 if wet else 8)
    rows=[]
    for a in r.rows:
        rows.append([a.s,*[self.point(point(a,o)) for o in (-w,0,w)]])
    self.alignments.append(dict(owner=self.name,mesh='Sweep'+deck+suffix,width=width,rail=rail,
        length=r.length,rows=rows,sections=sections,branches=branches,openings=curbBreaks,
        vehicle=vehicle,hardware=fitting,traffic=traffic,landings=r.landings,maxGrade=maxGrade,retain=retain,foundationY=None if retain is None else self.origin[1]+retain))
    for a,b in zip(r.rows,r.rows[1:]):
        u,v=a.point(),b.point()
        dx,dy,dz=add(v,mul(u,-1))
        distance=hypot(dx,dz)
        wa,ga=profile(a)
        wb,gb=profile(b)
        for offset in (-w,w):
            P,Q=point(a,offset),point(b,offset)
            if abs(Q[1]-P[1])>maxGrade*hypot(Q[0]-P[0],Q[2]-P[2])+.00001:
                raise ValueError('Excess grade on route edge')
        self.links.append(dict(owner=self.name,a=self.point(u),b=self.point(v),width=min(wa,wb),grade=dy/distance,rail=rail))
        # Extend each chord to the outside mitre. Never rotate the walk surface
        # sideways at a bend. Maximum radial miss is bounded by alignment sampling.
        x=unit((dx,dy,dz));z=unit((-dz,0,dx));y=cross(z,x)
        if sections:
            y=unit(add(y,mul(z,-(ga+gb)*.5)))
            z=cross(x,y)
        over=width*abs(tan(((a.heading-b.heading+pi)%(2*pi)-pi)*.5))+.04
        center=add(mul(add(u,v),.5),mul(y,-.19))
        box=dict(owner=self.name,role='Road',center=self.point(center),
                 size=(dist(u,v)+over,.43,max(wa,wb)*(1+max(abs(ga),abs(gb))**2)**.5),axes=[add(self.point(axis),mul(self.origin,-1)) for axis in (x,y,z)])
        box["deck"]="Sweep"+deck+suffix
        self.collision.append(box)
        self.parts.append(box)
    for guides,branchWidth in turns:
        build(self,guides,width=branchWidth,curb=curb,wet=wet,retain=retain,finish=finish,maxGrade=maxGrade)


def finishes(roles):
    tiles={'SweepGutter':'sidewalk','SweepDrain':'cast_iron','SweepKerbPan':'sidewalk','SweepTactile':'sidewalk','SweepCurb':'sidewalk','SnowBed':'frost_stone','SweepBoard':'oak','SweepTrail':'cut_trail','EarthCut':'dry_sand','EarthSilt':'tidal_silt','EarthFlow':'flow','Wharf':'oak','Crate':'oak','Course':'slate_face',
           'Ridge':'raw_steel','Band':'raw_steel','Plank':'oak','Cord':'rope','TideMark':'salt_oak','OakEnd':'oak_end','StudHead':'raw_steel','Pole':'oak','Sleeper':'oak','Hem':'canvas','Pin':'cast_iron','Gutter':'lead_sheet','Talus':'river_gravel',
           'SweepDeck':'cobble','SweepWet':'wet_rock','SweepPaver':'cobble',
           'SweepFlow':'flow','SweepBank':'wet_sand','SweepWall':'ashlar','SweepRail':'raw_steel','Crag':'geo_granite','WashBed':'loam'}
    import mineral
    tiles.update({'Crag'+k.capitalize():'geo_'+k for k in mineral.FAMILIES})
    import re
    result={}
    for name in roles:
        # Only documented geometry suffixes can extend a material ID.
        base=re.sub(r'(?:Chip|Break|Fallen|Fan)?(?:B[0-9]+)?$','',name) if name.startswith('Crag') else name
        if base.startswith('Sweep'):base=re.sub(r'(?:Top)?[0-9]+$','',base)
        if base in tiles:result[name]=tiles[base]
    return result

