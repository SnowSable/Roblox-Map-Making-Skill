"""Search the paired Map Vault's real-world studies or its bundled metadata snapshot.

python scripts/fieldbook.py "canyon gravel" --limit 5
python scripts/fieldbook.py --id R295 --id R305 --offline
"""
from __future__ import annotations

import argparse
from functools import lru_cache
import json
from pathlib import Path
import re
import unicodedata

import map_vault
import vault_link

FALLBACK = Path(__file__).resolve().parents[1]/"references"/"fieldbook.json"
CATALOG = "Real world fieldbook/Photos.json"
EQUIPMENT = "Equipment/index.json"
LANDMARKS = "Clock towers and mountains/Photos.json"
STUDIES = FALLBACK.with_name('landmarks.json')
SURFACES="High surfaces/Photos.json"
PILOT="Environmental evidence/Photos.json"
ID = re.compile(r"(?<!\w)([retmpq])(\d{3,5})(?!\w)", re.I)
STOP = set("a an the in of on to over under around into and for from or at with by real photo photograph reference".split())
# These terms identify technical details reviewed in the additional equipment photographs.
EQUIPMENT_TERMS = {
    "E001": (21,"Alpine cable station chairlift return bullwheel"),
    "E002": (22,"Marine railway patent slipway boat repair yard"),
    "E003": (33,"Tea withering trough drying racks"),
}
ALIASES = {"kerb":"curb", "harbour":"harbor", "armour":"armor", "colour":"color",
           "quayside":"pier", "quay":"pier", "wharf":"pier", "bookshop":"bookstore", "turf":"grass",
           "belfry":"tower", "guttering":"gutter", "roofing":"roof", "foliage":"canopy"}


def tokens(text):
    plain = unicodedata.normalize("NFKD",text.casefold())
    plain = "".join(ch for ch in plain if not unicodedata.combining(ch))
    for word in re.findall(r"[^\W_]+",plain):
        if word.endswith("ies") and len(word)>4:
            word = word[:-3]+"y"
        elif word.endswith("s") and not word.endswith(("ss","us","as")) and len(word)>3:
            word = word[:-1]
        if word not in STOP:
            yield ALIASES.get(word,word)


def stamp(path):
    if path is None:
        return None
    info = path.stat()
    return path,info.st_mtime_ns,info.st_size


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def compact(catalog,equipment,dest):
    """Ship metadata and study notes. Photo files stay in the paired vault."""
    doc = read(catalog)
    props = ("id","group","name","subject","file","source","artist","attribution","credit",
             "license","terms","width","height","provider")
    text = dict(groups=doc["groups"],equipment=read(equipment),
                photos=[{k:p[k] for k in props if p.get(k)} for p in doc["photos"]])
    dest.write_text(json.dumps(text,ensure_ascii=False,separators=(",",":"))+"\n",encoding="utf8")


