"""Persistent bounded local search queue. Startup NEVER runs the queue."""
from __future__ import annotations
from datetime import datetime,timezone
import math,threading,time,uuid
def stamp(ts):
    if not ts:return None
    try:return datetime.fromtimestamp(ts,timezone.utc).isoformat(timespec='seconds')
    except (ValueError,OverflowError,OSError):return None
def nint(x):return x if type(x)==int and x>=0 else 0
class SearchQueue:
    def __init__(self,engine,clock=None,min_intervals=None):
        self.e=engine;self.clock=clock or time.time
        self.spacing=min_intervals if min_intervals is not None else ({} if engine.search else {'web':12,'jobs':3,'worldbank_procurement':6,'wikidata':10,'osm':30,'overture_live':15})
        self.enforce_network_budget=engine.search is None
        self.guard=threading.Lock();self.worker=None;self.stop_event=threading.Event()
    def schema(self,db):
        for sql in (
        'CREATE TABLE IF NOT EXISTS search32_queue(cid TEXT PRIMARY KEY REFERENCES campaigns(id),provider TEXT NOT NULL,status TEXT NOT NULL,pages INTEGER NOT NULL,failures INTEGER NOT NULL,due REAL NOT NULL,updated REAL NOT NULL,claimed_cursor INTEGER,lease REAL NOT NULL DEFAULT 0)',
        'CREATE TABLE IF NOT EXISTS search32_gate(provider TEXT PRIMARY KEY,not_before REAL NOT NULL,token TEXT NOT NULL,lease REAL NOT NULL)',
        'CREATE TABLE IF NOT EXISTS search32_run(id INTEGER PRIMARY KEY,cid TEXT NOT NULL,provider TEXT NOT NULL,started REAL NOT NULL,elapsed_ms INTEGER NOT NULL,status TEXT NOT NULL,seen INTEGER NOT NULL,pointers INTEGER NOT NULL,inserted INTEGER NOT NULL,updated INTEGER NOT NULL,duplicates INTEGER NOT NULL,attempted INTEGER NOT NULL,note TEXT NOT NULL,screened INTEGER)',
        'CREATE INDEX IF NOT EXISTS idx_search32_due ON search32_queue(status,due,updated)',
        'CREATE INDEX IF NOT EXISTS idx_search32_stats ON search32_run(provider,started)'):db.execute(sql)
    def _camp(self,db,cid):return self.e._campaign(db,cid)
    def enqueue(self,d):
        pages=d.get('pages',1)
        if type(pages)!=int or not 1<=pages<=4:raise ValueError('select 1–4 batches, not an unlimited search')
        now=self.clock()
        with self.e.lock,self.e.db() as db:
            db.execute('BEGIN IMMEDIATE');c=self._camp(db,d.get('id'));p=c['provider']
            if p=='manual' or (p=='places' and not c.get('extract')):raise ValueError('only enabled sources and previously bound licensed imports can be queued')
            if c['status']=='complete':return {'status':'complete','note':'campaign exhausted'}
            prev=db.execute('SELECT status,pages,due FROM search32_queue WHERE cid=?',(c['id'],)).fetchone()
            if prev and prev['status'] in ('queued','waiting','running'):return {'status':prev['status'],'pages':prev['pages'],'next_at':stamp(prev['due']),'existing':True}
            db.execute('INSERT OR REPLACE INTO search32_queue(cid,provider,status,pages,failures,due,updated,lease) VALUES(?,?,?,?,?,?,?,0)',(c['id'],p,'queued',pages,0,now,now))
            return {'status':'queued','pages':pages}
    def cancel(self,d):
        with self.e.lock,self.e.db() as db:
            c=self._camp(db,d.get('id'))
            db.execute("UPDATE search32_queue SET status='cancelled',updated=? WHERE cid=?",(self.clock(),c['id']))
            return {'status':'cancelled','note':'an already issued read may finish; no further batch will start'}
    def _recover(self,db,now):
        db.execute("UPDATE search32_run SET status='interrupted',note='Process stopped before outcome was recorded' WHERE status='running' AND started<=?",(now-180,))
        for j in db.execute("SELECT * FROM search32_queue WHERE status='running' AND lease<=?",(now,)).fetchall():
            c=self._camp(db,j['cid'])
            advanced=(c['status']=='complete' or c['cursor']!=j['claimed_cursor'])
            left=max(0,j['pages']-(1 if advanced else 0));fail=j['failures'] if advanced else j['failures']+1
            status='complete' if c['status']=='complete' or left==0 else 'failed' if fail>=3 else 'queued'
            db.execute('UPDATE search32_queue SET status=?,pages=?,failures=?,due=?,updated=?,lease=0 WHERE cid=?',(status,left,fail,now,now,j['cid']))
    def _reserve(self,db,cid,queued,now):
        db.execute('BEGIN IMMEDIATE');self._recover(db,now)
        if queued:
            rows=db.execute("SELECT q.*,g.not_before AS gate_due,g.lease AS gate_lease FROM search32_queue q LEFT JOIN search32_gate g ON g.provider=q.provider WHERE q.status IN ('queued','waiting') ORDER BY q.updated,q.cid").fetchall()
            ready=[j for j in rows if max(j['due'],j['gate_due'] or 0,j['gate_lease'] or 0)<=now]
            if not ready:
                waits=[max(j['due'],j['gate_due'] or 0,j['gate_lease'] or 0) for j in rows]
                waits.extend(j['lease'] for j in db.execute("SELECT lease FROM search32_queue WHERE status='running' AND lease>?",(now,)))
                due=min(waits,default=None)
                return {'status':'waiting' if due is not None else 'idle','next_at':stamp(due),'retry_after':max(1,math.ceil(due-now)) if due else 0,'attempted':False}
            cid=ready[0]['cid']
        c=self._camp(db,cid);p=c['provider']
        if c['status']=='complete':
            if queued:db.execute("UPDATE search32_queue SET status='complete',pages=0 WHERE cid=?",(cid,))
            return {'status':'complete','seen':0,'note':'source already exhausted','attempted':False}
        if not queued and db.execute("SELECT 1 FROM search32_queue WHERE cid=? AND status IN ('queued','running','waiting')",(cid,)).fetchone():
            return {'status':'queued','note':'use queue progress or cancel this queued campaign','attempted':False}
        g=db.execute('SELECT * FROM search32_gate WHERE provider=?',(p,)).fetchone()
        due=max(g['lease'],g['not_before']) if g else 0
        if due>now:return {'status':'waiting','note':'provider cooldown; no request issued','next_at':stamp(due),'retry_after':math.ceil(due-now),'attempted':False}
        if self.enforce_network_budget and p=='web':
            start=int(now//86400)*86400
            used=db.execute('SELECT count(*) FROM search32_run WHERE provider=? AND started>=? AND started<?',(p,start,start+86400)).fetchone()[0]
            if used>=12:
                until=start+86400
                db.execute('INSERT OR REPLACE INTO search32_gate VALUES(?,?,?,0)',(p,until,''))
                if queued:db.execute("UPDATE search32_queue SET status='waiting',due=? WHERE cid=?",(until,cid))
                return {'status':'waiting','attempted':False,'next_at':stamp(until),'retry_after':max(1,math.ceil(until-now)),'note':'local daily web search cap reached'}
        token=uuid.uuid4().hex;lease=now+180
        db.execute('INSERT OR REPLACE INTO search32_gate VALUES(?,?,?,?)',(p,now+self.spacing.get(p,0),token,lease))
        if queued:db.execute("UPDATE search32_queue SET status='running',claimed_cursor=?,lease=?,updated=? WHERE cid=?",(c['cursor'],lease,now,cid))
        rid=db.execute("INSERT INTO search32_run(cid,provider,started,elapsed_ms,status,seen,pointers,inserted,updated,duplicates,attempted,note) VALUES(?,?,?,0,'running',0,0,0,0,0,1,'')",(cid,p,now)).lastrowid
        return cid,p,token,rid
    def step(self,d=None,*,queued=False,places=False):
        d={} if d is None else d
        with self.guard:
            now=self.clock()
            with self.e.lock,self.e.db() as db:reserved=self._reserve(db,d.get('id'),queued,now)
            if isinstance(reserved,dict):return reserved
            cid,p,token,rid=reserved
            before=time.monotonic();err=None
            try:res=self.e._run_step({**d,'id':cid},places=places)
            except (ValueError,TypeError,KeyError) as ex:
                err=ex;res={'status':'invalid','note':str(ex)[:250]}
            except (OSError,RuntimeError) as ex:
                res={'status':'unavailable','note':'source unavailable; no other provider substituted'}
            elapsed=max(0,round((time.monotonic()-before)*1000));after=self.clock()
            st=res.get('status','invalid');counts=res.get('counts',{});retry=nint(res.get('retry_after'));note=str(res.get('note',''))[:390]
            retry=max(2,retry or 30) if st=='rate_limited' else 30 if st=='unavailable' and res.get('retryable') is True else 0
            successes=('ready','complete');uncertain=('rate_limited','unavailable') if res.get('retryable') is True else ('rate_limited',)
            with self.e.lock,self.e.db() as db:
                db.execute('BEGIN IMMEDIATE')
                gate=db.execute('SELECT * FROM search32_gate WHERE provider=?',(p,)).fetchone()
                if not gate or gate['token']!=token:return {'status':'interrupted','attempted':True,'note':'lease expired; use current campaign state'}
                j=db.execute('SELECT * FROM search32_queue WHERE cid=?',(cid,)).fetchone() if queued else None
                fail=(j['failures'] if j else 0)+(st in uncertain);due=max(gate['not_before'],after+retry)
                db.execute("UPDATE search32_gate SET token='',lease=0,not_before=? WHERE provider=?",(due,p))
                db.execute('UPDATE search32_run SET elapsed_ms=?,status=?,seen=?,pointers=?,inserted=?,updated=?,duplicates=?,note=?,screened=? WHERE id=?',(elapsed,st,nint(res.get('seen')),nint(res.get('pointers')),nint(counts.get('inserted')),nint(counts.get('updated')),nint(counts.get('unchanged'))+nint(counts.get('duplicate')),note,(res['source_screened'] if type(res.get('source_screened')) is int and res['source_screened']>=0 else None),rid))
                if j and j['status']=='running':
                    left=max(0,j['pages']-(st in successes))
                    js=('complete' if st=='complete' or left==0 else 'queued') if st in successes else ('waiting' if fail<3 else 'failed') if st in uncertain else 'failed'
                    db.execute('UPDATE search32_queue SET status=?,pages=?,failures=?,due=?,updated=?,lease=0 WHERE cid=?',(js,left,fail if st not in successes else 0,due,after,cid))
            if err is not None and not queued:raise err
            return {**res,'campaign_id':cid,'provider':p,'elapsed_ms':elapsed,'next_at':stamp(due) if due>after else None,'retry_after':max(0,math.ceil(due-after)),'attempted':True}
    def start(self,d):
        budget=d.get('max_steps',4);seconds=d.get('max_seconds',90)
        if type(budget)!=int or not 1<=budget<=6 or type(seconds)!=int or not 1<=seconds<=180:raise ValueError('session bounds: 1–6 reads, 1–180 seconds')
        with self.e.lock:
            if self.worker is not None and self.worker.is_alive():return {'status':'already_running'}
            self.stop_event.clear()
            def work():
                until=time.monotonic()+seconds;used=0
                while used<budget and time.monotonic()<until and not self.stop_event.is_set():
                    try:res=self.step(queued=True)
                    except Exception:break
                    if res.get('attempted'):used+=1
                    if res['status']=='idle':break
                    delay=res.get('retry_after',0) if res.get('status')=='waiting' and not res.get('attempted') else 0
                    if delay:self.stop_event.wait(max(0,min(delay,until-time.monotonic())))
            self.worker=threading.Thread(target=work,name='ClientRadar-manual-search-session',daemon=True);self.worker.start()
            return {'status':'started','max_steps':budget,'max_seconds':seconds}
    def pause(self,d):
        self.stop_event.set();return {'status':'paused','note':'an in-flight request may finish'}
    def snapshot(self,db):
        rows=[]
        for j in db.execute('SELECT q.*,g.not_before AS cooldown FROM search32_queue q LEFT JOIN search32_gate g ON g.provider=q.provider ORDER BY updated DESC LIMIT 200'):
            rows.append({'campaign_id':j['cid'],'provider':j['provider'],'status':j['status'],'pages_left':j['pages'],'failures':j['failures'],'next_at':stamp(max(j['due'],j['cooldown'] or 0)),'updated_at':stamp(j['updated'])})
        stats=[dict(r) for r in db.execute('SELECT provider,count(*) AS batches,sum(elapsed_ms) AS elapsed_ms,sum(screened) AS source_screened,count(screened) AS screened_batches,sum(seen) AS retrieved,sum(pointers) AS transient_pointers,sum(inserted) AS inserted,sum(updated) AS refreshed,sum(duplicates) AS duplicates,sum(CASE WHEN status="rate_limited" THEN 1 ELSE 0 END) AS rate_limited,sum(CASE WHEN status IN ("invalid","unsupported","unavailable","needs_config") THEN 1 ELSE 0 END) AS failed FROM search32_run GROUP BY provider')]
        gates={r['provider']:stamp(max(r['not_before'],r['lease'])) for r in db.execute('SELECT * FROM search32_gate') if max(r['not_before'],r['lease'])>self.clock()}
        recent=[{**dict(r),'started':stamp(r['started'])} for r in db.execute('SELECT cid AS campaign_id,provider,started,elapsed_ms,status,seen,pointers,inserted,updated,duplicates,note FROM search32_run ORDER BY id DESC LIMIT 20')]
        return {'jobs':rows,'worker_active':bool(self.worker and self.worker.is_alive() and not self.stop_event.is_set()),'cooldowns':gates,'runs':stats,'recent':recent}
