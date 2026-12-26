"""Rebuild production studies without mutating a source vault or the smoke baselines."""
import json,argparse,traceback,hashlib,sys,contextlib
from pathlib import Path
from types import SimpleNamespace
import production_sites as sites
import world

def run(root,name,size,replay):
    folder=root/name
    folder.mkdir(parents=True,exist_ok=True)
    data=sites.build(name,size)
    src=folder/'Design.json'
    src.write_text(json.dumps(data,indent=2,ensure_ascii=False),encoding='utf8')
    checks=[]
    for i in range(1+int(replay)):
        path=folder/('Replay' if i else 'Build')
        opts=SimpleNamespace(brief=src,out=path,offline=True,roster=None,rounds=0,render=False,review=None,strict=False)
        with (folder/'build.log').open('w',encoding='utf8') as stream,contextlib.redirect_stdout(stream):world.run(opts)
        f=path/'pass_00'
        digest=hashlib.sha256((f/'World.glb').read_bytes()).hexdigest()
        checks.append(digest)
    report=json.loads((folder/'Build/pass_00/report.json').read_text(encoding='utf8'))
    issues=report.get('issues',[])
    if len(set(checks))!=1:issues.append(['nondeterminism',checks])
    res=dict(builds=checks,issues=issues,textureSize=size,site=name)
    (folder/'Checks.json').write_text(json.dumps(res,indent=2),encoding='utf8')
    print(name,round((f/'World.glb').stat().st_size/1048576,2),'MiB',str(issues)[:470],flush=True)
    return not issues

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    parser.add_argument('sites',nargs='*',default=sites.NAMES)
    parser.add_argument('--size',type=int,default=1024,choices=(256,512,1024))
    parser.add_argument('--replay',action='store_true')
    args=parser.parse_args()
    ok=True
    for name in args.sites:
        try:ok=run(args.root,name,args.size,args.replay) and ok
        except Exception:
            print(name,'FAILED',flush=True)
            traceback.print_exc()
            ok=False
    sys.exit(0 if ok else 1)

