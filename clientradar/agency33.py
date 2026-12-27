"""Manual, card-bound evidence gate for a specific marketing-agency campaign.

No network, scraping, outreach, model inference or global business qualification.
The caller supplies ONE current, attested snapshot and a trusted card ID.
A bounded negative search and a reviewed services list are never a claim of universal absence.
"""
from __future__ import annotations
import re
import unicodedata
from datetime import date, datetime, time, timezone
from urllib.parse import urlsplit, urlunsplit, parse_qs
from .discovery import CITIES, CITY_COUNTRY, COUNTRIES, public_url

TTL_DAYS = 90
KEYS = ('identity', 'profile', 'links', 'search', 'services')
SOCIAL = {'instagram.com','facebook.com','x.com','twitter.com','tiktok.com','youtube.com','linkedin.com','behance.net'}
HUB = {'linktr.ee','solo.to','beacons.ai','bio.site','linkin.bio','campsite.bio','taplink.cc','lnk.bio','linkbio.co','hoo.be','bio.link'}
SHARED = SOCIAL | HUB | {'wa.me','whatsapp.com','telegram.me','t.me','bit.ly','tinyurl.com','goo.gl','maps.app.goo.gl','g.page','google.com','google.iq','google.ae','duckduckgo.com','bing.com','search.yahoo.com','foursquare.com','github.com','github.io','reddit.com','pinterest.com','yelp.com','tripadvisor.com','maps.apple.com','wikipedia.org','openstreetmap.org','overturemaps.org','wikidata.org','share.google','threads.net','threads.com','snapchat.com'}
HOSTED = {'sites.google.com','github.io','wixsite.com','wordpress.com','blogspot.com','webflow.io','vercel.app','pages.dev','netlify.app','carrd.co','framer.website','notion.site','replit.app','myshopify.com','square.site'}
REDIRECTS = {'bit.ly','tinyurl.com','goo.gl','maps.app.goo.gl','share.google','t.co','l.instagram.com','l.facebook.com','lm.facebook.com','lnkd.in'}
RESERVED = set('p reel reels posts stories explore accounts account share sharing sharer links redirect link outbound login signin consent watch groups pages photos marketplace profile.php intent hashtag search company business directory home index health status policy privacy terms help support careers about legal ads API i follow dialog events video videos redirect.php l.php photo.php story.php'.lower().split())
OK = {'identity':{'marketing_agency','not_marketing_agency'},'profile':{'official'},'links':{'no_standalone'},'search':{'no_official_site'},'services':{'no_web_services','offers_web'},'standalone':{'confirmed'}}
HOLD = {'blocked','unknown','conflict','incomplete','unavailable','stale'}
REASONS = {
 'card_binding':'الدليل مو مربوط بنفس بطاقة الجهة.', 'invalid_evidence':'أكو دليل ناقص أو بصيغة غير صالحة.',
 'expired_evidence':'أكو دليل قديم ويحتاج مراجعة جديدة.', 'future_evidence':'تاريخ التحقق بالمستقبل.',
 'unresolved_evidence':'بعض الأدلة محجوبة أو غير محسومة أو متعارضة.', 'wrong_owner':'تعذّر ربط الدليل بنفس الحساب الرسمي.',
 'location_mismatch':'الموقع الجغرافي الموثق ما يطابق نطاق البحث.', 'not_agency':'الجهة الموثقة ليست وكالة تسويق.',
 'identity_missing':'ما توثّق نشاط وكالة تسويق وبلدها ومدينتها من الحساب الرسمي.',
 'profile_missing':'ما توثّق حساب عام رسمي لنفس الجهة.', 'links_missing':'روابط الحساب والصفحات الوسيطة ما انحسمت.',
 'search_missing':'ما اكتمل توثيق بحث موجّه بالمدينة واسم الجهة وحسابها.', 'services_missing':'ماكو قائمة خدمات رسمية كاملة أو نفي صريح لخدمات المواقع.',
 'unclassified_link':'أكو رابط خارجي أو تحويل غير محسوم؛ يحتاج تحديد مالكه ووجهته.', 'service_ambiguous':'نص الخدمات مبهم أو يتعارض ويا النتيجة المسجلة.',
 'standalone_confirmed':'أكو موقع مستقل موثّق للجهة، حتى لو مستضاف مجاناً.', 'web_services_confirmed':'الجهة تعلن تقديم تصميم أو تطوير المواقع.',
 'bounded_match':'وكالة تسويق؛ ما ظهر موقع مستقل ضمن الفحص الموثق، وما ظهرت خدمات مواقع ضمن الدليل الرسمي.',
}
def _s(x,n=2048):
    return x.strip() if isinstance(x,str) and len(x)<=n else ''