@lru_cache(maxsize=4)
def records(catalog,equipment,fallback,landmarks=None,pilot=None,high=None):
    bundled = read(fallback[0]) if fallback else {}
    doc = read(catalog[0]) if catalog else bundled
    extra = read(equipment[0]) if equipment else bundled["equipment"]
    groups = {g["n"]:g for g in doc["groups"]}
    rows = {}
    studies=read(landmarks[0] if landmarks else STUDIES)['photos']
    reviewed=read(pilot[0] if pilot else STUDIES.with_name("pilot.json"))["photos"]
    more=read(high[0])['photos'] if high else []
    for collection,stamp_,photos in ((SURFACES,high,more),(PILOT,pilot,reviewed),(CATALOG,catalog,doc["photos"]),(EQUIPMENT,equipment,extra),(LANDMARKS,landmarks,studies)):
        for p in photos:
            if p.get('collection','').lower()=='independent' or p.get('withheld') or p.get('reserved') or p.get('evaluatorOnly'):continue
            ident = p["id"].upper()
            if ident in rows:
                raise ValueError("Repeated fieldbook ID "+ident)
            number,subject = EQUIPMENT_TERMS.get(ident,(p.get('group'),p.get('subject',p.get('title'))))
            group = groups.get(number,{})
            family = p.get("family",group.get("title","Equipment"))
            vault = stamp_
            if collection==LANDMARKS:
                subject=p['theme']
                number=38 if ident.startswith('T') else 39
            path = Path(p["file"])
            if path.is_absolute() or ".." in path.parts:
                raise ValueError("Invalid catalog image path for "+ident)
            asset = (Path(collection).parent/path).as_posix()
            visible = p.get("observation",p.get("observe",""))
            row = dict(id=ident,title=p.get('name') or p.get('title') or subject,
                       file=asset,source=p["source"],group=number,family=family,subject=subject,
                       artist=p.get("artist",""),license=p.get("license",""),
                       terms=p.get("terms",p.get("licenseUrl","")),credit=p.get("credit",""),
                       attribution=p.get("attribution",""),width=p.get("width"),height=p.get("height"),
                       observation=visible or group.get('observe',''),scope='photo' if visible else 'group',
                       build=p.get('build',group.get('build','')),material=p.get('material',group.get('material','')),test=p.get('test',group.get('test','')),
                       scale=p.get("scale"),scaleCue=p.get("scaleCue"),environment=p.get("environment"),uncertainty=p.get("uncertainty"),review=p.get("review"),
                       key=ident in group.get("keyPhotos",[]),catalog="vault" if vault else "offline")
            subject_tokens = tuple(tokens(subject or ""))
            title_tokens = tuple(tokens(row['title']))
            terms = {}
            for weight,words in ((12,subject_tokens),(8,title_tokens),(7,tokens(family)),
                                 (6 if visible else 3,tokens(row["observation"])),
                                 (2,tokens(" ".join(row[k] for k in ("build","material","test"))))):
                for word in words:
                    terms.setdefault(word,weight)
            rows[ident] = row,terms,subject_tokens,title_tokens,tuple(tokens(family))
    return rows


def search(query,limit=6):
    """Return stable asset metadata. Explicit photo IDs override fuzzy matching in request order."""
    if type(limit) is not int or limit<0:
        raise ValueError("limit must be a nonnegative integer")
    if not isinstance(query,str):
        query = " ".join(map(str,query))
    photos = map_vault.optional(CATALOG)
    extra = map_vault.optional(EQUIPMENT)
    rows = records(stamp(photos),stamp(extra),stamp(FALLBACK) if not (photos and extra) else None,stamp(map_vault.optional(LANDMARKS)),stamp(map_vault.optional(PILOT)),stamp(map_vault.optional(SURFACES)))
    requested = dict.fromkeys(k.upper()+n.zfill(4 if k.lower() in ('p','q') else 3) for k,n in ID.findall(query))
    if requested:
        return [dict(rows[k][0],score=None,match="id") for k in requested if k in rows][:limit]
    from discovery import interpret
    info=interpret(query)
    words = tuple(dict.fromkeys(tokens(info['positive'])))
    if not words or not limit:
        return []
    ranked = []
    lighthouse='lighthouse' in info['literal'] and not re.search(r'\b(?:clock|belfry|campanile|watchtower)\b',info['literal'])
    # A named landform or working structure carries more evidence than its biome.
    focus=set(words)&{'pier','canyon','switchback','truss','talus','crane'}
    for row,terms,subject,title,family in rows.values():
        if lighthouse and (row['id'].startswith('T') or 'clock' in subject or 'bell' in subject):continue
        matched = [w for w in words if w in terms]
        concept_match=[key for key in info['functions'] if key in row['subject'].lower()]
        if concept_match and matched:
            matched=list(dict.fromkeys(matched))
        if not matched:
            continue
        exact = words==subject or words==title
        if any(re.search(r'\b'+re.escape(w)+r's?\b', (row['title']+' '+row['subject']+' '+row['observation']+' '+row['build']+' '+row['family']+' '+row['material']).lower()) for w in info['exclude']):continue
        score = sum(terms[w] for w in matched)+24*bool(concept_match)+10*(len(words)>1 and set(words)<=set(subject))
        if row['id'][0] in info['families']:score+=16
        if focus.intersection(subject):score+=48
        if row['id'].startswith('Q') and words[0] in family and words[0] in {'sandstone','granite','basalt','limestone','slate','marble','volcanic','coastal','glacial','maintained','weathering','aged','abandoned'}:
            score+=64
        score += 8*(len(matched)-1)+16*exact+14*(words==family)+2*row['key']
        ranked.append(dict(row,score=score,match="subject or title" if exact else "family" if words==family else "terms",
                           matched=matched))
    # Keep one weak word in a general note from filling out an otherwise precise search.
    threshold = max((r['score'] for r in ranked),default=0)*.28
    return sorted((r for r in ranked if r["score"]>=threshold),key=lambda r:(-r["score"],r["id"]))[:limit]


