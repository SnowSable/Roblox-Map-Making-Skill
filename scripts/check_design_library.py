"""Rebuild construction examples without modifying the source library."""
import argparse
import contextlib
import hashlib
import io
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

import art_direction
import assemble
import design
import fabricate
import map_vault
import vault_link
import visual_quality
import world


def check(root, scenes):
    directory=root/'Assets/Construction'
    folders=sorted(p.parent for p in directory.glob('*/Design.json'))
    if not folders:
        raise ValueError('Missing construction examples')
    fingerprints=set()
    count=0
    for folder in folders:
        label=folder.name
        src=design.read(folder/'Design.json')
        design.check_design(src)
        row=design.read(folder/'Checks.json')
        recipe=vault_link.recipe_file(folder/(label+'.json'))
        hero=next(o for o in src['instances'] if o['id']==src['design']['hero'])
        if not recipe or any(hero.get(k)!=v for k,v in recipe.items()):
            raise ValueError('Stale recipe for '+label)
        for tier in visual_quality.MODES:
            features=art_direction.infer(dict(src,quality=tier))['features']
            kit=fabricate.mesh(hero,features)
            cost=sum(map(len,kit.groups.values()))
            if cost!=row['untexturedTriangles'][tier] or not all(
                math.isfinite(n) for bound in assemble.bounds(kit) for n in bound):
                raise ValueError(f'Review {label} geometry at {tier}')
            count+=1
        if scenes:
            with TemporaryDirectory() as tmp:
                out=Path(tmp)/'Scene'
                with contextlib.redirect_stdout(io.StringIO()):
                    world.run(SimpleNamespace(brief=folder/'Design.json',out=out,offline=True,
                        roster=None,rounds=0,render=False,review=None,strict=False))
                run=out/'pass_00'
                report=design.read(run/'report.json')
                if report['issues'] or report['supportWarnings']:
                    raise ValueError(f'Review {label} route or support issues')
                key=hashlib.sha256((run/'World.glb').read_bytes()).hexdigest()
                if key in fingerprints:
                    raise ValueError('Duplicate world '+label)
                fingerprints.add(key)
        print(label,'OK',flush=True)
    print(json.dumps(dict(studies=len(folders),formBuilds=count,sceneBuilds=len(fingerprints))))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--vault',type=Path)
    parser.add_argument('--scenes',action='store_true',help='Also build the sample worlds and audit navigation')
    opts=parser.parse_args()
    check(map_vault.location(opts.vault),opts.scenes)

