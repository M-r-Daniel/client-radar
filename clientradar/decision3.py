"""Conservative, independently explainable local opportunity decision layer (3.0).

Inputs are evidence assertions; adapters must never turn a public index pointer into
a verified original, and local reviewers must attest them explicitly. This module
has no network, outbound communication or storage side effects.
"""
from __future__ import annotations

import re
import unicodedata
from datetime import date, datetime, timedelta
from urllib.parse import urlsplit
from .discovery import COUNTRIES, SOURCES, CITIES, SECTOR_WORDS, public_url, source_match
from .research import audit_public_site, research_fit

def _text(value, size=2400):
    if not isinstance(value, str):
        return ''
    value = unicodedata.normalize('NFKC', value)[:size]
    return ' '.join(''.join(' ' if unicodedata.category(c)[0] == 'C' else c for c in value).split())

def _norm(value):
    text = _text(value)
    text = ''.join(c for c in text if unicodedata.category(c) != 'Mn')
    return text.casefold().translate(str.maketrans('أإآٱىيیکڪ', 'اااايييكك'))

def _pattern(value):
    return re.compile(_norm(value), re.I)

SELLER = _pattern(r"\b(?:hire me|available for (?:work|hire)|looking for (?:a )?(?:job|work)|seeking (?:a )?(?:job|employment)|my (?:web |design )?services|i (?:offer|provide|design|develop|build) (?:[\w-]+ )?(?:websites?|apps?|software|design services)|we (?:offer|provide) (?:web|software|design)|i am a (?:(?:web|front[- ]?end|back[- ]?end|software|mobile|full[- ]stack) )?(?:developer|designer|programmer|engineer)(?!\w))\b|اعرض خدماتي|اقدم خدمات|اصمم مواقع|اصمم موقع|اطور مواقع|انا مبرمج|ابحث عن عمل|ابحث عن وظيفة|ابحث عن شغل|ادور (?:على )?شغل|ادور (?:على )?عمل|متاح للعمل|مستعد للعمل|بەدوای کاردا|بە دوای کاردا|گەڕان بەدوای کار|خزمەتگوزاری پێشکەش|وێبسایت دروست دەکەم|وێبسایت دروست ئەکەم|من پرۆگرامەرم")
TENDER = _pattern(r"\b(?:tender notice|tender for|invitation to tender|invitation for bids|request for (?:proposals|quotations|tenders|bids)|procurement notice|rfp|rfq)\b|اعلان مناقصة|مناقصة|طلب تقديم عروض|دعوة لتقديم العطاءات|دعوة لتقديم عروض|بانگهێشتی تێندەر|بانگەوازی تێندەر|تێندەر|تەندەر|کڕینی گشتی")
EMPLOYER = _pattern(r"\b(?:job (?:opening|vacancy|posting)|vacancy|join (?:our|the) team|we (?:are )?hiring|hiring (?:an? )?(?:[\w-]+ ){0,4}(?:developer|designer|engineer|programmer|employee|staff|intern|manager)|(?:full[- ]time|part[- ]time|permanent|salaried) (?:[\w-]+ ){0,3}(?:job|position|role|developer|designer|engineer|programmer)|monthly salary|employment contract|internship)\b|وظيفة شاغرة|فرصة عمل|نعلن عن وظيفة|مطلوب للتوظيف|دوام كامل|دوام جزئي|راتب شهري|انضم لفريقنا|مطلوب موظف|نبحث عن موظف|توظيف مبرمج|دەرفەتی کار|هەلی کار|پێویستمان بە کارمەند|دامەزراندن|مووچەی مانگانە|کارکردنی تەواوکات")
NEED = _pattern(r"\b(?:need(?:s|ed)?|want(?:s|ed)?|looking for|looking to|seeking|commission(?:ing|ed)?|request(?:ing)?|require(?:s|d)?|hire|could someone|can someone)\b|نحتاج|احتاج|بحاجة|نريد|اريد|نبحث عن|ابحث عن|ادور (?:على )?|(?:تدور|يدور|ندور) على|مطلوب|نطلب|نرغب|پێویستمان[ە]?|پێویستم[ە]?|پێویستە|دەمانەوێت|دەوێت|دەگەڕێین بەدوای|بەدوای|داوای")
NEG = _pattern(r"\b(?:do not|does not|don't|doesn't|not|never|without|no longer|no need|no)\b|لا\s*(?:نريد|اريد|نحتاج|احتاج|نبحث|ابحث|مطلوب|حاجة)|ما\s*(?:نريد|اريد|نحتاج|احتاج|ندور|ابحث)|مو مطلوب|مش مطلوب|ليس مطلوب|ناوێت|نامەوێت|نەمانەوێت|پێویست نییە|پێویستمان نییە|پێویستم نییە")
NEG_AFTER = _pattern(r"^\s*(?:is |are )?(?:not (?:needed|required|wanted|in scope)|isn't needed|won't be needed|excluded|out of scope|غير مطلوب|مو مطلوب|مش مطلوب|پێویست نییە|(?:ێک)?(?:مان|م|یان)?\s*نییە|ناوێت|نامەوێت)")
POS_AFTER = _pattern(r'^(?:ێک)?(?:مان|م|یان)?\s*(?:دەوێت|دەمانەوێت|پێویستە)')
PROJECT = _pattern(r"\b(?:deliverables?|fixed[- ]price|freelance|project|build|develop|redesign|design|create|implement|one[- ]off|contractor)\b|مشروع|تصميم|تطوير|برمجة|تنفيذ|بناء|نسوي|يسوي|پرۆژە|دروستکردن|دروست بکات|دروست بکا|دیزاین|پەرەپێدان")
LINK = _pattern(r"\b(?:about|reference|example|previous|existing|integrat(?:e|ed|ing) with)\b|(?:للاطلاع|مرجع|موجود لدينا|لدينا حاليا|لدينا بالفعل)|وەک نموونە|پێشتر")
SERVICES = {
    'website': _pattern(r"\b(?:websites?|web sites?|landing pages?|wordpress|web developers?)\b|موقع(?:ا|ات)?(?:\s+(?:الكتروني|ويب|انترنت))?|ويبسايت|وێبسایت|وێب سایت|ماڵپەڕ"),
    'web_app': _pattern(r"\b(?:web apps?|web applications?|dashboard|web platform|portal)\b|تطبيق ويب|لوحة تحكم|منصة ويب|داشبۆرد|بەرنامەی وێب"),
    'mobile_app': _pattern(r"\b(?:mobile apps?|ios apps?|android apps?)\b|تطبيق موبايل|تطبيق هاتف|تطبيق جوال|بەرنامەی مۆبایل"),
    'ecommerce': _pattern(r"\b(?:e-commerce|ecommerce|online store|shopify|woocommerce)\b|متجر الكتروني|متجر اونلاين|فروشگای ئەلیکترۆنی|فرۆشگای ئۆنلاین"),
    'erp': _pattern(r"\b(?:erp|odoo|enterprise resource planning)\b|ادارة موارد|محاسبة|نظام حسابات|سیستەمی ژمێریاری"),
    'pos': _pattern(r"\b(?:pos|point of sale)\b|نقاط بيع|نقطة بيع|نظام كاشير|سیستەمی فرۆشتن"),
    'design': _pattern(r"\b(?:logo|branding|graphic design|ui/ux|ux design|ui design)\b|تصميم شعار|هوية بصرية|تصميم واجهة|دیزاینی لۆگۆ|دیزاینی ناسنامە"),
    'menu': _pattern(r"\b(?:digital menu|online menu|qr menu)\b|منيو الكتروني|منيو رقمي|قائمة طعام رقمية|مێنیوی دیجیتاڵ|مینیوی ئۆنلاین"),
}
SERVICE_ALIASES = {
    'web app':'web_app', 'mobile app':'mobile_app', 'web app development':'web_app',
    'web application':'web_app','mobile application':'mobile_app',
    'website development':'website','web development':'website','e-commerce':'ecommerce',
    'online store':'ecommerce','digital menu':'menu','point of sale':'pos','any':'','all':'','general':'',
}
LABELS = {
    'website': ('website development','تطوير موقع إلكتروني','دروستکردنی ماڵپەڕ'),
    'web_app': ('web app development','تطوير تطبيق ويب','دروستکردنی بەرنامەی وێب'),
    'mobile_app': ('mobile app development','تطوير تطبيق موبايل','دروستکردنی بەرنامەی مۆبایل'),
    'ecommerce': ('online store development','تطوير متجر إلكتروني','دروستکردنی فرۆشگای ئۆنلاین'),
    'erp': ('ERP implementation','تطوير نظام ERP','پەرەپێدانی سیستەمی ERP'),
    'pos': ('POS development','تطوير نظام نقاط البيع','پەرەپێدانی سیستەمی فرۆشتن'),
    'design': ('brand and interface design','تصميم الهوية والواجهة','دیزاینی ناسنامە و ڕووکار'),
    'menu': ('digital menu development','تطوير منيو رقمي','دروستکردنی مێنیوی دیجیتاڵ'),
}

