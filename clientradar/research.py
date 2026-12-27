"""One ClientRadar workbench. Independent, bounded, local transformations only."""
from __future__ import annotations

from datetime import date, timedelta
from html.parser import HTMLParser
import re
import posixpath
import unicodedata
from urllib.parse import unquote, urlsplit

from .discovery import COUNTRIES, public_url, review_opportunity

CATS = {
    'restaurant': ('restaurant', 'cafe', 'مطعم', 'مقهى', 'چێشتخانە', 'قاوەخانە'),
    'retail': ('retail', 'supermarket', 'متجر', 'سوبر ماركت', 'فرۆشگا', 'سوپەرمارکێت'),
    'healthcare': ('clinic', 'healthcare', 'عيادة', 'مركز صحي', 'کلینیک', 'تەندروستی'),
    'jewelry': ('jewelry', 'jewellery', 'صياغة', 'محل ذهب', 'زێڕنگەری', 'زێڕفرۆشی'),
    'marketing': ('marketing agency', 'advertising agency', 'وكالة تسويق', 'وكالة إعلانات', 'ئاژانسی مارکێتینگ'),
    'construction': ('construction', 'contractor', 'مقاولات', 'شركة بناء', 'بیناسازی'),
}
HUBS = ('instagram.com','facebook.com','tiktok.com','linkedin.com','youtube.com','wa.me','whatsapp.com',
         'x.com','twitter.com','t.me','linktr.ee','beacons.ai','solo.to','snapchat.com','behance.net','bio.site',
        'linkin.bio','taplink.cc','lnk.bio','maps.google.com','maps.app.goo.gl','g.page','maps.apple.com',
        'bing.com/maps','yellowpages.com','yelp.com','tripadvisor.com','foursquare.com','goo.gl/maps')
CONNECTORS = {
    'leadshoot': ('local_evidence_fit', 'Workflow ideas only: assess gaps and return research tasks.'),
    'leadengine': ('local_site_audit', 'Local HTML facts, category aliases and namespaced identity.'),
    'leadhound': ('local_buyer_review', 'Strict prior opportunity review, then explanation and optional local draft.'),
    'activepieces': ('disabled_sidecar_contract', 'Allowlisted local workflow; no Activepieces server connected.'),
    'twenty_crm': ('disabled_sidecar_contract', 'Schema review + local CRM mapping plan; no CRM reads or writes.'),
}


def token(value, *, size=150):
    if not isinstance(value,str) or len(value)>size:
        return ''
    normalized=unicodedata.normalize('NFKC', value)
    if any(unicodedata.category(ch)[0]=='C' for ch in normalized):return ''
    return ' '.join(normalized.split())


def _words(value):
    return ' '.join(re.findall(r'[^\W_]+',token(value).casefold(),flags=re.UNICODE))


def categories(value):
    words=' '+_words(value)+' '
    match=[k for k,syn in CATS.items() if any(' '+_words(label)+' ' in words for label in syn)]
    return {'matches':match,'status':'observed_label_match' if len(match)==1 else 'review',
            'qualification':'not_evaluated'}


def _recent(value, today, days=30):
    if not isinstance(value,str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}',value):
        return False
    try:return today-timedelta(days=days)<=date.fromisoformat(value)<=today
    except ValueError:return False


def stable_identity(provider, source_id):
    if provider not in ('overture','osm','reviewed_manual') or not isinstance(source_id,str):
        return None
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9/_-]{1,99}',source_id) or '//' in source_id:
        return None
    if provider=='osm' and not re.fullmatch(r'(?:node|way|relation)/[1-9][0-9]{0,20}',source_id):
        return None
    return f'{provider}:{source_id}'