def _norm(s):
    s=unicodedata.normalize('NFKC',_s(s,5000)).casefold().translate(str.maketrans('أإآىیك','اااييک'))
    return re.sub(r'\s+',' ',''.join(c for c in s if c!='ـ' and not unicodedata.combining(c) and unicodedata.category(c)!='Cf')).strip()
def _key(s):
    return re.sub(r'[\W_]+','',_norm(s))
def _loc(val, options):
    key=_key(val)
    return next((code for code,alts in options.items() if key and any(key==_key(a) for a in (code,*alts))), '')
def _parse_time(x):
    if isinstance(x, datetime): return x.astimezone(timezone.utc) if x.tzinfo is not None else None
    if isinstance(x,date):return datetime.combine(x,time(),tzinfo=timezone.utc)
    x=_s(x,64)
    try:
        if re.fullmatch(r'\d{4}-\d{2}-\d{2}',x): return _parse_time(date.fromisoformat(x))
        if not re.match(r'\d{4}-\d{2}-\d{2}T',x): return None
        return _parse_time(datetime.fromisoformat(x.replace('Z','+00:00')))
    except (TypeError,ValueError,OverflowError):return None
def _url(x):
    if not _s(x,1200) or x.strip()!=x or not public_url(x): return ''
    p=urlsplit(x); host=(p.hostname or '').lower().removeprefix('www.')
    if p.scheme!='https' or any(t in p.path for t in ('%','//')) or any(t in ('.','..') for t in p.path.split('/')): return ''
    return urlunsplit(('https',host,p.path.rstrip('/'),p.query,''))
def _host(u): return urlsplit(u).hostname or ''
def _at(host,pool):return any(host==h or host.endswith('.'+h) for h in pool)
def _profile(u):
    p=urlsplit(u); h=_host(u); a=[x for x in p.path.split('/') if x]
    if h not in SOCIAL or p.query or not a or any(x.casefold() in RESERVED for x in a if x!='company'):return ''
    if h=='linkedin.com':
        if len(a)!=2 or a[0]!='company':return ''
    elif len(a)!=1 or (h in ('tiktok.com','youtube.com') and not a[0].startswith('@')):return ''
    return u if re.fullmatch(r'@?[\w.-]{2,100}',a[-1]) else ''
def _shared(u):
    h=_host(u); p=urlsplit(u)
    if not h:return True
    if h=='sites.google.com':return not re.match(r'^/(?:view|site)/[^/]+',p.path)
    if any(h.endswith('.'+s) for s in HOSTED):return False
    return _at(h,SHARED|REDIRECTS|HOSTED) or bool(re.fullmatch(r'(?:[a-z]+\.)?google\.[a-z]{2,4}(?:\.[a-z]{2,3})?',h))
def _urlset(x):
    if not isinstance(x,list) or not 1<=len(x)<=80:return set()
    vals={_url(v) for v in x}
    return vals if '' not in vals else set()
def _usable_negative_link(u):
    h=_host(u); p=urlsplit(u)
    if (_at(h,REDIRECTS) or re.search(r'/(?:url|redir(?:ect)?|away|out|l\.php|flx|linkshim)(?:/|$)',p.path,re.I)
            or any(k.lower() in {'u','url','target','redirect','redirect_uri','next','to','destination','href','link'} for k in parse_qs(p.query))):return False
    return _at(h,SOCIAL|HUB|{'t.me','telegram.me','wa.me','whatsapp.com','threads.net','threads.com','snapchat.com'})
