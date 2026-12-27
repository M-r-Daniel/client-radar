"""Offline preview of operator-authorized LinkedIn/X public buyer posts.

This module never reads a platform, browser, tokens, accounts, or a campaign DB.
Only a separately reviewed, manually submitted preview can become a campaign card.
"""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from datetime import date, timedelta
from urllib.parse import urlsplit

from .decision3 import assess, SERVICES
from .discovery import COUNTRIES, CITIES, CITY_COUNTRY, review_opportunity

MAX_BYTES = 32_768
MAX_EXCERPT = 1500
SOURCE_HOSTS = {
    'linkedin': frozenset(('linkedin.com', 'www.linkedin.com')),
    'x': frozenset(('x.com', 'www.x.com', 'twitter.com', 'www.twitter.com')),
}
FIELDS = frozenset((
    'source', 'url', 'direct_status', 'source_permission_attested',
    'nonpersonal_excerpt_attested', 'first_person_original_attested',
    'published_date', 'checked_date', 'excerpt', 'publisher_role',
    'target_country', 'service', 'market_scope', 'market_country',
    'remote_countries', 'availability',
))
ROLES = frozenset(('buyer', 'seller', 'employer', 'procurer', 'unknown'))
SCOPES = frozenset(('country', 'remote_worldwide', 'remote_countries', 'unknown'))
AVAILABILITY = frozenset(('open', 'closed', 'unknown'))
FIRST_PERSON = re.compile(
    r"\b(?:i|we)\s+(?:(?:am|are)\s+|['’]m\s+|['’]re\s+)?"
    r"(?:need|want|require|look(?:ing)?\s+for|seek(?:ing)?|commission(?:ing)?)\b"
    r"|\b(?:i['’]m|we['’]re)\s+(?:looking for|seeking|commissioning)\b"
    r"|نحتاج|أحتاج|احتاج|نريد|أريد|اريد|نبحث عن|أبحث عن|ابحث عن|ندور على|أدور على|ادور على"
    r"|پێویستمان|پێویستم|دەمانەوێت|دەوێتم|دەگەڕێین بەدوای",
    re.I,
)
THIRD_PARTY = re.compile(
    r"\b(?:repost(?:ed|ing)?|retweet(?:ed|ing)?|quoting|on behalf of|"
    r"my friend|my client|a client of mine|someone (?:else|is looking)|"
    r"for (?:a|my|our|the) (?:friend|client|customer|partner)|broker|intermediary|recruit(?:er|ment)|"
    r"project by|request by|request from|sharing (?:a|this|their)|fictional|hypothetical|example|sample|demo|pretend|scenario|"
    r"(?:he|she|they) (?:need|want|are looking|said)|forwarded message|posted by|as quoted)\b"
    r"|إعادة نشر|اعادة نشر|منقول|نقلاً عن|نقلا عن|على لسان|بالنيابة عن|نيابة عن|صديقي|صديقتي|عميلي|أحد العملاء|لصديق|لصديقة|لعميل|لزبون|وسيط|سمسار|مثال|افتراضي|خيالي|نموذج تجريبي|کەسێکی تر|هاوڕێکەم",
    re.I,
)
PRIVATE = re.compile(
    r"@|https?://|\bwww\.|\b(?:mailto|tel):|\b(?:wa\.me|t\.me|bit\.ly)\b"
    r"|\d(?:[\d\s().,+\-]*\d){5,}|\b(?:email|phone number|mobile number|whatsapp|telegram)\b"
    r"|\b(?:contact|e-mail|mailbox|mobile|telephone|call me|text me|reach me|message me|dm me)\b"
    r"|\b(?:at|dot)\s+[a-z0-9_-]+\s+(?:at|dot)\s+[a-z0-9_-]+\b"
    r"|واتساب|واتس اب|رقم هاتف|رقم التواصل|رقم الاتصال|رقم الهاتف|رقم الموبايل|للتواصل|اتصل بي|راسلني|بريد إلكتروني|بريد الكتروني|تلجرام|تليگرام",
    re.I,
)
CLOSED_CONTEXT = re.compile(
    r"\b(?:closed|completed|finished|fulfilled|awarded|cancelled|canceled|withdrawn|expired|"
    r"no longer|already (?:done|built|hired|filled)|old project|past project|deadline passed|"
    r"not (?:needed|required|looking)|used to)\b"
    r"|مغلق|مغلقة|انتهى|انتهت|مكتمل|مكتملة|تم الانتهاء|تم التنفيذ|تم التسليم|تم التعاقد|تم الالغاء|مشروع قديم|لم نعد|ما نحتاج|لم نحتاج|انقضى",
    re.I,
)
SCOPE_CONFLICT = re.compile(
    r"\b(?:except|excluding|not|outside|only|rather than|instead of|no applicants from|"
    r"but|however|unless|neither|nor)\b"
    r"|باستثناء|ما عدا|ماعدا|من غير دول|ليس|ليست|مو |مش |فقط|لكن|بل |بدلا من|جگە لە",
    re.I,
)
REMOTE = re.compile(r"\bremote\b|عن بعد|عن بُعد|اونلاين|أونلاين|لە دوورەوە", re.I)
WORLDWIDE = re.compile(
    r"\b(?:worldwide|globally|from anywhere|any country)\b|من أي دولة|من اي دولة|حول العالم|جميع الدول|لە هەر وڵاتێک",
    re.I,
)