class _Signals(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title_text=[]
        self.title_depth=0
        self.lang=False
        self.description=False
        self.viewport=False
        self.h1=0
        self.forms=0
        self.body=False
    def handle_starttag(self,tag,attrs):
        a={k:(v or '') for k,v in attrs}
        if tag=='html': self.lang |= bool(a.get('lang','').strip())
        elif tag=='body': self.body=True
        elif tag=='title': self.title_depth+=1
        elif tag=='h1': self.h1+=1
        elif tag=='form': self.forms+=1
        elif tag=='meta':
            name=a.get('name','').strip().casefold()
            content=a.get('content','').strip().casefold()
            if name=='description': self.description |= bool(content)
            elif name=='viewport': self.viewport |= 'width=device-width' in content.replace(' ','')
    def handle_endtag(self,tag):
        if tag=='title': self.title_depth=max(0,self.title_depth-1)
    def handle_data(self,data):
        if self.title_depth and len(self.title_text)<20:self.title_text.append(data[:128])


def _social(url):
    parsed=urlsplit(url)
    host=(parsed.hostname or '').removeprefix('www.')
    path=posixpath.normpath(unquote(parsed.path).casefold()).rstrip('/')
    for entry in HUBS:
        domain,sep,folder=entry.partition('/')
        if (host==domain or host.endswith('.'+domain)) and (not sep or path=='/'+folder or path.startswith('/'+folder+'/')):
            return True
    # Google has regional hostnames; treat only its maps/local paths as pointers.
    return bool(re.fullmatch(r'google\.[a-z]+(?:\.[a-z]+)?',host) and
                (path in ('/maps','/local') or path.startswith(('/maps/','/local/'))))


def _suppression_clear(row):
    if row.get('suppression_verified_clear') is not True:return False
    # Original explicit boolean-only schema remains accepted. If a status is
    # present, even empty/null, it must normalize to the canonical clear value.
    return 'suppression_status' not in row or token(row['suppression_status'],size=40).casefold()=='clear'


def _owns_page(lead,audit,identity,today):
    if not identity:return False
    url=public_url(audit.get('source_url'))
    if not url or _social(url) or audit.get('binding_path_ambiguous') is True:return False
    owned=public_url(lead.get('website_url')) if lead.get('website_ownership_verified') is True else ''
    if owned:
        if urlsplit(lead['website_url']).query or _social(owned) or not _recent(lead.get('website_verified_date') or lead.get('checked_date'),today,14):
            return False
        left,right=urlsplit(owned),urlsplit(url)
        if (left.hostname or '').removeprefix('www.')!=(right.hostname or '').removeprefix('www.'):
            return False
        # Preserve provider-hosted microsite boundaries and do not assign any
        # tampered encoded path. Host-root verification covers same-host paths.
        if any(x in path for path in (left.path,right.path) for x in ('%','//','\\')):
            return False
        if any(segment in ('.','..') for segment in (left.path+'/'+right.path).split('/')):
            return False
        base=posixpath.normpath(left.path or '/').rstrip('/')
        observed=posixpath.normpath(right.path or '/').rstrip('/')
        return not base or observed==base or observed.startswith(base+'/')
    return audit.get('attested_linked_identity')==identity and _recent(audit.get('checked_date'),today,14)


def audit_public_site(snapshot, *, today=None):
    """Analyse one previously captured, explicitly authorized public HTML snapshot; never fetch."""
    if not isinstance(snapshot,dict): raise ValueError('snapshot must be an object')
    today=today or date.today()
    url=public_url(snapshot.get('url'))
    state={'result':'unknown','reason':'missing_or_unverified_snapshot',
           'website_status':'unknown','qualification':'not_evaluated'}
    if not url or snapshot.get('public_snapshot') is not True:
        return state
    if not _recent(snapshot.get('checked_date'),today,14):
        return {**state,'reason':'stale_or_invalid_snapshot_date'}
    if _social(url):
        return {**state,'result':'social_pointer','reason':'social_or_link_hub_not_standalone','source_url':url}
    status=snapshot.get('status_code')
    if type(status) is not int or status!=200 or snapshot.get('blocked') is True:
        return {**state,'reason':'site_response_unknown_or_non200','source_url':url}
    html=snapshot.get('html')
    if not isinstance(html,str) or not 1<=len(html)<=65536:
        return {**state,'reason':'missing_or_oversized_html','source_url':url}
    hints=_Signals()
    try:hints.feed(html);hints.close()
    except (AssertionError,ValueError):return {**state,'reason':'invalid_html','source_url':url}
    title=' '.join(' '.join(hints.title_text).split())
    if (not hints.body or not title or
        re.search(r'^(?:just a moment|access denied|verify you are human|checking your browser|sign in|page not found|403 forbidden|attention required|robot check)\b',title,re.I) or
        re.search(r'cf-chl-|id=["\']challenge-form|<meta[^>]+http-equiv=["\']refresh',html,re.I)):
        return {**state,'reason':'incomplete_or_interstitial','source_url':url}
    signals={'page_title':True,'meta_description':hints.description,'html_lang':hints.lang,
             'responsive_viewport_hint':hints.viewport,'h1_count':hints.h1,'form_count':hints.forms}
    linked=snapshot.get('verified_link') if isinstance(snapshot.get('verified_link'),dict) else {}
    binding_url=public_url(linked.get('source_url'))
    identity=stable_identity(linked.get('provider'),linked.get('source_id')) if (
        linked.get('identity_verified') is True and binding_url==url and _recent(linked.get('checked_date'),today,14)) else None
    return {'result':'observed_page','source_url':url,'checked_date':snapshot['checked_date'],
            'website_status':'observed_on_supplied_page_not_ownership_confirmation','signals':signals,
            'attested_linked_identity':identity,'binding_path_ambiguous':bool(urlsplit(snapshot['url']).query),
            'qualification':'not_evaluated'}


def research_fit(lead, audit, *, today=None):
    """Explain webpage facts and gaps. Never converts signal counts into eligibility."""
    if not isinstance(lead,dict) or not isinstance(audit,dict):raise ValueError('lead and audit must be objects')
    vertical=categories(lead.get('sector',''))
    checks=[]; facts=[]
    identity=stable_identity(lead.get('provider'),lead.get('source_id'))
    source_binding='not_observed'
    if not identity:checks.append('confirm_stable_business_identity')
    if vertical['status']=='review':checks.append('confirm_business_sector')
    market=lead.get('verified_country')
    if not isinstance(market,str) or market not in COUNTRIES:checks.append('confirm_market_from_primary_source')
    if audit.get('result')!='observed_page':
        checks.append('verify_current_standalone_website_from_independent_evidence')
    elif not _owns_page(lead,audit,identity,today or date.today()):
        source_binding='unlinked'
        checks.append('bind_sampled_page_to_current_verified_business_identity')
    else:
        source_binding='verified'
        observed=audit['signals']
        if not observed['meta_description']:facts.append('meta_description_not_seen_on_sampled_page')
        if not observed['html_lang']:facts.append('html_language_not_declared_on_sampled_page')
        if not observed['responsive_viewport_hint']:facts.append('mobile_viewport_hint_not_seen_on_sampled_page')
        if not observed['h1_count']:facts.append('h1_not_seen_on_sampled_page')
    return {'status':'research_only','category':vertical,'observed_gaps':facts,'source_binding':source_binding,
            'next_checks':checks,'qualification':'not_evaluated'}


BUYER_SERVICES={
    'website': r'\b(?:website|web site|landing page|wordpress)\b|موقع إلكتروني|موقع الكتروني|ماڵپەڕ',
    'web_app': r'\b(?:web app|dashboard)\b|تطبيق ويب|لوحة تحكم|داشبۆرد',
    'mobile_app': r'\b(?:mobile app|ios app|android app)\b|تطبيق موبايل|ئەپڵیکەیشنی مۆبایل',
    'ecommerce': r'\b(?:shopify|online store|e.commerce)\b|متجر إلكتروني|متجر الكتروني|فرۆشگای ئۆنلاین',
    'erp': r'\b(?:erp|odoo)\b|إدارة موارد|بەڕێوەبردنی سەرچاوە',
    'design': r'\b(?:design|logo|branding|ui|ux)\b|تصميم|هوية بصرية|دیزاین',
}
AR_SERVICES={'website':'الموقع الإلكتروني','web_app':'تطبيق الويب','mobile_app':'تطبيق الموبايل',
             'ecommerce':'المتجر الإلكتروني','erp':'نظام إدارة الموارد','design':'التصميم'}


SELLER_INTENT=re.compile(
    r'\b(?:looking for work|hire me|my services|i (?:offer|provide)\b)\b'
    r'|أبحث عن (?:عمل|وظيفة|زبائن|عملاء)|ابحث عن (?:عمل|وظيفة|زبائن|عملاء)|'
    r'أقد[مّ]م.{0,20}خدمات|نقدم خدمات|أعرض خدماتي|متاح للعمل|أصمم لك|أصمم لكم|'
    r'گەڕان بۆ کار|خزمەتگوزارییەکانم|بەردەستم بۆ کار',re.I)
DIRECT_NEED=re.compile(
    r'\b(?:looking for|seeking|need|commission|request)\b|أحتاج|احتاج|نحتاج|أريد|اريد|أبحث عن|ابحث عن|مطلوب|'
    r'پێویستمان|پێویستم|داوا دەکەین|گەڕان بۆ',re.I)
CONCRETE_REQUEST=re.compile(
    r'\b(?:to (?:build|develop|redesign|design|implement|create)|for (?:my|our)|one.off|'
    r'deliverables?|fixed.price|project budget)\b|'
    r'تنفيذ|تطوير|تصميم|لمتجري|لموقعنا|لمشروعنا|موقعي|ميزانية المشروع|سعر ثابت|'
    r'دروستکردن|پڕۆژە|بۆ فرۆشگاکەم|بۆ کۆمپانیاکەمان',re.I)
CURRENCY_MARKERS={
    'IQD':r'\bIQD\b|دينار عراقي|دیناری عێراقی',
    'USD':r'\bUSD\b|دولار أمريكي|دولاری ئەمریکی',
    'SAR':r'\bSAR\b|ريال سعودي', 'AED':r'\bAED\b|درهم إماراتي',
    'QAR':r'\bQAR\b|ريال قطري', 'KWD':r'\bKWD\b|دينار كويتي',
    'BHD':r'\bBHD\b|دينار بحريني', 'OMR':r'\bOMR\b|ريال عماني',
}


CONTEXT_BREAK=re.compile(r'[.!?;؛؟\n…۔]+|\b(?:but|however|though)\b|لكن|بەڵام',re.I)
NEG_BEFORE=re.compile(
    r"\b(?:do not|does not|don.t|doesn.t|no|not|never|without|instead of|exclude|excluding|"
    r"no longer|not looking for)\b|ما\s*(?:نحتاج|أحتاج|احتاج|نريد|أريد|اريد)|"
    r"لا\s*(?:نحتاج|أحتاج|احتاج|نريد|أريد|اريد|نطلب|يشمل)|غير مطلوب|(?<!\w)مو(?!\w)|بدون|"
    r"لسنا بحاجة|نەک|بێ\s|پێویست\s+نییە",re.I)
NEG_AFTER=re.compile(
    r"^(?:مان|تان|ەکەمان|ەکە)?\s*(?:(?:is|are|will be|was)\s+)?(?:not\s+(?:needed|required|wanted|in scope)|"
    r"isn.t\s+(?:needed|required)|not\s+included|out of scope|غير\s+(?:مطلوب|ضروري)|"
    r"ليس مطلوب|پێویست\s+نیی?ە|پێویستمان\s+نیی?ە|نیی?ە|ناوێت?)",re.I)
REFERENCE=re.compile(
    r"\b(?:for|from|on|using|like|similar to|based on|integrated (?:with|into))\s+(?:the|our|my|your|an existing|existing|a current)\s*$"
    r"|(?:مثل|بمثل|داخل|ضمن|من|على)\s*(?:ال)?\s*$",re.I)
# Separate the action/intention from a merely mentioned topic or seller's work.
MENTION=re.compile(r'\b(?:reference|for context|previous project|we already have)\b|للمرجع|مثال فقط|نموذج قديم',re.I)


def _requested_service(excerpt,service):
    affirmative=negated=False
    for part in CONTEXT_BREAK.split(excerpt):
        for term in re.finditer(BUYER_SERVICES[service],part,re.I):
            prefix=part[:term.start()]
            suffix=part[term.end():term.end()+40]
            nearby=prefix[-96:]
            if NEG_BEFORE.search(nearby) or NEG_AFTER.search(suffix):
                negated=True
            elif DIRECT_NEED.search(nearby) and not (REFERENCE.search(nearby) or MENTION.search(nearby)):
                affirmative=True
    if negated:return 'negated_or_contradictory'
    return 'affirmative' if affirmative else 'unlinked'


def buyer_fit(record, service, *, today=None):
    if not isinstance(record,dict) or not isinstance(service,str) or service not in BUYER_SERVICES:
        raise ValueError('invalid buyer record or service')
    if record.get('mode')!='buyer_project':
        return {'status':'wrong_track','score':None,'reasons':['buyer_project_track_required'],'qualification':'not_evaluated'}
    excerpt=record.get('excerpt','') if record.get('evidence')=='manual_public_native' else ''
    excerpt=unicodedata.normalize('NFKC',excerpt)[:2400] if isinstance(excerpt,str) else ''
    excerpt=''.join(ch for ch in excerpt if unicodedata.category(ch) not in ('Mn','Cf'))
    if SELLER_INTENT.search(excerpt):
        return {'status':'excluded','score':None,'reasons':['explicit_seller_or_job_seeker'],'qualification':'not_evaluated'}
    judged=review_opportunity(record,today=today)
    if judged['status']!='evidence_ready':
        return {'status':judged['status'],'score':None,'reasons':judged['reasons'],'qualification':'not_evaluated'}
    if not DIRECT_NEED.search(excerpt) or not CONCRETE_REQUEST.search(excerpt):
        return {'status':'needs_review','score':None,'reasons':['buyer_objective_or_deliverable_unclear'],'qualification':'not_evaluated'}
    service_claim=_requested_service(excerpt,service)
    if service_claim!='affirmative':
        return {'status':'needs_review','score':None,
                'reasons':['requested_service_explicitly_negated_or_conflicting' if service_claim=='negated_or_contradictory'
                           else 'service_mention_not_linked_to_an_affirmative_request'],
                'qualification':'not_evaluated'}
    result={'status':'evidence_ready','score':60,'reasons':['requested_service_in_reviewed_public_excerpt'],
            'source_url':judged['url'],'budget_currency':None,'qualification':'not_evaluated'}
    currency=record.get('budget_currency')
    observed=[cc for cc,pattern in CURRENCY_MARKERS.items() if re.search(pattern,excerpt,re.I)]
    if record.get('budget_verified') is True and isinstance(currency,str) and observed==[currency]:
        result['budget_currency']=currency
        result['score']+=20;result['reasons'].append('budget_currency_confirmed_in_reviewed_public_excerpt')
    if _recent(record.get('published_date'),today or date.today(),7):
        result['score']+=20;result['reasons'].append('source_posted_within_7_days')
    return result


def local_draft(record, service, *, confirmed=False,today=None):
    fit=buyer_fit(record,service,today=today)
    if (confirmed is not True or not _suppression_clear(record) or fit['status']!='evidence_ready' or 'requested_service_in_reviewed_public_excerpt' not in fit['reasons']):
        return {'status':'held','reason':'explicit_review_service_match_and_clear_suppression_required','sent':False}
    # No raw contact data, snippets, unsupported credentials, or personalized claims.
    draft=f'هلا، شفت طلبكم بخصوص {AR_SERVICES[service]}. أگدر أساعدكم بتنفيذ هذا الجزء حسب التفاصيل اللي بالطلب. إذا المشروع بعده مفتوح، نكدر نثبت نطاق العمل والمدة قبل ما أقدّم عرض.'
    return {'status':'local_draft_only','draft':draft,'source_url':fit['source_url'],'sent':False}


def _domain(value):
    url=public_url(value)
    if not url or _social(url):return None
    return (urlsplit(url).hostname or '').removeprefix('www.')


def crm_plan(records, *, today=None):
    """Prepare local Twenty Company projections; no connection, sync or API writes."""
    if not isinstance(records,list) or len(records)>100:raise ValueError('use a bounded list of company review records')
    today=today or date.today()
    staged=[]; skipped=[]; ids=set(); conflicted=set()
    held_keys={stable_identity(r.get('provider'),r.get('source_id')) for r in records
               if isinstance(r,dict) and (not _suppression_clear(r) or r.get('identity_conflict') is True)}
    # Check domain collisions across the input batch, BEFORE suppressions or
    # field validation filter rows. Stable identities are never merged by domain.
    domains={}
    for i,r in enumerate(records):
        if not isinstance(r,dict) or r.get('website_ownership_verified') is not True:continue
        host=_domain(r.get('website_url'))
        if host:
            key=stable_identity(r.get('provider'),r.get('source_id'))
            domains.setdefault(host,set()).add(key or ('unresolved_row',i))
    for index, row in enumerate(records):
        if not isinstance(row,dict):
            skipped.append({'index':index,'reason':'invalid_record'});continue
        key=stable_identity(row.get('provider'),row.get('source_id'))
        evidence_url=public_url(row.get('source_url'))
        name=token(row.get('name',''),size=180)
        if (row.get('mode')!='business' or not key or key in held_keys or not name or '@' in name or
            re.search(r'\d(?:[\d ()+.-]*\d){5}',name) or not evidence_url or
            row.get('human_reviewed') is not True or row.get('public_business_verified') is not True or
            not _suppression_clear(row) or row.get('identity_conflict') is True or
            not isinstance(row.get('verified_country'),str) or row['verified_country'] not in COUNTRIES or
            not _recent(row.get('checked_date'),today,14)):
            skipped.append({'index':index,'reason':'public_verified_current_non_suppressed_business_required'})
            continue
        host=_domain(row.get('website_url')) if row.get('website_ownership_verified') is True else None
        previous=next((p for p in staged if p['external_review_id']==key),None)
        if key in ids:
            if previous and (previous['company']['name']!=name or previous['observed_domain']!=host):
                conflicted.add(key)
            skipped.append({'index':index,'reason':'canonical_duplicate_needs_resolution' if key in conflicted else 'duplicate_stable_identity'})
            continue
        ids.add(key)
        company={'name':name}
        if host:
            observed_scheme=urlsplit(public_url(row.get('website_url'))).scheme
            company['domainName']={'primaryLinkUrl':observed_scheme+'://'+host,'primaryLinkLabel':host}
        # Stable key and source facts remain in the local mapping. Match with a verified
        # custom CRM field only after schema validation, not a speculative upstream field.
        staged.append({'index':index,'external_review_id':key,'company':company,'observed_domain':host,
                       'source_url':evidence_url,'checked_date':row['checked_date']})
    safe=[]
    for entry in staged:
        if entry['external_review_id'] in conflicted or len(domains.get(entry['observed_domain'],()))>1:
            skipped.append({'index':entry['index'],'reason':'canonical_identity_or_domain_collision'})
        else:safe.append(entry)
    return {'status':'local_crm_projection_only','companies':safe,'skipped':skipped,'sent':False,'mutated':False}


def blueprint_catalog():
    return [{'id':key,'status':status,'description':description,'external_enabled':False}
            for key,(status,description) in CONNECTORS.items()]


def run_workbench(action, inputs):
    """A fixed local facade, not an arbitrary workflow engine or outbound connector."""
    if not isinstance(action,str) or not isinstance(inputs,dict):raise ValueError('invalid workbench request')
    allowed={'site_fit':{'lead','snapshot'},'buyer_fit':{'record','service'},'local_draft':{'record','service','confirmed'},
             'crm_preview':{'records'},'catalog':set()}
    if action not in allowed or set(inputs)-allowed[action]:
        raise ValueError('operation or fields outside the local workbench allowlist')
    if action=='catalog':return blueprint_catalog()
    if action=='site_fit':
        audit=audit_public_site(inputs.get('snapshot',{}))
        return {'audit':audit,'fit':research_fit(inputs.get('lead',{}),audit)}
    if action=='buyer_fit':return buyer_fit(inputs.get('record',{}),inputs.get('service'))
    if action=='local_draft':return local_draft(inputs.get('record',{}),inputs.get('service'),confirmed=inputs.get('confirmed'))
    return crm_plan(inputs.get('records'))