def _official_page(src,prof,inspected):
    if src==prof:return True
    if src not in inspected:return False
    # An owner-linked, inspected hub may carry the owner's complete offerings.
    # A linked social account belonging to a client/partner is not automatically official.
    if _host(src) in HUB:
        alias=urlsplit(src).path.strip('/').split('/')[0].lstrip('@')
        return bool(alias and _key(alias)==_key(urlsplit(prof).path.split('/')[-1].lstrip('@')))
    if _host(src)==_host(prof):return src.startswith(prof+'/') and _usable_negative_link(src)
    return False
# Recognize likely web offerings in either word order, in three languages. Text
# alone is NEVER evidence of absence: scope and first-party source are mandatory.
_EN_WEB=r'\b(?:web(?:\s*site)?s?|landing[ -]pages?|online (?:stores?|shops?)|e[ -]?commerce(?: (?:sites?|stores?))?|wordpress|shopify|webflow|wix)\b'
_NEAR=r"(?:[\w'’ -]{0,45})"
_EN_ACT=r'\b(?:design(?:ers?|ing)?|develop(?:ers?|ing|ment)?|buil[dt](?:ing)?|creat(?:e|ing|ion)|implement(?:ation)?|making|make|cod(?:e|ing)|launch(?:ing)?)\b'
_AR_WEB=r'(?:مواقع|موقع|ويب\s*سايت|ويب|متاجر\s*(?:(?:ال)?الکتروني[ةه]|رقمي[ةه])|متجر\s*(?:ال)?الکتروني|صفحات?\s*(?:ال)?هبوط|وردبريس|ووردبريس|شوبيفاي)'
_AR_ACT=r'(?:تصميم|تطوير|برمج[ةه]|بناء|انشاء|نسوي|نسويلک|نبرمج|نطور|نصمم|تنفيذ|عمل)'
_K_WEB=r'(?:وێب\s*سایت|وێبسایت|ماڵپەڕ|فرۆشگای ئۆنلاین|پەڕەی نیشتنەوە)'
_K_ACT=r'(?:دروست|گەشەپێدان|گەشەدان|دیزاین|دیزاینی|پەرەپێدان|پەرەدان|بەرنامەسازی)'
WEB_WORDS=re.compile('|'.join((_EN_WEB,_AR_WEB,_K_WEB)),re.I)
PAIR=re.compile('|'.join(a+_NEAR+b for word,act in ((_EN_WEB,_EN_ACT),(_AR_WEB,_AR_ACT),(_K_WEB,_K_ACT)) for a,b in ((word,act),(act,word))),re.I)
DENY=re.compile(r"\b(?:we (?:do not|don't|don’t|never|cannot|can't|can’t) (?:offer|provide|design|develop|build|make|create)|we (?:offer|provide) no|we no longer (?:offer|provide))\b|(?:لا|ما)\s*(?:نقدم|نوفر|نصمم|نطور|نبرمج|نسوي|عدنا خدم[ةه])|(?:ناکەین|ناکەين|دروست ناکەین|پێشکەش ناکەین|نەکەین)")
CAVEAT=re.compile(r"\b(?:not|no|never|without|except|other|third.party|hiring|hire|wanted|seeking|looking for|partner|clients?|freelancer|might|perhaps|planning|previously|coming soon|need|want|referral|referred|outsourc\w*)\b|(?:(?<!\w)مو(?!\w)|ماکو|ليس|ليست|لا\s|ما\s|نحتاج|نبحث|شريک|عملاء|زباين|وظيف|توظيف|سابقا|قريبا|للغير|طرف ثالث)|(?:نا(?:کە|کەي)|پێويست|پێویست|هاوبەش|کڕیار|دەگەڕێ|نەک)")
NONWEB=re.compile(r'(?:photograph|video|branding|social media|marketing|advertis|campaign|poster|motion|graphic|content|print|تصوير|تسويق|تسویق|تصاميم|غرافيک|جرافيک|مونتاج|اعلان|محتوي|انتاج|منصات|سوشيال|سوشال|هوي[ةه]|دعاي[ةه]|چاپ|وێنە|میدیای|تۆڕە|مارکێتینگ|ڕیکلام|ڕێکلام|ڕاگەیاندن|بەڕێوەبردن|ڤیدیۆ|براند)')
PARTIAL=re.compile(r'\betc\b|\be\.g\b|\bamong (?:many )?others\b|and (?:much )?more|not limited to|for example|including but|وغيرها|والمزيد|علي سبيل المثال|و اکثر|وهتد|هتد|بۆ نموونە|\.{3}|…')
UNRELATED_NEG=re.compile(r'\bnot only\b|ليس فقط|مو بس|نەک تەنها|(?:never|not|لا|ما)\s+(?:stop|نتوقف)')
# Fold variant Arabic/Persian letters in both regex vocabulary and source text.
def _fold_pattern(rx):
    return re.compile(rx.pattern.translate(str.maketrans('أإآىیك','اااييک')),rx.flags)
