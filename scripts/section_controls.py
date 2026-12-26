"""Run deliberate missing-face and winding faults on the six material classes."""
import numpy as np,json
import sections,studio_mesh
def run():
    report={}
    unit=sections.Section('high',150)
    unit.build([{'type':'grove','params':{'species':'fir'}},{'type':'room'},
        {'type':'wheel','params':{'dial':True}},{'type':'awning'},{'type':'meadow'}])
    for role in ['Canopypine','Soil','Lintel','Glass','Dial','Canvas']:
        group=unit.k.groups[role]
        if not group:raise ValueError('missing '+role)
        t=np.asarray([a for a,_,_ in group],dtype='<f4')
        if role not in ['Canopypine','Dial']:t=t[:12]
        inv=t.copy()
        inv[0]=inv[0,::-1]
        case={k:studio_mesh.topology(v) for k,v in [('clean',t),('missingFace',t[1:]),('flipped',inv)]}
        case['passed']=all(case['clean'][k]==0 for k in ['windingErrors','boundaryEdges','invertedSolid','nonManifoldEdges','degenerateTriangles']) and case['missingFace']['boundaryEdges']>0 and case['flipped']['windingErrors']>0
        report[role]=case
    return report
if __name__=='__main__':
    r=run()
    print(json.dumps(r,indent=1))
    raise SystemExit(int(not all(c['passed'] for c in r.values())))

