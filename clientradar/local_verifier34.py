"""Single-app, deterministic local research index; licensed map data stays separate.

Every import is an explicit operator-authorized file in the fixed imports folder.
Archived claims and map pointers are NOT fresh observations or contact permission.
No operation in this layer sends requests, modifies the campaign database or creates
a qualified lead. Source JSON/GeoJSON files are never modified.
"""
from __future__ import annotations

import contextlib
from datetime import date, datetime, timezone
import json
import os
from pathlib import Path
import re
import sqlite3
import tempfile
import threading
from urllib.parse import urlsplit, urlunsplit, parse_qs, urlencode

from .discovery import public_url
from .verifier34 import local_verify as index
from .verifier34 import reconcile
from .verifier34.import_osm_agencies import convert

MAX_BYTES = 16 * 1024 * 1024
MAX_ARCHIVE = 15000
MAX_OSM = 2000
MAX_RECONCILE = 500
DATASETS = ('archive', 'osm')
STATUSES = ('pending', 'strong', 'discovery', 'hold', 'excluded')
ATTRIBUTION = 'https://www.openstreetmap.org/copyright'
# Avoid importing contact information from historical free text. No network data.
EMAIL = re.compile(r'\b[^\s<>@]+@[^\s<>@]+\.[a-z]{2,}\b', re.I)
PHONE = re.compile(r'(?<!\w)\+?\d[\d .()\-]{6,}\d(?!\w)')


def _text(value, n):
    if not isinstance(value, str):
        return ''
    return ' '.join(value.replace('\x00', '').split())[:n]


def _public_text(value, n):
    return PHONE.sub('[redacted contact]', EMAIL.sub('[redacted contact]', _text(value, n)))


def _source_url(value):
    # public_url validates syntax and strips queries. Keep only a numeric Facebook
    # profile identity, or a bounded search-query identity used by historical proof.
    url = public_url(value)
    if not url:
        return ''
    p = urlsplit(value.strip())
    host, path = urlsplit(url).hostname, p.path
    if host in ('wa.me', 'telegram.org') or host == 'whatsapp.com' or host.endswith('.whatsapp.com'):
        return ''
    if host in ('t.me','telegram.me') and path.lstrip('/').startswith(('+','joinchat/')):
        return ''
    q = parse_qs(p.query)
    if host in ('www.facebook.com', 'facebook.com', 'm.facebook.com', 'web.facebook.com') and path.strip('/') == 'profile.php':
        ids = q.get('id', [])
        return url + '?' + urlencode({'id': ids[0]}) if len(ids) == 1 and ids[0].isascii() and ids[0].isdigit() and len(ids[0]) <= 30 else ''
    if host in ('www.google.com', 'google.com', 'www.google.iq', 'google.iq') and path.rstrip('/') == '/search':
        terms = q.get('q', [])
        if len(terms) == 1 and 0 < len(terms[0]) <= 300:
            safe = _public_text(terms[0], 300)
            return url + '?' + urlencode({'q': safe})
    return url


def _urls(value):
    if not isinstance(value, str):
        return ''
    return '; '.join(dict.fromkeys(u for x in value.split(';')[:16] if (u := _source_url(x.strip()))))


def _observation(raw, card_id):
    if not isinstance(raw, dict) or raw.get('card_id') != card_id:
        return None
    o = {}
    for key, length in (
        ('card_id', 160), ('kind', 24), ('result', 40), ('checked_at', 40),
        ('country', 80), ('city', 100), ('agency_name', 210), ('scope', 100),
    ):
        if isinstance(raw.get(key), str):
            o[key] = _text(raw[key], length)
    for key in ('source_url', 'profile_url'):
        if (v := _source_url(raw.get(key))):
            o[key] = v
    for key in ('text', 'note'):
        if isinstance(raw.get(key), str):
            o[key] = _public_text(raw[key], 1600)
    for key in ('inspected_urls', 'checked_urls'):
        if isinstance(raw.get(key), list):
            o[key] = list(dict.fromkeys(u for x in raw[key][:24] if (u := _source_url(x))))
    if isinstance(raw.get('queries'), list):
        o['queries'] = [_public_text(x, 300) for x in raw['queries'][:8] if isinstance(x, str)]
    # Never import program lookup IDs, receipts, native database IDs, or proof flags.
    return o


