"""Export just the new assets and validate them independently from the host map."""
import argparse,json
from pathlib import Path
import materials,studio_mesh

def export(folder,dest,names):
    data=json.loads((folder/'manifest.json').read_text('utf8'))
    selection=[o for o in data['instances'] if o['id'] in names]
    if not selection or set(names)!={o['id'] for o in selection}:
        raise ValueError('Every selected object must exist in the built map')
    dest.mkdir(parents=True,exist_ok=True)
    src=dest/'Landmarks.glb'
    src.write_bytes(materials.combine(folder/'library',selection))
    return studio_mesh.convert(src,dest/'Studio-landmarks.glb',names)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('pass_folder',type=Path)
    p.add_argument('destination',type=Path)
    p.add_argument('names',nargs='+')
    a=p.parse_args()
    report=export(a.pass_folder,a.destination,a.names)
    print(report['status'],report['issues'])
    raise SystemExit(int(not report['geometryReady']))
