"""Offline reviewer worklist for the marketing-agency partnership campaign.

This is a plan, not evidence. Reading a card must never fetch a URL, reserve a
budget, mark a check complete, attest identity, or infer an absent service.
No input URL or untrusted search snippet is emitted as a fetch target.
"""
from __future__ import annotations

import re
import unicodedata
from urllib.parse import urlsplit

from .discovery import COUNTRIES, CITIES, CITY_COUNTRY, terms
from .social31 import normalize_profile

_CHECKS = (
    ("identity", "الشركة والمدينة", "طابق اسم الجهة ومدينتها ونشاطها التسويقي على مصدر رسمي. تشابه الاسم أو تصنيف الخريطة وحده ما يكفي.",
     "official_business_identity", ["source_url", "country", "city", "checked_at"]),
    ("profile", "الحساب الرسمي", "ثبّت أن الحساب تابع لنفس الشركة، من رابط متبادل أو وصف وموقع متطابقين مع مصدر مستقل. لا تخمّن المعرّف.",
     "official_profile_manual_or_authorized_api", ["source_url", "checked_at"]),
    ("links", "روابط البايو", "افحص الروابط الظاهرة في الحساب الرسمي، بما فيها وجهات صفحة الروابط. المتجر أو البورتفوليو المستقل يحسب موقع حتى لو على استضافة مجانية. رابط تواصل أو دليل مو موقع للشركة. إذا وجهة محجوبة أو ملكيتها مو واضحة، يبقى الملف قيد التحقق.",
     "owner_link_inventory", ["profile_url", "inspected_urls", "checked_at"]),
    ("search", "بحث الموقع", "ابحث مرة باسم الشركة ومدينتها ومرة بمعرّفها الرسمي. راجع الصفحات الأصلية ذات الصلة وسجّل الاستعلامين والروابط الفعلية، مو مقتطفات الفهرس. غياب نتائج البحث مو إثبات.",
     "public_index_then_permitted_originals", ["profile_url", "queries", "checked_urls", "checked_at"]),
    ("services", "قائمة الخدمات", "اقرأ قائمة الخدمات الكاملة المنشورة من الشركة أو تصريحاً صريحاً منها. ميّز بين بيع تصميم المواقع والمتاجر وبين إعلان وظيفة مطوّر أو شغل سوّته للغير كتصوير. إذا ماكو غير نبذة مختصرة، لا تحسم.",
     "official_services_catalogue_or_explicit_denial", ["source_url", "profile_url", "scope", "text", "checked_at"]),
)
_UNSAFE = re.compile(r'://|[<>\\@#?=&]|(?:[\w.-]+\.)[A-Za-z]{2,}(?=\W|$)|[^\S ]')
_NUM = re.compile(r'(?:\d[\s()._+-]*){6}')
_WARN = (
    "هاي خطوات تحقق، مو دليل إن الشركة بلا موقع أو بلا خدمات مواقع.",
    "المصدر المحجوب أو القديم أو المتعارض يبقى قيد التحقق. لا تتجاوز تسجيل الدخول أو CAPTCHA ولا تراسل الشركة.",
)

def _phrase(value, limit):
    if not isinstance(value, str) or not 0 < len(value) <= limit:
        return ""
    value = unicodedata.normalize("NFKC", value)
    if _UNSAFE.search(value) or _NUM.search(value) or any(unicodedata.category(ch).startswith("C") for ch in value):
        return ""
    try:
        return terms(value, bound=limit)
    except ValueError:
        return ""

def _city_key(value):
    if not value:
        return ""
    n = value.casefold()
    return next((k for k, labels in CITIES.items() if n in {v.casefold() for v in (k, *labels)}), "")

