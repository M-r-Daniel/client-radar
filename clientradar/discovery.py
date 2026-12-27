"""Build bounded public-index plans; keep pointers transient and reviews explicit."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import date, timedelta
from urllib.parse import urlsplit, urlunsplit
import re
import unicodedata

COUNTRIES = {
    'IQ': ('Iraq', 'العراق', 'عێراق'), 'SA': ('Saudi Arabia', 'السعودية', 'سعودیە'),
    'AE': ('United Arab Emirates', 'الإمارات', 'ئیمارات'),
    'QA': ('Qatar', 'قطر', 'قەتەر'), 'KW': ('Kuwait', 'الكويت', 'کوێت'),
    'BH': ('Bahrain', 'البحرين', 'بەحرەین'), 'OM': ('Oman', 'عُمان', 'عومان'),
}
LANGS = ('en', 'ar', 'ckb')
SOURCES = {
    'x': ('x.com', 'twitter.com'), 'reddit': ('reddit.com',),
    'linkedin': ('linkedin.com',), 'upwork': ('upwork.com',),
    'freelancer': ('freelancer.com',),
    'kaasb': ('kaasb.com',), 'ungm': ('ungm.org',),
    'himalayas': ('himalayas.app',), 'remotive': ('remotive.com',),
}
MODE_SOURCES = {
    'business': ('public_web',),
    'buyer_project': ('x', 'reddit', 'linkedin', 'upwork', 'freelancer', 'kaasb'),
    'employment': ('linkedin', 'himalayas', 'remotive'),
    'tender': ('ungm',),
}
TERMS = {
    'business': ('business official', 'نشاط تجاري', 'بازرگانی'),
    'buyer_project': ('"looking for" freelance project', 'مطلوب مستقل تنفيذ مشروع', 'گەڕان بۆ فریلانسەر پڕۆژە'),
    'employment': ('job vacancy', 'وظيفة شاغرة', 'هەلی کار'),
    'tender': ('tender solicitation', 'مناقصة دعوة تقديم عروض', 'بانگەوازی تەندەر'),
}
CITIES = {
    'erbil': ('Erbil', 'أربيل', 'هەولێر'), 'baghdad': ('Baghdad', 'بغداد', 'بەغدا'),
    'basra': ('Basra', 'البصرة', 'بەسرە'), 'sulaymaniyah': ('Sulaymaniyah', 'السليمانية', 'سلێمانی'),
    'mosul': ('Mosul', 'الموصل', 'مووسڵ'), 'duhok': ('Duhok', 'دهوك', 'دهۆک'),
    'najaf': ('Najaf', 'النجف', 'نەجەف'), 'kirkuk': ('Kirkuk', 'كركوك', 'کەرکووک'),
    'riyadh': ('Riyadh', 'الرياض', 'ڕیاز'), 'dubai': ('Dubai', 'دبي', 'دوبەی'),
    'doha': ('Doha', 'الدوحة', 'دەوحە'), 'muscat': ('Muscat', 'مسقط', 'مەسقەت'),
    'manama': ('Manama', 'المنامة', 'مەنەما'), 'kuwait city': ('Kuwait City', 'مدينة الكويت', 'شاری کوێت'),
}
CITY_COUNTRY = {
    'erbil': 'IQ', 'baghdad': 'IQ', 'basra': 'IQ', 'sulaymaniyah': 'IQ', 'mosul': 'IQ', 'duhok': 'IQ',
    'najaf': 'IQ', 'kirkuk': 'IQ', 'riyadh': 'SA', 'dubai': 'AE', 'doha': 'QA', 'muscat': 'OM',
    'manama': 'BH', 'kuwait city': 'KW',
}
SERVICES = {
    'website': ('website development', 'تصميم موقع إلكتروني', 'دروستکردنی ماڵپەڕ'),
    'web app': ('web app', 'تطبيق ويب', 'ئەپڵیکەیشنی وێب'),
    'mobile app': ('mobile app', 'تطبيق موبايل', 'ئەپڵیکەیشنی مۆبایل'),
    'pos': ('point of sale software', 'برنامج نقاط بيع', 'سیستەمی فرۆشتن POS'),
    'erp': ('ERP software', 'برنامج إدارة موارد ERP', 'سیستەمی ERP'),
}
SECTOR_WORDS = {
    'restaurant': ('restaurant', 'مطعم', 'چێشتخانە'), 'retail': ('retail store', 'متجر', 'فرۆشگا'),
    'healthcare': ('clinic', 'عيادة', 'کلینیک'), 'jewelry': ('jewelry shop', 'محل صياغة', 'زێڕنگەری'),
    'construction': ('construction company', 'شركة مقاولات', 'کۆمپانیای بیناسازی'),
    'education': ('training provider', 'مركز تدريب', 'ناوەندی ڕاهێنان'),
    'marketing': ('marketing agency', 'وكالة تسويق', 'ئاژانسی مارکێتینگ'),
}


def terms(value: str, *, bound: int = 65) -> str:
    """Strip search operators and reject emails, phone-like sequences and hidden Unicode controls."""
    if not isinstance(value, str) or len(value) > bound * 3:
        raise ValueError('expected bounded public search text')
    s = unicodedata.normalize('NFKC', value)
    if '@' in s or re.search(r'\d(?:[\d .()+-]*\d){5}', s):
        raise ValueError('personal identifiers are not search inputs')
    s = ' '.join(''.join(ch if unicodedata.category(ch)[0] in 'LMN' or ch in ' -' else ' '
                         for ch in s).split())[:bound].strip(' -')
    if re.search(r'(?i)\b(?:site|inurl|intitle|filetype|cache|related|after|before)\b', s):
        raise ValueError('search operators are configured by ClientRadar')
    return s


def _word(value: str, choices: dict, i: int) -> str:
    value = terms(value)
    folded = value.casefold()
    if folded in choices:
        return choices[folded][i]
    return next((v[i] for v in choices.values() if folded in [x.casefold() for x in v]), value)


@dataclass(frozen=True)
class Query:
    mode: str
    source: str
    country: str
    language: str
    query: str
    city: str = ''
    sector: str = ''
    service: str = ''


def _all_queries(mode: str, countries=('IQ',), *, city='', sector='', service='website',
                 languages=('ar', 'ckb', 'en'), sources=None):
    if not isinstance(mode, str) or mode not in MODE_SOURCES:
        raise ValueError('unknown mode')
    countries = tuple(dict.fromkeys(countries))
    languages = tuple(dict.fromkeys(languages))
    sources = MODE_SOURCES[mode] if sources is None else tuple(dict.fromkeys(sources))
    if not countries or any(c not in COUNTRIES for c in countries):
        raise ValueError('countries must be ISO codes in Iraq/GCC')
    if not languages or any(l not in LANGS for l in languages):
        raise ValueError('languages must be en/ar/ckb')
    if not sources or any(s not in MODE_SOURCES[mode] for s in sources):
        raise ValueError('source not permitted for the selected mode')
    city, sector, service = terms(city), terms(sector), terms(service)
    if city and len(countries) != 1:
        raise ValueError('select one country when filtering by city')
    if city:
        city_key = next((k for k, vals in CITIES.items() if city.casefold() in
                         [x.casefold() for x in vals]), None)
        if city_key and CITY_COUNTRY[city_key] != countries[0]:
            raise ValueError('selected city does not belong to selected country')
    pool = []
    for lang in languages:
        i = LANGS.index(lang)
        for c in countries:
            for src in sources:
                if src == 'kaasb' and c != 'IQ':
                    continue
                loc = ' '.join(f'"{x}"' for x in (_word(city, CITIES, i), COUNTRIES[c][i]) if x)
                subject = _word(sector, SECTOR_WORDS, i) if mode == 'business' else _word(service, SERVICES, i)
                subject = subject or ('local business', 'نشاط محلي', 'کاری خۆماڵی')[i]
                focus = ' '.join(x for x in (loc, f'"{subject}"', TERMS[mode][i]) if x)
                prefix = '' if src == 'public_web' else 'site:' + SOURCES[src][0] + ' '
                pool.append(Query(mode, src, c, lang, prefix + focus, city, sector, service))
    if not pool:
        raise ValueError('no selected source serves the selected markets')
    # The catalogue is bounded. Serve a deterministic prefix with
    # symmetric counts instead of exhausting the first language or market.
    chosen = []
    used = Counter()
    axes = lambda q: (('source', q.source), ('country', q.country), ('language', q.language))
    def priority(q):
        count = tuple(used[a] for a in axes(q))
        # When restricted sources block a perfect match, prefer the unrepresented
        # market, then source and language; resume covers every valid combination.
        return (-count.count(0), count[1] != 0, count[0] != 0, count[2] != 0,
                tuple(sorted(count, reverse=True)))
    while pool:
        index = min(range(len(pool)), key=lambda i: priority(pool[i]))
        q = pool.pop(index)
        chosen.append(q)
        used.update(axes(q))
    return chosen


def plan_page(mode: str, countries=('IQ',), *, cursor=0, max_plans=24, **fields):
    """Return a balanced page; reuse the cursor only with the identical query parameters."""
    if type(cursor) is not int or cursor < 0 or type(max_plans) is not int or not 1 <= max_plans <= 72:
        raise ValueError('invalid plan cursor or limit')
    expected = _all_queries(mode, countries, **fields)
    total = len(expected)
    if cursor > total:
        raise ValueError('cursor beyond plan range')
    end = min(cursor + max_plans, total)
    return {'queries': expected[cursor:end], 'total': total, 'remaining': total - end,
            'next_cursor': end if end < total else None}


def plan(mode: str, countries=('IQ',), *, max_plans=24, **fields):
    """Compatibility convenience. Use plan_page for full continuation metadata."""
    return plan_page(mode, countries, max_plans=max_plans, **fields)['queries']


def public_url(value: object) -> str:
    """Conservative public URL syntax, never fetched here. Drop query/fragment and credentials."""
    if not isinstance(value, str) or len(value) > 1200:
        return ''
    if re.search(r'[\x00-\x20\x7f\\]', value.strip()):
        return ''
    try:
        p = urlsplit(value.strip())
        host = (p.hostname or '').encode('idna').decode('ascii').lower()
        if (p.scheme not in ('http', 'https') or p.username is not None or p.password is not None
                or p.port is not None or not re.fullmatch(r'(?:[a-z0-9-]+\.)+[a-z]{2,63}', host)
                or host.endswith(('.local', '.internal', '.test', '.invalid', '.localhost', '.onion'))):
            return ''
        return urlunsplit((p.scheme, host, p.path or '/', '', ''))
    except (UnicodeError, ValueError):
        return ''


def source_match(source: str, value: object) -> str:
    normalized = public_url(value)
    if not normalized:
        return ''
    host = urlsplit(normalized).hostname
    path = urlsplit(normalized).path
    if source != 'public_web' and not any(host == suffix or host.endswith('.' + suffix)
                                         for suffix in SOURCES.get(source, ())):
        return ''
    paths = {
        'x': r'^/[^/]+/status/[0-9]+/?$', 'reddit': r'^/r/[^/]+/comments/[a-z0-9]+(?:/.*)?$',
        'linkedin': r'^/(posts/[^/]+|feed/update/urn:li:activity:[0-9]+|jobs/view/[^/]+)/?$',
        'upwork': r'^/(?:freelance-jobs/apply/[^/]+|jobs/[^/]+)/?$',
        'freelancer': r'^/projects/[^/]+/[^/]+/?$',
        'kaasb': r'^/(?:en/)?jobs/[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}/?$', 'ungm': r'^/Public/Notice/[0-9]+/?$',
        'himalayas': r'^/companies/[^/]+/jobs/[^/]+/?$', 'remotive': r'^/remote-jobs/[^/]+/[^/]+/?$',
    }
    if source in paths and not re.search(paths[source], path, re.I):
        return ''
    return normalized.rstrip('/')


def find_pointers_page(queries, discover, *, cursor=0, per_query=5):
    """One call per step. Use the returned cursor after the adapter's normal backoff."""
    if type(cursor) is not int or not 0 <= cursor <= len(queries) or not 1 <= per_query <= 5:
        raise ValueError('invalid discovery cursor or public cap')
    if cursor == len(queries):
        return {'pointers': [], 'attempted_source': None, 'next_cursor': None, 'remaining': 0}
    q = queries[cursor]
    if not isinstance(q, Query) or not any(
        q == permitted for permitted in plan(q.mode, (q.country,), city=q.city, sector=q.sector,
                                             service=q.service, languages=(q.language,), sources=(q.source,))
    ):
        raise ValueError('queries must come from the validated public discovery planner')
    # Do not advance if the provider raises rate-limit/unavailability; retry the same
    # cursor under the existing worker's backoff, without a fallback provider.
    rows = discover(q.query, limit=per_query, provider='agent_reach') or []
    if not isinstance(rows, list):
        raise ValueError('unexpected adapter result type')
    out, seen = [], set()
    for row in rows[:per_query]:
        if not isinstance(row, dict) or row.get('provider') != 'agent_reach':
            continue
        url = source_match(q.source, row.get('url'))
        if url and url not in seen:
            seen.add(url)
            out.append({'mode': q.mode, 'source': q.source, 'country_hint': q.country,
                        'url': url, 'evidence': 'index_pointer', 'transient_only': True,
                        'status': 'needs_review'})
    left = len(queries) - cursor - 1
    return {'pointers': out, 'attempted_source': q.source, 'remaining': left,
            'next_cursor': cursor + 1 if left else None}


