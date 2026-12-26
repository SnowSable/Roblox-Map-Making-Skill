"""Check terrain drainage and water against the actual world build."""
import heapq,json
from pathlib import Path
import numpy as np
import performance,studio_mesh

def drainage(y):
    """Minimum spill height from each occupied node to any connected border."""
    costs=np.full(y.shape,np.inf)
    rows,cols=y.shape
    heap=[]
    for a,b in np.ndindex(y.shape):
        if (a in (0,rows-1) or b in (0,cols-1)) and np.isfinite(y[a,b]):
            costs[a,b]=y[a,b]
            heapq.heappush(heap,(float(y[a,b]),a,b))
    while heap:
        h,a,b=heapq.heappop(heap)
        if h!=costs[a,b]:continue
        for i,j in ((a+1,b),(a-1,b),(a,b+1),(a,b-1)):
            if not (0<=i<rows and 0<=j<cols and np.isfinite(y[i,j])):continue
            trial=max(h,float(y[i,j]))
            if trial<costs[i,j]:
                costs[i,j]=trial
                heapq.heappush(heap,(trial,i,j))
    mask=np.isfinite(y)
    valid=np.isfinite(costs)&mask
    delta=costs[valid]-y[valid]
    return dict(samples=int(mask.sum()),unconnected=int((mask & ~valid).sum()),
        maxSpill=round(float(delta.max()),4) if delta.size else None,depressions=int((delta>.05).sum()))

def review(folder):
    manifest=json.loads((folder/'manifest.json').read_text('utf8'))
    spec=json.loads((folder/'blueprint.json').read_text('utf8'))['terrain']
    size=spec['size']
    n=spec['segments']
    y=np.full((n+1,n+1),np.nan)
    doc,raw=performance.read(folder/'library'/'Landscape.glb')
    for mesh in doc['meshes']:
        if mesh['name'].split('_')[0]!='Ground':continue
        for p in mesh['primitives']:
            pts=studio_mesh.attribute(doc,raw,p['attributes']['POSITION'])
            uv=(pts[:,[0,2]]/size+.5)*n
            mask=(np.abs(uv-np.round(uv))<.0001).all(axis=1)
            i,j=np.round(uv[mask]).astype(int).T
            y[j,i]=pts[mask,1]
    water=manifest['hydrology'].get('water',[])
    return dict(ground=drainage(y),dryChannelSamples=sum(r.get('dryCenterSamples',0) for r in water),
        wetArea=sum(r.get('wetArea',0) for r in water),
        scope='Grid vertices on Ground only. Paved cuts and trimmed faces omitted. Standing water or local depressions require inspection before designating a runoff course.')