def _normalized(value: str) -> str:
    n = unicodedata.normalize('NFKC', value).casefold()
    return ''.join(c for c in n if unicodedata.category(c) != 'Mn').translate(
        str.maketrans('أإآٱىيیکڪ', 'اااايييكك'))


def _explicit_country(text: str, country: str) -> bool:
    n = _normalized(text)
    extra = {'AE': ('UAE', 'U.A.E.', 'الإمارات'), 'SA': ('KSA', 'K.S.A.')}
    labels = (*COUNTRIES[country], *extra.get(country, ()), *(label for city, aliases in CITIES.items()
                                    if CITY_COUNTRY.get(city) == country for label in aliases))
    return any(re.search(r'(?<!\w)' + re.escape(_normalized(label)) + r'(?!\w)', n)
               for label in labels)


def _post_id(source: str, raw: object) -> tuple[str, str] | None:
    """Reject noncanonical/untrusted routing and keep operator's exact safe URL.

    Stable platform ID de-duplicates host variants without inventing a source URL.
    """
    if type(raw) is not str or not 1 <= len(raw) <= 350 or not raw.isascii():
        return None
    if re.search(r'[\x00-\x20\x7f%\\?#]', raw):
        return None
    try:
        p = urlsplit(raw)
        if p.scheme != 'https' or p.netloc not in SOURCE_HOSTS[source] or p.query or p.fragment:
            return None
        if source == 'x':
            m = re.fullmatch(r'/[A-Za-z0-9_]{1,20}/status/([1-9][0-9]{5,29})/?', p.path)
        else:
            m = re.fullmatch(r'/feed/update/urn:li:activity:([1-9][0-9]{5,29})/?', p.path)
            if not m and p.path.count('_activity-') == 1:
                m = re.fullmatch(r'/posts/[A-Za-z0-9_-]{1,180}_activity-([1-9][0-9]{5,29})(?:-[A-Za-z0-9_-]{1,40})?/?', p.path)
        return (m.group(1), raw) if m else None
    except (ValueError, KeyError):
        return None


def _date(value: object) -> date | None:
    if type(value) is not str or not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', value):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def _safe_excerpt(value: object) -> str | None:
    if type(value) is not str or not 12 <= len(value) <= MAX_EXCERPT:
        return None
    if value != ' '.join(value.split()):
        # Native campaign normalizes whitespace. Require an exact minimal single-line excerpt.
        return None
    if any(unicodedata.category(c)[0] == 'C' or c in '<>' for c in value):
        return None
    normalized = unicodedata.normalize('NFKC', value)
    if PRIVATE.search(normalized) or PRIVATE.search(_normalized(normalized)):
        return None
    return value


