"""Perpendicular equal-span wings with an actual shared valley. Y up."""
from pathlib import Path
from kit_geometry import unit,cross,add,mul
import sys,math
WOOD=(113,69,46)
STONE=(205,181,147)
SLATE=(91,104,121)
LEAD=(80,86,92)

def prism(site,role,col,pts,extrude,r,h):
    # Orient around an outward normal, cap both ends, join homologous edges.
    start=len(site.k.groups[role])
    p=[site.point(t) for t in pts]
    q=[site.point(add(t,extrude)) for t in pts]
    delta=lambda x,y:add(x,mul(y,-1))
    n=cross(delta(p[1],p[0]),delta(p[2],p[0]))
    if sum(a*b for a,b in zip(n,delta(q[0],p[0])))>0:
        p.reverse();q.reverse()
    site.k.face(role,col,*p)
    site.k.face(role,col,*q[::-1])
    for i in range(len(p)):
        site.k.face(role,col,p[i-1],q[i-1],q[i],p[i])

    if site.stud:
        # The eight-stud atlas begins at the outside corner, at eave level.
        # Work in building space so turning or moving the house retains every joint.
        for tri,(nx,ny,nz),_ in site.k.groups[role][start:]:
            normal=(nx*site.c-nz*site.s,ny,nx*site.s+nz*site.c)
            axis=max(range(3),key=lambda j:abs(normal[j]))
            for pt in tri:
                a,b,c=delta(pt,site.origin)
                x,z=a*site.c-c*site.s+r,c*site.c+a*site.s+r
                u,v=((z,h-b),(x,z),(x,h-b))[axis]
                site.k.uv[role].append((u/8,v/8))

def wing(self,span=12,length=18,height=10,pitch=.54,openRoof=False,probeFault=None):
    if not (10<=span<=26 and span<=length<=70 and 9<=height<=20 and .3<=pitch<=1):
        raise ValueError('Expected a positive equal-span masonry return within study dimensions')
    r=span/2;h=height;t=length;peak=h+r*pitch
    def box(role,p,sz,col=STONE,solid=True):
        self.box(role,col,p,sz,solid=solid)
    # Each front wall returns into the shorter inside wall. Keep wall joints flush.
    box('Wall',(-r+.25,h/2,(t-r)/2),(.5,h,t+r))
    box('Wall',((t-r+.5)/2,h/2,-r+.25),(t+r-.5,h,.5))
    box('Wall',(r-.25,h/2,(r+t-.5)/2),(.5,h,t-r+.5))
    box('Wall',((r+t)/2,h/2,r-.25),(t-r,h,.5))
    box('Wall',(t-.25,h/2,0),(.5,h,span-1))
    for sign in (-1,1):
        x=sign*(r+2.)/2
        box('Wall',(x,h/2,t-.25),(r-3,h,.5))
        box('DoorFrame',(sign*2.38,4,t-.22),(.24,8,.72),WOOD)
    box('Wall',(0,(8+h)/2,t-.25),(5,h-8,.5))
    box('Beam',(0,8.18,t-.17),(3 if probeFault=='tie' else 6,.36,.9),WOOD,False)
    box('Floor',(0,-.17,(t-r)/2),(span,.34,t+r))
    box('Floor',((t+r)/2,-.17,0),(t-r,.34,span))
    for side in range(2):
        def g(u,y,v):return (v,y,u) if side else (u,y,v)
        prism(self,'ReturnGable'+str(side),STONE,[g(-r,h,t),g(0,peak,t),g(r,h,t)],g(0,0,-.5),r,h)
        self.beam('Beam',WOOD,g(-r,h,t+.04),g(r,h,t+.04),.29)
        for i in range(-3,4):
            u=i*r/4
            self.beam('Post',WOOD,g(u,h,t+.04),g(u,peak-abs(u)*pitch-(1 if probeFault=="stud" and i==0 and side==0 else 0),t+.04),.2)
        for sign in (-1,1):
            self.beam('Beam',WOOD,g(0,peak,t+.05),g(sign*r,h,t+.05),.32,overlap=.12)
        if self.level>=2:
            for sign in (-1,1):
                for j in range(int(h/.6)):
                    self.box('Ashlar',STONE if j%2 else (181,152,124),g(sign*(r-.5),.3+.6*j,t+.025),g(.94 if j%2 else .7,.56,.09),solid=False)
        if openRoof:continue
        for sign in (-1,1):
            x=sign*r
            prism(self,'ReturnRoof'+str(side)+('A' if sign<0 else 'B'),SLATE,[g(0,peak,0),g(x,h,x),g(x,h,t),g(0,peak,t)],(0,.24,0),r,h)
            if self.level==3 and not self.stud and self.state.get('roofShelter') and self.state.get('season')=='snow' and not self.state.get('locked'):
                # Offset into the supporting roof and clear both the valley and the gutter.
                inner=.29*sign
                outer=x-.33*sign
                bed=[g(u,peak-abs(u)*pitch+.21,z) for u,z in ((inner,inner+.31),(outer,outer+.31),(outer,t-.18),(inner,t-.18))]
                prism(self,'ReturnRoofSnow'+str(side)+('A' if sign<0 else 'B'),(229,239,248),bed,(0,.23,0),r,h)
            self.beam('Beam',WOOD,g(x,h-.12,x),g(x,h-.12,t),.31)
            if self.level>=2:
                for j in range(1,int(r/.55)):
                    u=sign*r*j/int(r/.55)
                    y=peak-abs(u)*pitch+.25
                    self.beam('SlateFace',SLATE,g(u,y,u),g(u,y,t),.055)
        self.beam('Ridge',LEAD,g(0,peak+.25,0),g(0,peak+.25,t),.37)
        self.beam('Gutter',LEAD,g(r+.105,h-.01,r),g(r+.105,h-.01,t),.26)
        self.beam('Gutter',LEAD,g(-r-.105,h-.01,-r),g(-r-.105,h-.01,t),.26)
    if not openRoof:
        self.beam('Ridge',LEAD,(0,peak+.25,0),(-r,h+.25,-r),.34)
        self.beam('LeadSheet',LEAD,(0,peak+.24,0),(r,h+.24,r),.44,.12)
        self.beam('Gutter',LEAD,(r,h+.24,r),(r+.12,h-.01,r+.12),.23)
        self.post(r+.12,r+.12,.37,h,.22,LEAD,'Gutter')
        self.beam('Gutter',LEAD,(r+.12,.44,r+.12),(r+.64,.18,r+.64),.22)

