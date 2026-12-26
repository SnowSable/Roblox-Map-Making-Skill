"""Local, reproducible surface library. Generate only in a new staging directory."""
from pathlib import Path
import sys, json, hashlib
from io import BytesIO
from PIL import Image
import numpy as np
import materials, field_materials

def make(root):
    rows=[]
    for size in (256,512,1024):
        d=root/str(size)
        d.mkdir(parents=True,exist_ok=True)
        for name in (*field_materials.SPAN,"limestone","clay","mortar","farbrick","farlimestone"):
            paths=[d/(name+"_"+c+".png") for c in ("color","normal","orm","roughness","metalness")]
            if not all(f.exists() for f in paths):
                rgb,norm,orm=materials.bake(name,size)
                for p,data in zip(paths,[rgb,norm,orm]):p.write_bytes(data)
                im=Image.open(BytesIO(orm))
                for i in (1,2):im.getchannel(i).save(paths[i+2])
            for p in paths:
                with Image.open(p) as im:
                    im.load()
                    if im.size!=(size,size):raise ValueError(p)
            a=np.asarray(Image.open(paths[2]))
            for i in (1,2):
                if not np.array_equal(a[:,:,i],np.asarray(Image.open(paths[i+2]))):raise ValueError(name)
            rows.append(dict(material=name,resolution=size,span=field_materials.SPAN.get(name,materials.relief.SPAN.get(name)),
                roughness=np.percentile(a[:,:,1]/255,[5,50,95]).round(4).tolist(),
                metal=float(np.mean(a[:,:,2]>127)),hashes=[hashlib.sha256(p.read_bytes()).hexdigest() for p in paths]))
            print(size,name,flush=True)
    (root/"Field measurements.json").write_text(json.dumps(rows,indent=1))
if __name__=="__main__":make(Path(sys.argv[1]))