def _archive_rows(doc):
    if not isinstance(doc, dict) or not isinstance(doc.get('rows'), list):
        raise ValueError('archive must be a JSON object with rows')
    if len(doc['rows']) > MAX_ARCHIVE:
        raise ValueError('archive exceeds bounded row limit')
    rows = []
    for raw in doc['rows']:
        if not isinstance(raw, dict) or raw.get('group') != 'agency':
            continue
        ident = raw.get('id')
        if not isinstance(ident, str) or not re.fullmatch(r'[a-zA-Z0-9_.:-]{1,140}', ident):
            raise ValueError('each agency archive row requires a bounded public audit ID')
        name = _public_text(raw.get('name'), 210)
        if not name:
            raise ValueError('agency name missing in archive')
        if raw.get('status') not in STATUSES:
            raise ValueError('unsupported archive status; qualified claims are not imported')
        row = {'group': 'agency', 'id': ident, 'name': name, 'city': _public_text(raw.get('city'), 120) or 'Iraq (city unverified)',
               'status': raw['status'], 'source_data': {'provider': 'authorized local research archive', 'fresh_evidence': False}}
        for key in ('profile', 'evidence', 'alternate'):
            row[key] = _urls(raw.get(key))
        for key, length in (('observation', 1000), ('website', 600), ('services', 1000), ('checked_at', 40), ('access', 40)):
            row[key] = _public_text(raw.get(key), length) if key not in ('checked_at', 'access') else _text(raw.get(key), length)
        obs = raw.get('radar_observations', [])
        row['radar_observations'] = [o for v in obs[:64] if (o := _observation(v, ident))] if isinstance(obs, list) else []
        replay = raw.get('radar_replay')
        if isinstance(replay, dict) and isinstance((p := replay.get('persisted')), dict):
            # This retains only the old audit label; it is never native proof.
            if p.get('status') == 'excluded' and p.get('outreach_allowed') is False and p.get('draft_empty') is True:
                row['radar_replay'] = {'persisted': {'status': 'excluded', 'outreach_allowed': False, 'draft_empty': True}}
        rows.append(row)
    if not rows:
        raise ValueError('no agency rows found in archive')
    if len({r['id'] for r in rows}) != len(rows):
        raise ValueError('duplicate archive audit ID')
    return rows


