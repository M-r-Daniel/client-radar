"""Evidence-limited analyst observations of public business profiles.
Pure rules only: no network, images, inference service, messaging or campaign scoring.
"""
from datetime import date, datetime, time, timezone
import re
from urllib.parse import parse_qsl, urlsplit

UTC = timezone.utc
MAX_EVIDENCE_AGE_DAYS = 30
OLD_POST_DAYS = 90
SOURCES = {"manual_public", "authorized_api"}
ACCESS = {"public_visible", "private", "login_required", "unavailable"}
AVATARS = {"logo", "photo", "photo_no_logo", "default", "none", "unclear"}
COUNT_BASES = {"platform_count", "complete_public_view"}
_PLATFORMS = {
    "instagram.com": "instagram", "facebook.com": "facebook", "fb.com": "facebook",
    "x.com": "x", "twitter.com": "x", "tiktok.com": "tiktok",
    "linkedin.com": "linkedin", "youtube.com": "youtube", "threads.net": "threads",
    "threads.com": "threads", "reddit.com": "reddit",
}
_RESERVED = {
    "instagram": {"accounts", "about", "api", "developer","direct", "directory", "emails", "explore", "legal", "oauth", "p", "press", "privacy", "reel", "reels", "share", "static", "stories", "terms", "web"},
    "facebook": {"about", "ads", "business", "events", "groups", "help", "home", "home.php", "l.php", "login", "login.php", "marketplace", "pages", "people", "permalink.php", "photo", "photo.php", "photos", "policies", "privacy", "reel", "reels", "search", "share", "sharer", "watch"},
    "x": {"about", "account", "compose", "download", "explore", "hashtag", "home", "i", "intent", "jobs", "login", "messages", "notifications", "privacy", "search", "settings", "share", "signup", "tos"},
}
_HANDLE = re.compile(r"^[\w.-]{1,96}$", re.UNICODE)
_LANG = {"twitter": "x", "fb": "facebook", "ig": "instagram"}

def _profile(value, platform=None):
    if not isinstance(value, str) or not value or len(value) > 1000 or re.search(r"[\s\\%?#@]", value.partition("://")[0]):
        raise ValueError("رابط الحساب غير صالح")
    if re.search(r"[\s\\\x00-\x1f\x7f]", value):
        raise ValueError("رابط الحساب غير صالح")
    try:
        p = urlsplit(value)
        if p.scheme != "https" or p.username is not None or p.password is not None or p.port not in (None, 443) or p.fragment:
            raise ValueError
        host = (p.hostname or "").lower().removeprefix("www.")
        if host in {"m.facebook.com", "mobile.facebook.com"}:
            host = "facebook.com"
        kind = _PLATFORMS[host]
    except (KeyError, ValueError):
        raise ValueError("استعمل رابط HTTPS مباشراً لحساب على منصة مدعومة") from None
    if platform:
        if not isinstance(platform, str) or _LANG.get(platform.lower(), platform.lower()) != kind:
            raise ValueError("المنصة المحددة لا تطابق رابط الحساب")
    path = p.path.strip("/")
    parts = path.split("/")
    if not path or p.path.startswith("//") or "//" in p.path or any(x in {".", ".."} for x in parts):
        raise ValueError("الرابط ليس صفحة حساب")
    query = ""
    if kind == "facebook" and path.lower() == "profile.php":
        params = parse_qsl(p.query, keep_blank_values=True)
        if len(params) != 1 or params[0][0] != "id" or not re.fullmatch(r"[0-9]{1,24}", params[0][1]):
            raise ValueError("رابط حساب Facebook الرقمي يحتاج معرّفاً واحداً")
        query = "?id=" + params[0][1]
    else:
        if p.query:
            raise ValueError("استعمل رابط الحساب بلا معاملات تتبع")
        if kind in {"facebook", "instagram", "x"}:
            ok = len(parts) == 1 and _HANDLE.fullmatch(parts[0]) and parts[0].lower() not in _RESERVED[kind]
            if kind == "facebook":
                ok = ok and not parts[0].lower().endswith(".php")
        elif kind in {"tiktok", "threads"}:
            ok = len(parts) == 1 and parts[0].startswith("@") and _HANDLE.fullmatch(parts[0][1:])
        elif kind == "linkedin":
            ok = len(parts) == 2 and parts[0] in {"company", "school", "showcase"} and _HANDLE.fullmatch(parts[1])
        elif kind == "reddit":
            ok = len(parts) == 2 and parts[0] in {"u", "user"} and _HANDLE.fullmatch(parts[1])
        else:
            ok = (len(parts) == 1 and parts[0].startswith("@") and _HANDLE.fullmatch(parts[0][1:])) or (len(parts) == 2 and parts[0] in {"channel", "c", "user"} and _HANDLE.fullmatch(parts[1]))
        if not ok:
            raise ValueError("أدخل صفحة الحساب نفسه، وليس منشوراً أو صفحة بحث")
    return "https://" + host + "/" + path + query, kind