WEB_WORDS, PAIR, DENY, CAVEAT, NONWEB, PARTIAL, UNRELATED_NEG=map(_fold_pattern,
    (WEB_WORDS,PAIR,DENY,CAVEAT,NONWEB,PARTIAL,UNRELATED_NEG))
DIRECT=re.compile(r'\b(?:we (?:offer|provide|build|develop|create)|our services(?: include|:))\s+(?:custom |professional )?(?:websites?|landing pages?|e[ -]?commerce (?:sites?|stores?)|online (?:shops?|stores?))\b|(?:نقدم|نوفر|نسوي)\s+(?:خدم[ةه]\s+)?(?:مواقع|متاجر الکتروني[ةه]|صفحات هبوط)')
def _offer_clause(c):
    if re.search(r'\b(?:they|their|competitors?|tutorial|learn(?:ing)?|course|training|example|journal|article|question|tips|trend|insight|guide|benefits?|what is|how to|recommend|ask|former(?:ly)?|used to|if|whether|can you)\b|مثال|دورة|دور[ةه] تدريب|کورس|تعلم|شرح|کيف|هل |سؤال|امثل[ةه]|خدماتهم|عندهم|خدمات شرک[ةه]|سەبارەت|نمونە|فێر|ئەوان',c):return False
    return bool(re.search(r"\bwe (?:also |can )?(?:offer|provide|speciali[sz]e|build|design|develop|create|make)|\bour (?:full )?(?:services|offerings|packages)\b|\bservices?\s*[:：]|خدماتنا|نقدم|نوفر|نصمم|نسوي|نطور|نبرمج|خزمەتگوزارييەکانمان|پێشکەش دەکەين",c) or
        re.match(r'^(?:web(?:site)?|landing[ -]page|e[ -]?commerce|online store|wordpress|shopify|design(?:ing)?|development|building|تصميم|تطوير|برمج[ةه]|بناء|انشاء|دروستکردن|ديزاين|پەرەپێدان)',c))
def advertises_web_services(text):
    """A strict hint from already-verified first-party copy, not ownership or absence.
    Use only to veto a potential match. False is NOT proof of no web services.
    """
    return _service_text(text)=='offer' and bool(re.search(
        r"\bwe (?:also |can )?(?:offer|provide|speciali[sz]e|build|design|develop|create|make)|\bour (?:full )?(?:services|offerings|packages)\b|خدماتنا|نقدم|نوفر|نصمم|نسوي|نطور|نبرمج|خزمەتگوزارييەکانمان|پێشکەش دەکەين",_norm(text)))
GENERIC_NAME={'agency','media','marketing','advertising','design','studio','social','creative','company','official','group','iq','iraq','co','agencies','ميديا','وکالة','وکاله','شرکة','شرکه','تسويق','للتسويق'}
def _anchored(q,anchors):
    # Whole normalized words/phrases only; 'Acme Media' and 'Other Media' do
    # not match just because both have 'media'. Compact spelling may represent
    # a contiguous full handle, e.g. 'fictional.nebula.qa' or 'Fictional Nebula QA'.
    words=[_key(w) for w in re.findall(r'\w+',q)]
    return bool({''.join(words[i:i+j]) for i in range(len(words)) for j in range(1, min(6,len(words)-i)+1)} & anchors)
