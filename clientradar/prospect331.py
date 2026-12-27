"""Typed, public pointers and additional software-service veto. Never fetch social platforms."""
from __future__ import annotations
import re,hashlib
from urllib.parse import urlsplit
from .agency33 import _norm
from .discovery import public_url

MODE='profile_first'
BANDS=(('linkedin.com/company','linkedin.com'),('linktr.ee','linktr.ee'),('behance.net','behance.net'),('solo.to','solo.to'))
def profile_search(spec,cursor,fields):
    from . import providers3 as p
    if type(cursor)!=int or cursor<0:return p._out(status='invalid')
    if cursor>=len(BANDS):return p._out(status='complete')
    _,country,lang,query,city,sector,service=fields;scope,host=BANDS[cursor]
    language='ku' if lang=='ckb' else lang
    words={'ar':'وكالة تسويق ودعاية خدمات','ku':'ئاژانسی مارکێتینگ ڕیکلام','en':'marketing advertising agency services'}.get(language,'marketing agency')
    # Countries from predefined sources, caller city already sanitized and bounded by providers3._spec.
    q='site:'+scope+' '+words+' '+str(city)+' '+p.COUNTRIES[country][0]+' '+query
    hits=p.v1.discover(q[:225],limit=p.INDEX_PAGE_SIZE,provider='agent_reach',timeout=14)
    rows=[];seen=set()
    for item in hits[:p.INDEX_PAGE_SIZE]:
        if not isinstance(item,dict) or item.get('provider')!='agent_reach':continue
        raw=item.get('url') or ''
        if not public_url(raw):continue
        parsed=urlsplit(raw);hostname=(parsed.hostname or '').lower().removeprefix('www.')
        parts=[s for s in parsed.path.split('/') if s]
        if parsed.scheme!='https' or parsed.query or parsed.fragment:continue
        if host=='linkedin.com':
            if hostname not in ('linkedin.com','iq.linkedin.com') or len(parts)!=2 or parts[0]!='company':continue
            raw='https://www.linkedin.com/company/'+parts[1]
        else:
            if hostname!=host or len(parts)!=1:continue
            raw='https://'+host+'/'+parts[0]
        if not re.fullmatch(r'[a-zA-Z0-9_.-]{2,80}',parts[-1]) or parts[-1].lower() in ('home','login','signup','directory','explore','pricing','gallery','jobs','search','blog','company'):continue
        if raw in seen:continue
        seen.add(raw);rows.append(p._row('public_profile_index',hashlib.sha256(raw.encode()).hexdigest(),'business',url=raw,provider='agent_reach',evidence='index_pointer',country_hint=country,city_hint=city,transient_only=True))
    return p._out(rows,cursor+1 if cursor+1<len(BANDS) else None,note='Public business profile/hub pointers only; no platform fetch, proof or outreach.',transient_only=True,counts={'screened':len(hits)})

SOFT=re.compile(r'\b(?:software|mobile apps?|mobile applications?|app development|mobile development|custom apps?|ERP|POS|CRM|SaaS|android apps?|ios apps?|programming|software systems?)\b|(?:تطبيق(?:ات)?(?:\s+(?:الهاتف|الموبايل|الجوال|ذکي[ةه]))?|برمجيات|حلول برمجي[ةه]|برامج محاسب|انظم[ةه] نقاط البيع|انظم[ةه] ادار[ةه] الموارد|بەرنامەسازی|نەرمەکاڵا|ئەپ(?:ەکان)?|ئەپليکەيشن|سیستەمی فرۆشتن)',re.I)
BUILD=re.compile(r'\b(?:develop(?:s|ed|ers?|ing|ment)?|build(?:s|ing)?|built|creat(?:e|ed|ing|ion)|programming|engineer(?:ing)?|implement(?:ation|ed|ing)?|custom|software development)\b|(?:برمج[ةه]|نبرمج|نطور|طورنا|تطوير|انشاء|ننشئ|بناء|نصمم|تصميم|تنفيذ|حلول برمجي|دروست|پەرەپێدان|بەرنامەسازی|گەشەپێدان)',re.I)
SELL=re.compile(r'\b(?:we|our (?:services|specialties|products|solutions)|services\s*:|specialties\s*:|custom software development|mobile app development|software development)\b|خدماتنا|نقدم|نطور|طورنا|بنينا|نصمم|نوفر|نبرمج|خزمەتگوزاري|دەکەين|پێشکەش|دروست دەکەين',re.I)
CONTEXT=re.compile(r"\b(?:not|never|don't|don’t|no|only use|hiring|vacancy|referr?al|recommended|recommend|partner|seeking|explainer|course|tutorial|learn|they|third.party|client's|client’s|outsourc\w*)\b|لا نقدم|لا نطور|لا نبرمج|ما نقدم|ما نبرمج|ما نطور|شريک|شرکاؤنا|طرف ثالث|دور[ةه]|نبحث عن|نستخدم|للبيع بالنياب[ةه]|لا نصمم|مو من خدماتنا|ناکەين|ناکات|هاوبەش|فێر|بەکاری دەهێنين",re.I)
DENIES_ALL=re.compile(r"(?:we (?:do not|don't|never) (?:offer|provide|build|develop).{0,20}(?:any |custom )?software|لا (?:نقدم|نطور|نبرمج).{0,16}(?:اي )?(?:برمجيات|خدمات برمجي[ةه]|حلول برمجي[ةه])|(?:نەرمەکاڵا|بەرنامەسازی).{0,25}ناکەين)",re.I)

