"""Reject incomplete imported-map evidence before comparing walk failures."""
from pathlib import Path
import sys,json,math,itertools

def review(job,record):
    if not job.get('speeds') or not all(math.isfinite(s) and s>0 for s in job['speeds'].values()):raise ValueError('Missing or invalid speed')
    if not job.get('buildHash') or not job['owners'] or not job['rigs'] or not job['routes']:raise ValueError('Missing run requirements')
    if not record.get('studioBuild') or record.get('buildHash')!=job['buildHash']:raise ValueError('Wrong build')
    if not job['bindings'] or job['bindings']!=record.get('verifiedBindings'):raise ValueError('Check material slots first')
    if record.get('streaming')!=job['streaming'] or record.get('cameraClearance')!=job['cameraClearance']:raise ValueError('Run settings differ')
    required=set(itertools.product(job['rigs'],job['routes'],('forward','reverse'),job['speeds']))
    failed=[]
    for run in record['runs']:
        key=tuple(run[k] for k in ('rig','route','direction','pace'))
        if key not in required or run['speed']!=job['speeds'][key[-1]]:raise ValueError('Duplicate or unexpected pass')
        required.remove(key)
        last=-1
        if len(run['samples'])<2 or not run['reachedEnd']:raise ValueError('Truncated pass')
        for x in run['samples']:
            if x['time']<0 or x['owner'] not in job['owners'] or not math.isfinite(x['time']) or not x['time']>last:raise ValueError('Unknown owner or bad sample time')
            last=x['time']
            flags=[k for k in ('snag','blocked','buried','missingDeck') if x[k] is not False]
            for field,cap in [('surface',.045),('proxy',.11)]:
                if not math.isfinite(x[field]) or abs(x[field])>min(cap,job.get(field+'Limit',cap)):flags.append(field)
            if flags:failed.append(dict(passKey=key,owner=x['owner'],time=last,flags=flags))
    if required:raise ValueError('Missing directions, rigs, speeds or routes')
    rays=record.get('isolated',{})
    if rays.get('failures') or not rays.get('tests',0)>0 or rays['misses'] or rays['high'] or not 0<=rays['worst']<=min(.11,job.get('proxyLimit',.11)):
        raise ValueError('Missing or failed independent proxy rays')
    return dict(failures=failed,passed=not failed,approved=False)

if __name__=='__main__':
    result=review(*(json.loads(Path(f).read_bytes()) for f in sys.argv[1:]))
    print(json.dumps(result,indent=2))
    sys.exit(int(not result['passed']))