def _search_results(u,queries,anchors):
    p=urlsplit(u); h=_host(u)
    googles={'google.com','google.iq','google.com.iq','google.ae','google.com.sa','google.com.kw','google.com.qa','google.com.bh','google.com.om','google.co.uk'}
    kinds={'bing.com':('/search','q'),'search.yahoo.com':('/search','p'),
           'duckduckgo.com':('','q'),'search.brave.com':('/search','q'),'search.yahoo.co.jp':('/search','p')}
    if h in googles:path,key='/search','q'
    elif h in kinds:path,key=kinds[h]
    else:return False
    if p.path.rstrip('/')!=path:return False
    actual=parse_qs(p.query).get(key,[])
    if len(actual)!=1:return False
    words={_norm(w) for w in re.findall(r'[\w.-]+',actual[0])}
    return _anchored(actual[0],anchors) and any(
        words and words<={_norm(w) for w in re.findall(r'[\w.-]+',q)} for q in queries)
def _denies_web(c):
    # Require the denial to govern the web offering, not some other service.
    # Ambiguous codeswitches, double negatives, and indirect quotes are held.
    d=DENY.search(c)
    if not d or re.search(r'\band (?:we |can |also |build|offer|design|develop)|\b(?:even if|unless|yet)\b|وايضا|ونقدم|ونسوي|ونصمم|ونوفر|ونطور|وكذلك|ەڵام',c):return False
    clause=c[d.start():]
    if re.search(r'\b(?:logo|print|branding|photography|video|social media)\b|شعار|تصوير|اعلان|براند|وێنە',clause):return False
    first_person=not re.search(r'\b(?:they|vendor|agency|said|says|claim)\b|يقول|تقول|يذکر|وتي|گوت',c[:d.start()])
    return first_person and (d.start()==0 or (bool(re.search(_K_WEB,c)) and d.end()==len(c)))
def _site_note(value):
    note=_norm(_s(value,2500))
    # A reviewer selecting 'confirmed' while documenting uncertainty/another
    # owner must not exclude the card merely because a domain was mentioned.
    if len(note)<8:return False
    return not bool(re.search(r"\b(?:not (?:theirs?|owned|official|linked|confirmed|verified|their)|isn['’]t theirs|unverified|unrelated|maybe|possibly|unclear|unknown|unconfirmed|could be|appears to|looks like|might be|third.party|someone else|different (?:agency|owner|company))\b|(?:مو|ليس|ليست)\s+(?:موقعهم|موقعها|تابع|رسمي)|غير (?:مؤکد|موثق|تابع|رسمي)|ما نعرف|مو متاکد|جهة اخري|ربما|احتمال|نامعلوم|ناديار|لایەنی تر|لایەني تر|هي ئەوان نييە",note))
# A flattened service menu often loses line breaks in a public profile view.
# Only recognize whole, explicitly enumerated headings, never a substring of
# an arbitrary claim. A bounded token scanner avoids ambiguous regex backtracking.
_MENU_WEB=frozenset(('web design','website design','web development','website development',
                     'web & app development','web and app development','web/app development',
                     'web / app development','responsive web design','responsive website design',
                     'responsive web development','responsive website development',
                     'mobile-first web design','mobile-first website design'))
_MENU_OTHER=frozenset(('branding','social media','content creation','graphic design',
                       'photography','video production','digital marketing','marketing','advertising',
                       'e-commerce platform','e-commerce platforms','ecommerce platform','ecommerce platforms'))
_MENU_LABEL=re.compile(r'(?:'+'|'.join(re.escape(x) for x in sorted(_MENU_WEB|_MENU_OTHER,key=lambda v:(-len(v),v)))+r')(?=$|[\s,;|·•،؛])')
_MENU_SEPARATOR=re.compile(r'[\s,;|·•،؛]+')
def _exact_service_headings_offer(t):
    if not 7<=len(t)<=512 or '?' in t or '؟' in t or CAVEAT.search(t) or PARTIAL.search(t) or UNRELATED_NEG.search(t):
        return False
    t=t.strip(' ,;|·•،؛')
    i=0; web=False
    while i<len(t):
        label=_MENU_LABEL.match(t,i)
        if not label:return False
        web=web or label.group() in _MENU_WEB
        i=label.end()
        if i==len(t):return web
        sep=_MENU_SEPARATOR.match(t,i)
        if not sep:return False
        i=sep.end()
    return False