def _dt(value, name):
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        dt = value
    elif isinstance(value, date):
        dt = datetime.combine(value, time.min, UTC)
    elif isinstance(value, str):
        try:
            if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
                dt = datetime.combine(date.fromisoformat(value), time.min, UTC)
            else:
                dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except (TypeError, ValueError, OverflowError):
            raise ValueError("تاريخ غير صالح: " + name) from None
    else:
        raise ValueError("تاريخ غير صالح: " + name)
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ValueError("حدّد المنطقة الزمنية أو استخدم تاريخاً بلا وقت: " + name)
    return dt.astimezone(UTC)

def _choice(value, choices, title):
    if not isinstance(value, str) or value not in choices:
        raise ValueError("قيمة غير صالحة: " + title)
    return value

def assess_social(observation, *, now=None):
    """Describe only one analyst-attested profile, scoped to its capture date.

    post_count must come from an explicit platform count or a documented complete
    public view, not the number of tiles rendered by a partial page. avatar=photo
    alone does not establish whether a logo is visible within it.
    """
    if not isinstance(observation, dict):
        raise ValueError("ملاحظة الحساب يجب أن تكون سجلاً")
    x = observation
    link, platform = _profile(x.get("profile_url"), x.get("platform"))
    source = _choice(x.get("source"), SOURCES, "مصدر الملاحظة")
    access = _choice(x.get("access", "unavailable"), ACCESS, "إمكانية الوصول")
    avatar = _choice(x.get("avatar", "unclear"), AVATARS, "صورة الحساب")
    now = _dt(now, "now") if now is not None else datetime.now(UTC)
    when = _dt(x.get("observed_at"), "observed_at")
    last = _dt(x.get("last_post_at"), "last_post_at")
    raw_note = x.get("evidence", "")
    if not isinstance(raw_note, str) or len(raw_note) > 1500:
        raise ValueError("الدليل النصّي غير صالح أو يتجاوز 1500 حرف")
    note = " ".join(raw_note.split())
    count = x.get("post_count")
    if count == "":
        count = None
    if isinstance(count, str) and 0 < len(count) <= 9 and count.isdecimal():
        count = int(count)
    if count is not None and (type(count) is not int or not 0 <= count <= 999999999):
        raise ValueError("عدد المنشورات يجب أن يكون عدداً صحيحاً غير سالب")
    basis = x.get("count_basis")
    if basis not in (None, "", "unknown", "partial_view") and not (isinstance(basis, str) and basis in COUNT_BASES):
        raise ValueError("طريقة احتساب المنشورات غير صالحة")
    fresh = when is not None and when <= now and (now - when).total_seconds() <= MAX_EVIDENCE_AGE_DAYS * 86400
    res = {
        "profile_url": link, "platform": platform, "access": access, "source": source,
        "source_provenance": "analyst_supplied_not_independently_fetched",
        "observed_at": when.isoformat() if when else None, "fresh": fresh,
        "assessment_scope": "single_public_profile_at_observation",
        "posts_state": "unknown", "activity_state": "unknown", "logo_state": "unknown",
        "post_count_observed": None, "last_post_observed_at": None, "avatar_observed": "unknown",
        "confidence": "unknown", "reasons_ar": [], "followup_ar": [],
        "authorizes_outreach": False, "proves_business_has_no_logo": False,
    }
    reasons, followup = res["reasons_ar"], res["followup_ar"]
    if x.get("profile_owner_verified") is not True:
        reasons.append("ربط الحساب بهذه الجهة غير مثبت.")
        followup.append("تحقّق من ملكية حساب النشاط قبل نسب أي ملاحظة إليه.")
    if access != "public_visible":
        reasons.append("الحساب غير متاح للفحص العام؛ تعذّر الوصول لا يُثبت غياب المنشورات أو الشعار.")
        followup.append("أعد الفحص فقط عند إتاحة مشاهدة عامة مشروعة.")
    if not fresh:
        reasons.append("تاريخ الفحص مفقود أو مستقبلي أو مرّ عليه أكثر من 30 يوماً.")
        followup.append("حدّث الملاحظة بتاريخ فحص صحيح قبل اعتمادها.")
    if not note:
        reasons.append("لا توجد ملاحظة دليل تشرح ما ظهر فعلياً.")
        followup.append("أضف وصفاً قصيراً لما شاهدته في رابط الحساب.")
    if reasons:
        return res
    reasons.append("دليل أدخله المراجع لهذا الحساب؛ ليس فحصاً آلياً مستقلاً.")
    conflict = (last is not None and last > when) or (last is not None and count == 0 and basis in COUNT_BASES)
    if conflict:
        reasons.append("تعارض في عدد المنشورات أو توقيتها؛ لم يعتمد نشاط الحساب.")
        followup.append("راجع عداد الحساب وتاريخ آخر منشور ظاهر.")
    else:
        if count is not None and basis in COUNT_BASES:
            res["post_count_observed"] = count
            res["posts_state"] = "zero_observed" if count == 0 else "posts_observed"
            reasons.append("العدد المرصود لهذا الحساب في تاريخ الفحص: " + str(count) + ".")
            if count == 0:
                res["activity_state"] = "no_posts_observed"
        elif count is not None:
            reasons.append("عدد العناصر الظاهرة في صفحة جزئية ليس عداد الحساب.")
            followup.append("وثّق عداد المنصة أو مشاهدة عامة كاملة بدلاً من عدّ المربعات الظاهرة.")
        if last is not None:
            res["last_post_observed_at"] = last.isoformat()
            res["posts_state"] = "posts_observed"
            old = (when - last).total_seconds() >= OLD_POST_DAYS * 86400
            res["activity_state"] = "last_post_90d_or_more" if old else "recent_post_observed"
            reasons.append("عمر أحدث منشور ظاهر وقت الفحص: 90 يوماً أو أكثر." if old else "أحدث منشور ظاهر عمره أقل من 90 يوماً وقت الفحص.")
        elif res["activity_state"] == "unknown":
            followup.append("وثّق تاريخ أحدث منشور ظاهر إذا أردت تقييم نشاط النشر.")
    res["avatar_observed"] = avatar
    if avatar == "logo":
        res["logo_state"] = "logo_observed"
        reasons.append("شعار ظاهر في صورة الحساب حسب الملاحظة.")
    elif avatar in {"none", "default", "photo_no_logo"}:
        res["logo_state"] = "no_logo_in_profile_image"
        reasons.append("لا يظهر شعار في صورة هذا الحساب؛ هذا لا يثبت أن النشاط بلا شعار.")
    else:
        followup.append("صورة عادية أو غير واضحة لا تكفي للحكم؛ تحقّق من صورة الحساب.")
    unknown = sum(res[k] == "unknown" for k in ("posts_state", "activity_state", "logo_state"))
    res["confidence"] = "observed" if unknown == 0 else "unknown" if unknown == 3 else "partial"
    return res


def normalize_profile(url, platform=None):
    """Return (platform, canonical_url) after strict supported profile validation."""
    link, kind = _profile(url, platform)
    return kind, link