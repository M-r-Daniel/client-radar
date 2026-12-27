from __future__ import annotations

import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys

from .discovery import plan_page, review_opportunity, COUNTRIES, MODE_SOURCES
from .poi import import_places
from .registry import catalog
from .public_workbench3 import run_workbench


def run(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == 'social-buyer-preview':
        from .buyer_post_import import main
        return main(argv[1:])
    if argv and argv[0] == 'cloud-service':
        from .cloud_service import main
        return main(argv[1:])
    p = argparse.ArgumentParser(description='ClientRadar portable discovery; no credentials or outbound actions.')
    sub = p.add_subparsers(dest='command', required=True)
    sub.add_parser('social-buyer-preview', help='Offline operator-authorized LinkedIn/X post preview from stdin')
    sub.add_parser('cloud-service', help='Private shared MCP/REST staging and offline archive import/export')
    sites = sub.add_parser('plan', help='Generate public search queries (does not send them)')
    sites.add_argument('mode', choices=MODE_SOURCES)
    sites.add_argument('--countries', nargs='+', choices=COUNTRIES, default=['IQ'])
    sites.add_argument('--city', default='')
    sites.add_argument('--sector', default='')
    sites.add_argument('--service', default='website')
    sites.add_argument('--languages', nargs='+', choices=['ar', 'ckb', 'en'], default=['ar', 'ckb', 'en'])
    sites.add_argument('--sources', nargs='+')
    sites.add_argument('--limit', type=int, default=24)
    sites.add_argument('--cursor', type=int, default=0)
    poi = sub.add_parser('import-poi', help='Use a locally downloaded licensed Overture or OSM extract')
    poi.add_argument('file', type=Path)
    poi.add_argument('--provider', choices=['overture', 'osm'], required=True)
    poi.add_argument('--release', required=True)
    poi.add_argument('--accessed', required=True)
    poi.add_argument('--countries', nargs='+', choices=COUNTRIES, default=['IQ'])
    poi.add_argument('--city', default='')
    poi.add_argument('--category', default='')
    poi.add_argument('--licensed', action='store_true', help='attest local extract is from authorized source')
    poi.add_argument('--limit', type=int, default=500)
    rv = sub.add_parser('review', help='Evaluate explicit native public evidence in a local JSON file')
    rv.add_argument('file', type=Path)
    rv.add_argument('--max-age', type=int, default=30)
    sub.add_parser('sources', help='Connector statuses and official links')
    work = sub.add_parser('workbench', help='Run one fixed local research operation')
    work.add_argument('action',choices=['catalog','site_fit','buyer_fit','local_draft','crm_preview'])
    work.add_argument('file',type=Path,nargs='?')
    lv=sub.add_parser('local-verifier',help='Integrated local no-AI indexing and agency evidence review')
    lv.add_argument('action',choices=['status','import','import-osm','search','batch','reconcile'])
    lv.add_argument('--data-dir',type=Path,required=True,help='ClientRadar shared data directory')
    lv.add_argument('--imports',type=Path,help='Authorized local imports directory; defaults beside data-dir')
    lv.add_argument('--filename');lv.add_argument('--authorized',action='store_true');lv.add_argument('--licensed',action='store_true')
    lv.add_argument('--release');lv.add_argument('--dataset',choices=['archive','osm'],default='archive')
    lv.add_argument('--query');lv.add_argument('--limit',type=int,default=20);lv.add_argument('--all',action='store_true')
    a = p.parse_args(argv)
    try:
        if a.command == 'plan':
            out = plan_page(a.mode, a.countries, city=a.city, sector=a.sector, service=a.service,
                            languages=a.languages, sources=a.sources, max_plans=a.limit, cursor=a.cursor)
            out['queries'] = [asdict(q) for q in out['queries']]
        elif a.command == 'import-poi':
            out = import_places(a.file.parent, a.file.name, provider=a.provider, release=a.release,
                                accessed_date=a.accessed, countries=a.countries, city=a.city, category=a.category,
                                limit=a.limit, public_licensed_extract=a.licensed)
        elif a.command == 'local-verifier':
            from .local_verifier34 import LocalVerifier
            v=LocalVerifier(a.data_dir,a.imports or a.data_dir.parent/'imports')
            if a.action=='status':out=v.status()
            elif a.action=='import':out=v.import_snapshot({'filename':a.filename,'authorized':a.authorized})
            elif a.action=='import-osm':out=v.import_osm({'filename':a.filename,'authorized':a.authorized,'licensed':a.licensed,'release':a.release})
            elif a.action=='search':out=v.search({'dataset':a.dataset,'query':a.query,'limit':a.limit})
            elif a.action=='batch':out=v.batch({'dataset':a.dataset,'all':a.all})
            else:out=v.reconcile({})
        elif a.command == 'review':
            if not a.file.is_file() or a.file.stat().st_size > 65536:
                raise ValueError('review requires bounded local JSON')
            rec = json.loads(a.file.read_text(encoding='utf-8-sig'))
            if not isinstance(rec, dict):
                raise ValueError('review expects a JSON object')
            out = review_opportunity(rec, max_age_days=a.max_age)
        elif a.command == 'workbench':
            if a.file is None:
                inputs={}
            else:
                if not a.file.is_file() or a.file.stat().st_size>70000:
                    raise ValueError('workbench requires a bounded local JSON file')
                inputs=json.loads(a.file.read_text(encoding='utf-8-sig'))
            out=run_workbench(a.action,inputs)
        else:
            out = catalog()
    except (ValueError, OSError, RuntimeError) as exc:
        p.exit(2, f'ClientRadar: {exc}\n')
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(run())