# An explicitly action-bearing service heading can describe a delivered
# web product by contrasting it with a brochure. Limit the exception to an
# entire affirmative deliverable sentence and the non-web comparator; never
# discard a generic negation or infer services from a bare noun heading.
_MENU_CONTRAST=re.compile(
    r'(?:websites?|web (?:sites?|platforms?|apps?))'
    r'(?: and (?:websites?|web (?:sites?|platforms?|apps?)))*'
    r' (?:built|designed|developed|created) as (?:products|business tools|sales tools)'
    r', not (?:a )?(?:brochure|brochures)\.?')
def _exact_service_heading_contrast(t):
    if len(t)>512:return False
    title,sep,description=t.partition(':')
    return bool(sep and title.strip() in _MENU_WEB
                and _MENU_CONTRAST.fullmatch(description.strip()))

# A leading Arabic conjunction can continue an affirmative service catalog.
# Interpret it only in a whole-input, exact finite menu. Never turn detached
# hiring/denial/third-party sentences into a new offer.
# Whole continuation grammar: bounded explicit action(s) + known web object.
# An arbitrary suffix can negate availability, refer to another agency, or
# indicate hiring. Never remove conjunction from free-form descriptions.
_AR_CONT_ACTIONS=tuple(map(_norm,('تصميم','تطوير','برمجة','صيانة','بناء','إنشاء','نصمم','نطور','نبرمج')))
_AR_CONT_WEB_OBJECTS=tuple(map(_norm,(
    'المواقع','المواقع الإلكترونية','مواقع','مواقع إلكترونية',
    'مواقع الويب','الويب سايت','ويب سايت','الويب','ويب',
    'المتاجر الإلكترونية','متاجر إلكترونية','المتجر الإلكتروني','متجر إلكتروني',
    'صفحات الهبوط','صفحات هبوط','صفحة الهبوط','صفحة هبوط',
    'المواقع والتطبيقات','المواقع الإلكترونية والتطبيقات',
)))
def _ar_cont_alternation(values):
    return '(?:'+'|'.join(re.escape(v) for v in sorted(set(values),key=lambda v:(-len(v),v)))+')'
_AR_CONT_ACTION=_ar_cont_alternation(_AR_CONT_ACTIONS)
_AR_CONT_WEB_OBJECT=_ar_cont_alternation(_AR_CONT_WEB_OBJECTS)
_AR_EXACT_HEADING=re.compile(_AR_CONT_ACTION+'(?: و'+_AR_CONT_ACTION+'){0,3} '+_AR_CONT_WEB_OBJECT)
_AR_CONTINUED_ACTION=re.compile('و'+_AR_EXACT_HEADING.pattern)
def _exact_ar_service_menu(t):
    # Validate the entire input before interpreting a single conjunction.
    # No clause may be discarded: a detached suffix could deny availability,
    # ownership, or intent. A trailing dot is purely formatting.
    if not 7<=len(t)<=512:return False
    if t.endswith('.'):t=t[:-1].rstrip()
    parts=[p.strip() for p in re.split(r'[,;،؛|·•]',t)]
    if not 2<=len(parts)<=8 or any(not 1<=len(p)<=160 for p in parts):return False
    if not _AR_EXACT_HEADING.fullmatch(parts[0]):return False
    seen_conjunction=False
    for part in parts[1:]:
        if _AR_CONTINUED_ACTION.fullmatch(part):seen_conjunction=True
        elif not _AR_EXACT_HEADING.fullmatch(part):return False
    return seen_conjunction