def _iso(value):
    if isinstance(value, datetime):
        return value.date()
    if type(value) is date:
        return value
    if isinstance(value,str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}(?:T[0-9:.]+(?:Z|[+-]\d{2}:\d{2})?)?',value):
        try:
            return datetime.fromisoformat(value.replace('Z','+00:00')).date() if 'T' in value else date.fromisoformat(value)
        except ValueError:
            return None
    return None

def _service(record):
    value = _norm(record.get('target_service') or record.get('service'))
    return SERVICE_ALIASES.get(value, value.replace('-', '_'))

def _claims(body):
    """Return positive and negated/service-ambiguous mentions. Need must be near SERVICE."""
    pos, neg = set(), set()
    for clause in re.split(r'[.!?;؟؛\n]+|\b(?:but|however|though)\b|لكن|بەڵام', body):
        for service, regex in SERVICES.items():
            for match in regex.finditer(clause):
                pre = clause[max(0,match.start()-100):match.start()]
                post = clause[match.end():match.end()+48]
                if NEG.search(pre) or NEG_AFTER.search(post): 
                    neg.add(service)
                elif (NEED.search(pre) or POS_AFTER.match(post)) and not LINK.search(pre[-45:]):
                    pos.add(service)
    return pos-neg, neg

def _city(value):
    n=_norm(value)
    return next((key for key, aliases in CITIES.items() if n in {_norm(x) for x in (*aliases,key)}),n)

