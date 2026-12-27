"""Local, evidence-bearing history. This module never contacts a network or an organization.

Transactions are owned by the caller. A past search or absence from a log is not permission.
"""

import csv
import hashlib
import io
import json
import re
import secrets
import unicodedata
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit

from .identity3 import owner_alias

EVENTS = ('researched', 'drafted', 'contacted', 'replied', 'declined', 'do_not_contact')
REPEAT_HOLD = frozenset(EVENTS[2:])
REQUIRED = {'name','event_type','occurred_at','source','evidence'}
OPTIONAL = {'record_source','source_id','profile_url','profile_owner_verified','owner_url','owner_verified_date','country','city'}
MAX_BYTES = 1024 * 1024
MAX_ROWS = 1000
_RESERVED = frozenset('home about accounts account explore reel reels p post posts people pages groups profile.php photo photos videos video watch shorts embed events marketplace business stories story login logout signin signup register dialog help support settings search share intent i notifications messages directory company companies hashtag hashtags tags creator trending privacy policy terms plugins ads jobs hiring careers browse feed forum developers status discover username www'.split())

def _str(value, limit, *, required=False):
    if value is None: value = ''
    if not isinstance(value,str): raise ValueError('invalid history text')
    value=value.strip()
    if len(value)>limit or (required and not value) or any(ord(c)<32 and c not in '\n\r\t' for c in value):
        raise ValueError('history field missing or too long')
    return value

def _norm(x):
    return ' '.join(unicodedata.normalize('NFKC', x).casefold().split())

