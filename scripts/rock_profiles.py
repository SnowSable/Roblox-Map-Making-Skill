"""Compare the actual bank generator before and after the fracture and scree passes."""
import json,hashlib,sys
from pathlib import Path
import numpy as np
from PIL import Image
import sections,surface_lab,surface_review,mineral
def render(recipe,dest,seed,width=384):
    dest.mkdir(parents=True,exist_ok=True)
    views=[recipe['views'][0],dict(name='Profile',eye=[24,6,0],target=[-1,5,0],fov=64),recipe['views'][1]]
    summary={}
    previous={}
    for detail in (False,True):
        ops=[op for op in recipe['operations'] if op['type']=='bank' or (detail and op['type']=='scree')]
        section=sections.Section('high',seed,dict(fracture=detail)).build(ops)
        faces=[t for batch in section.k.groups.values() for t in batch]
        tris=np.array([t[0] for t in faces])
        normal=np.array([t[1] for t in faces])
        clay=(114+98*np.clip(normal@np.array([.5,.75,.4]),-.8,1)).astype('uint8')
        for view in views:
            name=view['name']
            i,_=surface_review.visible(tris,view,width,width*9//16)
            mask=i>=0
            if not mask.any():raise ValueError('Empty silhouette')
            if not detail:
                previous[name]=mask
                Image.fromarray(np.where(mask,0,255).astype('uint8')).save(dest/(name+'-mass.png'))
                summary[name]=dict(pixels=int(mask.sum()),mask=hashlib.sha256(mask.tobytes()).hexdigest())
            else:
                summary[name].update(changedPixels=int((mask^previous[name]).sum()),lostPixels=int((previous[name]&~mask).sum()))
                Image.fromarray(np.where(mask,clay[i],250).astype('uint8')).save(dest/(name+'-clay.png'))
    return dict(seed=seed,cameras=views,views=summary)
def matrix(folder):
    records={}
    for k in mineral.FAMILIES:
        records[k]=[render(surface_lab.plate(k),folder/k/str(s),s) for s in (453,604,817)]
        for view in ('Approach','Profile','Reverse'):
            if len({r['views'][view]['mask'] for r in records[k]})!=3:raise ValueError('Repeated '+k)
        print(k,flush=True)
    (folder/'Profiles.json').write_text(json.dumps(records,indent=1))
if __name__=='__main__':matrix(Path(sys.argv[1]))

