"""Apply opt-in environment context without moving an authored object."""
from copy import deepcopy

def dress(design):
    result=deepcopy(design)
    if result['quality']!='high':
        return result
    config=result.setdefault('surfaces',{})
    config.setdefault('roofShelter',True)
    result.setdefault('cavity',1.)
    season=config.get('season')
    climate=config.get('climate')
    for obj in result['operations']:
        if obj.get('locked') or obj['id'] in config.get('protected',[]):continue
        if obj['type']=='bank':
            weather='glacial' if season=='snow' else 'coastal' if climate=='salt' else None
            if weather:obj.setdefault('surfaces',{}).setdefault('weathering',weather)
    if any(o['type']=='quay' for o in result['operations']):
        water=[o for o in result['operations'] if o.get('params',{}).get('role')=='Water']
        if len(water)==1:
            o=water[0]
            config.setdefault('tide',o.get('at',[0,0,0])[1]+o['params']['p'][1]+o['params']['sz'][1]*.5)
    result.setdefault('inspection',{}).setdefault('ao',result['cavity'])
    return result