def _hash(parts):
    return hashlib.sha256(json.dumps(parts,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()

def _when(value):
    raw=_str(value,40,required=True)
    today=datetime.now(timezone.utc)
    try:
        if re.fullmatch(r'\d{4}-\d{2}-\d{2}',raw):
            d=date.fromisoformat(raw)
            if d>today.date(): raise ValueError
            return d.isoformat()
        d=datetime.fromisoformat(raw.replace('Z','+00:00'))
        if d.tzinfo is None or d>today: raise ValueError
        return d.astimezone(timezone.utc).isoformat(timespec='seconds')
    except (TypeError,ValueError,OverflowError):
        raise ValueError('history date must be a past or current ISO date or timezone-aware timestamp') from None

def _profile(value):
    # Use the social observer's strict supported profile grammar as a single source
    # of truth. Exact path semantics stay intact for case-sensitive channel IDs.
    from .social31 import normalize_profile
    try:
        kind,canonical=normalize_profile(value)
        parsed=urlsplit(canonical);path=parsed.path.strip('/')
        parts=path.split('/')
        if len(parts)==1 and path.casefold() in _RESERVED and not (kind=='facebook' and parsed.query):return ''
        if kind=='reddit' and len(parts)==2 and parts[0] in ('u','user'):
            path='user/'+parts[1]
        if kind not in ('youtube','linkedin') and path.isascii():
            path=path.lower()
        if kind=='youtube' and path.startswith('@') and path.isascii():
            path=path.lower()
        return kind+'/'+path+('?' + parsed.query if parsed.query else '')
    except (ValueError,TypeError):return ''

def _trusted_profiles(card):
    if card.get('identity_verified') is not True or card.get('identity_conflict') is True:
        return []
    candidates=[]
    # An unrelated link can appear on even a verified organization's page.
    if card.get('profile_owner_verified') is True:
        candidates.append(card.get('profile_url'))
    if card.get('original_verified') is True and card.get('profile_owner_verified') is not False:
        candidates.append(card.get('url'))
    return list(dict.fromkeys(x for x in candidates if isinstance(x,str) and _profile(x)))

def _identity(card):
    if not isinstance(card,dict):raise ValueError('history requires a record')
    name=_str(card.get('company_name') or card.get('title'),210)
    src=_str(card.get('source'),60); ident=_str(card.get('source_id'),350)
    strong=set();weak=set()
    if bool(src)!=bool(ident): raise ValueError('record_source and source_id must be supplied together')
    if src and ident:strong.add('source:'+_hash([src.casefold(),ident]))
    if card.get('identity_verified') is True and card.get('identity_conflict') is not True:
        for v in _trusted_profiles(card):
            p=_profile(v)
            if p:strong.add('profile:'+_hash(p))
        own=owner_alias(dict(card,source=src or 'history',source_id=ident or 'user-verified'))
        if own:strong.add(own)
    country=_norm(_str(card.get('country'),80));city=_norm(_str(card.get('city'),100))
    if name and (city or country) and (card.get('company_name') or card.get('kind') not in ('job','project','tender')):
        if country:
            weak.add('country-any:'+_hash([_norm(name),country]))
            if not city:weak.add('country-no-city:'+_hash([_norm(name),country]))
        if city:weak.add('city:'+_hash([_norm(name),country,city]))
    return name,strong,weak

def _legacy_keys(card):
    # Existing 3.0 uses these strictly as negative-only keys; never merge permission or identities.
    from .campaigns3 import checked_url, key
    out=set()
    src=(card.get('source') or '').strip();sid=(card.get('source_id') or '').strip()
    if src and sid:out.add('id:'+key(src.casefold()+'|'+sid))
    if card.get('identity_verified') is True and card.get('identity_conflict') is not True:
        own=owner_alias(dict(card,source=src or 'history',source_id=sid or 'user-verified'))
        if own:out.add(own)
        for value in _trusted_profiles(card):
            if _profile(value):
                normalized=checked_url(value)
                if normalized:out.add('url:'+key(normalized))
    return out

def _schema(db):
    for q in (
        'CREATE TABLE IF NOT EXISTS history31_event(event_id TEXT PRIMARY KEY,name TEXT NOT NULL,event_type TEXT NOT NULL,occurred_at TEXT NOT NULL,source TEXT NOT NULL,evidence TEXT NOT NULL,recorded_at TEXT NOT NULL)',
        'CREATE TABLE IF NOT EXISTS history31_alias(event_id TEXT NOT NULL REFERENCES history31_event(event_id),alias TEXT NOT NULL,strength TEXT NOT NULL,PRIMARY KEY(event_id,alias))',
        'CREATE INDEX IF NOT EXISTS history31_lookup ON history31_alias(alias,event_id)',
        'CREATE TABLE IF NOT EXISTS history31_legacy(event_id TEXT NOT NULL REFERENCES history31_event(event_id),alias TEXT NOT NULL,PRIMARY KEY(event_id,alias))',
        'CREATE TABLE IF NOT EXISTS history31_preview(token TEXT PRIMARY KEY,filename TEXT NOT NULL,digest TEXT NOT NULL,expires TEXT NOT NULL,state TEXT NOT NULL,report TEXT)',
        'CREATE TABLE IF NOT EXISTS history31_import(id INTEGER PRIMARY KEY,filename TEXT NOT NULL,digest TEXT NOT NULL,inserted INTEGER NOT NULL,duplicates INTEGER NOT NULL,at TEXT NOT NULL)'
    ):db.execute(q)

class History31:
    def __init__(self,db,imports_dir):
        self.db=db;self.imports=Path(imports_dir);_schema(db)

    def _prepare(self,card,event_type,occurred_at,evidence,source):
        if event_type not in EVENTS:raise ValueError('unrecognized history event_type')
        stamp=_when(occurred_at);note=_str(evidence,800,required=True);origin=_str(source,200,required=True)
        name,strong,weak=_identity(card)
        if not (strong or weak):raise ValueError('history requires supported profile, verified site, source ID, or name and locality')
        event_id=_hash([sorted(strong),sorted(weak),_norm(name),event_type,stamp,origin,note])
        return dict(event_id=event_id,name=name,event_type=event_type,occurred_at=stamp,source=origin,evidence=note,strong=strong,weak=weak,legacy=_legacy_keys(card))

    def _put(self,r):
        cur=self.db.execute('INSERT OR IGNORE INTO history31_event VALUES(?,?,?,?,?,?,?)',
            (r['event_id'],r['name'],r['event_type'],r['occurred_at'],r['source'],r['evidence'],datetime.now(timezone.utc).isoformat(timespec='seconds')))
        if cur.rowcount!=1:return False
        self.db.executemany('INSERT INTO history31_alias(event_id,alias,strength) VALUES(?,?,?)',
            [(r['event_id'],k,s) for s in ('strong','weak') for k in r[s]])
        self.db.executemany('INSERT OR IGNORE INTO history31_legacy(event_id,alias) VALUES(?,?)',
            [(r['event_id'],k) for k in r['legacy']])
        return True

    def legacy_holds(self, *, only_optouts=False):
        kinds=('do_not_contact',) if only_optouts else tuple(sorted(REPEAT_HOLD))
        ph=','.join('?' for _ in kinds)
        return [r[0] for r in self.db.execute('SELECT DISTINCT l.alias FROM history31_legacy l JOIN history31_event e ON e.event_id=l.event_id WHERE e.event_type IN ('+ph+')',kinds)]

    def record(self,card,event_type,occurred_at,evidence,source):
        self._put(self._prepare(card,event_type,occurred_at,evidence,source))
        return self.summary(card)

    def _matches(self,keys,strength):
        if not keys:return set()
        p=','.join('?' for _ in keys)
        return {r[0] for r in self.db.execute('SELECT DISTINCT event_id FROM history31_alias WHERE strength=? AND alias IN ('+p+')',[strength,*sorted(keys)])}

    def summary(self,card):
        _,strong,weak=_identity(card)
        # Prefer known cities on both sides. Country alone is ambiguous, but an
        # explicitly different branch in another known city is not a weak match.
        if _norm(_str(card.get('city'),100)):
            weak={('country-no-city:'+k.split(':',1)[1]) if k.startswith('country-any:') else k for k in weak}
        exact=self._matches(strong,'strong');possible=self._matches(weak,'weak')-exact
        def by_type(ids):
            rows=[]
            seq=sorted(ids)
            for i in range(0,len(seq),200):
                xs=seq[i:i+200]; ph=','.join('?' for _ in xs)
                for rr in self.db.execute('SELECT event_id,event_type,occurred_at,source,evidence FROM history31_event WHERE event_id IN ('+ph+')',xs):
                    rows.append(dict(zip(('event_id','event_type','occurred_at','source','evidence'),tuple(rr))))
            return rows
        records=sorted(by_type(exact),key=lambda r:(r['occurred_at'],r['event_id']),reverse=True)
        exact_types={r['event_type'] for r in records}
        possible_hold=any(r['event_type'] in REPEAT_HOLD for r in by_type(possible))
        ranked=('do_not_contact','declined','replied','contacted','drafted','researched')
        return {'match':'exact' if records else 'possible' if possible else 'none',
                'status':next((k for k in ranked if k in exact_types),'unknown'),
                'hold_draft':bool(exact_types & REPEAT_HOLD) or possible_hold,
                'blocked':'do_not_contact' in exact_types,'events':records[:30],
                'exact_count':len(records),'possible_count':len(possible),'possible_hold':possible_hold,
                'researched':bool('researched' in exact_types),'previously_contacted':bool(exact_types & {'contacted','replied','declined'}) or None}

    def _read_csv(self,filename):
        if not isinstance(filename,str) or not re.fullmatch(r'[\w ()-][\w ().-]{0,120}\.csv',filename,re.I) or '..' in filename or filename!=Path(filename).name:
            raise ValueError('choose a CSV filename inside the fixed imports folder')
        if filename.split('.')[0].rstrip(' .').upper() in {'CON','PRN','AUX','NUL',*{'COM'+str(i) for i in range(1,10)},*{'LPT'+str(i) for i in range(1,10)}}:raise ValueError('reserved import filename')
        base=self.imports
        # Reject reparse points, including a replaced fixed imports directory.
        if base.is_symlink() or (hasattr(base,'is_junction') and base.is_junction()):raise ValueError('imports folder must not be redirected')
        path=base/filename
        if path.is_symlink() or (hasattr(path,'is_junction') and path.is_junction()) or path.resolve().parent!=base.resolve():
            raise ValueError('redirected import path not allowed')
        try:
            if not path.is_file() or path.stat().st_size>MAX_BYTES:raise ValueError('CSV missing or exceeds 1 MiB')
            with path.open('rb') as fh: data=fh.read(MAX_BYTES+1)
            if len(data)>MAX_BYTES:raise ValueError('CSV exceeds 1 MiB')
            raw=data.decode('utf-8-sig')
        except (OSError,UnicodeError):raise ValueError('CSV must be a readable local UTF-8 file') from None
        reader=csv.DictReader(io.StringIO(raw,newline=''),strict=True);heads=reader.fieldnames or []
        if len(heads)!=len(set(heads)) or not REQUIRED.issubset(heads) or not set(heads)<=REQUIRED|OPTIONAL:
            raise ValueError('invalid CSV headers; required: '+','.join(sorted(REQUIRED)))
        out=[];errors=[]
        try:
            for i,row in enumerate(reader,start=2):
                if i>MAX_ROWS+1:raise ValueError('maximum 1000 rows per file')
                try:
                    if None in row or None in row.values():raise ValueError('wrong CSV column count')
                    row={k:v.strip() for k,v in row.items()}
                    if not row['name']: raise ValueError('name missing')
                    own=row.get('owner_url',''); at=row.get('owner_verified_date','')
                    card=dict(title=row['name'],source=row.get('record_source',''),source_id=row.get('source_id',''),
                        profile_url=row.get('profile_url',''),website_url=own,website_verified_date=at,
                        identity_verified=bool(own or row.get('profile_url')),website_ownership_verified=bool(own),
                        country=row.get('country',''),city=row.get('city',''))
                    flag=row.get('profile_owner_verified','').casefold()
                    if flag not in ('','true','false'):raise ValueError('profile_owner_verified must be true or false')
                    card['profile_owner_verified']=flag=='true'
                    if flag=='true' and not card['profile_url']:raise ValueError('verified profile URL missing')
                    if card['profile_url'] and (not _profile(card['profile_url']) or flag!='true'):
                        raise ValueError('verified official profile URL and explicit profile_owner_verified=true required')
                    if bool(own)!=bool(at) or (own and not owner_alias(dict(card,source=card['source'] or 'history',source_id=card['source_id'] or 'user-verified'))):
                        raise ValueError('verified first-party URL and valid owner_verified_date required')
                    r=self._prepare(card,row['event_type'],row['occurred_at'],row['evidence'],row['source']);out.append(r)
                except ValueError as exc:errors.append({'row':i,'reason':str(exc)})
        except csv.Error:raise ValueError('malformed CSV') from None
        return hashlib.sha256(data).hexdigest(),out,errors

    def preview(self,filename):
        digest,rows,errors=self._read_csv(filename)
        if not rows and not errors:raise ValueError('empty CSV')
        token=secrets.token_urlsafe(22);now=datetime.now(timezone.utc)
        ids={r['event_id'] for r in rows}
        existing=sum(bool(self.db.execute('SELECT 1 FROM history31_event WHERE event_id=?',(k,)).fetchone()) for k in ids)
        self.db.execute('DELETE FROM history31_preview WHERE expires<?',(now.isoformat(),))
        if not errors:
            self.db.execute('INSERT INTO history31_preview VALUES(?,?,?,?,?,?)',(token,filename,digest,(now+timedelta(minutes=15)).isoformat(),'ready',None))
        return {'preview_id':None if errors else token,'valid_rows':len(rows),'invalid_count':len(errors),'errors':errors[:30],
                'duplicates':len(rows)-len(ids)+existing,'new_rows':len(ids)-existing,
                'weak_only':sum(not r['strong'] for r in rows),
                'rows':[{'name':r['name'],'event_type':r['event_type'],'occurred_at':r['occurred_at'],'identity':'anchored' if r['strong'] else 'possible_only'} for r in rows[:20]]}

    def commit(self,filename,preview_id):
        if not isinstance(preview_id,str) or not 15<=len(preview_id)<=100:raise ValueError('a valid dry-run is required')
        row=self.db.execute('SELECT filename,digest,expires,state,report FROM history31_preview WHERE token=?',(preview_id,)).fetchone()
        now=datetime.now(timezone.utc).isoformat()
        if not row or row[0]!=filename or row[2]<now:raise ValueError('dry-run is missing or expired')
        digest,rows,errors=self._read_csv(filename)
        if errors or digest!=row[1]:raise ValueError('CSV changed since preview; run a new preview')
        if row[3]=='applied':return {**json.loads(row[4]),'replayed':True}
        inserted=sum(self._put(r) for r in rows)
        report=dict(inserted=inserted,duplicates=len(rows)-inserted,replayed=False)
        self.db.execute('INSERT INTO history31_import(filename,digest,inserted,duplicates,at) VALUES(?,?,?,?,?)',(filename,digest,inserted,len(rows)-inserted,now))
        self.db.execute("UPDATE history31_preview SET state='applied',report=? WHERE token=?",(json.dumps(report),preview_id))
        return report

