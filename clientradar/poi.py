"""Read local licensed extracts, not map service screens or private profiles."""
from __future__ import annotations

from collections import Counter
from datetime import date
import csv
import json
from pathlib import Path
import re
import unicodedata

from .discovery import COUNTRIES, CITIES, public_url

OVERTURE = 'https://docs.overturemaps.org/attribution/'
OSM = 'https://www.openstreetmap.org/copyright'
FIELDS = ('id', 'name', 'country', 'city', 'category', 'website', 'dataset')
LIMIT_BYTES = 64 * 1024 * 1024
LIMIT_ROWS = 50000
PLACE_TYPES = {
    'meta': ('CDLA-Permissive-2.0', 'Overture Maps Foundation; Meta'),
    'microsoft': ('CDLA-Permissive-2.0', 'Overture Maps Foundation; Microsoft'),
    'foursquare': ('Apache-2.0', 'Overture Maps Foundation; Foursquare Labs, Inc. (retain original NOTICE)'),
    'alltheplaces': ('CC0-1.0', 'Overture Maps Foundation; AllThePlaces'),
    'pinmeto': ('CDLA-Permissive-2.0', 'Overture Maps Foundation; PinMeTo'),
    'krick': ('CDLA-Permissive-2.0', 'Overture Maps Foundation; Krick'),
    'renderseo': ('CDLA-Permissive-2.0', 'Overture Maps Foundation; RenderSEO'),
    'dac': ('CDLA-Permissive-2.0', 'Overture Maps Foundation; DAC'),
    'brightquery': ('CDLA-Permissive-2.0', 'Overture Maps Foundation; BrightQuery'),
    'birdeye': ('CDLA-Permissive-2.0', 'Overture Maps Foundation; Birdeye'),
    'uberall': ('CDLA-Permissive-2.0', 'Overture Maps Foundation; Uberall'),
    'opentravelalliance': ('CDLA-Permissive-2.0', 'Overture Maps Foundation; OpenTravel Alliance'),
}
SOCIAL = {
    'facebook.com', 'instagram.com', 'tiktok.com', 'linkedin.com', 'youtube.com', 'youtu.be',
    'wa.me', 'whatsapp.com', 'x.com', 'twitter.com', 't.me', 'telegram.org', 'threads.net',
    'linktr.ee', 'maps.google.com', 'maps.app.goo.gl', 'goo.gl', 'solo.to', 'beacons.ai', 'taplink.cc', 'snapchat.com', 'linkin.bio', 'bio.site',
}


def leaf(root, requested, endings):
    """File must be a regular, non-symlink child of an explicitly chosen local folder."""
    name = str(requested)
    if not re.fullmatch(r'[^/\\:*?\x00-\x1f]+', name) or name in ('.', '..'):
        raise ValueError('use a local filename, without directories, wildcards or URLs')
    root = Path(root).resolve(strict=True)
    candidate = root / name
    if candidate.is_symlink() or candidate.suffix.lower() not in endings or not candidate.is_file():
        raise ValueError('expected a supported regular local extract')
    if not 0 < candidate.stat().st_size <= LIMIT_BYTES:
        raise ValueError('extract exceeds limit; re-export a smaller geographic area')
    return candidate


def _clean(value, max_len):
    if not isinstance(value, str):
        return ''
    return ' '.join(''.join(c for c in unicodedata.normalize('NFKC', value)
                            if unicodedata.category(c)[0] != 'C').split())[:max_len]


def _key(value):
    return re.sub(r'[\W_]+', '', _clean(value, 100).casefold())


def _city_key(v):
    key = _key(v)
    for row in CITIES.values():
        if key in [_key(x) for x in row]:
            return _key(row[0])
    return key


