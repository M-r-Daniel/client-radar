"""Local unified campaigns: bounded providers, citable evidence, human review. No outbound contact."""
from __future__ import annotations
import contextlib, hashlib, json, sqlite3, threading, time, uuid
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit
from .discovery import public_url

PROVIDERS = [
    {'id':'web','label':'بحث الويب العام · Agent Reach','mode':'live_search'},
    {'id':'jobs','label':'Himalayas · وظائف فقط','mode':'live_jobs'},
    {'id':'places','label':'Overture / OSM · ملف مرخّص محلي','mode':'local_import'},
    {'id':'overture_live','label':'Overture Places · bounded city-centre data','mode':'live_places'},
    {'id':'worldbank_procurement','label':'World Bank · procurement notices only','mode':'live_tenders'},
    {'id':'manual','label':'دليل علني راجعته يدوياً','mode':'manual_evidence'}]
COUNTRIES = ('IQ','SA','AE','KW','QA','BH','OM')
KINDS = ('business','project','job','tender','agency_fit')
STAGES = ('new','review','approved','rejected','blocked')
BOOL_KEYS = set(('original_verified','identity_verified','geography_verified','eligible_from_iq','accepting','deadline_time_verified','website_gap_verified','website_ownership_verified','payout_verified','city_verified','work_arrangement_verified','location_verified','identity_conflict','blocked','manual_block','do_not_contact','suppressed','opted_out','work_location_verified','employer_country_verified','applicant_eligibility_verified','eligible_countries_verified','sector_verified','profile_owner_verified','service_match_verified','suppression_verified_clear'))
TEXT_KEYS = {'source':60,'profile_url':1200,'source_id':350,'title':210,'url':1200,'excerpt':1600,'country':80,'city':100,'sector':120,'published_at':35,'checked_at':40,'checked_date':35,'kind':30,'deadline':35,'availability':35,'verified_gap':360,'website_url':1200,'verified_country':80,'verified_city':100,'verified_role':50,'work_arrangement':80,'applicant_country':50,'work_location_country':80,'employer_country':80,'eligible_country':80,'evidence':100,'website_verified_date':35,'market_scope':80,'contact_permission':35,'suppression_status':35,'expiry_date':35,'application_link':1200,'attribution_url':1200,'listed_at':35,'expiry_timestamp':40,'company_name':150,'listed_website':900,'website_status':35,'country_hint':60,'city_hint':80,'remote_scope':35,'target_service':80,'license':250,'release':80,'attribution':520,'accessed_date':35,'service':100,'gap_source_url':1200,'gap_checked_at':35,'website_gap_source_url':1200,'website_gap_checked_at':35}
def txt(v,n): return ' '.join(v.split())[:n] if isinstance(v,str) else ''
def dump(v): return json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(',',':'))
def utcnow(): return datetime.now(timezone.utc).isoformat(timespec='seconds')
def key(s): return hashlib.sha256(s.encode()).hexdigest()
def check_choice(v,options,field):
    if v not in options: raise ValueError('invalid '+field)
    return v
def checked_url(raw):
    # Preserve functional query parameters (job IDs etc.); do not normalize distinct posts to one.
    if not isinstance(raw,str) or not public_url(raw) or len(raw)>1200: return ''
    p=urlsplit(raw);return urlunsplit((p.scheme.lower(),p.netloc.lower(),p.path or '/',p.query,''))