def _result(status: str, classification: str, reasons: list[str], record=None) -> dict:
    return {
        'status': status, 'classification': classification, 'reasons': reasons,
        'qualification': 'not_evaluated', 'contact_permission': 'unknown',
        'mutated': False, 'sent': False, 'record': record,
        'records': [record] if record is not None else [],
        'import_requires_operator_review': True,
    }


def _scope(row: dict, excerpt: str) -> tuple[bool, bool]:
    """Return (scope explicitly supported, known out-of-market)."""
    target, scope = row['target_country'], row['market_scope']
    if SCOPE_CONFLICT.search(excerpt) or SCOPE_CONFLICT.search(_normalized(excerpt)):
        return False, False
    market, remote = row.get('market_country'), row.get('remote_countries')
    named_countries = {c for c in COUNTRIES if _explicit_country(excerpt, c)}
    if scope == 'country':
        if type(market) is not str or market not in COUNTRIES or remote is not None:
            return False, False
        matched = named_countries == {market}
        return matched, matched and market != target
    if scope == 'remote_worldwide':
        if market is not None or remote is not None:
            return False, False
        return bool(REMOTE.search(excerpt) and WORLDWIDE.search(excerpt) and not named_countries), False
    if scope == 'remote_countries':
        if market is not None or type(remote) is not list or not 1 <= len(remote) <= len(COUNTRIES):
            return False, False
        if any(type(c) is not str or c not in COUNTRIES for c in remote) or len(set(remote)) != len(remote):
            return False, False
        matched = bool(REMOTE.search(excerpt)) and named_countries == set(remote)
        return matched, matched and target not in remote
    return False, False