def evidence(query):
    """Shortlist three independent views per requested family. No inferred inspection."""
    from discovery import interpret
    info=interpret(query)
    result=dict(brief=query,excluded=info['exclude'],views=[],missing=[])
    roles={'T':['street skyline approach','supports junction frame mounting','dial stone metal hands'],
           'M':['ridge skyline valley','apron shoulder foothills','rock fracture scree']}
    if re.search(r'\b(lighthouse|beacon|watchtower|gatehouse)\b',info['literal']) and not re.search(r'\bclock',info['literal']):
        roles['T']=['tower skyline approach','support base masonry','lantern roof railing']
    for family in info['families']:
        seen=set()
        for role,terms in zip(('silhouette','junction','material'),roles[family]):
            candidates=search(query+' '+terms,300)
            row=next((r for r in candidates if r['id'].startswith(family) and r['id'] not in seen),None)
            if not row:
                result['missing'].append(family+' '+role)
                continue
            seen.add(row['id'])
            try:
                state='available' if map_vault.optional(row['file']) else ('metadata only' if row['catalog']=='offline' else 'missing JPEG')
            except FileNotFoundError:
                state='missing JPEG'
            if state!='available':result['missing'].append(row['id'])
            result['views'].append(dict(id=row['id'],file=row['file'],role=role,status=state,
                why=row['subject']+' matched '+', '.join(row.get('matched',[])),
                observation=row['observation'],inference=row['build'],source=row['source']))
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query",nargs="*")
    parser.add_argument("--id",action="append",help="Return only these exact IDs in order")
    parser.add_argument("--limit",type=int,default=6)
    parser.add_argument("--offline",action="store_true",help="Read only the bundled metadata")
    parser.add_argument('--brief',action='store_true',help='Select silhouette, junction and material evidence')
    parser.add_argument('--plan',action='store_true',help='Break an unfamiliar request into locks and assembly evidence')
    parser.add_argument('--surface-index',type=Path,help='High surfaces directory for compound filters')
    for field in ('family','scale','environment','quality','failure'):
        parser.add_argument('--'+field)
    args=parser.parse_args()
    if not args.surface_index and any([args.environment,args.family,args.failure,args.quality,args.scale]):
        parser.error('Supply --surface-index with the High surfaces folder for these filters')
    if args.surface_index:
        if args.limit<0 or args.plan or args.brief:parser.error('Use a nonnegative result limit and one search mode')
        import evidence_browser
        filters={k:getattr(args,k) for k in ('family','scale','environment','quality','failure')}
        rows=evidence_browser.catalog(args.surface_index)
        found=[r for q in (args.id or [' '.join(args.query)]) for r in evidence_browser.find(rows,q,**filters)]
        print(json.dumps(found[:args.limit],ensure_ascii=True))
        return
    if args.plan and (args.id or args.brief):parser.error('Choose one lookup mode')
    if args.id and args.brief:parser.error('Choose a brief or exact IDs')
    def lookup():
        if args.plan:
            from brief_parts import ledger
            return ledger(' '.join(args.query),search)
        return evidence(' '.join(args.query)) if args.brief else search(args.id or args.query,args.limit)
    if not args.id and not args.query:
        parser.error("Supply a search phrase or --id")
    if args.id and any(not ID.fullmatch(i) for i in args.id):
        parser.error("Use a single R, E, T, M, P or Q identifier per --id")
    if args.limit < 0:
        parser.error("Use a nonnegative limit")
    if args.offline:
        with vault_link.session(Path("."),True):
            results=lookup()
    else:
        results=lookup()
    if args.id:
        for item in args.id:
            if item.upper() not in {r['id'] for r in results}:parser.error("Missing or truncated reference "+item)
    print(json.dumps(results,ensure_ascii=True,allow_nan=False,indent=2))


if __name__=="__main__":
    main()
