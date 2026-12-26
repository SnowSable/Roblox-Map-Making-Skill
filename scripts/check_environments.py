"""Check distributed studies and optionally rebuild each study in all modes without network access."""
import argparse,contextlib,io,json,tempfile,sys
from pathlib import Path
from types import SimpleNamespace
import design,environment_sites,map_vault,vault_link,visual_quality,world,performance

def require(ok,msg):
    if not ok:raise ValueError(msg)

def check(root,rebuild=False):
    base=root/'Assets'/'Environment trials'
    total=0
    versions=0
    for name,make in environment_sites.SITES.items():
        p=base/name
        src=design.read(p/'Design.json')
        require(src==make(),name+' changed brief')
        design.check_design(src)
        hero=src['design']['hero']
        filename=p/(hero+'.json')
        recipe=vault_link.recipe_file(filename)
        require(recipe and recipe.get('parts')==src['instances'][0]['parts'],name+' recipe')
        require((p/(hero+'.glb')).is_file(),name+' missing landmark')
        for camera in src['views']:
            require((p/(camera['id']+'.png')).is_file(),name+' missing view '+camera['id'])
        modes=design.read(p/'Checks.json')
        require(set(modes)==set(visual_quality.MODES),name+' tier matrix')
        report=design.read(p/'Surfaces.json')
        require(report['buildId']==modes['high']['buildId']==map_vault.sha(p/'World.glb'),name+' stale inspection')
        require(not report['errors'] and report['routeCost'][hero]['pixels']>0,name+' invisible or invalid hero')
        require(not (p/'ProxyTest.json').exists() or design.read(p/'ProxyTest.json')['server']['buildId']=='proxy-'+report['buildId'],name+' stale proxy')
        baseline=root/'Assets'/'Environment matrix'/name/'Checks.json'
        target=design.read(baseline) if baseline.is_file() else modes
        require(set(target)==set(modes),name+' missing current mode')
        for tier,row in modes.items():
            require(row['offlineClear'] and row['placed']>0 and row['views']>0,name+' '+tier)
            row=target[tier]
            require(row["offlineClear"] and row.get("deterministic",True),name+" current matrix "+tier)
            if rebuild:
                with tempfile.TemporaryDirectory() as temp:
                    tmp=Path(temp)
                    design.save(tmp/'Trial.json',dict(src,quality=tier))
                    with contextlib.redirect_stdout(io.StringIO()):
                        world.run(SimpleNamespace(brief=tmp/'Trial.json',out=tmp/'Output',roster=None,offline=True,render=False,strict=False,rounds=0,review=None))
                    d=tmp/'Output/pass_00'
                    r=design.read(d/'report.json')
                    require(not (r['issues'] or r['supportWarnings'] or design.read(d/'intent.json')['problems']),name+' '+tier+' build errors')
                    require(r['clearance']['verifiedAll'] and r['clearance']['floorCoverage']['checked'],name+' '+tier+' clearance')
                    require(r['placedTriangles']==row['placed'],name+' '+tier+' cost drift')
                    if map_vault.sha(d/'World.glb')!=row['buildId']:versions+=1
            total+=1
        print(name,hero,modes['high']['placed'],flush=True)
    print(json.dumps(dict(checked=total,rebuilt=total if rebuild else 0,binaryDifferences=versions)))
    if versions:print('Inspect differing binaries before carrying over any device evidence.',file=sys.stderr)
    return int(versions>0)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--vault',type=Path)
    parser.add_argument('--rebuild',action='store_true')
    args=parser.parse_args()
    sys.exit(check(map_vault.location(args.vault),args.rebuild))