def _service_text(text):
    t=_norm(text)
    # Marketing a merchant's online store is not building one. Other web/app terms
    # in the same sentence remain visible to the positive/ambiguity gate.
    t=re.sub(r'\be[ -]?commerce marketing\b|تسويق المتاجر الالکتروني[ةه]','digital marketing',t)
    if len(t)<7:return 'ambiguous'
    # An ellipsis/partial qualifier can otherwise disappear during splitting.
    if WEB_WORDS.search(t) and PARTIAL.search(t):return 'ambiguous'
    if _exact_service_headings_offer(t) or _exact_service_heading_contrast(t) or _exact_ar_service_menu(t):return 'offer'
    chunks=[c.strip() for c in re.split(r'[.!?;\n؛؟،]|\bbut\b|\bhowever\b|ولکن|لکن|بەڵام',t) if c.strip()]
    tags=set()
    for c in chunks:
        if not WEB_WORDS.search(c):continue
        if UNRELATED_NEG.search(c) or PARTIAL.search(c):tags.add('ambiguous')
        elif _denies_web(c) and PAIR.search(c) and not re.search(r'\b(?:partners?|clients?|they|third.party)\b|شريک|عملاء|هاوبەش|کڕیار',c):tags.add('denial')
        elif (PAIR.search(c) or DIRECT.search(c)) and not CAVEAT.search(re.sub(r'\bfor (?:our )?clients\b','',c)) and _offer_clause(c) and '?' not in t and '؟' not in t:tags.add('offer')
        else:tags.add('ambiguous')
    if len(tags)>1 or 'ambiguous' in tags:return 'ambiguous'
    if tags:return tags.pop()
    return 'list' if NONWEB.search(t) and not PARTIAL.search(t) else 'ambiguous'