def clean_record(raw):
    if not isinstance(raw,dict): raise ValueError('record must be an object')
    r={k:txt(raw[k],n) for k,n in TEXT_KEYS.items() if k in raw and isinstance(raw[k],str)}
    r.update({k:raw[k] for k in BOOL_KEYS if isinstance(raw.get(k),bool)})
    for name in ('eligible_countries','work_countries','work_location_countries','location_restrictions'):
        if isinstance(raw.get(name),list):r[name]=[txt(x,70) for x in raw[name][:18] if isinstance(x,str)]
    # Citation metadata required by each dataset; no arbitrary raw records or contact arrays.
    pv=raw.get('provenance')
    if isinstance(pv,dict) and len(dump(pv))<=4000:
        fields=('provider','source','source_id','dataset','datasets','sources','release','release_date','source_url','url','dataset_names','attribution_url','upstream_url','dataset_url','license','licenses','attribution','required_attribution','accessed_date','confidence','record_id')
        r['provenance']={k:pv[k] for k in fields if k in pv}
    r['url']=checked_url(r.get('url'))
    if r.get('profile_url'):
        from .social31 import normalize_profile
        _,r['profile_url']=normalize_profile(r['profile_url'])
    if not r.get('source') or not r.get('source_id') or not r.get('title'):raise ValueError('source, source_id and title required')
    for f in ('application_link','attribution_url','website_url','gap_source_url','website_gap_source_url'):
        if f in r:r[f]=checked_url(r[f])
    if not r['url'] and not r.get('provenance'): raise ValueError('valid public source URL or licensed provenance required')
    from .provider_metadata3 import normalize_provider_fields
    normalize_provider_fields(raw,r)
    return r
def aliases(r):
    a={'id:'+key(r['source'].casefold()+'|'+r['source_id'])}
    if r.get('url') and not r.get('provenance'):a.add('url:'+key(r['url']))
    from .identity3 import owner_alias
    owned=owner_alias(r)
    if owned:a.add(owned)
    return sorted(a)
