"""Run all recipe variants and byte-for-byte High replays in an empty output folder."""
import sys,json,concurrent.futures,traceback
from pathlib import Path
import visual_quality as vq
from workshop import build,save
def run(inputs):
    f,base=inputs
    data=json.loads(f.read_bytes())
    rows=[]
    for q in (*vq.MODES[1:],'replay'):
        try:
            r=build(data,base/f.stem/q,'high' if q=='replay' else q,(q=='high' or (f.stem in ('03','12') and q!='replay')))
            print(f.stem,q,r['triangles'],r['geometryFindings'][:1],r['clearanceFindings'][:1],flush=True)
            rows.append(r)
        except Exception:
            print(f.stem,q,traceback.format_exc(),flush=True)
    return dict(scene=f.stem,count=len(rows),replay=len(rows)==9 and rows[0]['glb']==rows[-1]['glb'],
        conversionMethod=rows[0].get('conversion',{}).get('method','missing') if rows else 'missing',
        invariant=len(rows)==9 and all(len({r[k] for r in rows})==1 for k in ('collision','navigation','cameras')),
        failures=[r['quality'] for r in rows if r['geometryFindings'] or r['clearanceFindings'] or r.get('routeFindings') or r.get('sectionTransfer',{}).get('issues')],
        importIssues=rows[0].get('sectionTransfer',{}).get('issues','unverified') if rows else 'missing')
if __name__=='__main__':
    folder=Path(sys.argv[1])
    folder.mkdir(parents=True)
    scenes=sorted((Path(__file__).resolve().parents[1]/'references/sections').glob('*.json'))
    with concurrent.futures.ProcessPoolExecutor(3) as pool:
        results=list(pool.map(run,[(f,folder) for f in scenes]))
    save(folder/'Matrix.json',results)
    sys.exit(int(any(not r['replay'] or not r['invariant'] or r['failures'] or r['importIssues'] for r in results)))
