"""Regression briefs for connections across trades. Run outside the vault."""
import sys,json,concurrent.futures
from pathlib import Path
import workshop,field_lab,visual_quality

def cases():
    result=field_lab.designs()
    def part(op,name,x,z,y=0,yaw=0,**params):
        return dict(type=op,id=name,at=[x,y,z],yaw=yaw,params=params)
    def study(name,activity,extras):
        base=field_lab.quay(activity)
        base['name']=name
        base['operations'].extend(extras)
        result[name]=base
    study('Salvage','freight',[
        part('box','Apron',18,0,role='Wharf',color=[117,82,56],p=[0,-2.6,0],sz=[18,5.2,24],solid=True),
        part('crane','Hoist',20,0,yaw=90,h=22)])
    study('Signal','empty',[
        part('bank','Reef',-23,-8,-5,w=20,d=23,h=8),
        part('beacon','Signal',-23,-8,2.6,h=24,dial=False)])
    for name in ('Market','HighPass'):
        base=dict(name=name,seed=824,quality='high',profile='desktop',rig=dict(width=3.3,height=7.35,grade=.36),
                  views=[dict(name='Approach',eye=[0,5,28],target=[0,5,0],fov=73),
                         dict(name='Reverse',eye=[0,5,-24],target=[0,4,1],fov=80),
                         dict(name='Overview',eye=[29,31,42],target=[0,3,0],fov=66)])
        ops=[part('box','Earth',0,0,role='Soil',color=[156,126,92],p=[0,-1,0],sz=[56,2,66],solid=True),
             part('route','Way',0,0,points=[[0,0,32],[0,0,-32]],width=8,curb=False,finish='earth' if name=='HighPass' else 'paved')]
        if name=='Market':
            ops[1]['params'].update(curb=True,branches=[[8,1,6,18],[56,-1,6,18]])
            ops.append(part('tunnel','Arcade',0,0,length=38,width=26,rise=6))
            for i,z in enumerate((-12,0,12)):
                for side in (-1,1):ops.append(part('awning',f'Stall{side}x{i}',11*side,z,yaw=-90*side,w=9,d=5))
        else:
            for side in (-1,1):
                ops.extend([part('bank',f'Ice{side}',side*21.5,0,w=19,d=39,h=23+3*side,kind='ice',snow=True),
                    part('grove',f'Fir{side}',side*9,23*side,species='fir',wind=.7,h=14)])
            ops.append(part('tunnel','SnowShed',0,0,width=18,length=22,rise=5,stone=False))
        result[name]=dict(base,operations=ops)
    from field_capture import study_plan
    for name,design in result.items():design["texturePlan"]=study_plan(name)
    return result

def run(job):
    folder,name,recipe=job
    states={}
    for q in (*visual_quality.MODES[1:],'replay'):
        r=workshop.build(recipe,folder/name/q,'high' if q=='replay' else q,True)
        states[q]={k:r[k] for k in ('glb','collision','cameras','navigation','triangles')}
        import field_review
        field=field_review.inspect(folder/name/q)
        states[q]['issues']=field_lab.issues(r)+field['bearings']+list(field['blocked'])
        states[q]['transferTriangles']=r['sectionTransfer']['triangles']
        print(name,q,r['triangles'],states[q]['issues'][:2],flush=True)
    return name,dict(variants=states,replay=states['high']['glb']==states['replay']['glb'],
        stable=all(len({v[k] for v in states.values()})==1 for k in ('collision','cameras','navigation')),
        clean=not any(v['issues'] for v in states.values()))
if __name__=='__main__':
    dest=Path(sys.argv[1])
    dest.mkdir(parents=True,exist_ok=False)
    with concurrent.futures.ProcessPoolExecutor(3) as pool:
        result=dict(pool.map(run,[(dest,n,d) for n,d in cases().items()]))
    workshop.save(dest/'Audit.json',result)
    sys.exit(int(not all(v['stable'] and v['replay'] and v['clean'] for v in result.values())))