def preview_post(row: object, *, today: date | None = None) -> dict:
    if type(row) is not dict or not row.keys() <= FIELDS:
        return _result('held', 'invalid', ['bounded_exact_fields_required'])
    today = today or date.today()
    source = row.get('source')
    if type(source) is not str or source not in SOURCE_HOSTS:
        return _result('held', 'invalid', ['unsupported_post_source'])
    post = _post_id(source, row.get('url'))
    if not post:
        return _result('held', 'invalid', ['exact_public_post_url_required'])
    if row.get('source_permission_attested') is not True:
        return _result('held', 'uncertain', ['source_permission_attestation_required'])
    if row.get('direct_status') != 'public_original':
        return _result('held', 'uncertain', ['original_public_post_unavailable'])
    if row.get('nonpersonal_excerpt_attested') is not True:
        return _result('held', 'uncertain', ['minimal_nonpersonal_excerpt_attestation_required'])
    excerpt = _safe_excerpt(row.get('excerpt'))
    if excerpt is None:
        return _result('held', 'uncertain', ['safe_exact_nonpersonal_excerpt_required'])
    pub, checked = _date(row.get('published_date')), _date(row.get('checked_date'))
    if pub is None or checked is None or not pub <= checked <= today:
        return _result('held', 'uncertain', ['actual_publication_and_review_dates_required'])
    if pub < today - timedelta(days=30):
        return _result('excluded', 'stale', ['outside_30_day_recency'])
    if checked < today - timedelta(days=2):
        return _result('held', 'uncertain', ['fresh_review_required'])
    role, service = row.get('publisher_role'), row.get('service')
    target, scope, availability = row.get('target_country'), row.get('market_scope'), row.get('availability')
    for val, allowed in ((role, ROLES), (service, SERVICES), (target, COUNTRIES),
                         (scope, SCOPES), (availability, AVAILABILITY)):
        if type(val) is not str or val not in allowed:
            return _result('held', 'invalid', ['invalid_role_service_market_or_state'])
    scope_ok, outside = _scope(row, excerpt)
    # The native reviewer classifies actual evidence, not the publisher label alone.
    # Preview assertion flags are intentionally false in the durable record.
    sid, url = post
    r = {
        'source': source, 'source_id': f'{source}:{sid}', 'url': url,
        'kind': 'project', 'title': 'Buyer post — manual review',
        'excerpt': excerpt, 'published_at': pub.isoformat(), 'checked_date': checked.isoformat(),
        'country_hint': target, 'target_service': service, 'market_scope': scope,
        'evidence': 'operator_attested_public_post_review_only',
        'attribution': 'Original public post; operator attested local evidence use only. No contact permission or qualification.',
        'original_verified': False, 'identity_verified': False, 'geography_verified': False,
        'availability': 'unknown', 'contact_permission': 'unknown',
    }
    if scope == 'country' and scope_ok:
        r['country'] = row['market_country']
    elif scope in ('remote_worldwide', 'remote_countries') and scope_ok:
        r['remote_scope'] = 'worldwide' if scope == 'remote_worldwide' else 'countries'
        if scope == 'remote_countries':
            r['work_location_countries'] = list(row['remote_countries'])
    assessment = assess({**r, 'target_country': target}, today=today)
    local_review = review_opportunity({
        'mode': 'buyer_project', 'source': source, 'url': url,
        'evidence': 'manual_public_native', 'excerpt': excerpt,
        'verified_role': role, 'published_date': pub.isoformat(), 'checked_date': checked.isoformat(),
        'availability': availability, 'target_country': target,
        'verified_country': row.get('market_country') if scope == 'country' and scope_ok else None,
        'applicant_country': 'IQ',
    }, today=today)
    if role == 'seller' or assessment['kind'] == 'seller' or 'seller_promotion_or_job_seeker' in local_review['reasons']:
        return _result('excluded', 'vendor_or_job_seeker', ['seller_or_job_seeker_not_buyer'])
    if role == 'employer' or assessment['kind'] == 'job':
        return _result('excluded', 'employment', ['employment_wrong_track'])
    if role == 'procurer' or assessment['kind'] == 'tender':
        return _result('excluded', 'procurement', ['procurement_wrong_track'])
    if 'ordinary_employment_or_tender_wrong_track' in local_review['reasons']:
        return _result('excluded', 'employment_or_procurement', ['wrong_opportunity_track'])
    if availability == 'closed':
        return _result('excluded', 'closed', ['operator_observed_closed'])
    if CLOSED_CONTEXT.search(excerpt) or CLOSED_CONTEXT.search(_normalized(excerpt)):
        return _result('held', 'uncertain', ['possibly_closed_completed_or_historical_request'])
    if outside:
        return _result('excluded', 'out_of_market', ['explicit_scope_excludes_selected_market'])
    if not scope_ok:
        return _result('held', 'uncertain', ['explicit_supported_market_or_remote_scope_required'])
    if (role != 'buyer' or row.get('first_person_original_attested') is not True
            or THIRD_PARTY.search(excerpt) or THIRD_PARTY.search(_normalized(excerpt))
            or not FIRST_PERSON.search(excerpt)):
        return _result('held', 'uncertain', ['first_person_original_buyer_demand_required'])
    if ('explicit_buyer_deliverable_missing' in local_review['reasons']
            or 'conflicting_project_and_hiring_or_tender_signals' in local_review['reasons']
            or assessment['kind'] != 'project' or service not in assessment['matched_services']):
        return _result('held', 'uncertain', ['unlinked_ambiguous_or_negated_deliverable'])
    if local_review['status'] == 'excluded':
        return _result('excluded', 'wrong_track', list(local_review['reasons']))
    return _result('preview_ready', 'buyer_request_review_only',
                   ['operator_attested_buyer_evidence_not_qualified',
                    'verify_current_opening_identity_scope_and_eligibility_separately'], r)


def _unique(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise ValueError('duplicate fields')
        out[k] = v
    return out


def _invalid_constant(_):
    raise ValueError('invalid constant')


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv:
        print('Supply one bounded operator-authorized JSON object on stdin.', file=sys.stderr)
        return 2
    try:
        raw = sys.stdin.buffer.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise ValueError('input size')
        row = json.loads(raw.decode('utf-8'), object_pairs_hook=_unique, parse_constant=_invalid_constant)
        out = preview_post(row)
        if hasattr(sys.stdout, 'reconfigure'):
            sys.stdout.reconfigure(encoding='utf-8')
        sys.stdout.write(json.dumps(out, ensure_ascii=False, allow_nan=False) + '\n')
        return 0
    except (ValueError, TypeError, UnicodeError, OSError, OverflowError, RecursionError):
        print('Invalid bounded buyer-post preview input.', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