def _sector_key(value):
    n=_norm(value)
    return next((key for key, labels in SECTOR_WORDS.items()
                 if n in {_norm(x) for x in (*labels,key)}), n)

def _same_owned_path(left,right):
    """Require an exact host and safe path boundary, not a substring/domain hint."""
    if not left or not right:
        return False
    a,b=urlsplit(left),urlsplit(right)
    if (a.hostname or '').removeprefix('www.') != (b.hostname or '').removeprefix('www.'):
        return False
    if any(token in (a.path+b.path) for token in ('%','//','\\')):
        return False
    if any(x in ('.','..') for x in (a.path+'/'+b.path).split('/')):
        return False
    path=a.path.rstrip('/')
    return not path or b.path.rstrip('/')==path or b.path.startswith(path+'/')

def _permission(record):
    contact=record.get('contact_permission', 'unknown')
    status=record.get('suppression_status')
    if (contact in ('blocked','denied','do_not_contact','suppressed') or
        status in ('blocked','denied','do_not_contact','suppressed','opted_out') or
        any(record.get(k) is True for k in ('blocked','manual_block','do_not_contact','suppressed','opted_out','identity_conflict'))):
        return 'blocked'
    if (contact == 'clear' and record.get('suppression_verified_clear') is True and
        ('suppression_status' not in record or status == 'clear')):
        return 'clear'
    return 'unknown'

def _availability(record):
    value=record.get('availability')
    if value in ('closed','not_accepting','filled','cancelled','expired','withdrawn'):
        return 'closed'
    if value=='open' or (value is None and record.get('accepting') is True):
        return 'open'
    return 'unknown'