class Campaigns:
    def __init__(self, path, *, search=None, verify=None, assessor=None, drafter=None, imports=None):
        self.path=Path(path); self.imports=Path(imports) if imports is not None else self.path.parent.parent/'imports'
        self.search=search; self.verify=verify; self.assessor=assessor;self.drafter=drafter
        from .extensions31 import Extensions31
        from .queue32 import SearchQueue
        from .workflow33 import AgencyWorkflow
        self.agency=AgencyWorkflow(self);self.features=Extensions31(self);self.search_queue=SearchQueue(self)
        self.lock=threading.RLock();self.run_lock=threading.Lock();self.ram=[]
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with self.db() as db:
            db.executescript("""CREATE TABLE IF NOT EXISTS campaigns(id TEXT PRIMARY KEY,spec TEXT NOT NULL,cursor INTEGER NOT NULL DEFAULT 0,status TEXT NOT NULL DEFAULT 'ready',seen INTEGER NOT NULL DEFAULT 0,note TEXT NOT NULL DEFAULT '',updated TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS cards(id TEXT PRIMARY KEY,campaign_id TEXT NOT NULL REFERENCES campaigns(id),identity TEXT NOT NULL,record TEXT NOT NULL,stage TEXT NOT NULL DEFAULT 'new',permission TEXT NOT NULL DEFAULT 'unknown',note TEXT NOT NULL DEFAULT '',draft TEXT NOT NULL DEFAULT '',updated TEXT NOT NULL, UNIQUE(campaign_id,identity));
            CREATE TABLE IF NOT EXISTS suppression(alias TEXT PRIMARY KEY);
            CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY,campaign_id TEXT,card_id TEXT,action TEXT,time TEXT,note TEXT);
            CREATE INDEX IF NOT EXISTS card_campaign ON cards(campaign_id,identity);""")
            self.features.start(db);self.search_queue.schema(db);self.agency.schema(db)
            self._propagate_holds(db)
    @contextlib.contextmanager
    def db(self):
        conn=sqlite3.connect(self.path,timeout=12);conn.row_factory=sqlite3.Row
        try:
            conn.execute('PRAGMA foreign_keys=ON')
            with conn:yield conn
        finally:conn.close()
    def create(self,data):
        query=txt(data.get('query'),220)
        if not query:raise ValueError('search phrase required')
        spec={'query':query,'kind':check_choice(data.get('kind','business'),KINDS,'track'),'country':check_choice(data.get('country','IQ'),COUNTRIES,'market'),'language':check_choice(data.get('language','ar'),('ar','ku','ckb','en'),'language'),'provider':check_choice(data.get('provider','web'),('web','jobs','places','manual','overture_live','worldbank_procurement'),'provider')}
        for f,n in (('city',65),('sector',75),('service',80)):spec[f]=txt(data.get(f),n)
        spec['service']=spec['service'] or 'website'
        if spec['provider']=='jobs' and spec['kind']!='job':raise ValueError('jobs provider only supports employment')
        if spec['provider']=='worldbank_procurement' and spec['kind']!='tender':raise ValueError('procurement source supports tenders only')
        if spec['provider']=='overture_live' and not spec.get('city'):raise ValueError('choose a supported city for bounded Places search')
        if spec['kind']=='agency_fit':
            spec['sector']='marketing agency'
            if spec['provider']=='web':spec['discovery_mode']=check_choice(data.get('discovery_mode','profile_first'),('profile_first','general'),'discovery mode')
        if spec['provider'] in ('places','overture_live') and spec['kind'] not in ('business','agency_fit'):raise ValueError('places provider only supports businesses')
        ident=uuid.uuid4().hex
        with self.lock,self.db() as db:
            db.execute('INSERT INTO campaigns(id,spec,updated) VALUES(?,?,?)',(ident,dump(spec),utcnow()))
        return {'id':ident}
    def _campaign(self,db,cid):
        if not isinstance(cid,str):raise ValueError('campaign id required')
        row=db.execute('SELECT * FROM campaigns WHERE id=?',(cid,)).fetchone()
        if row is None:raise ValueError('unknown campaign')
        return {**dict(row),**json.loads(row['spec'])}
    def _blocked(self,db,r):
        return any(db.execute('SELECT 1 FROM suppression WHERE alias=? AND alias NOT IN (SELECT alias FROM crm31_compat)',(a,)).fetchone() for a in aliases(r))
    def _propagate_holds(self,db):
        # Transitively extend persistent block aliases when verified identity links become known.
        held={x[0] for x in db.execute('SELECT alias FROM suppression')}
        if not held:return
        pending=[set(aliases(json.loads(c[0]))) for c in db.execute('SELECT record FROM cards')]
        initial=held.copy()
        while pending:
            rest=[]; expanded=False
            for keys in pending:
                if keys & held:
                    if keys-held:expanded=True
                    held.update(keys)
                else:rest.append(keys)
            if not expanded:break
            pending=rest
        db.executemany('INSERT OR IGNORE INTO suppression VALUES(?)',[(x,) for x in held-initial])
    def _assessment(self,r):
        if self.assessor:return self.assessor(r)
        from .decision3 import assess
        return assess(r)
    def _get_draft(self,r,a):
        if self.drafter:return self.drafter(r,a,approved=True)
        from .decision3 import make_draft
        return make_draft(r,a,approved=True)
    def _eval(self,db,c):
        r=json.loads(c['record']);spec=self._campaign(db,c['campaign_id'])
        r.update(target_country=spec['country'],target_city=spec['city'],target_kind=spec['kind'],target_sector=spec['sector'],service=spec['service'],language='ckb' if spec['language']=='ku' else spec['language'])
        p='blocked' if self._blocked(db,r) or c['stage']=='blocked' else c['permission']
        r.update(contact_permission=p,human_reviewed=c['stage']=='approved',suppression_status=p,suppression_verified_clear=p=='clear' and c['stage']=='approved')
        if spec['kind']=='agency_fit':
            # A target profile is not purchase intent. No draft/review route or generic sales metric may promote this track.
            return r,{'kind':'agency_fit','eligibility':'review','priority':0,'confidence':0,'reasons':[],'evidence':[],'suggestion':''},p
        a=self._assessment(r)
        # Different kinds have different review criteria, never promote one as another.
        if r.get('source') in ('overture','osm','overture_live') and r.get('provenance'):
            a={**a,'eligibility':'review','priority':0,'reasons':a['reasons']+['directory_is_discovery_only']}
        if a['kind']!=spec['kind'] and a['eligibility']=='eligible':
            a={**a,'eligibility':'review','priority':0,'reasons':a['reasons']+['wrong_campaign_track']}
        if p=='blocked' or c['stage']=='rejected':
            a={**a,'eligibility':'excluded','priority':0,'reasons':a['reasons']+['manual_hold']}
        return r,a,p
    def _one(self,db,cid):
        if not isinstance(cid,str):raise ValueError('card id required')
        c=db.execute('SELECT * FROM cards WHERE id=?',(cid,)).fetchone()
        if not c:raise ValueError('unknown card')
        return c
    def _upsert(self,db,camp,raw):
        r=clean_record(raw);identity=key(r['source'].casefold()+'|'+r['source_id']);keys=aliases(r)
        explicit_block=r.get('contact_permission') in ('blocked','denied','do_not_contact','suppressed') or r.get('suppression_status') in ('blocked','denied','do_not_contact','suppressed','opted_out') or any(r.get(k) is True for k in ('identity_conflict','blocked','manual_block','do_not_contact','suppressed','opted_out'))
        # An import cannot clear history or grant permission; human approval is always separate.
        r.pop('contact_permission',None);r.pop('suppression_status',None);r.pop('suppression_verified_clear',None)
        if explicit_block or self._blocked(db,r):
            db.executemany('DELETE FROM crm31_compat WHERE alias=?',[(a,) for a in keys])
            db.executemany('INSERT OR IGNORE INTO suppression VALUES(?)',[(a,) for a in keys])
        prior=db.execute('SELECT * FROM cards WHERE campaign_id=? AND identity=?',(camp['id'],identity)).fetchone()
        if prior is None and r.get('url') and not r.get('provenance'):
            # Catch two source IDs for one actual public posting without equating two distinct paths.
            prior=db.execute("SELECT * FROM cards WHERE campaign_id=? AND json_extract(record,'$.url')=? AND json_extract(record,'$.provenance') IS NULL",(camp['id'],r['url'])).fetchone()
        if camp['kind']=='agency_fit':
            if prior is not None:self.agency.remember_source(db,json.loads(prior['record']))
            if prior is None or json.loads(prior['record'])['source_id']==r['source_id']:self.agency.remember_source(db,r)
        if prior is not None:
            old=json.loads(prior['record'])
            if old==r:return 'unchanged'
            # Never change ownership identifiers of a stored card on a fuzzy URL collision.
            if old['source_id']!=r['source_id'] or old['source']!=r['source']:
                return 'duplicate'
            stage=prior['stage'] if prior['stage'] in ('blocked','rejected') else 'review'
            db.execute("UPDATE cards SET record=?,stage=?,draft='',permission=CASE WHEN permission='blocked' THEN 'blocked' ELSE 'unknown' END,updated=? WHERE id=?",(dump(r),stage,utcnow(),prior['id']))
            return 'updated'
        db.execute("INSERT INTO cards(id,campaign_id,identity,record,updated) VALUES(?,?,?,?,?)",(uuid.uuid4().hex,camp['id'],identity,dump(r),utcnow()))
        return 'inserted'
    def import_records(self,data):
        rows=data.get('records')
        if not isinstance(rows,list) or not 1<=len(rows)<=50:raise ValueError('supply 1–50 public records')
        counts={}
        with self.lock,self.db() as db:
            camp=self._campaign(db,data.get('id'))
            for row in rows:
                if not isinstance(row,dict) or row.get('transient_only') or row.get('evidence')=='index_pointer':raise ValueError('pointer is not a public original')
                outcome=self._upsert(db,camp,row);counts[outcome]=counts.get(outcome,0)+1
            self.features.sync(db)
            db.execute("INSERT INTO audit(campaign_id,action,time,note) VALUES(?,?,?,?)",(camp['id'],'manual_import',utcnow(),dump(counts)))
        return {'counts':counts}
    def run(self,data,*,places=False):
        return self.search_queue.step(data,places=places)
    def _run_step(self,data,*,places=False):
        if not self.run_lock.acquire(blocking=False):raise ValueError('another search batch is running; retry after completion')
        try:
            with self.db() as db:camp=self._campaign(db,data.get('id'))
            spec=json.loads(camp['spec']);pos=camp['cursor']
            if camp['status']=='complete':return {'status':'complete','seen':0,'note':'Search complete; repeated click made no further request.'}
            if places:
                if spec['provider']!='places':raise ValueError('select a places campaign')
                name=data.get('filename')
                if not isinstance(name,str) or len(name)>150 or name!=Path(name).name or any(x in name for x in (':','/','\\','..')):raise ValueError('supply a filename inside imports')
                if data.get('licensed') is not True:raise ValueError('licensed public extract confirmation required')
                provider=check_choice(data.get('provider'),('overture','osm'),'place source')
                binding=[provider,name,txt(data.get('release'),100),txt(data.get('accessed_date'),20)]
                if spec.get('extract') and binding!=spec['extract']:raise ValueError('start a new campaign to change extract')
                spec['extract']=binding
            elif spec['provider']=='manual':raise ValueError('manual source: use public evidence import')
            elif spec['provider']=='places' and not spec.get('extract'):raise ValueError('provide the licensed extract to import first')
            runner=self.search;verifier=self.verify
            if runner is None and spec['provider']=='worldbank_procurement':
                from .intent32 import search_source as runner
            if runner is None and spec['provider']=='overture_live':
                from .business32 import search_source as runner
            if runner is None:
                from .providers3 import search_source,verify_pointer
                runner=search_source;verifier=verify_pointer
            requested=dict(spec)
            if requested['kind']=='agency_fit':requested['kind']='business'
            if spec['provider']=='places':
                provider,name,rel,access=spec['extract'];requested.update(extract_root=self.imports,extract_filename=name,extract_release=rel,extract_accessed_date=access,public_licensed_extract=True)
            else:provider={'web':'agent_reach','jobs':'himalayas','overture_live':'overture_live','worldbank_procurement':'worldbank_procurement'}[spec['provider']]
            result=runner(provider,requested,cursor=pos)
            if not isinstance(result,dict) or not isinstance(result.get('rows'),list):raise ValueError('invalid source response')
            rows=result['rows'][:50];durable=[];pointers=[]
            for r in rows:
                if not isinstance(r,dict):continue
                if r.get('transient_only'):
                    url=checked_url(r.get('url'))
                    if url:pointers.append({'id':key(camp['id']+url),'campaign_id':camp['id'],'url':url,'title':urlsplit(url).hostname,'t':time.monotonic()})
                else:durable.append(r)
            if pointers and verifier is not None and spec.get('discovery_mode') not in ('profile_first','bound_lookup'):
                # One attempt per step. Metadata from the index is NEVER retained.
                candidates=[r for r in rows if r.get('transient_only') and checked_url(r.get('url'))]
                if not self.verify:
                    import sources as allowed_transport
                    allowed=allowed_transport._configured_hosts()
                    candidates=[r for r in candidates if urlsplit(r['url']).hostname in allowed]
                found=verifier(candidates[0]) if candidates else None
                if found and not found.get('transient_only') and found.get('title'):durable.append(found)
            counts={};provider_status=str(result.get('status') or 'unavailable')
            next_pos=result.get('next_cursor')
            status=('complete' if next_pos is None else 'ready') if provider_status in ('ok','complete') else provider_status
            note=txt(result.get('note'),450)
            source_counts=result.get('counts') or {}
            if provider=='overture_live' and type(source_counts.get('matches')) is int:
                note+=f" Window: {source_counts['matches']} matching directory records before a {source_counts.get('cap',100)}-record cap. This is not a per-page total."

            with self.lock,self.db() as db:
                # If another app instance advanced this campaign during I/O, never regress its cursor.
                curr=self._campaign(db,camp['id'])
                if curr['cursor']!=pos or curr['status']=='complete':return {'status':curr['status'],'note':'another instance completed this batch'}
                if camp.get('discovery_mode')=='bound_lookup' and provider_status in ('ok','complete'):
                    from .receipts331 import complete
                    complete(db,camp,len(pointers))
                for row in durable:
                    outcome=self._upsert(db,camp,row);counts[outcome]=counts.get(outcome,0)+1
                self.features.sync(db)
                db.execute('UPDATE campaigns SET cursor=?,spec=?,status=?,seen=seen+?,note=?,updated=? WHERE id=?',(next_pos if type(next_pos)==int else pos,dump(spec),status,len(rows),note,utcnow(),camp['id']))
                db.execute('INSERT INTO audit(campaign_id,action,time,note) VALUES(?,?,?,?)',(camp['id'],'run',utcnow(),dump({'status':status,'pointers':len(pointers),'counts':counts})))
                self.ram=[p for p in self.ram if p['t']>time.monotonic()-900]
                ids={p['id'] for p in self.ram}
                self.ram=(self.ram+[p for p in pointers if p['id'] not in ids])[-100:]
            return {'status':status,'seen':len(rows),'pointers':len(pointers),'counts':counts,'note':note,'retry_after':result.get('retry_after',0),'retryable':result.get('retryable') is True,'source_screened':(result.get('counts') or {}).get('screened')}
        finally:self.run_lock.release()
    def review(self,data):
        stage=check_choice(data.get('stage'),STAGES,'stage');permission=check_choice(data.get('contact_permission','unknown'),('clear','blocked','unknown'),'permission')
        note=txt(data.get('note'),650)
        if (stage in ('approved','rejected','blocked') or permission!='unknown') and not note:raise ValueError('review note required')
        with self.lock,self.db() as db:
            c=self._one(db,data.get('id'));r=json.loads(c['record']);old=dict(r)
            if self._campaign(db,c['campaign_id'])['kind']=='agency_fit' and (stage=='approved' or permission=='clear'):raise ValueError('agency fit is research only; no contact approval')
            if (self._blocked(db,r) or c['permission']=='blocked' or c['stage']=='blocked') and stage!='blocked':raise ValueError('blocked identity cannot be promoted')
            if permission=='blocked' or stage=='blocked':
                db.executemany('DELETE FROM crm31_compat WHERE alias=?',[(x,) for x in aliases(r)])
                stage='blocked';permission='blocked';db.executemany('INSERT OR IGNORE INTO suppression VALUES(?)',[(x,) for x in aliases(r)])
            allowed_review=set('url excerpt published_at country city sector availability deadline checked_date checked_at verified_gap verified_role work_arrangement remote_scope website_url website_verified_date gap_source_url gap_checked_at website_gap_source_url website_gap_checked_at verified_country verified_city employer_country work_location_country'.split())|BOOL_KEYS
            evidence_edit=False
            for field in allowed_review:
                if field not in data:continue
                v=data[field]
                if field in BOOL_KEYS:
                    if v is None and field=='eligible_from_iq':
                        evidence_edit=evidence_edit or field in r;r.pop(field,None);continue
                    if type(v)!=bool:raise ValueError('invalid verification checkbox')
                else:v=txt(v,TEXT_KEYS[field])
                if field in ('url','website_url','gap_source_url','website_gap_source_url') and v:
                    v=checked_url(v)
                    if not v:raise ValueError('invalid public evidence URL')
                if field=='url' and v!=r.get('url'):raise ValueError('new original URL requires a new cited record')
                if r.get(field)!=v:r[field]=v;evidence_edit=True
            if 'work_countries' in data:
                values=data['work_countries']
                if not isinstance(values,list) or len(values)>30 or not all(isinstance(x,str) and len(x)==2 and x.isupper() for x in values):raise ValueError('work countries require ISO codes')
                evidence_edit=evidence_edit or r.get('work_countries')!=values;r['work_countries']=values
            if evidence_edit and not note:raise ValueError('note required for changed evidence')
            if permission=='clear' and data.get('suppression_verified_clear') is not True:raise ValueError('explicit confirmation of checked contact history required')
            if stage=='approved' and (not note or any(r.get(k) is not True for k in ('original_verified','identity_verified','geography_verified'))):
                raise ValueError('confirm the original, identity, and market before approval')
            r.pop('suppression_verified_clear',None)
            r=clean_record(r)
            if r.get('source') in ('overture','osm','overture_live') and r.get('provenance') and stage=='approved':raise ValueError('a dataset row alone is not original business evidence; import an independently verified company record')
            if stage=='approved' and self.features.summary(db,r)['hold_draft']:raise ValueError('previous contact or possible duplicate requires resolution; no approval')
            preview=dict(c);preview.update(record=dump(r),permission=permission,stage=stage)
            _,a,_=self._eval(db,preview)
            if stage=='approved' and a.get('eligibility')!='eligible':raise ValueError('evidence not eligible: '+', '.join(a.get('reasons',[])[:5]))
            if self._campaign(db,c['campaign_id'])['kind']=='agency_fit':self.agency.remember_source(db,old);self.agency.remember_source(db,r)
            db.execute("UPDATE cards SET record=?,stage=?,permission=?,note=?,draft='',updated=? WHERE id=?",(dump(r),stage,permission,note,utcnow(),c['id']))
            self._propagate_holds(db)
            if stage in ('approved','review') and note and r.get('original_verified') is True:self.features.track(db,r,'researched',note)
            db.execute('INSERT INTO audit(campaign_id,card_id,action,time,note) VALUES(?,?,?,?,?)',(c['campaign_id'],c['id'],'review:'+stage,utcnow(),note))
        return {'stage':stage,'contact_permission':permission}
    def draft(self,data):
        with self.lock,self.db() as db:
            c=self._one(db,data.get('id'));r,a,p=self._eval(db,c)
            if self.features.summary(db,r)['hold_draft']:raise ValueError('history prevents a duplicate draft')
            if c['stage']!='approved' or p!='clear' or a['eligibility']!='eligible':raise ValueError('human approval, eligible current evidence and clear contact history required')
            draft=self._get_draft(r,a)
            if not isinstance(draft,str) or not draft:raise ValueError('no draft available for this evidence or track')
            db.execute('UPDATE cards SET draft=?,updated=? WHERE id=?',(draft,utcnow(),c['id']))
            self.features.track(db,r,'drafted','Local draft prepared by the operator; no message sent.')
            return {'draft':draft,'sent':False}
    def site_audit(self,data):
        from .research import audit_public_site,research_fit
        if data.get('public_snapshot') is not True or data.get('ownership_verified') is not True:raise ValueError('confirm public snapshot permission and verified ownership')
        url=checked_url(data.get('url'));html=data.get('html');checked=txt(data.get('checked_date'),35)
        if not url or not isinstance(html,str) or not 1<=len(html)<=65536:raise ValueError('public URL and bounded HTML required')
        with self.lock,self.db() as db:
            c=self._one(db,data.get('id'));r=json.loads(c['record'])
            if self._blocked(db,r) or c['stage'] in ('blocked','rejected'):raise ValueError('held card may not be promoted')
            if self._campaign(db,c['campaign_id'])['kind']!='business':raise ValueError('business campaign required')
            owned=r.get('website_url') or (r.get('url') if not r.get('provenance') else None)
            if not owned or r.get('identity_verified') is not True or r.get('provenance'):return {'binding':'unlinked','gaps':[],'updated':False}
            snapshot={'url':url,'public_snapshot':True,'status_code':200,'checked_date':checked,'html':html}
            audit=audit_public_site(snapshot)
            lead={'provider':'reviewed_manual','source_id':key(r['source']+'|'+r['source_id']),'sector':r.get('sector'),'verified_country':r.get('country'),'website_url':owned,'website_ownership_verified':True,'website_verified_date':checked}
            fit=research_fit(lead,audit)
            gaps=fit.get('observed_gaps') or []
            if fit.get('source_binding')!='verified' or not gaps:return {'binding':fit.get('source_binding','unlinked'),'gaps':gaps,'updated':False}
            r.update(website_gap_verified=True,verified_gap='; '.join(gaps)[:350],gap_source_url=url,gap_checked_at=checked,website_url=owned,website_ownership_verified=True,website_verified_date=checked)
            # Do not retain captured HTML or approve outreach. New evidence revokes any old approval.
            db.execute("UPDATE cards SET record=?,stage='review',permission='unknown',draft='',updated=? WHERE id=?",(dump(r),utcnow(),c['id']))
            self._propagate_holds(db)
            db.execute('INSERT INTO audit(campaign_id,card_id,action,time,note) VALUES(?,?,?,?,?)',(c['campaign_id'],c['id'],'bound_site_audit',utcnow(),'; '.join(gaps)[:350]))
            return {'binding':'verified','gaps':gaps,'updated':True}
    def state(self):
        with self.lock,self.db() as db:
            # Remove expired third-party jobs and keep no excerpts in audit.
            db.execute("DELETE FROM cards WHERE json_extract(record,'$.source')='himalayas' AND ((json_extract(record,'$.expiry_timestamp') IS NOT NULL AND json_extract(record,'$.expiry_timestamp')<=?) OR (json_extract(record,'$.expiry_timestamp') IS NULL AND json_extract(record,'$.expiry_date')<=?))",(utcnow(),datetime.now(timezone.utc).date().isoformat()))
            camps=[{k:v for k,v in self._campaign(db,c['id']).items() if k!='spec'} for c in db.execute('SELECT id FROM campaigns ORDER BY updated DESC')]
            camps=[c for c in camps if not c.get('parent_card')]
            cards=[]
            for c in db.execute('SELECT * FROM cards ORDER BY updated DESC'):
                r,a,p=self._eval(db,c);draft=''
                h=self.features.summary(db,r);social=self.features.social_view(db,c['id'],r)
                if c['draft'] and not h['hold_draft'] and c['stage']=='approved' and p=='clear' and a['eligibility']=='eligible':
                    current=self._get_draft(r,a)
                    if current==c['draft']:draft=current
                detail=self.agency.view(db,c,r,h) if r['target_kind']=='agency_fit' else None
                if detail and detail['status']=='excluded':a={**a,'eligibility':'excluded'}
                cards.append({'id':c['id'],'campaign_id':c['campaign_id'],'stage':c['stage'] if p!='blocked' else 'blocked','record':r,'assessment':a,'contact_permission':p,'review_note':c['note'],'draft':draft,'history':h,'social':social,**({'agency':detail} if detail else {})})
            for camp in camps:
                if camp['kind']=='agency_fit':
                    subset=[c['agency']['status'] for c in cards if c['campaign_id']==camp['id'] and c.get('agency')]
                    camp['agency_counts']={s:subset.count(s) for s in ('qualified','pending','excluded')}
            # Matches across campaigns: discovery in another run is not human contact.
            campaign_index={}
            for card in cards:
                for alias in aliases(card['record']):campaign_index.setdefault(alias,set()).add(card['campaign_id'])
            for card in cards:
                matches=set()
                for alias in aliases(card['record']):matches.update(campaign_index.get(alias,()))
                matches.discard(card['campaign_id']);card['history']['other_campaigns_seen']=len(matches)
            cards.sort(key=lambda c:(c['assessment']['eligibility']=='eligible',c['assessment']['priority']),reverse=True)
            self.ram=[p for p in self.ram if p['t']>time.monotonic()-900]
            queue=self.search_queue.snapshot(db)
            # Pipeline counters are observables, never a precision estimate. Attribute human
            # imports to their evidence source, not automatically to a live campaign connector.
            outcomes={}
            for card in cards:
                r=card['record'];a=card['assessment']
                name=r.get('source') or 'unattributed'
                out=outcomes.setdefault(name,{'source':name,'cards':0,'held_or_unknown':0,'evidence_eligible':0,'human_approved':0,'actionable_buyers':0,'excluded':0})
                out['cards']+=1
                eligible=a.get('eligibility')=='eligible'
                ready=eligible and card['stage']=='approved' and card['contact_permission']=='clear' and not card['history']['hold_draft']
                out['evidence_eligible']+=int(eligible)
                out['human_approved']+=int(eligible and card['stage']=='approved')
                out['actionable_buyers']+=int(ready and a.get('kind') in ('business','project'))
                out['excluded']+=int(a.get('eligibility')=='excluded')
                out['held_or_unknown']+=int(a.get('eligibility')=='review' or card['history']['hold_draft'])
            queue['outcomes']=list(outcomes.values())
            return {'version':'3.4','release':'3.4.0','queue':queue,'campaigns':camps,'cards':cards,'providers':PROVIDERS,'pointers':[{k:v for k,v in p.items() if k!='t'} for p in self.ram]}
