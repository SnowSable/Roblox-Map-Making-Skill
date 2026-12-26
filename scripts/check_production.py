"""Audit shipped High studies against recipes and generated evidence. Never marks an import approved."""
import argparse,json
from pathlib import Path
from PIL import Image
import map_vault,production_sites,vault_link,fieldbook

def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))

def verify(root):
    assets=root/'Assets'
    lib=assets/'Production studies'
    errors=[]
    totals=dict(studies=0,photos=0,views=0,bindings=0,proxyParts=0,grassSites=0,finishSets=0)
    holds=[]
    def expect(ok,where):
        if not ok:errors.append(where)
    rows=read(lib/'Index.json')
    expect([s['key'] for s in rows]==list(production_sites.NAMES),'study names or order changed')
    originals=read(assets/fieldbook.CATALOG)['photos']+read(assets/fieldbook.EQUIPMENT)
    expect(len({r['id'] for r in originals})==len(originals),'duplicate photo IDs')
    expect(len({r['sha256'] for r in originals})==len(originals),'duplicate photo bytes')
    with vault_link.session(root,False):
        lookup=fieldbook.search([r['id'] for r in originals],len(originals))
        expect({r['id'] for r in lookup}=={r['id'] for r in originals},'incomplete photo discovery')
        hashes={r['id']:r['sha256'] for r in originals}
        for r in lookup:
            path=map_vault.safe(assets,r['file'])
            expect(path.is_file() and map_vault.sha(path)==hashes[r['id']],r['id']+' file or credit record mismatch')
            expect(r.get('source') and r.get('license'),r['id']+' missing source or license')
            totals['photos']+=1
    for s in rows:
        n=s['key']
        if n not in production_sites.NAMES:continue
        d=lib/n
        design=read(d/'Design.json')
        expected=production_sites.build(n,original=True)
        if n in ('market','alpine'):
            revised=read(assets/'Landmark studies'/n/'Design.json')
            expect(revised==production_sites.build(n,512),n+' landmark source drift')
        expect(design==expected,n+' source drift')
        check=read(d/'Checks.json')
        reg=read(d/'surface-registry.json')
        imp=read(d/'Import audit.json')
        glb=map_vault.sha(d/'World.glb')
        expect(glb==reg['buildId'] and check['builds']==[glb,glb],n+' stale or non-deterministic geometry')
        expect(not reg['errors'] and not reg['access']['errors'] and not check['issues'] and check['clearance'],n+' offline blockers')
        expect(not read(d/'performance.json')['warnings'],n+' cost above profile')
        expect(set(reg['evidence']['sources'])<=set(hashes),n+' unknown photo')
        keys=set()
        for b in reg['bindings']:
            expect(b['id'] not in keys,n+' duplicate '+b['id'])
            keys.add(b['id'])
            expect(b['triangles'] and b['targets'],n+' empty '+b['id'])
            expect(set(b.get('photos',[]))<=set(hashes),n+' unresolved evidence '+b['id'])
            for node in b['targets']:
                primitive=reg['assets'][b['asset']]['primitives'].get(node[len(b['owner'])+2:])
                expect(primitive and (not b['finish'] or b['finish']==primitive['finish']),n+' missing or substituted '+node)
        totals['bindings']+=len(keys)
        views={v['id'] for v in design['views']}
        expect({v[0] for v in s['files'] if v[1]=='neutral'}==views,n+' incomplete neutral coverage')
        expect({'target','clay'}<={v[1] for v in s['files']},n+' missing light or clay test')
        for cam,mode,file in s['files']:
            expect(file==cam+'-'+mode+'.png' and cam in views,n+' invalid image entry')
            with Image.open(map_vault.safe(d,file)) as im:im.verify()
            totals['views']+=1
        p=check['studioProxy']
        expect(p['expected']==p['collision'] and p['grassIgnored'] and p['floor'] and not p['errors'],n+' collision proxy failure')
        totals['proxyParts']+=p['collision']
        if design.get('grass'):
            grass=read(d/'grass-review.json')
            expect(grass['verifiedWorld'] and grass['coverage']==1 and not grass['issues'],n+' grass failure')
            totals['grassSites']+=1
        if 'stream' in check:
            st=check['stream']
            expect(st['allTiersVerified'] and st['stress']['missingCellFrames']==0,n+' missing cell in simulated traversal')
        a=imp['Repaired']
        expect(not a['uvViolations'] and a['maxTriangles']<=19000,n+' Studio UV or triangle overflow')
        if not a['geometryReady'] or not check['studioImport'] or not check['deviceMeasured']:
            holds.append(n)
            expect(not check['releaseApproved'] and not read(d/'quality.json')['passed'],n+' false approval')
        totals['studies']+=1
    for row in read(assets/'Finishes'/'Field measurements.json'):
        name=row['material']
        size=row.get('size',row.get('resolution'))
        actual=[map_vault.sha(assets/'Finishes'/str(size)/(name+'_'+suffix+'.png')) for suffix in ('color','normal','orm','roughness','metalness')]
        expect(actual==row['hashes'],name+' channel drift')
        totals['finishSets']+=1
    return dict(**totals,studioHolds=holds,errors=errors)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--vault',type=Path)
    parser.add_argument('--release',action='store_true',help='Also fail for any remaining Studio or device hold')
    args=parser.parse_args()
    result=verify(map_vault.location(args.vault))
    print(json.dumps(result,indent=2))
    raise SystemExit(int(bool(result['errors'] or args.release and result['studioHolds'])))
