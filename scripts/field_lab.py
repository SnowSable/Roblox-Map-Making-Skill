"""Rebuild the river, seasonal control, loading quay and cambered approach."""
import sys,json
from pathlib import Path
import site_trials,workshop

def quay(activity='nets'):
    witnesses=[]
    for z in (-12,-4,4,12):
        for s in (-1,1):
            for name,x,y,a,b in [('Seat',7.45,9,'Post','Beam'),('Toe',7.45,-.98,'Beam','Post'),('Eave',9,9.52,'Roof','Steel'),('Brace',7.45,6.96,'Post','Brace'),('Ridge',0,9.75+9*.42,'Ridge','Roof')]:
                if not x and s==-1:continue
                witnesses.append(dict(id=f'{name}{s}x{z}',at=[x*s,y,z],members=[['Landing',a],['Landing',b]]))
    return dict(name='Quay',seed=702,quality='high',profile='desktop',
        operations=[dict(type='box',id='Tide',params=dict(role='Water',color=[46,131,147],p=[0,-3.45,0],sz=[100,.7,95])),
          dict(type='quay',id='Landing',params=dict(activity=activity)),
          dict(type='route',id='Pier',params=dict(points=[[0,0,38],[0,0,13]],width=9,finish="timber")),
          dict(type='route',id='Aisle',params=dict(points=[[0,.05,12.94],[0,.05,-12]],width=5,curb=False,finish="timber"))]+[
            dict(type='post',id=f'Pile{i}',at=[s*3.8,0,z],params=dict(x=0,z=0,y=-5,top=-.32,w=.67))
            for i,(s,z) in enumerate((s,z) for z in (16,24,32,37) for s in (-1,1))]+[
            dict(type='bank',id=f'Bluff{i}',at=[x,-5,-36],params=dict(w=w,d=18,h=h,kind='rock'))
            for i,(x,w,h) in enumerate([(-32,32,13),(-11,13,8),(21,29,20),(36,15,11)])],
        bearings=witnesses,
        sightlines=[dict(view='Approach',id='ClearAisle',targets=[[-1,4,-10],[0,5,-10],[1,4,-10]])],
        rig=dict(width=3.3,height=7.35,grade=.36),views=[
          dict(name='Approach',eye=[2,5,28],target=[0,5,0],fov=72),
          dict(name='Reverse',eye=[-2,5,-10],target=[2,4,4],fov=82),
          dict(name='Overview',eye=[28,21,33],target=[0,3,0],fov=65)])
def ridge():
    d=site_trials.canyon(False)
    d['name']='Ridge'
    d['views'][1].update(eye=[-8,11,-43],target=[-6,6,0])
    d['operations'][1]['params']=dict(points=[[-7,0,45],[-10,2,12],[-6,4,-12],[-8,6,-45]],
        width=10,retain=-1,sections=[[0,7,0],[.32,9,.045],[.65,10,-.035],[1,7,0]],curbBreaks=[[-1,6,11]])
    return d

def designs():
    from field_capture import study_plan
    cases={'River':site_trials.canyon(True),'Wash':site_trials.canyon(False),'Quay':quay(),'Ridge':ridge()}
    for k,data in cases.items():data['texturePlan']=study_plan(k)
    return cases
def issues(r):
    return [*r['geometryFindings'],*r['clearanceFindings'],*r.get('routeFindings',[]),*r.get('sectionTransfer',{}).get('issues',['no transfer'])]
if __name__=='__main__':
    fail=False
    for name,design in designs().items():
        if sys.argv[2:] and name not in sys.argv[2:]:continue
        r=workshop.build(design,Path(sys.argv[1])/name,'high',True)
        print(name,r['triangles'],issues(r)[:8],flush=True)
        fail |= bool(issues(r))
    sys.exit(int(fail))

