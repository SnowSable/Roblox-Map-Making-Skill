"""Mounted lantern, metal return, tensioned cloth and flush glazing. All placements in studs."""
from pathlib import Path
from math import cos,sin,radians
import sys

def sample(angle=0,mirror=False,age='maintained',quality='high'):
    import visual_quality
    side=-1 if mirror else 1
    angle=float(angle)
    ca,sa=cos(radians(angle)),sin(radians(angle))
    def world(p):
        x,y,z=p
        return [x*ca+z*sa,y,z*ca-x*sa]
    ops=[];bearing=[]
    def add(kind,ident,role,color,**params):
        ops.append(dict(type=kind,id=ident,yaw=angle,params=dict(role=role,color=color,**params)))
    def box(name,role,p,size,c=(156,135,112)):
        add('box',name,role,c,p=p,sz=size)
    def beam(name,role,a,b,w,c=(119,93,62)):
        add('beam',name,role,c,a=a,b=b,w=w)
        ops[-1]['params']['col']=ops[-1]['params'].pop('color')
    for s in (-1,1):
        box('Jamb'+str(s),'Post',(s*3,3.6,0),(.48,7.2,.64))
        box('Plate'+str(s),'CastIron',(s*3,6.5,.4),(.45,1.15,.16),(46,51,55))
        for j,y in enumerate((6.12,6.88)):
            name='Pin'+str(s)+'x'+str(j)
            box(name,'RawSteel',(s*3,y,.07),(.119,.119,.96))
            if visual_quality.base(quality) in ('high','medium'):
                box('Nut'+name,'RawSteel',(s*3,y,.525),(.206,.206,.09))
            bearing.append(dict(id=name,at=world([s*3,y,.32]),members=[['Jamb'+str(s),'Post'],['Plate'+str(s),'CastIron'],[name,'RawSteel']]))
        beam('Bracket'+str(s),'PaintedSteel',(s*3,6.5,.45),(s*3,5.86,3),.145)
        beam('Knee'+str(s),'RawSteel',(s*3,5.23,.26),(s*3,6,2.48),.099)
    for j,y in enumerate((.37,6.5)):
        box('Rail'+str(j),'Beam',(0,y,0),(5.55,.27,.42))
    box('Light','Glass',(0,3.44,0),(5.54,5.88,.12),(136,177,193))
    box('Mullion','SashWood',(0,3.44,0),(.172,5.88,.24))
    box('Drip','LeadSheet',(0,6.57,.33),(6.5,.095,.42))
    box('Lip','LeadSheet',(0,6.505,.52),(6.5,.11,.054))
    box('Stretch','RawSteel',(0,5.86,3),(6.18,.125,.125))
    n={'slop':2,'low':3,'medium':5,'high':10}[visual_quality.base(quality)]
    def curve(t):return (0,6.59-.64*t-.41*t*(1-t),.44+2.56*t)
    for j in range(n):
        a,b=curve(j/n),curve((j+1)/n)
        # Beam depth runs across the width of the sheet.
        add('beam','Fold'+str(j),'Canvas',(182,101,51),a=a,b=b,w=6.15,h=.082,overlap=.008)
        params=ops[-1]['params'];params['col']=params.pop('color')
    x=side*2.25
    beam('Cord','Cord',(x,5.89,3),(x,5.12,3),.057)
    box('Shade','LanternPaper',(x,4.51,3),(.81,1.18,.81),(253,214,149))
    for i,y in enumerate((3.9,5.12)):
        box('Ring'+str(i),'CastIron',(x,y,3),(.9,.097,.9))
    for s in (-1,1):
        for t in (-1,1):box('Rib'+str(s)+'x'+str(t),'SashWood',(x+.39*s,4.51,3+.39*t),(.064,1.18,.064))
    views=[dict(name=label,eye=world(p),target=world([0,4,1]),fov=59) for label,p in [('Approach',[6,5,11]),('Reverse',[-7,7,-8]),('Overview',[6,13,7])]]
    return dict(name='Installation',rig=dict(width=3.3,height=7,grade=.36),seed=604,quality=quality,profile='desktop',operations=ops,bearings=bearing,
        surfaces=dict(age=age,climate='humid'),views=views)

if __name__=='__main__':
    import workshop,field_lab,field_review
    for i,args in enumerate(((0,False,'new'),(0,False,'abandoned'),(37,True,'maintained'),(37,True,'maintained','medium'),(37,True,'maintained','low'),(37,True,'maintained','slop'))):
        v=sample(*args);d=Path(sys.argv[1])/str(i)
        r=workshop.build(v,d,v['quality'],True)
        found=field_lab.issues(r)+field_review.inspect(d)['bearings']
        print(i,r['triangles'],found,flush=True)
        if found:raise ValueError(found)