def _get_sources(provider, datasets):
    if provider == 'osm':
        if not datasets or any(_key(d) not in ('openstreetmap', 'osm', 'geofabrik') for d in datasets):
            return None
        return [{'dataset': 'OpenStreetMap / Geofabrik', 'license': 'ODbL-1.0',
                 'attribution': '© OpenStreetMap contributors', 'attribution_url': OSM}]
    if not datasets:
        return None
    out = []
    for name in dict.fromkeys(datasets):
        info = PLACE_TYPES.get(_key(name))
        if not info:
            return None
        out.append({'dataset': name, 'license': info[0], 'attribution': info[1],
                    'attribution_url': OVERTURE})
    return out


def _website(value):
    normalized = public_url(value)
    if not normalized:
        return None
    host = normalized.split('/')[2]
    if any(host == site or host.endswith('.' + site) for site in SOCIAL) or (host in ('google.com', 'www.google.com') and '/maps' in normalized.split(host, 1)[1]):
        return None
    # Mappings are neither live nor proof the page is agency-owned/standalone.
    return normalized


def _valid_date(value):
    try:
        return date.fromisoformat(value).isoformat() == value and value <= date.today().isoformat()
    except (TypeError, ValueError):
        return False


def _csv(path):
    with path.open('r', encoding='utf-8-sig', newline='') as infile:
        reader = csv.DictReader(infile)
        if (len(reader.fieldnames or ()) != len(set(reader.fieldnames or ()))
                or not set(FIELDS).issubset(reader.fieldnames or ())):
            raise ValueError('normalized CSV must have all seven unique fields')
        yield from reader


def _parquet(path):
    try:
        import duckdb
    except ImportError:
        raise RuntimeError('optional DuckDB is not installed; use GeoJSON or normalized CSV') from None
    # Local tabular Parquet only. Exact path, no globs, extension downloads, or remote reads.
    db = duckdb.connect(':memory:', config={'autoload_known_extensions': 'false',
                                          'autoinstall_known_extensions': 'false',
                                          'memory_limit': '256MB', 'threads': '1'})
    try:
        db.execute('SET allowed_paths = ?', [[str(path)]])
        db.execute("SET temp_directory = ''")
        db.execute('SET enable_external_access = false')
        rs = db.execute('SELECT id,name,country,city,category,website,dataset FROM read_parquet(?) LIMIT ?',
                        [str(path), LIMIT_ROWS + 1])
        while rows := rs.fetchmany(512):
            for values in rows:
                yield dict(zip(FIELDS, values))
    finally:
        db.close()


def _geojson(path):
    with path.open(encoding='utf-8-sig') as infile:
        data = json.load(infile)
    if not isinstance(data, dict) or data.get('type') != 'FeatureCollection' or not isinstance(data.get('features'), list):
        raise ValueError('expected an Overture GeoJSON FeatureCollection')
    for feat in data['features']:
        p = feat.get('properties') if isinstance(feat, dict) else None
        if not isinstance(p, dict):
            yield {}
            continue
        addresses = [x for x in (p.get('addresses') or []) if isinstance(x, dict)]
        # Conflicting geographic addresses are not guessed.
        country_set = {x['country'] for x in addresses if isinstance(x.get('country'), str)}
        address = next((x for x in addresses if x.get('country') in country_set), {}) if len(country_set) == 1 else {}
        locality = address.get('locality')
        if not locality:
            locality = next((x.get('value') for x in (address.get('address_levels') or [])
                             if isinstance(x, dict) and x.get('type') in ('locality', 'city')), '')
        names = p.get('names') if isinstance(p.get('names'), dict) else {}
        taxonomy = p.get('taxonomy') if isinstance(p.get('taxonomy'), dict) else {}
        sites = p.get('websites') or []
        records = p.get('sources')
        # Preserve each source slot; dropping one could falsely attribute a mixed record.
        datasets = [x.get('dataset') if isinstance(x, dict) else None for x in records] if isinstance(records, list) else []
        valid_datasets = bool(datasets) and all(isinstance(x, str) and x.strip() and '|' not in x for x in datasets)
        yield {'id': p.get('id') or feat.get('id'), 'name': names.get('primary'), 'country': address.get('country'),
               'city': locality, 'category': p.get('basic_category') or taxonomy.get('primary'),
               'website': next((s for s in sites if _website(s)), '') if isinstance(sites, list) else '',
               'dataset': '|'.join(datasets) if valid_datasets else None}