def qualify_agency(observations, *, country='', city='', now=None, card_id='', _receipt_pairs=()):
    """Evaluate one human/API-attested evidence snapshot. Never fetch or send."""
    checks=dict.fromkeys(KEYS,False); holds=set(); exclusions=set()
    current=datetime.now(timezone.utc) if now is None else _parse_time(now)
    card=_s(card_id,256); rows=[]
    if not card:holds.add('card_binding')
    if current is None or not isinstance(observations,(list,tuple)) or len(observations)>200:
        holds.add('invalid_evidence'); observations=[]
    for raw in observations:
        if not isinstance(raw,dict):holds.add('invalid_evidence');continue
        if not card or _s(raw.get('card_id'),256)!=card:holds.add('card_binding');continue
        k=_s(raw.get('kind'),24); r=_s(raw.get('result'),40)
        if k not in OK:holds.add('invalid_evidence');continue
        if r in HOLD:holds.add('unresolved_evidence');continue
        src=_url(raw.get('source_url')); at=_parse_time(raw.get('checked_at'))
        if r not in OK[k] or not src or at is None:holds.add('invalid_evidence');continue
        if at>current:holds.add('future_evidence');continue
        if (current.date()-at.date()).days>TTL_DAYS:holds.add('expired_evidence');continue
        rows.append((k,r,src,raw))
    profiles={src for k,r,src,o in rows if k=='profile' and _profile(src)}
    prof=next(iter(profiles)) if len(profiles)==1 else ''
    checks['profile']=bool(prof)
    if len(profiles)>1:holds.add('wrong_owner')
    identity_locations=set(); agency_names=set(); scoped=[]; external=set()
    country_key=_loc(country,COUNTRIES); city_key=_loc(city,CITIES) or _key(city)
    for k,r,src,o in rows:
        if k=='profile':
            if not _profile(src):holds.add('wrong_owner')
            continue
        if (src if k=='identity' else _url(o.get('profile_url')))!=prof or not prof:
            holds.add('wrong_owner');continue
        if k=='identity':
            c=_loc(o.get('country'),COUNTRIES)
            area=_loc(o.get('city'),CITIES) or _key(o.get('city'))
            if not c or not area or not any(ch.isalpha() for ch in area) or area in {'unknown','unknowncity','unconfirmed','notavailable','notknown','none','null','na','نامعلوم','غيرمعروف','غيرمحدد','ناديار'}:
                holds.add('identity_missing');continue
            if area in CITY_COUNTRY and CITY_COUNTRY[area]!=c:holds.add('location_mismatch');continue
            identity_locations.add((c,area)); agency_names.add(_norm(_s(o.get('agency_name'),150)))
            if (country and c!=country_key) or (city and area!=city_key):holds.add('location_mismatch');continue
            if r=='not_marketing_agency':exclusions.add('not_agency')
            else:checks['identity']=True
            continue
        scoped.append((k,r,src,o))
    if len(identity_locations)>1:holds.add('location_mismatch')
    for k,r,src,o in scoped:
        if k!='links':continue
        seen=_urlset(o.get('inspected_urls'))
        if prof not in seen or src not in seen or (src!=prof and _host(src) not in HUB):
            holds.add('links_missing');continue
        if any(not _usable_negative_link(u) for u in seen):holds.add('unclassified_link');continue
        external.update(seen);checks['links']=True
    for k,r,src,o in scoped:
        if k=='standalone':
            if (not _shared(src) and _site_note(o.get('note'))):exclusions.add('standalone_confirmed')
            else:holds.add('unclassified_link')
        elif k=='services':
            if not _official_page(src,prof,external):
                holds.add('wrong_owner');continue
            text=_s(o.get('text'),5000); label=_service_text(text); scope=_s(o.get('scope'),40)
            if r=='offers_web' and label=='offer':exclusions.add('web_services_confirmed')
            elif r=='no_web_services' and ((scope=='explicit_denial' and label=='denial') or
                  (scope=='complete_official_list' and label in ('list','denial'))):
                checks['services']=True
            else:holds.add('service_ambiguous')
        elif k=='search':
            qs=o.get('queries'); urls=_urlset(o.get('checked_urls'))
            if not isinstance(qs,list) or not 2<=len(qs)<=40:holds.add('search_missing');continue
            queries=set(_norm(_s(q,512)) for q in qs)
            handle=urlsplit(prof).path.rstrip('/').rsplit('/',1)[-1].lstrip('@')
            cities={x[1] for x in identity_locations}
            names={_norm(n) for a in cities for n in (*CITIES.get(a,()),a)}
            anchors={_key(w) for w in re.split(r'[\W_]+',handle) if len(_key(w))>=2}
            anchors|={_key(n) for n in agency_names if len(_key(n))>=2}
            anchors.add(_key(handle)); anchors-=GENERIC_NAME
            qloc={q for q in queries if _anchored(q,anchors) and any(re.search(r'(?<!\w)'+re.escape(n)+r'(?!\w)',q) for n in names) and len(q.split())>=2}
            qhandle={q for q in queries if _anchored(q,{_key(handle)})}
            if ('' in queries or len(queries)<2 or not any(l!=h for l in qloc for h in qhandle)
                or prof not in urls or len(urls)<2 or src==prof or src not in urls
                or len({_host(u) for u in urls})<2 or not (_search_results(src,queries,anchors) or (tuple(sorted(queries)) in _receipt_pairs and len(_s(o.get('note'),480))>=24 and src in urls))):holds.add('search_missing');continue
            checks['search']=True
    for k in KEYS:
        if not checks[k]:holds.add(k+'_missing')
    # Positive exclusions require a fresh owner anchor. An explicit contradictory
    # identity/owner blocks exclusion as well as qualification. A verified site
    # outweighs a bounded search miss; the latter never proves absolute absence.
    uncertain_owner=bool({'wrong_owner','card_binding','location_mismatch'} & holds) or len(profiles)!=1
    if checks['identity'] and 'not_agency' in exclusions:
        holds.add('unresolved_evidence');uncertain_owner=True
    if exclusions and not uncertain_owner:
        status='excluded'; codes=sorted(exclusions)
    elif holds or exclusions:
        status='pending'; codes=sorted(holds | (exclusions if not holds else set()))
    else:
        status='qualified';codes=['bounded_match']
    return {'status':status,'codes':codes,'reasons':[REASONS[c] for c in codes], 'checks':checks,
            'summary':{'qualified':REASONS['bounded_match'],'excluded':'مستبعد من حملة وكالات التسويق.','pending':'قيد التحقق؛ مو جاهز للتواصل.'}[status]}
