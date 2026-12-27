"""Isolated, locally attested campaign evidence. No network, discovery or contact privileges."""
from __future__ import annotations
import json,hashlib
from .campaigns3 import checked_url, dump, txt, utcnow
from .social31 import normalize_profile

def profile_id(value):
    if not value:return ''
    try:return normalize_profile(value)[1]
    except (ValueError,TypeError):return ''

def tag(value):
    return ' '.join((value or '').casefold().split()) if isinstance(value,str) else ''

class AgencyWorkflow:
    def __init__(self,engine):self.engine=engine

    @staticmethod
    def schema(db):
        from .receipts331 import schema as receipt_schema
        receipt_schema(db)
        db.executescript("""CREATE TABLE IF NOT EXISTS agency33_reviews(
            seq INTEGER PRIMARY KEY,card_id TEXT NOT NULL REFERENCES cards(id) ON DELETE CASCADE,
            created TEXT NOT NULL,note TEXT NOT NULL,owner_name TEXT NOT NULL,anchor TEXT NOT NULL,
            observations TEXT NOT NULL,prior_positive INTEGER NOT NULL DEFAULT 0);
            CREATE INDEX IF NOT EXISTS agency33_card ON agency33_reviews(card_id,seq DESC);
            CREATE INDEX IF NOT EXISTS agency33_prior ON agency33_reviews(anchor,prior_positive);""")
        db.execute('CREATE TABLE IF NOT EXISTS agency33_known(subject TEXT NOT NULL,signal TEXT NOT NULL,value TEXT NOT NULL,day TEXT NOT NULL,PRIMARY KEY(subject,signal,value,day))')
        columns={row[1] for row in db.execute('PRAGMA table_info(agency33_reviews)')}
        if 'record_fingerprint' not in columns:db.execute("ALTER TABLE agency33_reviews ADD COLUMN record_fingerprint TEXT NOT NULL DEFAULT ''")
        if 'hint_checks' not in columns:db.execute("ALTER TABLE agency33_reviews ADD COLUMN hint_checks TEXT NOT NULL DEFAULT '[]'")

    @staticmethod
    def anchor(r):
        # An opaque dataset/aggregator URL alone never binds a company social profile.
        from_url=profile_id(r.get('url')) if not r.get('provenance') else ''
        other=profile_id(r.get('profile_url')) if r.get('identity_verified') is True and r.get('profile_owner_verified') is True else ''
        if other and from_url and other!=from_url:return ''
        return other or from_url

    @staticmethod
    def subjects(r):
        tokens={'record:'+hashlib.sha256((r['source'].casefold()+'|'+r['source_id']).encode()).hexdigest()}
        anchor=AgencyWorkflow.anchor(r)
        if anchor:tokens.add('profile:'+anchor)
        return tuple(sorted(tokens))

    def remember_source(self,db,r):
        from .agency33 import advertises_web_services
        from .prospect331 import software_signal
        if r.get('provenance') or r.get('identity_verified') is not True:return
        facts=[]
        u=r.get('website_url')
        if u and r.get('website_ownership_verified') is True and not _shared(u) and not profile_id(u):
            facts.append(('owned_site',u,r.get('website_verified_date') or ''))
        if self.anchor(r) and r.get('original_verified') is True and (advertises_web_services(r.get('excerpt') or '') or software_signal(r.get('excerpt') or '')=='offer'):
            facts.append(('web_service',r.get('url') or self.anchor(r),r.get('checked_at') or r.get('checked_date') or ''))
        for f in facts:
            for subject in self.subjects(r):
                db.execute('INSERT OR IGNORE INTO agency33_known VALUES(?,?,?,?)',(subject,*f))

    def source_facts(self,db,r):
        keys=self.subjects(r);place=','.join('?' for _ in keys)
        return [dict(x) for x in db.execute('SELECT DISTINCT signal,value,day FROM agency33_known WHERE subject IN ('+place+')',keys)]

    @staticmethod
    def normalize_batch(items,cid):
        if not isinstance(items,list) or not 1<=len(items)<=18:raise ValueError('supply 1-18 dated observations')
        out=[]
        for item in items:
            if not isinstance(item,dict):raise ValueError('observations must be objects')
            if item.get('card_id') not in (None,cid):raise ValueError('observation belongs to a different card')
            row={'card_id':cid}
            for k,n in {'kind':30,'result':45,'source_url':1100,'profile_url':1100,'checked_at':48,'note':480,'country':70,'city':90,'scope':45,'text':1000}.items():
                if k not in item:continue
                v=item[k]
                if not isinstance(v,str) or len(v)>n:raise ValueError('invalid '+k)
                if ('<html' in v.casefold() or '<script' in v.casefold()):raise ValueError('submit a brief public excerpt, not HTML')
                row[k]=txt(v,n)
            for k in ('source_url','profile_url'):
                if row.get(k) and not (row[k].startswith('https://') and checked_url(row[k])):raise ValueError('valid public HTTPS evidence URL required')
            if not row.get('kind') or not row.get('result') or not row.get('checked_at') or not row.get('source_url'):raise ValueError('kind, result, source URL and checked date required')
            for k,limit in (('inspected_urls',15),('checked_urls',15),('queries',8)):
                if k not in item:continue
                v=item[k]
                if not isinstance(v,list) or len(v)>limit or any(not isinstance(x,str) or len(x)>(200 if k=='queries' else 1100) for x in v):raise ValueError('invalid '+k)
                row[k]=[x.strip() for x in v if x.strip()]
                if k!='queries' and any(not (x.startswith('https://') and checked_url(x)) for x in row[k]):raise ValueError('invalid public checked URL')
            if 'lookup_ids' in item:
                v=item['lookup_ids']
                if not isinstance(v,list) or len(v)!=2 or any(not isinstance(i,str) or len(i)!=32 for i in v):raise ValueError('two real local receipt identifiers required')
                row['lookup_ids']=v
            out.append(row)
        return out

    @staticmethod
    def force(a,status,code,reason):
        return {**a,'status':status,'codes':list(dict.fromkeys([code]+list(a.get('codes',[])))),'reasons':list(dict.fromkeys([reason]+list(a.get('reasons',[])))),'summary':reason}

    @staticmethod
    def fingerprint(c):
        return hashlib.sha256(c['record'].encode('utf8')).hexdigest()

    @staticmethod
    def hints(r):
        # Unverified listed fields are leads to investigate, never proof that a website exists.
        hints=[]
        for key in ('website_url','listed_website'):
            value=r.get(key)
            if not value or value in hints:continue
            if isinstance(value,str) and (not checked_url(value) or not (_shared(value) or profile_id(value))):hints.append(value)
        return hints

    @staticmethod
    def hint_checks(items,hints,anchor):
        from datetime import datetime,date,timezone
        if not isinstance(items,list) or len(items)>4:raise ValueError('invalid site hint checks')
        out=[];today=datetime.now(timezone.utc).date()
        for item in items:
            if not isinstance(item,dict):raise ValueError('site hint check must be an object')
            u=item.get('url');src=item.get('source_url');note=txt(item.get('note'),480)
            if (u not in hints or not checked_url(u) or u!=src or item.get('result')!='not_owned' or
               not anchor or profile_id(item.get('profile_url'))!=anchor or len(note)<16):raise ValueError('inspect and identify the exact listed public URL and its owner before disproof')
            try:when=date.fromisoformat(item.get('checked_at',''))
            except (TypeError,ValueError):raise ValueError('invalid hint check date')
            if not 0<=(today-when).days<=30:raise ValueError('a current dated disproof is required')
            out.append({'url':u,'source_url':src,'result':'not_owned','note':note,'profile_url':anchor,'checked_at':when.isoformat()})
        return out

    def evaluate(self,obs,spec,cid,db=None,card=None,r=None):
        from .agency33 import qualify_agency
        from .prospect331 import constrain
        from .receipts331 import pair
        from .agency33 import _norm
        verified=[]
        for o in obs:
            if o.get('kind')=='search' and o.get('lookup_ids') and db is not None and card is not None and r is not None:
                actual=pair(db,self,card,r,o['lookup_ids'],o.get('checked_at',''))
                if o.get('_inspected_from_receipt') is True and actual and sorted(_norm(q) for q in actual)==sorted(_norm(q) for q in o.get('queries',[])):verified.append(tuple(sorted(_norm(q) for q in actual)))
        return constrain(qualify_agency(obs,country=spec['country'],city=spec['city'],card_id=cid,_receipt_pairs=tuple(verified)),obs)

    def view(self,db,c,r,h):
        from .agency_tasks33 import verification_plan
        spec=self.engine._campaign(db,c['campaign_id'])
        anchor=self.anchor(r)
        row=db.execute('SELECT * FROM agency33_reviews WHERE card_id=? ORDER BY seq DESC LIMIT 1',(c['id'],)).fetchone()
        items=json.loads(row['observations']) if row else []
        a=self.evaluate(items,spec,c['id'],db,c,r)
        held=db.execute('SELECT 1 FROM agency33_reviews WHERE (card_id=? OR anchor=?) AND prior_positive=1 LIMIT 1',(c['id'],anchor)).fetchone()
        if not anchor or row and (row['anchor']!=anchor or tag(row['owner_name']) not in (tag(r.get('title')),tag(r.get('company_name')))):
            a=self.force(a,'pending','card_owner_not_bound','يلزم ربط بطاقة المنشأة بحسابها الرسمي المطابق، لا بسجل دليل أو اسم مشابه.')
        if held and a['status']!='excluded':
            a=self.force(a,'pending','prior_positive_unresolved','سجّل فحص سابق دليلاً إيجابياً على موقع أو خدمة ويب. لا تُمحى هذه النتيجة باستبدال الفحص.')
        facts=self.source_facts(db,r)
        if facts:
            from datetime import datetime,timezone
            for fact in facts:
                try:days=(datetime.now(timezone.utc).date()-datetime.fromisoformat(fact['day'].replace('Z','+00:00')).date()).days
                except (ValueError,TypeError):days=-1
                if 0<=days<=30:
                    a=self.force(a,'excluded','source_positive_verified','هناك دليل إيجابي مؤرخ في سجل المصدر لموقع مستقل أو لخدمات مواقع. لا يُلغى بحذف خانة من استيراد لاحق.')
                    break
            else:
                if a['status']!='excluded':a=self.force(a,'pending','source_positive_needs_recheck','يوجد دليل إيجابي سابق غير حديث؛ يلزم إعادة التحقق قبل اعتبار الوكالة مطابقة.')
        if r.get('website_url') and r.get('website_ownership_verified') is True and r.get('identity_verified') is True:
            # Even old positive ownership evidence must be reconciled. A listing link by itself proves nothing.
            from datetime import datetime,timezone
            try:
                age=(datetime.now(timezone.utc).date()-datetime.fromisoformat(r['website_verified_date'].replace('Z','+00:00')).date()).days
            except (ValueError,KeyError,TypeError):age=-1
            a=self.force(a,'excluded' if 0<=age<=30 else 'pending','record_cites_owned_site','يوجد في البطاقة دليل ملكية موقع مستقل؛ تحقق من تاريخه قبل أي اعتبار للمطابقة.') if not profile_id(r['website_url']) and not _shared(r['website_url']) else a
        if row and r.get('identity_verified') is True and r.get('geography_verified') is True:
            from .agency33 import _loc,_key
            from .discovery import COUNTRIES,CITIES
            known_country=_loc(r.get('verified_country') or r.get('country'),COUNTRIES)
            known_city=r.get('verified_city') or (r.get('city') if r.get('city_verified') is True else '')
            matches=[o for o in items if o.get('kind')=='identity' and o.get('result')=='marketing_agency']
            if any((known_country and _loc(o.get('country'),COUNTRIES)!=known_country) or
                   (known_city and (_loc(known_city,CITIES) or _key(known_city))!=(_loc(o.get('city'),CITIES) or _key(o.get('city')))) for o in matches):
                a=self.force(a,'pending','record_market_conflict','الموقع الموثق في البطاقة يتعارض مع المراجعة الجديدة؛ تحقق من الفرع والهوية.')
        if r.get('identity_conflict') is True:a=self.force(a,'pending','record_identity_conflict','تعارض في هوية المنشأة؛ البطاقة غير محسومة.')
        hints=self.hints(r)
        saved_hints=json.loads(row['hint_checks']) if row else []
        # A stale disproof must not restore a match. Validate each on read.
        cleared=set()
        for item in saved_hints:
            try:self.hint_checks([item],hints,anchor);cleared.add(item['url'])
            except ValueError:pass
        if a['status']=='qualified' and any(hint not in cleared for hint in hints):
            a=self.force(a,'pending','listed_site_unresolved','موجود رابط موقع غير محسوم في البطاقة؛ افحصه وحدد مالكه قبل المطابقة.')
        if row and row['record_fingerprint']!=self.fingerprint(c) and a['status']=='qualified':
            a=self.force(a,'pending','source_record_changed','تغيّر سجل المصدر بعد توثيق الفحص؛ أعد مراجعة الهوية والخدمات والأدلة.')
        if h.get('blocked') or self.engine._blocked(db,r) or c['stage'] in ('blocked','rejected'):
            a=self.force(a,'excluded','existing_hold','البطاقة مرفوضة أو عليها منع قائم؛ لا تُدرج ضمن النتائج المطابقة.')
        elif h.get('hold_draft') and a['status']=='qualified':
            a=self.force(a,'pending','history_review','المعايير البحثية متحققة لكن السجل يتطلب مراجعة لمنع التكرار.')
        from .receipts331 import view as receipt_view
        return {**a,'lookups':receipt_view(db,self,c,r),'anchor':anchor,'observations':items,'site_hints':hints,'hint_checks':saved_hints,'source_facts':facts,'reviewed_at':row['created'] if row else None,
                'review_note':row['note'] if row else '', 'verification_plan':verification_plan(r,spec),'outreach_allowed':False}

    def record(self,data):
        cid=data.get('id'); note=txt(data.get('note'),480);name=txt(data.get('observed_name'),210)
        if data.get('reviewed') is not True or len(note)<5 or not name:raise ValueError('explicit review, observed company name and evidence note required')
        items=self.normalize_batch(data.get('observations'),cid)
        with self.engine.lock,self.engine.db() as db:
            c=self.engine._one(db,cid);r=json.loads(c['record']);sp=self.engine._campaign(db,c['campaign_id'])
            if sp['kind']!='agency_fit':raise ValueError('select an agency-fit campaign')
            if tag(name) not in (tag(r.get('title')),tag(r.get('company_name'))):raise ValueError('observed agency name does not match this card')
            anchor=self.anchor(r)
            if not anchor:raise ValueError('independently bind the official public profile first; a directory row is insufficient')
            for item in items:
                if item['kind'] in ('identity','profile') and profile_id(item.get('source_url'))!=anchor:raise ValueError('official identity URL does not match this card')
                if item['kind'] not in ('identity','profile') and (not item.get('profile_url') or profile_id(item.get('profile_url'))!=anchor):raise ValueError('evidence is not bound to this official profile')
            for o in items:
                if o['kind']=='identity':o['agency_name']=name
                if o.get('lookup_ids'):
                    from .receipts331 import matched
                    if not matched(db,self,c,r,o):raise ValueError('open and review a returned public original while the two actual lookup batches are available')
                    o['_inspected_from_receipt']=True
            result=self.evaluate(items,sp,cid,db,c,r)
            hints=self.hint_checks(data.get('hint_checks',[]),self.hints(r),anchor)
            # Keep strong positives sticky even if today's review later gets replaced or expires.
            db.execute('INSERT INTO agency33_reviews(card_id,created,note,owner_name,anchor,observations,prior_positive,record_fingerprint,hint_checks) VALUES(?,?,?,?,?,?,?,?,?)',
                       (cid,utcnow(),note,name,anchor,dump(items),int(bool({'standalone_confirmed','web_services_confirmed','software_services_confirmed'} & set(result['codes']))),self.fingerprint(c),dump(hints)))
            db.execute("UPDATE cards SET stage=CASE WHEN stage IN ('blocked','rejected') THEN stage ELSE 'review' END,permission=CASE WHEN permission='blocked' THEN permission ELSE 'unknown' END,draft='',updated=? WHERE id=?",(utcnow(),cid))
            db.execute("INSERT INTO audit(campaign_id,card_id,action,time,note) VALUES(?,?,?,?,?)",(sp['id'],cid,'agency_fit_review',utcnow(),note))
            updated=self.engine._one(db,cid)
            return self.view(db,updated,r,self.engine.features.summary(db,r))

def _shared(url):
    # Use the same business-hosted versus social/hub/directory identity rule as the gate.
    from .agency33 import _url, _shared as shared
    normalized=_url(url)
    return bool(normalized) and shared(normalized)