def find_pointers(queries, discover, *, max_calls=1, per_query=5):
    """Compatibility path: first step only. Use find_pointers_page to rotate sources."""
    if max_calls != 1:
        raise ValueError('only one approved public call per step')
    return find_pointers_page(tuple(queries), discover, per_query=per_query)['pointers']


SELLER = re.compile(r"\b(i (?:offer|provide|build) (?:web|app|software)|available for (?:work|hire)|hire me|my services|"
                    r"i am (?:a )?(?:web developer|designer) looking for|looking for (?:a )?job)\b|"
                    r"أقد[مّ]م.{0,20}خدمات|نقدم خدمات|أعرض خدماتي|أصمم لك|متاح للعمل|(?:أبحث|ابحث) عن (?:عمل|وظيفة|زبائن|عملاء)|گەڕان بۆ کار|خزمەتگوزارییەکانم|بەردەستم بۆ کار", re.I)
EMPLOYMENT = re.compile(r"\b(full[- ]time|part[- ]time|salary|employment|join our team|permanent position|"
                        r"internship)\b|دوام (?:كامل|جزئي)|موظف بدوام|راتب شهري|کارمەندی", re.I)
TENDER = re.compile(r"\b(tender|solicitation|request for proposals|rfp|rfq|procurement)\b|"
                    r"مناقص[ةه]|طلب تقديم عروض|بانگەوازی تەندەر", re.I)