class LocalVerifier:
    def __init__(self, data_dir, imports):
        self.data_dir = Path(data_dir)
        self.imports = Path(imports)
        self.folder = self.data_dir / 'local-verifier'
        self.lock = threading.RLock()

    @staticmethod
    def _dataset(data):
        ds = data.get('dataset', 'archive')
        if ds not in DATASETS:
            raise ValueError('dataset must be archive or osm')
        return ds

    def _index(self, ds):
        if ds not in DATASETS:
            raise ValueError('dataset must be archive or osm')
        path = self.folder / (ds + '.sqlite3')
        if any(p.is_symlink() for p in (self.data_dir, self.folder, path)):
            raise ValueError('redirected local verifier path')
        return path

    def _leaf(self, data, endings):
        if data.get('authorized') is not True:
            raise ValueError('authorize this local public-data import')
        name = data.get('filename')
        if not isinstance(name, str) or not 1 <= len(name) <= 160 or not re.fullmatch(r'[^/\\:*?\x00-\x1f]+', name) or name in ('.', '..'):
            raise ValueError('use a local leaf filename inside imports')
        path = self.imports / name
        if self.imports.is_symlink() or path.is_symlink() or path.suffix.lower() not in endings or not path.is_file():
            raise ValueError('expected a regular local import file')
        if not 0 < path.stat().st_size <= MAX_BYTES:
            raise ValueError('local import exceeds bounded file size')
        with path.open('rb') as f:
            raw = f.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise ValueError('local import exceeds bounded file size')
        try:
            return name, json.loads(raw.decode('utf-8-sig'))
        except (UnicodeError, json.JSONDecodeError, RecursionError):
            raise ValueError('invalid bounded JSON import') from None

    def _replace(self, ds, rows, filename, release=''):
        # Atomically replace the derived index only after a complete successful build.
        target = self._index(ds)
        self.folder.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='.verifier-build-', dir=self.folder) as td:
            temp = Path(td) / 'index.sqlite3'
            stats = index.build_rows(rows, temp)
            with contextlib.closing(sqlite3.connect(temp)) as db, db:
                db.execute('CREATE TABLE import_meta(key TEXT PRIMARY KEY,value TEXT NOT NULL)')
                db.executemany('INSERT INTO import_meta VALUES (?,?)', (
                    ('filename', filename), ('release', release),
                    ('imported_at', datetime.now(timezone.utc).isoformat(timespec='seconds')),
                    ('source_mode', 'ODbL discovery only' if ds == 'osm' else 'archived research only'),
                ))
                if db.execute('PRAGMA quick_check').fetchall() != [('ok',)]:
                    raise ValueError('local verifier index validation failed')
            # Both database connections are closed before Windows-compatible replace.
            os.replace(temp, target)
        return {**stats, 'dataset': ds, 'filename': filename, 'qualified': 0,
                'created_native_cards': 0, 'new_live_evidence': False, 'ai_calls': 0, 'network_requests': 0}

    def import_snapshot(self, data):
        with self.lock:
            name, doc = self._leaf(data, ('.json',))
            return self._replace('archive', _archive_rows(doc), name)

    def import_osm(self, data):
        with self.lock:
            if data.get('licensed') is not True:
                raise ValueError('confirm the licensed ODbL source and attribution')
            name, doc = self._leaf(data, ('.json', '.geojson'))
            if not isinstance(doc, dict) or not isinstance(doc.get('features'), list) or len(doc['features']) > MAX_OSM:
                raise ValueError('bounded normalized OSM FeatureCollection required')
            release = data.get('release')
            if not isinstance(release, str):
                raise ValueError('actual OSM release date required')
            try:
                day = date.fromisoformat(release)
                if day.isoformat() != release or day > date.today():
                    raise ValueError()
            except ValueError:
                raise ValueError('actual OSM release date must be YYYY-MM-DD and not future') from None
            features = []
            seen_ids = set()
            for f in doc['features']:
                p = f.get('properties') if isinstance(f, dict) else None
                if not isinstance(p, dict):
                    continue
                object_name = p.get('name')
                # Treat handle-shaped records as unresolved individuals, not businesses.
                if not isinstance(object_name, str) or '@' in object_name or re.fullmatch(r'[A-Za-z0-9_]+[._]\d+', object_name) or EMAIL.search(object_name) or PHONE.search(object_name):
                    continue
                clean = {k: p[k] for k in ('osm_type','osm_id','office','country','name','city','disused','abandoned') if k in p}
                key = (str(clean.get('osm_type')), str(clean.get('osm_id')))
                if key in seen_ids:
                    raise ValueError('duplicate OSM object ID; prior index retained')
                seen_ids.add(key)
                for k in ('website','contact:website'):
                    if (v := _source_url(p.get(k))):
                        clean[k] = v
                features.append({'properties': clean})
            out = convert({'type':'FeatureCollection','features':features}, release)
            if not out['rows']:
                raise ValueError('no usable advertising-agency OSM objects; prior index retained')
            for row in out['rows']:
                for key in ('profile', 'evidence', 'alternate'):
                    row[key] = _urls(row.get(key))
                row['name'] = _public_text(row['name'], 210)
                row['city'] = _public_text(row['city'], 120)
            return {**self._replace('osm', out['rows'], name, release),
                    'license': 'ODbL-1.0', 'attribution_url': ATTRIBUTION, 'objects_only': True}

    def _read(self, ds):
        target = self._index(ds)
        if not target.is_file():
            raise ValueError('import this local dataset first')
        return target

    def _rows(self, ds):
        target = self._read(ds)
        with contextlib.closing(sqlite3.connect(target.resolve().as_uri() + '?mode=ro', uri=True)) as db:
            return [json.loads(x[0]) for x in db.execute('SELECT body FROM cards ORDER BY id')]

    def status(self):
        datasets = {}
        with self.lock:
            for ds in DATASETS:
                target = self._index(ds)
                if not target.is_file():
                    datasets[ds] = {'imported': False, 'indexed_agencies': 0, 'research_status': {}}
                    continue
                with contextlib.closing(sqlite3.connect(target.resolve().as_uri() + '?mode=ro', uri=True)) as db:
                    counts = dict(db.execute('SELECT status, count(*) FROM cards GROUP BY status'))
                    meta = dict(db.execute('SELECT key,value FROM import_meta'))
                    datasets[ds] = {'imported': True, 'indexed_agencies': sum(counts.values()), 'research_status': counts,
                                    'source': meta, **({'license': 'ODbL-1.0', 'attribution_url': ATTRIBUTION} if ds == 'osm' else {})}
        return {'datasets': datasets, 'qualified': 0, 'ai_calls': 0, 'network_requests': 0, 'new_live_evidence': False,
                'mode': 'local_research_only'}

    def search(self, data):
        ds = self._dataset(data)
        q = data.get('query', '')
        limit = data.get('limit', 20)
        if not isinstance(q, str) or not 1 <= len(q.strip()) <= 500 or type(limit) is not int or not 1 <= limit <= 100:
            raise ValueError('bounded query and limit 1–100 required')
        with self.lock:
            rows = index.search(self._read(ds), q.strip(), limit)
        return {'dataset': ds, 'rows': rows, 'count': len(rows), 'qualified': 0,
                'ai_calls': 0, 'network_requests': 0, 'new_live_evidence': False}

    def batch(self, data):
        ds = self._dataset(data)
        all_rows = data.get('all', False)
        limit = data.get('limit', 200)
        if type(all_rows) is not bool or type(limit) is not int or not 1 <= limit <= 500:
            raise ValueError('bounded review response limit required')
        # All OSM indicators are holds/discoveries; review them without pretending they are active leads.
        with self.lock:
            out = index.batch(self._read(ds), candidates_only=(ds == 'archive' and not all_rows))
        out['returned'] = min(len(out['rows']), limit)
        out['rows'] = out['rows'][:limit]
        return {**out, 'dataset': ds, 'qualified': 0, 'fresh_verification': False}

    def reconcile(self, data):
        with self.lock:
            osm, archive = self._rows('osm'), self._rows('archive')
            if len(osm) > MAX_RECONCILE:
                raise ValueError('reconciliation currently limited to 500 map objects; import a smaller extract')
            groups = reconcile.duplicate_groups(osm)
            suggestions = reconcile.match(osm, archive)
        return {'duplicate_groups': groups, 'suggestions': suggestions, 'map_objects': len(osm),
                'auto_merges': 0, 'qualified': 0, 'network_requests': 0, 'ai_calls': 0, 'new_live_evidence': False}

    def handoff_preview(self, data):
        """A selected map object's bounded native record; caller decides explicit import."""
        ident = data.get('id')
        if not isinstance(ident, str) or not re.fullmatch(r'OSM-[0-9a-f]{24}', ident):
            raise ValueError('select one indexed OSM object')
        with self.lock, contextlib.closing(sqlite3.connect(self._read('osm').resolve().as_uri() + '?mode=ro', uri=True)) as db:
            value = db.execute('SELECT body FROM cards WHERE id=?', (ident,)).fetchone()
            if value is None:
                raise ValueError('unknown map object')
            row = json.loads(value[0])
        p = row['source_data']
        source_id = p['osm_type'] + '/' + p['osm_id']
        url = 'https://www.openstreetmap.org/' + source_id
        record = {'source': 'osm', 'source_id': source_id, 'title': row['name'], 'url': url,
                  'country': 'IQ', 'city': '' if row['city'] == 'Iraq (city unverified)' else row['city'],
                  'sector': p['category'], 'kind': 'business',
                  'excerpt': 'Open map category ' + p['category'] + '; owner and service scope unverified.',
                  'checked_at': row['checked_at'], 'license': 'ODbL-1.0', 'release': p['release'],
                  'attribution': '© OpenStreetMap contributors', 'attribution_url': ATTRIBUTION,
                  'provenance': {'provider': 'osm', 'dataset': 'OpenStreetMap / Geofabrik',
                                 'record_id': source_id, 'source_url': url, 'license': 'ODbL-1.0',
                                 'release': p['release'], 'accessed_date': row['checked_at'],
                                 'attribution': '© OpenStreetMap contributors', 'attribution_url': ATTRIBUTION}}
        for u in row['alternate'].split('; '):
            t = reconcile.classify_url(u)
            if t and t[0] == 'domain':
                record['listed_website'] = u
                record['website_status'] = 'listed_unverified'
                break
        return {'record': record, 'qualified': False, 'review_only': True, 'new_live_evidence': False}