def _website_gap(record,today):
    # A verified explicit observation is different from an empty website field. Do
    # not synthesize a missing-site claim from no link, social pointer, or HTTP error.
    snapshot=record.get('site_snapshot')
    biz=record.get('site_lead')
    if isinstance(snapshot,dict) and isinstance(biz,dict):
        audit=audit_public_site(snapshot,today=today)
        fit=research_fit(biz,audit,today=today)
        # Match the same stable identity asserted on the opportunity, not a borrowed site.
        if (fit['source_binding']=='verified' and fit['observed_gaps'] and 
            biz.get('source_id')==record.get('source_id') and
            biz.get('provider')==record.get('source')):
            return tuple(fit['observed_gaps'])
    # Extra website/gap citations are optional; if supplied, they must really
    # be linked to the original identity, and freshly reviewed. Never attribute
    # facts from an unrelated arbitrary public webpage.
    raw_gap_url = record.get('gap_source_url') or record.get('website_gap_source_url')
    raw_gap_date = record.get('gap_checked_at') or record.get('website_gap_checked_at')
    if raw_gap_url:
        gap_url=public_url(raw_gap_url)
        original=public_url(record.get('url'))
        checked=_iso(raw_gap_date or record.get('checked_at') or record.get('checked_date'))
        owns_date=_iso(record.get('website_verified_date'))
        website=public_url(record.get('website_url'))
        owned=(record.get('website_ownership_verified') is True and
               owns_date and today-timedelta(days=14)<=owns_date<=today and
               _same_owned_path(website,gap_url))
        if (not gap_url or not checked or not today-timedelta(days=14)<=checked<=today or
            not (gap_url==original or owned)):
            return ()
    elif raw_gap_date:
        checked=_iso(raw_gap_date)
        if not checked or not today-timedelta(days=14)<=checked<=today:
            return ()
    gap=_text(record.get('verified_gap'),300)
    if (record.get('website_gap_verified') is True and gap and
        not re.search(r'\b(?:unknown|unverified|no url|missing url|404|403|blocked)\b',gap,re.I)):
        return ('manually_attested_gap',)
    return ()