def software_signal(text):
    value=_norm(text);states=set()
    for part in re.split(r'[.!?؟؛;\n]|\bbut\b|بەڵام|لکن',value):
        if not SOFT.search(part):continue
        if not CONTEXT.search(part) and (BUILD.search(part) or re.search(r'\bour services.{0,100}(?:mobile apps|software solutions)',part)) and SELL.search(part):states.add('offer')
        else:states.add('review')
    return 'offer' if 'offer' in states else 'review' if states else 'none'

def constrain(a,observations):
    from .agency33 import _url,_profile,_official_page
    # Do not attribute another profile/agency's software text to this card. The web gate
    # independently validates card IDs, date/freshness and sources; new positives can only veto.
    from .agency33 import _parse_time,TTL_DAYS
    from datetime import datetime,timezone
    now=datetime.now(timezone.utc)
    def fresh(o):
        at=_parse_time(o.get('checked_at'));return bool(at and 0<=(now.date()-at.date()).days<=TTL_DAYS and at<=now)
    owners={_url(o.get('source_url')) for o in observations if o.get('kind')=='profile' and o.get('result')=='official' and fresh(o) and _profile(_url(o.get('source_url')))}
    if len(owners)!=1:return a
    owner=next(iter(owners));inspected={_url(u) for o in observations if o.get('kind')=='links' and _url(o.get('profile_url'))==owner and fresh(o) for u in o.get('inspected_urls',[])}
    observed=[o for o in observations if o.get('kind')=='services' and _url(o.get('profile_url'))==owner and fresh(o) and _official_page(_url(o.get('source_url')),owner,inspected)]
    def forced(status,code,msg):
        return {**a,'status':status,'codes':[code]+a['codes'],'summary':msg,'reasons':[msg]+a['reasons']}
    for o in observed:
        value=o.get('text','');signal=software_signal(value)
        if signal=='offer' and not set(a['codes']) & {'wrong_owner','card_binding','location_mismatch'}:
            return forced('excluded','software_services_confirmed','الجهة تعرض بناء برمجيات أو تطبيقات أو أنظمة أعمال، حتى لو لم تعرض تصميم مواقع.')
    if a['status']!='qualified':return a
    if any(software_signal(o.get('text',''))=='review' and not DENIES_ALL.search(_norm(o.get('text',''))) for o in observed):
        return forced('pending','software_scope_ambiguous','النص يذكر برمجيات بسياق غير محسوم؛ لا يُفسّر تلقائياً كخدمة للوكالة أو كنفي.')
    if not any(o.get('scope')=='complete_official_list' or (o.get('scope')=='explicit_denial' and DENIES_ALL.search(_norm(o.get('text','')))) for o in observed):
        return forced('pending','software_scope_missing','نفي تصميم المواقع وحده لا ينفي تقديم تطوير برامج أو تطبيقات. افحص القائمة الرسمية أو تصريحاً يشمل البرمجيات.')
    return a