def _handle(record):
    # Never invent a username from display text. A supplied profile remains an
    # unverified pointer, not an ownership assertion. No personal /people, DM or post URLs.
    for maybe in (record.get("profile_url"), record.get("url")):
        try:
            platform, profile = normalize_profile(maybe)
            p = urlsplit(profile)
            value = p.path.rstrip("/").rsplit("/", 1)[-1].removeprefix("@")
            if platform == "reddit" or p.query or not re.fullmatch(r"[\w.-]{2,48}", value):
                continue
            if (value in {".",".."} or value.startswith((".", "-")) or value.endswith((".", "-")) or _NUM.search(value)
                    or not any(ch.isalpha() for ch in value)):
                continue
            return value
        except (ValueError, TypeError, UnicodeError):
            continue
    return ""

def verification_plan(record, spec):
    """Return actionable display-only tasks and bounded public query suggestions.

    No storage/network. Do not use these rows as observations. Distinct, dated
    human attestations are validated by the separate agency-qualification gate.
    """
    record = record if isinstance(record, dict) else {}
    spec = spec if isinstance(spec, dict) else {}
    lang = {"ar":1,"ckb":2,"ku":2,"en":0}.get(spec.get("language") if isinstance(spec.get("language"),str) else "",1)
    code = spec.get("country") or record.get("country") or "IQ"
    country = code if isinstance(code,str) and code in COUNTRIES else ""
    name = _phrase(record.get("title") or record.get("name"),90)
    raw_city = _phrase(spec.get("city") or record.get("city") or record.get("city_hint"),64)
    key = _city_key(raw_city)
    city = CITIES[key][lang] if key else raw_city
    region = (city + " " if city else "") + (COUNTRIES[country][lang] if country else "")
    handle = _handle(record)
    warnings = list(_WARN)
    queries = []
    def add(check, query, purpose):
        queries.append({"check":check,"query":query,"purpose_ar":purpose})
    known_country = record.get("country")
    known_city = _phrase(record.get("city"),64)
    campaign_city = _phrase(spec.get("city"),64)
    city_conflict = bool(known_city and campaign_city and (_city_key(known_city) or known_city.casefold()) != (_city_key(campaign_city) or campaign_city.casefold()))
    if not country or (key and country != CITY_COUNTRY[key]) or city_conflict or (known_country and known_country != country):
        warnings.append("المدينة والبلد مو متطابقين أو خارج نطاق الحملة؛ ثبّت السوق قبل البحث.")
    elif not name:
        warnings.append("اسم تجاري علني صالح مطلوب؛ لا تستخدم هواتف أو إيميلات أو عناوين خاصة للبحث.")
    else:
        if city:
            add("search", f'"{name}" {region}', "اسم الشركة والمدينة: ابحث عن حضورها الرسمي.")
        else:
            add("identity", f'"{name}" {region}', "ابحث عن مصدر يثبت المدينة؛ البلد وحده ما يغطي فحص الاسم والمدينة.")
        if handle:
            add("search", f'"{handle}" {region} ' + ("official website" if lang == 0 else "الموقع الرسمي" if lang == 1 else "ماڵپەڕی فەرمی"),
                "استعلام المعرّف: استخدمه بعد تأكيد أن الحساب للشركة.")
        else:
            warnings.append("استعلام المعرّف ينتظر رابط الحساب الرسمي؛ ما أنشأنا معرّفاً من الاسم.")
        add("services", f'"{name}" {region} ' + ("services web design ecommerce" if lang == 0 else "خدمات تصميم مواقع ومتاجر" if lang == 1 else "خزمەتگوزاری دیزاینی ماڵپەڕ"),
            "دوّر على القائمة الرسمية، وليس فقط نتائج تذكر اسم الشركة.")
    return {
        "mode":"review_only", "automatic_requests":0, "scope":{"country":country,"city":city},
        "queries":queries, "warnings":warnings,
        "tasks":[{"check":c,"label_ar":label,"instruction_ar":instruction,"source_mode":access,
                  "requires":list(fields)} for c,label,instruction,access,fields in _CHECKS],
    }

