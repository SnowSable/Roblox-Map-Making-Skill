"""High surface controls. Decoration has no authority over gameplay solids."""
from math import sin,cos,dist
from kit_geometry import tint
import mineral,performance
AGES=dict(new=0,maintained=.12,lightly_weathered=.26,aged=.51,abandoned=.72,ruined=.9,ancient=1)
def resolve(config,op,name):
    state={**config,**config.get("owners",{}).get(name,{}),**op.get("surfaces",{})}
    if op.get("locked") or state.get('locked') or name in config.get('protected',[]):return {'locked':True}
    if state.get('age','new') not in AGES or state.get('climate','dry') not in ('dry','humid','salt','freezing'):raise ValueError('Unsupported exposure')
    if state.get('season','summer') not in ('summer','wet','snow'):raise ValueError('Unsupported season')
    if state.get('season')=='snow' and state.get('climate','freezing')!='freezing':raise ValueError('Snow needs freezing conditions')
    structural=('removeSupports','damageGeometry','alterTraversal','openHoles')
    if any(state.get(k) for k in structural):
        raise ValueError('Structural changes belong in an explicit geometry brief. Exposure only changes appearance.')
    if state.get('width',1)<=0:raise ValueError('Invalid transition width')
    return state

def budget(data,s):
    high=s.level==3 and not s.stud
    ceiling=min(1024,performance.profile(data.get('profile','desktop'))['texture']) if high else 512 if s.level==3 else 256
    plan=data.get('texturePlan')
    if high and plan and plan.get('priorityViews') and 'priority' not in plan:
        # Surface inspection must not silently lower the existing geology budget.
        plan=dict(plan,priority=list(mineral.SPAN))
    if high and plan is None and 'textureSize' not in data:
        plan=dict(priority=[t for t in mineral.SPAN if t.startswith('geo_')]+['dry_sand','cut_trail'],targetPixelsPerStud=128)
    return dict(resolution=data.get('textureSize',ceiling) if s.level==3 else 256,density=plan)
def bind(s,styles,data):
    rules={}
    if s.level==3 and not s.stud:
        import field_materials
        rules=field_materials.assign(s.k,styles,'section',{},data)
        for name in styles:
            if name.startswith('Crag') and name not in data.get('materials',{}):rules[name]='parent geology'
    return rules
def report(s,styles,rules,data):
    rows=[]
    for role,tile in styles.items():
        if not s.k.groups.get(role):continue
        got=s.k.finish_keys.get(role)
        hero=role in data.get('heroRoles',[])
        if s.level==3 and not s.stud and ((tile and tile!=got) or (hero and not got)):
            raise ValueError(f'Unresolved High finish {role}: {tile} -> {got}')
        rows.append(dict(role=role,requested=data.get('materials',{}).get(role),resolved=tile,exported=got,reason=rules.get(role,'assembly' if tile else 'vertex pigment')))
    return rows