BUYER = re.compile(r"\b(?:looking for|need(?:s|ed)?|want(?:s|ed)?|seeking|looking to hire|commission)\b|"
                   r"نحتاج|أحتاج|احتاج|مطلوب|أبحث عن|ابحث عن|اريد|أريد|داوا دەکەین|گەڕان بۆ|پێویستمان|پێویستم", re.I)
PROJECT = re.compile(r"\b(freelance|project|deliverables?|fixed[- ]price|budget|build (?:a|our)|"
                     r"redesign|commission)\b|مشروع|مستقل|ميزانية|إعادة تصميم|تنفيذ|پڕۆژە|فریلانس", re.I)
ROUTE = {'buyer_project': 'buyer', 'employment': 'employer', 'tender': 'procurer'}


def _date(value):
    if isinstance(value, str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
        try:
            return date.fromisoformat(value)
        except ValueError:
            pass
    return None


# Contextual hiring/solicitation signals, not 'employment agency' or 'recruitment website'.
HIRING = re.compile(
    r'\b(?:join (?:our|the) team|job (?:opening|vacancy|application)|apply for (?:a|the) job|'
    r'(?:hiring|looking for|seeking) (?:an? )?(?:full[- ]time|part[- ]time|permanent|salaried) '
    r'(?:[a-z-]+ ){0,3}(?:developer|designer|engineer|employee|manager|intern|staff|position|role)|'
    r'(?:full[- ]time|part[- ]time|permanent|salaried) (?:job|role|position)|'
    r'(?:monthly|annual) salary)\b|وظيفة شاغرة|موظف بدوام|راتب شهري|هەلی کار', re.I)
CONTRACT_DELIVERABLE = re.compile(
    r'\b(?:deliverables?|fixed[- ]price|build (?:a|our)|redesign|one[- ]off|contract deliverable)\b'
    r'|تسليم|تنفيذ مشروع|إعادة تصميم|سعر ثابت|فریلانس', re.I)
SOLICIT = re.compile(
    r'\b(?:tender for|tender notice|procurement notice|request for proposals|request for quotation|rfp|rfq)\b'
    r'|دعوة.{0,18}تقديم عروض|إعلان مناقص[ةه]|بانگەوازی تەندەر', re.I)


def _country(value):
    return value if isinstance(value, str) and re.fullmatch(r'[A-Z]{2}', value) else None


def _country_list(value):
    if not isinstance(value, (list, tuple)) or not 1 <= len(value) <= 250 or any(not _country(x) for x in value):
        return None
    return set(value)


def _review_job_geography(record, native, market, exclude, wait):
    """Employer's geographies, searched market and applicant eligibility are separate."""
    if market not in COUNTRIES:
        wait.append('searched_employment_market_unverified')
    if not native:
        wait.append('work_geography_unverified')
        return
    arrangement = record.get('work_arrangement')
    scope = record.get('remote_scope')
    raw_geo = record.get('work_countries')
    geography = _country_list(raw_geo)
    if arrangement in ('onsite', 'hybrid') and scope not in (None, ''):
        wait.append('contradictory_remote_geography')
    if arrangement in ('onsite', 'hybrid') or (arrangement == 'remote' and scope == 'countries'):
        if not geography:
            wait.append('work_geography_unverified')
        elif market in COUNTRIES and market not in geography:
            exclude.append('employment_market_not_served')
        if arrangement == 'remote' and geography:
            applicant_location = _country(record.get('applicant_country', 'IQ'))
            if applicant_location not in COUNTRIES:
                wait.append('remote_applicant_work_location_unverified')
            elif applicant_location not in geography:
                exclude.append('remote_applicant_work_location_not_served')
    elif arrangement == 'remote' and scope == 'worldwide':
        if raw_geo not in (None, [], ()):
            wait.append('contradictory_remote_geography')
    else:
        wait.append('work_geography_unverified')


def review_opportunity(record: dict, *, today: date | None = None, max_age_days: int = 30) -> dict:
    """Validate structured, human-reviewed public evidence; never make a sales/eligibility decision."""
    today = today or date.today()
    if not 1 <= max_age_days <= 365:
        raise ValueError('invalid recency window')
    mode, source = record.get('mode'), record.get('source')
    if not isinstance(mode, str) or mode not in ROUTE or not isinstance(source, str) or source not in MODE_SOURCES[mode]:
        return {'status': 'excluded', 'reasons': ['wrong_track_or_source'], 'qualification': 'not_evaluated'}
    url = source_match(source, record.get('url'))
    native = record.get('evidence') == 'manual_public_native'
    excerpt = record.get('excerpt') if native else ''
    excerpt = unicodedata.normalize('NFKC', excerpt)[:2400] if isinstance(excerpt, str) else ''
    role = record.get('verified_role') if native else None
    exclude, wait = [], []
    if not url or not native or not excerpt:
        wait.append('verified_original_public_post_required')
    if native and (role == 'seller' or SELLER.search(excerpt)):
        exclude.append('seller_promotion_or_job_seeker')
    buyer_intent = bool(BUYER.search(excerpt) and PROJECT.search(excerpt) and (
        CONTRACT_DELIVERABLE.search(excerpt) or re.search(r'\b(?:to (?:develop|redesign|design|implement|create)|for (?:my|our)|project budget)\b|لمتجري|لموقعنا|لمشروعنا|موقعي|دروستکردن|بۆ فرۆشگاکەم|بۆ کۆمپانیاکەمان',excerpt,re.I)))
    explicit_wrong_track = HIRING.search(excerpt) or SOLICIT.search(excerpt)
    if mode == 'buyer_project' and native:
        if role in ('employer', 'procurer'):
            exclude.append('ordinary_employment_or_tender_wrong_track')
        elif explicit_wrong_track:
            if role == 'buyer' and buyer_intent and CONTRACT_DELIVERABLE.search(excerpt):
                wait.append('conflicting_project_and_hiring_or_tender_signals')
            else:
                exclude.append('ordinary_employment_or_tender_wrong_track')
        elif not buyer_intent and (EMPLOYMENT.search(excerpt) or TENDER.search(excerpt)):
            wait.append('ambiguous_project_or_employment_terms')
    if mode == 'employment' and native and (role in ('buyer', 'procurer') or SOLICIT.search(excerpt)):
        exclude.append('project_or_tender_wrong_track')
    if mode == 'tender' and native and role in ('buyer', 'employer'):
        exclude.append('project_or_employment_wrong_track')
    if role != ROUTE[mode]:
        wait.append('publishing_party_role_unverified')
    if mode == 'buyer_project' and not buyer_intent:
        wait.append('explicit_buyer_deliverable_missing')
    if mode == 'employment' and not EMPLOYMENT.search(excerpt):
        wait.append('employment_evidence_unclear')
    if mode == 'tender' and not TENDER.search(excerpt):
        wait.append('procurement_evidence_unclear')
    published = _date(record.get('published_date')) if native else None
    checked = _date(record.get('checked_date')) if native else None
    raw_deadline = record.get('deadline_date') if native else None
    deadline = _date(raw_deadline)
    if raw_deadline is not None and deadline is None:
        wait.append('invalid_explicit_deadline_date')
    if published and deadline and deadline < published:
        wait.append('deadline_before_publication')
        deadline = None
    if not published or published > today:
        wait.append('publication_date_missing_or_future')
    elif published < today - timedelta(days=max_age_days):
        exclude.append('outside_recency_window')
    if not checked or checked < today - timedelta(days=2) or checked > today or (published and checked < published):
        wait.append('fresh_review_required')
    state = record.get('availability') if native else None
    if state in ('closed', 'not_accepting', 'filled', 'cancelled') or (deadline and deadline < today):
        exclude.append('closed_or_expired')
    elif state != 'open' or (source == 'kaasb' and record.get('accepting_proposals_verified') is not True) or (deadline == today and record.get('deadline_time_verified') is not True):
        wait.append('opening_or_same_day_deadline_unverified')
    if mode == 'tender' and not deadline:
        wait.append('tender_deadline_unverified')
    market = _country(record.get('target_country'))
    verified_market = _country(record.get('verified_country')) if native else None
    if mode == 'employment':
        _review_job_geography(record, native, market, exclude, wait)
    elif verified_market and market in COUNTRIES and verified_market != market:
        exclude.append('out_of_market')
    elif market not in COUNTRIES or verified_market != market:
        wait.append('buyer_or_contracting_market_unverified')
    applicant = _country(record.get('applicant_country', 'IQ'))
    eligibility = _country_list(record.get('eligible_countries')) if native else None
    if not eligibility or applicant not in COUNTRIES:
        wait.append('applicant_country_eligibility_unverified')
    elif applicant not in eligibility:
        exclude.append('applicant_country_not_eligible')
    if mode == 'buyer_project' and source in ('kaasb', 'upwork', 'freelancer') and record.get('payout_verified') is not True:
        wait.append('marketplace_payout_unverified')
    return {'status': 'excluded' if exclude else 'needs_review' if wait else 'evidence_ready',
            'reasons': exclude + wait, 'qualification': 'not_evaluated', 'url': url}