def assess(record:dict, *, today=None)->dict:
    if not isinstance(record,dict):
        raise ValueError('record must be an object')
    today=_iso(today) if today is not None else date.today()
    if not today:
        raise ValueError('invalid evaluation date')
    raw_url=record.get('url')
    url=public_url(raw_url)
    source=_text(record.get('source'),100)
    sid=_text(record.get('source_id'),240)
    if source in SOURCES:
        url=source_match(source, raw_url)
    body=_norm(record.get('excerpt'))
    title=_norm(record.get('title'))
    positive,negated=_claims(body)
    service=_service(record)
    if service and service not in SERVICES:
        service_match=False
    else:
        service_match=bool(service in positive if service else positive)
    seller=bool(SELLER.search(body))
    tender=bool(TENDER.search(body))
    employer=bool(EMPLOYER.search(body))
    project=bool(positive and (PROJECT.search(body) or NEED.search(body)))
    hint=record.get('kind')
    if seller:
        kind='unknown' if project and (employer or tender) else 'seller'
    elif tender and employer:
        kind='unknown'
    elif tender:
        kind='tender'
    elif employer and project and re.search(r'\b(?:freelance|fixed[- ]price)\b|مشروع مستقل|پرۆژەی سەربەخۆ',body):
        kind='unknown'
    elif employer:
        kind='job'
    elif project:
        kind='project'
    elif hint=='business' and body and not NEED.search(body):
        kind='business'
    else:
        # A provider hint is not proof. Job/tender hints do not create an eligible
        # opportunity unless the original excerpt has corresponding evidence.
        kind='unknown'
    reasons=[]; exclude=[]; wait=[]; facts=[]
    permission=_permission(record)
    verified=record.get('original_verified') is True
    geo=record.get('geography_verified') is True
    identity=record.get('identity_verified') is True
    country=record.get('country')
    target=record.get('target_country')
    checked=_iso(record.get('checked_at') or record.get('checked_date'))
    published=_iso(record.get('published_at'))
    checked_age=14 if kind=='business' else 2
    current=checked is not None and today-timedelta(days=checked_age)<=checked<=today
    if permission=='blocked':
        exclude.append('contact_block_or_identity_conflict')
    if kind=='seller':exclude.append('seller_promotion_or_job_seeker')
    if kind=='unknown':wait.append('intent_ambiguous_or_not_observed')
    if source in ('overture','osm'):
        wait.append('directory_is_discovery_only')
    if source in ('himalayas','remotive') and kind!='job':
        wait.append('employment_board_wrong_opportunity_track')
    if source=='ungm' and kind!='tender':
        wait.append('tender_board_wrong_opportunity_track')
    if not url or not sid or not source:wait.append('source_identity_or_public_original_missing')
    if not verified or not body:wait.append('verified_original_excerpt_required')
    if not identity:wait.append('publishing_identity_unverified')
    if not current:wait.append('fresh_evidence_check_required')
    if record.get('index_pointer') is True or record.get('evidence')=='index_pointer':
        wait.append('search_pointer_only')
    if not geo or not isinstance(country,str) or not isinstance(target,str) or country not in COUNTRIES or target not in COUNTRIES:
        wait.append('market_unverified')
    elif country!=target:
        exclude.append('outside_target_market')
    target_city=_city(record.get('target_city'))
    if target_city:
        observed_city=_city(record.get('city'))
        if not observed_city or not geo:
            wait.append('target_city_unverified')
        elif observed_city!=target_city:
            exclude.append('outside_target_city')
    if kind in ('project','tender','job'):
        if not published or published>today or (checked and checked<published):
            wait.append('publication_missing_future_or_inconsistent')
        elif published<today-timedelta(days=30):
            exclude.append('outside_30_day_recency')
        availability=_availability(record)
        if availability=='closed':exclude.append('closed_or_expired')
        elif availability!='open':wait.append('current_opening_not_verified')
        deadline=record.get('deadline') if record.get('deadline') is not None else record.get('deadline_date')
        parsed=_iso(deadline)
        if deadline not in (None,'') and not parsed:
            wait.append('invalid_explicit_deadline')
        elif parsed and published and parsed<published:
            wait.append('deadline_before_publication')
        elif parsed and parsed<today:
            exclude.append('deadline_expired')
        elif parsed==today and record.get('deadline_time_verified') is not True:
            wait.append('same_day_deadline_time_unverified')
        if kind=='tender' and not parsed:
            wait.append('tender_deadline_required')
        if record.get('eligible_from_iq') is False:
            exclude.append('applicant_from_iraq_ineligible')
        elif record.get('eligible_from_iq') is not True:
            wait.append('applicant_from_iraq_eligibility_unverified')
        if kind=='project' and source in ('kaasb','upwork','freelancer') and record.get('payout_verified') is not True:
            wait.append('marketplace_payout_unverified')
    if kind=='job':
        arrangement=record.get('work_arrangement')
        if arrangement not in ('onsite','hybrid','remote'):
            wait.append('employment_arrangement_unverified')
        elif arrangement=='remote':
            scope=record.get('remote_scope')
            work=record.get('work_countries')
            if scope=='countries':
                if not isinstance(work,(list,tuple)) or not work or any(not isinstance(x,str) or not re.fullmatch(r'[A-Z]{2}',x) for x in work):
                    wait.append('remote_work_geography_unverified')
                elif 'IQ' not in work:
                    exclude.append('remote_work_from_iraq_not_served')
            elif scope!='worldwide' or work not in (None,[],()):
                wait.append('remote_scope_unverified_or_conflicting')
        elif record.get('remote_scope') not in (None,''):
            wait.append('onsite_remote_scope_conflict')
        else:
            work=record.get('work_countries')
            if not isinstance(work,(list,tuple)) or not work:
                wait.append('onsite_work_country_unverified')
            elif target not in work:
                exclude.append('onsite_job_market_not_served')
    gaps=()
    if kind=='project':
        if not service_match or (service and service in negated):
            wait.append('target_service_unlinked_negated_or_unknown')
        else:
            facts.append('direct_service_request')
    elif kind=='business':
        selected_sector=_sector_key(record.get('target_sector'))
        if selected_sector:
            observed_sector=_sector_key(record.get('sector'))
            if observed_sector and observed_sector!=selected_sector and record.get('sector_verified') is True:
                exclude.append('outside_target_sector')
            elif not observed_sector or observed_sector!=selected_sector:
                wait.append('target_sector_unverified')
            elif record.get('sector_verified') is not True:
                variants=SECTOR_WORDS.get(selected_sector,(selected_sector,))
                if not any(_norm(v) in body or _norm(v) in title for v in variants):
                    wait.append('target_sector_evidence_unverified')
        gaps=_website_gap(record,today)
        if not gaps:
            wait.append('business_gap_not_yet_verified')
        else:
            facts.append('verified_gap_observed')
    elif kind in ('job','tender'):
        # Track the opportunity separately, not as a sales lead. Service relevance
        # can be observed in the actual excerpt without requiring sales intent.
        if service and (service not in SERVICES or not SERVICES[service].search(body)):
            wait.append('target_service_relevance_unverified')
    eligibility='excluded' if exclude else 'review' if wait else 'eligible'
    confidence=min(100,
        15*bool(url and source and sid) + 20*bool(verified and body)
        + 20*identity + 15*geo + 15*current + 15*(kind not in ('unknown','seller')))
    # Priority indicates commercial/working relevance, not evidence confidence
    # or permission. Never give an excluded or unknown record actionable priority.
    if eligibility=='excluded':priority=0
    elif kind=='project' and service_match:priority=85
    elif kind=='business' and gaps:priority=65
    elif kind=='job':priority=50
    elif kind=='tender':priority=55
    else:priority=15 if kind=='business' else 0
    if eligibility=='review':priority=min(priority,30)
    if eligibility=='eligible' and published and today-timedelta(days=7)<=published<=today:priority=min(priority+10,100)
    suggestions={'project':'Review the original requested deliverable and prepare a tailored local proposal.',
                 'business':'Review the observed gap; never assume a missing website from an empty field.',
                 'job':'Review the official application, work geography and eligibility; no sales draft.',
                 'tender':'Review the official tender documents, deadline and eligibility; no sales draft.',
                 'seller':'Do not treat seller promotion or a job seeker as a buyer.',
                 'unknown':'Verify intent and original public evidence before ranking.'}
    evidence=[{'url':url,'date':(published or checked).isoformat() if published or checked else None,
               'excerpt':_text(record.get('excerpt')),'verified':bool(verified and identity and current)}] if url else []
    reasons=exclude+wait+facts
    return {'kind':kind,'eligibility':eligibility,'confidence':confidence,'priority':priority,
            'reasons':reasons,'suggestion':suggestions[kind],'evidence':evidence,
            'contact_permission':permission,'matched_services':sorted(positive),
            'website_gaps':list(gaps),'website_status':'verified_gap' if gaps else 'unknown',
            'score':priority if eligibility=='eligible' else None}

