"""Offline ClientRadar research index. No network, AI, messages, or credentials."""
from __future__ import annotations
import collections, contextlib, json, re, sqlite3, time, unicodedata
from pathlib import Path
from .reconcile import classify_url,links as source_links

STATES = {'pending','strong','discovery','hold','excluded','qualified'}
FOLD = str.maketrans('أإآىیك','اااييک')
CITY_ALIASES = (
    ('Baghdad','بغداد'), ('Basra','البصرة','بصره'), ('Erbil','Irbil','أربيل','هەولێر'),
    ('Sulaymaniyah','Sulaimani','السليمانية','سلێمانی'), ('Duhok','دهوك','دهۆک'),
    ('Najaf','النجف'), ('Karbala','كربلاء'), ('Mosul','الموصل'), ('Kirkuk','كركوك'),
    ('Baqubah','بعقوبة','بعقوبه'), ('Nasiriyah','الناصرية'), ('Hilla','الحلة'),
    ('Ramadi','الرمادي'), ('Kut','الكوت'), ('Samawah','السماوة'), ('Tikrit','تكريت'),
    ('Amarah','العمارة'), ('Fallujah','الفلوجة'), ('Diwaniyah','الديوانية'),
)
def city_aliases(city):
    n=norm(city)
    return ' '.join(' '.join(group) for group in CITY_ALIASES if any(norm(x) in n for x in group))


def norm(text):
    return ''.join(c for c in unicodedata.normalize('NFKC',str(text)).casefold().translate(FOLD)
                   if not unicodedata.combining(c))

def terms(q):
    return re.findall(r'[^\W_]+',norm(q),re.UNICODE)[:20]

def build_rows(records, db):
    records=list(records)
    if len({r['id'] for r in records})!=len(records): raise ValueError('duplicate record ID')
    if any(r['status'] not in STATES or r['status']=='qualified' for r in records): raise ValueError('unexpected source status; review first')
    p=Path(db)
    # Refuse overwriting a existing database; index is a disposable separate file.
    if p.exists(): raise FileExistsError(p)
    with contextlib.closing(sqlite3.connect(p)) as con, con:
        con.execute('CREATE TABLE cards(id TEXT PRIMARY KEY, name TEXT, city TEXT, status TEXT, body TEXT NOT NULL)')
        con.execute('CREATE VIRTUAL TABLE idx USING fts5(id UNINDEXED, title, content, tokenize="unicode61")')
        con.execute('CREATE TABLE pointers(key TEXT NOT NULL,id TEXT NOT NULL,PRIMARY KEY(key,id))')
        for r in records:
            raw=json.dumps(r,ensure_ascii=False)
            for kind,key in source_links(r,('profile','alternate')):
                con.execute('INSERT OR IGNORE INTO pointers VALUES (?,?)',(kind+':'+key,r['id']))
            con.execute('INSERT INTO cards VALUES (?,?,?,?,?)',(r['id'],r['name'],r['city'],r['status'],raw))
            # Exclude arbitrary followup text and related-business URLs from identity index.
            con.execute('INSERT INTO idx VALUES (?,?,?)',(r['id'],norm(r['name']),norm(city_aliases(r.get('city',''))+' '+' '.join(str(r.get(k,'')) for k in ('city','profile','observation','website','services')))))
        con.execute('CREATE INDEX cards_status ON cards(status)')
    return {'indexed_agencies':len(records),'research_status':dict(collections.Counter(r['status'] for r in records)), 'network_requests':0,'ai_calls':0}

def search(db,q,limit=20):
    tokens=terms(q)
    if not tokens: return []
    # Narrow Arabic marketing-vocabulary expansion for search only.
    # This is deliberately not applied to name matching, identity or qualification.
    def expansion(t):
        families=(('اعلان','الاعلان','للاعلان','والاعلان','بالاعلان','اعلانات','الاعلانات','للاعلانات','والاعلانات'),
                  ('تسويق','التسويق','للتسويق','والتسويق','بالتسويق'),
                  ('دعايه','دعاية','الدعايه','الدعاية','للدعايه','للدعاية','والدعاية'),
                  ('موقع','الموقع','مواقع','المواقع','للمواقع','والمواقع'))
        for fam in families:
            if t in fam:return fam
        return (t,)
    query=' AND '.join('('+' OR '.join('"'+v.replace('"','""')+'"' for v in expansion(t))+')' for t in tokens)
    with contextlib.closing(sqlite3.connect(f'{Path(db).resolve().as_uri()}?mode=ro',uri=True)) as con:
        key=classify_url(q) if q.lower().startswith(('http://','https://')) else None
        if key and con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='pointers'").fetchone():
            return [dict(zip(('id','name','city','research_status'),x)) for x in con.execute('SELECT c.id,c.name,c.city,c.status FROM pointers p JOIN cards c ON c.id=p.id WHERE p.key=? ORDER BY c.id LIMIT ?',(':'.join(key),max(1,min(100,int(limit)))))]
        return [dict(zip(('id','name','city','research_status'),x)) for x in con.execute(
          'SELECT c.id,c.name,c.city,c.status FROM idx JOIN cards c ON c.id=idx.id WHERE idx MATCH ? ORDER BY bm25(idx,0,8,1),c.id LIMIT ?', (query,max(1,min(100,int(limit)))) )]

def batch(db, candidates_only=True):
    # Evaluate existing actual observations only. No inferred or fabricated receipts.
    from ..agency33 import qualify_agency
    from ..prospect331 import constrain
    from datetime import date
    with contextlib.closing(sqlite3.connect(f'{Path(db).resolve().as_uri()}?mode=ro',uri=True)) as con:
        sql='SELECT body FROM cards' + (" WHERE status IN ('pending','strong')" if candidates_only else "")
        rows=[json.loads(r[0]) for r in con.execute(sql)]
    start=time.perf_counter()
    out=[]
    for r in rows:
        obs=r.get('radar_observations',[])
        evidence=constrain(qualify_agency(obs,country='IQ',city=r['city'],card_id=r['id'],now=date.today().isoformat()),obs)
        # Never allow outreach/auto qualify from archive, even if underlying matcher returns positive.
        state='excluded_by_rule' if evidence['status']=='excluded' else 'review_required'
        # Existing exclusions do not become fresh candidates merely because archived proof
        # is incomplete or stored as source facts rather than observations. Keep separate.
        replay=r.get('radar_replay') or {}; persisted=replay.get('persisted') or {}
        if r['status']=='excluded' and state=='review_required':
            state='archived_native_exclusion' if persisted.get('status')=='excluded' and persisted.get('outreach_allowed') is False and persisted.get('draft_empty') is True else 'archived_exclusion_requires_refresh'
        out.append({'id':r['id'],'name':r['name'],'city':r['city'],'research_status':r['status'],
                    # An imported archive can claim a matching rule set, but it is
                    # not the native campaign proof workflow. Never expose it as qualified.
                    'rule_status':'pending' if evidence['status']=='qualified' else evidence['status'],
                    'decision':state,'codes':(['archive_review_required'] if evidence['status']=='qualified' else [])+evidence['codes'],
                    'outreach_allowed':False,'new_live_evidence':False})
    ms=(time.perf_counter()-start)*1000
    return {'count':len(out),'elapsed_ms':round(ms,3),'decisions':dict(collections.Counter(r['decision'] for r in out)), 'network_requests':0,'ai_calls':0,'mode':'archived_evidence_only','rows':out}