def bearings(owner='House',span=12,length=18,height=10,pitch=.54):
    r=span/2
    for sign in [-1,1]:
        yield dict(id='Lintel'+str(sign),at=[sign*2.38,8,length-.17],members=[[owner,'Beam'],[owner,'DoorFrame']])
    for i in range(-3,4):
        u=r*i/4;y=height+(r-abs(u))*pitch
        for j,p in enumerate(((u,y,length+.04),(length+.04,y,u))):
            yield dict(id=f'Gable{j}_{i}',members=[[owner,'Post'],[owner,'Beam']],at=p,tolerance=.035)

def design(openRoof=False,pitch=.54):
    return dict(name='MasonryReturn',quality='high',seed=2701,profile='desktop',
        operations=[dict(type='box',id='Court',params=dict(role='Soil',color=[156,141,119],p=[6,-.46,6],sz=[52,.5,52],solid=True)),
                    dict(type='wing',id='House',params=dict(pitch=pitch,openRoof=openRoof))],
        bearings=list(bearings(pitch=pitch)),rig=dict(width=3,height=7,grade=.35),
        materials=dict(ReturnGable0='ashlar',ReturnGable1='ashlar',ReturnRoof0A='slate_face',ReturnRoof0B='slate_face',ReturnRoof1A='slate_face',ReturnRoof1B='slate_face',Floor='cobble',Ridge='lead_sheet',Gutter='lead_sheet'),
        views=[dict(name=k,eye=e,target=t,fov=f) for k,e,t,f in [
            ('Approach',[22,7,37],[5,6,10],62),('Reverse',[0,4,13],[4,6,0],90),
            ('Overview',[25,33,24],[6,5,6],61),('Underside',[3,3,22],[0,10,18],86),
            ('Valley',[16,16,18],[6,10,6],60)]])
if __name__=='__main__':
    import workshop,field_review,field_lab
    for opened in (False,True):
        d=Path(sys.argv[1])/('Interior' if opened else 'Closed')
        r=workshop.build(design(opened),d,'high',True)
        problems=field_lab.issues(r)+field_review.inspect(d)['bearings']
        print(d,problems[:8],flush=True)
        if problems:raise RuntimeError('Unresolved geometry')

