"""Single-server shared queue for public business research, isolated from native DB."""
from __future__ import annotations
import hashlib
import ipaddress
import os
import json
import re
import secrets
import sqlite3
import time
import unicodedata
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

class QueueError(Exception):
    def __init__(self, status, message):
        self.status, self.message = status, message
        super().__init__(message)

def clean(value, length):
    if not isinstance(value, str) or len(value) > length or any(unicodedata.category(c).startswith('C') for c in value):
        raise QueueError(400, 'Invalid bounded text')
    value = ' '.join(value.split())
    if not value: raise QueueError(400, 'Empty text')
    return value

def norm(s):
    return ' '.join(unicodedata.normalize('NFKC',s).casefold().split())

def safe_url(value):
    value=clean(value, 2048)
    if any(c.isspace() for c in value) or '\\' in value: raise QueueError(400,'Invalid evidence URL')
    try:
        u=urlsplit(value)
        host=u.hostname
        if u.scheme not in ('https','http') or not host or u.username is not None or u.password is not None or u.port not in (None, 80,443):
            raise ValueError()
        host=host.rstrip('.').lower().encode('idna').decode('ascii')
        # URLs are references only; never fetched. Reject IP literals, local suffixes and query/fragment secrets.
        try: ipaddress.ip_address(host)
        except ValueError: pass
        else: raise ValueError()
        if not re.fullmatch(r'[a-z0-9-]+(?:\.[a-z0-9-]+)+',host) or not re.search(r'\.[a-z][a-z0-9-]*$',host) or host.endswith(('.localhost','.local','.internal','.test','.invalid','.example','.onion','.lan','.home')):
            raise ValueError()
        query=''; fragment=''
        if u.query:
            # Existing public Maps place pointers only; no network calls or arbitrary query parameters.
            values=parse_qsl(u.query,keep_blank_values=True,strict_parsing=True,max_num_fields=3)
            fields=dict(values)
            if host!='www.google.com' or u.path!='/maps/search/' or len(values)!=3 or set(fields)!={'api','query','query_place_id'} or fields['api']!='1' or not re.fullmatch(r'[A-Za-z0-9_-]{10,160}',fields['query_place_id']):
                raise ValueError()
            q=clean(fields['query'],240)
            if '@' in q or re.search(r'\d[ -]?\d[ -]?\d[ -]?\d[ -]?\d[ -]?\d[ -]?\d',q):raise ValueError()
            query=urlencode([('api','1'),('query',q),('query_place_id',fields['query_place_id'])])
        if u.fragment:
            if not u.path.lower().endswith('.pdf') or not re.fullmatch(r'page=[1-9][0-9]{0,4}',u.fragment) or query:raise ValueError()
            fragment=u.fragment
        return urlunsplit((u.scheme,host,u.path or '/', query, fragment))
    except (ValueError,UnicodeError): raise QueueError(400,'Use public HTTP(S) hostname and path without credentials, query or fragment') from None

def exact(obj, keys):
    if not isinstance(obj,dict) or set(obj)!=set(keys): raise QueueError(400,'Unexpected or missing fields')
    return obj