def import_places(root, filename, *, provider, release, accessed_date, countries=('IQ',), city='', category='',
                  limit=500, public_licensed_extract=False):
    """Return review candidates and filter accounting, without DB/network mutation."""
    if public_licensed_extract is not True or provider not in ('overture', 'osm'):
        raise ValueError('explicitly confirm an open Overture/OSM extract; Google is not accepted')
    if not _valid_date(accessed_date):
        raise ValueError('provide actual dataset access date in YYYY-MM-DD')
    release = _clean(release, 120)
    if not release or not 1 <= limit <= 10000:
        raise ValueError('release/snapshot identifier and bounded limit required')
    countries = tuple(dict.fromkeys(countries))
    if not countries or any(c not in COUNTRIES for c in countries):
        raise ValueError('countries must be in Iraq/GCC')
    path = leaf(root, filename, ('.csv', '.parquet', '.geojson', '.json'))
    if path.suffix.lower() in ('.geojson', '.json') and provider != 'overture':
        raise ValueError('OSM input uses source-attributed normalized CSV or Parquet')
    parser = {'.csv': _csv, '.parquet': _parquet, '.geojson': _geojson, '.json': _geojson}[path.suffix.lower()]
    counts = Counter()
    items = []
    seen = set()
    city, category = _city_key(city), _key(category)
    for row in parser(path):
        if counts['read'] == LIMIT_ROWS:
            counts['input_cap_reached'] += 1
            break
        counts['read'] += 1
        if None in row or not row:
            counts['unreadable'] += 1
            continue
        place_id, name = _clean(row.get('id'), 140), _clean(row.get('name'), 180)
        country, locality = _clean(row.get('country'), 2).upper(), _clean(row.get('city'), 90)
        vertical = _clean(row.get('category'), 120)
        raw_dataset = row.get('dataset')
        if not place_id or not name or not country or not vertical:
            counts['unreadable'] += 1
            continue
        raw_country = _clean(row.get('country'), 100)
        if len(raw_country) != 2 or country not in countries or (city and city != _city_key(locality)) or (
                category and category != _key(vertical)):
            counts['out_of_scope'] += 1
            continue
        if not isinstance(raw_dataset, str) or not 0 < len(raw_dataset) <= 500:
            counts['incomplete_provenance'] += 1
            continue
        # Reject control chars and blank contributors instead of normalizing them away.
        parts = [x.strip() for x in raw_dataset.split('|')]
        if any(not x for x in parts) or any(unicodedata.category(ch)[0] == 'C' for ch in raw_dataset):
            counts['incomplete_provenance'] += 1
            continue
        provenance = _get_sources(provider, parts)
        if not provenance:
            counts['unknown_license'] += 1
            continue
        if provider == 'osm' and not re.fullmatch(r'(?:node|way|relation)/[1-9][0-9]{0,20}', place_id):
            counts['unreadable'] += 1
            continue
        key = f'{provider}:{place_id}'
        if key in seen:
            counts['duplicate'] += 1
            continue
        seen.add(key)
        site = _website(row.get('website'))
        if len(items) == limit:
            counts['output_cap_reached'] += 1
            break
        authority = f'https://www.openstreetmap.org/{place_id}' if provider == 'osm' else (
            'https://docs.overturemaps.org/guides/places/')
        items.append({'id': key, 'mode': 'business', 'status': 'needs_review',
                      'name': name, 'country': country, 'city': locality, 'sector': vertical,
                      'listed_website': site,
                      'website_status': 'listed_unverified' if site else 'unknown',
                      'source': {'provider': provider, 'url': authority, 'source_id': place_id,
                                 'release': release, 'accessed_date': accessed_date, 'licenses': provenance}})
    return {'candidates': items, 'counts': dict(counts), 'qualified': 0}