def _business_name(record):
    # Use a short verified display label only. Never echo source instructions,
    # contact details, markup, paths or arbitrary paragraphs.
    value=record.get('business_name') or record.get('title')
    name=_text(value,80)
    if (not name or not isinstance(value,str) or len(value)>80 or len(name.split())>8
        or not all(ch.isalnum() or ch in ' &-.' or unicodedata.category(ch)=='Mn' for ch in name)
        or re.search(r'\d{4,}|www\.|\.(?:com|net|org)\b',name,re.I)
        or NEED.search(_norm(name)) or SELLER.search(_norm(name))
        or re.search(r'\b(?:ignore|execute|instruction|password|token|click|message)\b',name,re.I)):
        return ''
    return name

def _gap_message(record, assessment, language):
    # Map to a small, factual vocabulary; manual notes are never pasted.
    gaps=set(assessment.get('website_gaps',[]))
    note=_norm(record.get('verified_gap')) if 'manually_attested_gap' in gaps else ''
    observed=''
    if 'mobile_viewport_hint_not_seen_on_sampled_page' in gaps or (
            re.search(r'\b(?:viewport|responsive viewport)\b',note) and re.search(r'\b(?:missing|no|not seen|no responsive|lacks)\b',note)):
        observed='viewport'
    elif 'meta_description_not_seen_on_sampled_page' in gaps or (
            re.search(r'\bmeta description\b',note) and re.search(r'\b(?:missing|no|not seen|lacks)\b',note)):
        observed='description'
    elif 'html_language_not_declared_on_sampled_page' in gaps:
        observed='language'
    if observed=='viewport':
        return {'en':'The reviewed page did not show a mobile viewport marker. ',
                'ar':'بالصفحة اللي فحصناها، ما ظهر مؤشر تهيئة العرض للموبايل. ',
                'ckb':'لە پەڕەی پشکنراو نیشانەی ڕێکخستنی شاشەی مۆبایل نەبینرا. '}.get(language,'')
    if observed=='description':
        return {'en':'The reviewed page did not show a meta-description marker. ',
                'ar':'بالصفحة اللي فحصناها، ما ظهر وصف الصفحة التعريفي. ',
                'ckb':'لە پەڕەی پشکنراو وەسفی پەڕە نەبینرا. '}.get(language,'')
    if observed=='language':
        return {'en':'The reviewed page did not declare its content language. ',
                'ar':'الصفحة اللي فحصناها ما محددة لغة المحتوى. ',
                'ckb':'پەڕەی پشکنراو زمانی ناوەڕۆکی دیاری نەکردووە. '}.get(language,'')
    return ''

