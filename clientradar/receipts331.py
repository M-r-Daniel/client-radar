"""Search receipts for explicit public company lookups. No result URL/snippet is persisted here."""
import json,re,uuid
from datetime import datetime,timezone,timedelta,date
from urllib.parse import urlsplit
from .campaigns3 import dump,utcnow
from .discovery import terms
from .agency_tasks33 import _phrase
def schema(db):
 db.execute("""CREATE TABLE IF NOT EXISTS agency331_receipt(
    id TEXT PRIMARY KEY,card TEXT NOT NULL,child TEXT UNIQUE NOT NULL,anchor TEXT NOT NULL,
    fingerprint TEXT NOT NULL,slot TEXT NOT NULL,query TEXT NOT NULL,created TEXT NOT NULL,
    completed TEXT NOT NULL DEFAULT '',returned INTEGER NOT NULL DEFAULT 0)""")
 db.execute('CREATE INDEX IF NOT EXISTS agency331_card ON agency331_receipt(card,fingerprint,created)')
def add(work,d):
 if d.get('public_company_confirmed') is not True:raise ValueError('confirm name and city are public business facts that may be sent to the search index')
 e=work.engine
 with e.lock,e.db() as db:
  c=e._one(db,d.get('id'));campaign=e._campaign(db,c['campaign_id']);r=json.loads(c['record'])
  if campaign['kind']!='agency_fit':raise ValueError('agency campaign required')
  anchor=work.anchor(r)
  if not anchor or e._blocked(db,r) or e.features.summary(db,r).get('blocked'):raise ValueError('verified public business profile without a block required')
  name=_phrase(r.get('company_name') or r.get('title'),100);city=_phrase(r.get('verified_city') or r.get('city') or campaign.get('city'),64)
  if not name or not city:raise ValueError('valid public company name and city required')
  handle=urlsplit(anchor).path.rstrip('/').split('/')[-1].lstrip('@')
  if not re.fullmatch(r'[a-zA-Z0-9_.-]{2,75}',handle):raise ValueError('unsupported public business handle')
  fp=work.fingerprint(c);now=utcnow();cut=(datetime.now(timezone.utc)-timedelta(days=7)).isoformat()
  child_ids=[]
  for slot,query in (('name',name+' '+city+' marketing agency official website'),('handle',handle+' official website web software services')):
   # Idempotent for repeated clicks and limited failures; old failures can be retried by queue controls.
   existing=db.execute('SELECT child,completed FROM agency331_receipt WHERE card=? AND fingerprint=? AND slot=? AND created>=? ORDER BY created DESC LIMIT 1',(c['id'],fp,slot,cut)).fetchone()
   if existing:
    accessible=any(p['campaign_id']==existing[0] for p in e.ram)
    if not existing[1] or d.get('refresh') is not True or accessible:
     child_ids.append(existing[0]);continue
    since=(datetime.now(timezone.utc)-timedelta(hours=24)).isoformat()
    if db.execute('SELECT COUNT(*) FROM agency331_receipt WHERE card=? AND slot=? AND created>=?',(c['id'],slot,since)).fetchone()[0]>=3:raise ValueError('daily refresh cap reached')
   child=uuid.uuid4().hex;rid=uuid.uuid4().hex;spec={k:campaign[k] for k in ('country','language','city','sector','service')}
   spec.update(kind='agency_fit',provider='web',query=query,discovery_mode='bound_lookup',parent_card=c['id'],receipt_id=rid)
   db.execute('INSERT INTO campaigns(id,spec,updated) VALUES(?,?,?)',(child,dump(spec),now))
   db.execute('INSERT INTO agency331_receipt(id,card,child,anchor,fingerprint,slot,query,created) VALUES(?,?,?,?,?,?,?,?)',(rid,c['id'],child,anchor,fp,slot,query,now))
   child_ids.append(child)
 for child in child_ids:e.search_queue.enqueue({'id':child,'pages':1})
 return {'queued':child_ids,'note':'Two public index lookups are registered. Start the queue explicitly; positives must be opened and evaluated separately.'}

def perform(spec,cursor,fields):
 from . import providers3 as p
 if cursor!=0:return p._out(status='complete')
 hits=p.v1.discover(spec['query'],limit=p.INDEX_PAGE_SIZE,provider='agent_reach',timeout=14)
 rows=[];seen=set()
 for hit in hits[:p.INDEX_PAGE_SIZE]:
  if not isinstance(hit,dict) or hit.get('provider')!='agent_reach':continue
  u=p._index_url('public_web',hit.get('url'))
  if not u or u in seen:continue
  seen.add(u);rows.append(p._row('public_web',p.hashlib.sha256(u.encode()).hexdigest(),'business',url=u,provider='agent_reach',evidence='index_pointer',transient_only=True))
 return p._out(rows,None,status='ok',note='Card-bound public lookup; results are transient and not a finding about the agency.',counts={'screened':len(hits)})
def complete(db,camp,pointer_count):
 if camp.get('discovery_mode')=='bound_lookup':
  db.execute("UPDATE agency331_receipt SET completed=?,returned=? WHERE child=? AND id=? AND completed=''",(utcnow(),pointer_count,camp['id'],camp.get('receipt_id')))
def view(db,work,c,r):
 return [{**dict(x),'pointers':[p['url'] for p in work.engine.ram if p['campaign_id']==x['child'] and p['t']>__import__('time').monotonic()-900]} for x in db.execute('SELECT id,slot,query,created,completed,returned,child FROM agency331_receipt WHERE card=? AND fingerprint=? AND anchor=? ORDER BY created,slot',(c['id'],work.fingerprint(c),work.anchor(r)))]
def pair(db,work,c,r,ids,observed):
 if not isinstance(ids,list) or len(ids)!=2 or not all(isinstance(i,str) for i in ids) or len(set(ids))!=2:return None
 known=[x for x in view(db,work,c,r) if x['id'] in ids]
 if len(known)!=2 or {x['slot'] for x in known}!={'name','handle'}:return None
 try:
  day=date.fromisoformat(observed[:10]);today=datetime.now(timezone.utc).date()
  if any(x['returned']<1 or not x['completed'] or not (0<=(today-date.fromisoformat(x['completed'][:10])).days<=7) or date.fromisoformat(x['completed'][:10])>day for x in known):return None
 except (TypeError,ValueError,KeyError):return None
 return [x['query'] for x in known]

def matched(db,work,c,r,obs):
 from .agency33 import _url
 ids=obs.get('lookup_ids',[])
 if not pair(db,work,c,r,ids,obs.get('checked_at','')):return False
 needle=_url(obs.get('source_url'))
 return bool(needle and any(_url(u)==needle for item in view(db,work,c,r) if item['id'] in ids for u in item['pointers']))