def digest(obj):
    return hashlib.sha256(json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()

class SharedQueue:
    def __init__(self, directory: Path, clock=time.time):
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.path=directory/'cloud-queue.sqlite3'
        if directory.is_symlink() or self.path.is_symlink():raise ValueError('Redirected cloud data path')
        if os.name=='posix' and directory.stat().st_mode & 0o077:raise ValueError('Cloud directory must be owner-only')
        self.clock=clock
        with self.connect() as db:
            db.execute('PRAGMA journal_mode=WAL')
            db.executescript("""
            CREATE TABLE IF NOT EXISTS tasks(
              id TEXT PRIMARY KEY, identity TEXT UNIQUE NOT NULL, payload TEXT NOT NULL,
              status TEXT NOT NULL CHECK(status IN ('queued','leased','completed')),
              owner TEXT, lease_token TEXT, lease_until INTEGER, created INTEGER NOT NULL,
              completed_digest TEXT, completed_response TEXT);
            CREATE INDEX IF NOT EXISTS ready ON tasks(status, lease_until, created, id);
            CREATE TABLE IF NOT EXISTS requests(agent TEXT NOT NULL, operation TEXT NOT NULL, request_key TEXT NOT NULL,
              digest TEXT NOT NULL, response TEXT NOT NULL, PRIMARY KEY(agent,operation,request_key));
            CREATE TABLE IF NOT EXISTS evidence(id TEXT PRIMARY KEY, identity TEXT UNIQUE NOT NULL, payload TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS entities(entity_key TEXT PRIMARY KEY,name TEXT NOT NULL,city TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS evidence_entity(evidence_id TEXT PRIMARY KEY REFERENCES evidence(id),entity_key TEXT NOT NULL REFERENCES entities(entity_key));
            CREATE INDEX IF NOT EXISTS group_evidence ON evidence_entity(entity_key,evidence_id);
            CREATE TABLE IF NOT EXISTS task_evidence(task_id TEXT NOT NULL REFERENCES tasks(id), evidence_id TEXT NOT NULL REFERENCES evidence(id),
              PRIMARY KEY(task_id,evidence_id));
            """)
    @contextmanager
    def connect(self, write=False):
        db=sqlite3.connect(self.path,timeout=10,isolation_level=None)
        db.row_factory=sqlite3.Row
        db.execute('PRAGMA foreign_keys=ON')
        db.execute('PRAGMA synchronous=FULL')
        try:
            if write: db.execute('BEGIN IMMEDIATE')
            yield db
            if write: db.commit()
        except BaseException:
            if write: db.rollback()
            raise
        finally:db.close()

    def _retry(self,db,agent,op,key,data):
        key=clean(key,128)
        row=db.execute('SELECT digest,response FROM requests WHERE agent=? AND operation=? AND request_key=?',(agent,op,key)).fetchone()
        if row:
            if row['digest']!=digest(data): raise QueueError(409,'Idempotency key reused with different payload')
            return json.loads(row['response'])
        return None

    def _remember(self,db,agent,op,key,data,response):
        db.execute('INSERT INTO requests VALUES(?,?,?,?,?)',(agent,op,key,digest(data),json.dumps(response,ensure_ascii=False)))

    def enqueue(self,agent,data):
        exact(data,('request_key','campaign','kind','country','city','query'))
        key=clean(data['request_key'],128)
        payload={k:clean(data[k],200 if k=='query' else 80) for k in ('campaign','kind','country','city','query')}
        if payload['kind'] not in ('agency_discovery','agency_verify') or payload['country']!='IQ': raise QueueError(400,'Unsupported research task')
        identity=digest({k:norm(v) for k,v in payload.items()})
        with self.connect(True) as db:
            prev=self._retry(db,agent,'enqueue',key,payload)
            if prev is not None:return prev
            row=db.execute('SELECT id,status FROM tasks WHERE identity=?',(identity,)).fetchone()
            if row: out={'task_id':row['id'],'status':row['status'],'duplicate':True}
            else:
                tid=secrets.token_hex(16)
                db.execute("INSERT INTO tasks(id,identity,payload,status,created) VALUES(?,?,?,'queued',?)",(tid,identity,json.dumps(payload,ensure_ascii=False),int(self.clock())))
                out={'task_id':tid,'status':'queued','duplicate':False}
            self._remember(db,agent,'enqueue',key,payload,out)
            return out

    def claim(self,agent,data):
        exact(data,('request_key','lease_seconds'))
        key=clean(data['request_key'],128)
        lease=data['lease_seconds']
        if type(lease)!=int or not 30<=lease<=900:raise QueueError(400,'Lease must be 30-900 seconds')
        payload={'lease_seconds':lease}
        with self.connect(True) as db:
            now=int(self.clock())
            prev=self._retry(db,agent,'claim',key,payload)
            if prev is not None:return prev
            db.execute("UPDATE tasks SET status='queued',owner=NULL,lease_token=NULL,lease_until=NULL WHERE status='leased' AND lease_until<=?",(now,))
            active=db.execute("SELECT id,lease_until FROM tasks WHERE status='leased' AND owner=? LIMIT 1",(agent,)).fetchone()
            if active:
                out={'task_id':active['id'],'lease_until':active['lease_until'],'status':'already_claimed'}
                self._remember(db,agent,'claim',key,payload,out)
                return out
            row=db.execute("SELECT id,payload FROM tasks WHERE status='queued' ORDER BY created,id LIMIT 1").fetchone()
            if row:
                token=secrets.token_urlsafe(32)
                db.execute("UPDATE tasks SET status='leased',owner=?,lease_token=?,lease_until=? WHERE id=?",(agent,hashlib.sha256(token.encode()).hexdigest(),now+lease,row['id']))
                # Store replay token only hashed; retry same key returns a receipt; wait for expiry if secret was lost.
                out={'task_id':row['id'],'task':json.loads(row['payload']),'lease_token':token,'lease_until':now+lease}
                # Claim replay cannot mint another lease or expose the original secret: receipt only.
                self._remember(db,agent,'claim',key,payload,{'task_id':row['id'],'lease_until':now+lease,'status':'already_claimed'})
                return out
            out={'status':'idle'}
            self._remember(db,agent,'claim',key,payload,out)
            return out

    def append_evidence(self,db,record):
        identity=digest([norm(record['name']),norm(record['city']),record['source_url'],norm(record['observation']),record['status']])
        eid=secrets.token_hex(16)
        cur=db.execute('INSERT OR IGNORE INTO evidence VALUES(?,?,?)',(eid,identity,json.dumps(record,ensure_ascii=False)))
        actual=db.execute('SELECT id FROM evidence WHERE identity=?',(identity,)).fetchone()['id']
        key=digest([norm(record['name']),norm(record['city'])])
        db.execute('INSERT OR IGNORE INTO entities VALUES(?,?,?)',(key,record['name'],record['city']))
        db.execute('INSERT OR IGNORE INTO evidence_entity VALUES(?,?)',(actual,key))
        return actual,cur.rowcount

    def complete(self,agent,data):
        exact(data,('request_key','task_id','lease_token','evidence'))
        key=clean(data['request_key'],128)
        tid=clean(data['task_id'],32)
        token=hashlib.sha256(clean(data['lease_token'],128).encode()).hexdigest()
        items=data['evidence']
        if not isinstance(items,list) or len(items)>50: raise QueueError(400,'Maximum 50 evidence rows')
        rows=[]
        for item in items:
            exact(item,('name','city','source_url','observation','status'))
            record={k:clean(item[k],n) for k,n in [('name',160),('city',80),('observation',500),('status',40)]}
            if record['status'] not in ('discovery','pending','hold','excluded'):raise QueueError(400,'Unverified agent labels only')
            record['source_url']=safe_url(item['source_url'])
            # No qualification verdict; dedup identical observations, preserving conflicting/new evidence.
            rows.append(record)
        payload={'task_id':tid,'token_hash':token,'evidence':rows}
        with self.connect(True) as db:
            prev=self._retry(db,agent,'complete',key,payload)
            if prev is not None:return prev
            row=db.execute('SELECT * FROM tasks WHERE id=?',(tid,)).fetchone()
            if not row or row['owner']!=agent or not secrets.compare_digest(row['lease_token'] or '',token):raise QueueError(409,'Lease invalid')
            if row['status']=='completed':
                if row['completed_digest']!=digest(payload):raise QueueError(409,'Task already completed with different evidence')
                out=json.loads(row['completed_response'])
            else:
                if row['status']!='leased' or row['lease_until']<=int(self.clock()):raise QueueError(409,'Lease expired')
                count=0
                for record in rows:
                    actual,inserted=self.append_evidence(db,record)
                    count+=inserted
                    db.execute('INSERT OR IGNORE INTO task_evidence VALUES(?,?)',(tid,actual))
                out={'task_id':tid,'status':'completed','new_evidence':count,'submitted':len(rows)}
                db.execute("UPDATE tasks SET status='completed',completed_digest=?,completed_response=? WHERE id=?",(digest(payload),json.dumps(out),tid))
            self._remember(db,agent,'complete',key,payload,out)
            return out

    def evidence_page(self, data):
        exact(data,('after','limit'))
        after=data['after']
        if not isinstance(after,str) or (after and not re.fullmatch('[a-f0-9]{32}',after)):
            raise QueueError(400,'Invalid evidence cursor')
        limit=data['limit']
        if type(limit)!=int or not 1<=limit<=100: raise QueueError(400,'Page size 1-100')
        with self.connect() as db:
            rows=db.execute('SELECT e.id,e.payload,g.entity_key FROM evidence e JOIN evidence_entity g ON e.id=g.evidence_id WHERE e.id>? ORDER BY e.id LIMIT ?', (after,limit+1)).fetchall()
            return {'rows':[{'id':r['id'],'provisional_entity_key':r['entity_key'],**json.loads(r['payload'])} for r in rows[:limit]],
                    'next_after':rows[limit-1]['id'] if len(rows)>limit else None}

    def status(self):
        with self.connect() as db:
            counts={r['status']:r['n'] for r in db.execute('SELECT status,count(*) n FROM tasks GROUP BY status')}
            return {'queue':counts,'evidence_rows':db.execute('SELECT count(*) FROM evidence').fetchone()[0],
                    'provisional_name_city_groups':db.execute('SELECT count(*) FROM entities').fetchone()[0]}