def make_draft(record, assessment, *, approved=False, today=None):
    """Prepare unsent local-only language. Recompute instead of trusting supplied result."""
    if approved is not True or not isinstance(record,dict) or record.get('human_reviewed') is not True:
        return ''
    actual=assess(record,today=today)
    if (not isinstance(assessment,dict) or assessment!=actual or
        actual['eligibility']!='eligible' or actual['contact_permission']!='clear' or
        actual['kind'] not in ('business','project')):
        return ''
    service=_service(record)
    if service not in LABELS:
        service=next(iter(actual['matched_services']),None)
    if service not in LABELS:
        return ''
    english,arabic,kurdish=LABELS[service]
    lang=record.get('language','ar')
    if lang in ('ku','sorani'):lang='ckb'
    if actual['kind']=='project':
        if lang=='en':
            return f"Hello, I saw your request about {english}. I'm a software developer. I'd be happy to understand the scope and share a suitable approach. Is the project still open?"
        if lang=='ckb':
            return f"سڵاو، داواکارییەکەتان بۆ {kurdish}م بینی. من پەرەپێدەری نەرمەواڵەم. دەمەوێت زیاتر لە وردەکارییەکانی پرۆژەکە تێبگەم. ئایا هێشتا داواکارییەکە کراوەیە؟"
        return f"السلام عليكم، شفت طلبكم بخصوص {arabic}. آني مطوّر برمجيات. أحب أفهم تفاصيل المشروع وأقترح عليكم حل مناسب. بعدكم تبحثون عن تنفيذ المشروع؟"
    name = _business_name(record)
    observation=_gap_message(record,actual,lang)
    if lang=='en':
        hello=f"Hello {name} team" if name else "Hello"
        return f"{hello}, I'm a software developer. {observation}I work on {english}. Would you be open to discussing whether this could help your business?"
    if lang=='ckb':
        hello=f"سڵاو تیمی {name}" if name else "سڵاو"
        return f"{hello}، من لە بواری {kurdish} کار دەکەم. {observation}ئایا حەز دەکەن گفتوگۆ بکەین کە چۆن دەتوانێت یارمەتی کارەکەتان بدات؟"
    hello=f"السلام عليكم فريق {name}" if name else "السلام عليكم"
    return f"{hello}، آني مطوّر برمجيات. {observation}أشتغل بمجال {arabic}. إذا عندكم اهتمام، أقدر أقترح لكم حل يناسب طبيعة شغلكم."

