"""Ten inferred assembly exercises. Pair the same design with a user-supplied earlier toolkit."""
import sys,json,csv,hashlib,itertools
from pathlib import Path
TITLES=['Salt quarry','Basalt harbour','Glacial station','Flooded cloister','Hill shrine','Cliff railway','Covered market','Alpine observatory','Stud delta','Floating garden']
def briefs():
    for i,title in enumerate(TITLES):
        ops=[]
        def add(k,x,y,z,yaw=0,**kw):
            ops.append(dict(type=k,at=[x,y,z],id=k+str(len(ops)),params=kw,yaw=yaw))
        if i in (1,3,8,9):
            if i not in (8,9):add('box',0,-3.45 if i==1 else -.62,0,role='Water',p=[0,0,0],sz=[80,.7,87],color=[64,129,156])
        else:add('box',0,-1,0,role='Soil',p=[0,0,0],sz=[68,2,76],color=[148,138,113])
        if i==1:add('quay',0,0,0)
        elif i==8:
            for j in range(8):
                z=j*8-28
                for q in (-1,1):
                    offset=0 if j<=2 else 2*(j-2)
                    add('box',q*(15+offset*.5),-.8,z,role='Soil',p=[0,0,0],sz=[22-offset,1.6,8],color=[94,134,79])
                    if j>=4:add('grove',q*(8+offset),0,z,h=7+j*.53,species='palm')
                    add('box',q*(2+offset),-.73,z,role='Water',p=[0,0,0],sz=[4,.76,8],color=[53,144,154])
                if offset:add('box',0,-.85,z,role='Soil',p=[0,0,0],sz=[2*offset,1.7,8],color=[155,139,84])
        elif i==9:
            for x,z,w in ((0,0,18),(-14,-12,11),(13,9,8)):
                add('bank',x,-9,z,w=w,d=w,h=9)
                add('grove',x,-.25,z,species='oak',h=9)
        elif i in (2,4,7):
            add('room',0,0,-9,style={2:'gable',4:'court',7:'glass'}[i],use='empty')
            if i==7:add('beacon',13,0,-11,h=22,dial=False)
            if i==2:add('crane',12,0,-1,h=17)
            if i==4:
                for s in (-1,1):add('grove',s*10,0,9,species='fir',h=14)
        elif i==6:
            add('tunnel',0,0,0,length=38,width=26)
            for z,s in itertools.product((-12,0,12),(-1,1)):add('awning',s*11,0,z,-90*s)
        elif i==5:add('tunnel',0,0,-8,width=15,length=15)
        elif i==3:
            for s in (-1,1):add('span',s*10,-5,0,90,length=35,width=8,height=5,bays=4)
            add('span',0,-5,-20,length=29,width=7,height=5,bays=3)
        elif i==0:
            add('crane',14,0,0)
            add('scree',-13,.02,-2,length=24,kind='mesa')
        if i not in (1,3,8,9):
            add('route',0,0,0,points=[[0,0,31],[2,0,16],[0,0,0 if i in (2,4,7) else -26]],width=8,rail=i==5,finish='earth' if i==0 else 'paved')
        if i!=9:
            for j in range(5):
                add('bank',19*(j-2),-3,-40 if i in (0,6) else -30,kind='ice' if i in (2,7) else 'lava' if i in (1,5) else 'mesa' if i==0 else 'rock',w=22,d=14,h=(20,12,8,16,25)[j],snow=i in (2,7))
        views=[dict(name=n,eye=a,target=b,fov=68) for n,a,b in [
            ('Approach',[2,5,29],[0,4,-4]),('Reverse',[-3,8,-22],[0,5,3]),('Overview',[32,32,41],[0,4,0]),
            ('Left',[-26,11,12],[0,4,-4]),('Right',[24,7,20],[0,5,1])]]
        yield dict(name=title,quality='studhigh' if i==8 else 'high',operations=ops,seed=539+i,profile='desktop',
            rig=dict(width=3.3,height=7,grade=.36),views=views,blindProof=True,
            surfaces=dict(climate='freezing' if i in (2,7) else 'salt' if i in (0,1) else 'humid',
                age='maintained' if i==4 else 'aged',season='snow' if i in (2,7) else 'wet' if i in (3,6,8) else 'summer'))
def build(folder):
    import workshop,field_lab
    for i,recipe in enumerate(briefs()):
        row=workshop.build(recipe,folder/f'{i:02}',recipe['quality'],True)
        print(i,row['glb'],field_lab.issues(row)[:3],flush=True)

def compare(folder):
    result=[]
    for i,title in enumerate(TITLES):
        scores=[]
        for r in (1,2):
            items=[]
            for f in (folder/f'Reviewer{r}.csv',):
                items=[row for row in csv.DictReader(f.open(encoding='utf-8-sig')) if row['Brief']==title]
            if len(items)!=2 or set(x['Panel'] for x in items)!={'A','B'}:raise ValueError(title)
            scores.append([[int(item[c]) for c in ('Form','Material','Contact','Coherence','Traversal','Style')] for item in sorted(items,key=lambda r:r['Panel'])])
        if not all(1<=s<=5 for s in itertools.chain.from_iterable(itertools.chain.from_iterable(scores))):raise ValueError('Incomplete ratings')
        idx=(i+1)%2
        diff=sum(sum(r[idx])-sum(r[1-idx]) for r in scores)
        result.append(dict(brief=title,preference='candidate' if diff>0 else 'control' if diff<0 else 'tie',
            discuss=any(abs(a-b)>=2 for A,B in zip(*scores) for a,b in zip(A,B)),low=min(min(r[idx]) for r in scores)<3))
    return result

def decision(folder,critical=()):
    rows=compare(folder)
    wins=sum(r['preference']=='candidate' for r in rows)
    return dict(preferences=wins,ties=sum(r['preference']=='tie' for r in rows),
        unresolved=[r['brief'] for r in rows if r['discuss'] or r['low']],critical=list(critical),
        passed=wins>=8 and not critical and not any(r['discuss'] or r['low'] for r in rows),reviews=rows)
if __name__=='__main__':
    if sys.argv[1]=='build':build(Path(sys.argv[2]))
    elif sys.argv[1]=='decision':print(json.dumps(decision(Path(sys.argv[2]),sys.argv[3:]),indent=1))
    else:print(json.dumps(compare(Path(sys.argv[2])),indent=1))

