"""Bounded World Bank Procurement Notices extraction for review, never sales leads.

Public dataset 0037795 (CC BY 4.0). Only structured metadata is read; no
notice documents/contact fields, no authenticated APIs and no application actions.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import html
import re
import unicodedata
from urllib.parse import urlencode

import sources as net

PROVIDER = "worldbank_procurement"
API = "https://search.worldbank.org/api/v2/procnotices"
CATALOG = "https://datacatalog.worldbank.org/search/dataset/0037795/world-bank-procurement-notices"
PORTAL = "https://projects.worldbank.org/en/projects-operations/procurement-detail/"
LICENSE_URL = "https://creativecommons.org/licenses/by/4.0/"
CREDIT = "World Bank, World Bank Procurement Notices (CC BY 4.0). ClientRadar selected and reformatted public metadata; no endorsement."
COUNTRIES = {"IQ":"Iraq","SA":"Saudi Arabia","AE":"United Arab Emirates",
             "KW":"Kuwait","QA":"Qatar","BH":"Bahrain","OM":"Oman"}
OFFSETS = {"AE":4,"OM":4,"IQ":3,"SA":3,"KW":3,"QA":3,"BH":3}
# A named procurement type and future cutoff aren't evidence of bidder eligibility.
TYPES = {"specific procurement notice","request for expression of interest",
         "request for expressions of interest","request for bids","request for proposals",
         "invitation for bids","invitation to bid","request for quotations",
         "invitation for prequalification","invitation for initial selection"}
FIELDS = "id,notice_type,noticedate,notice_status,project_ctry_name,bid_description,submission_deadline_date"
PAGE, MAX_PAGES = 25, 4
MONTHS = dict(zip("jan feb mar apr may jun jul aug sep oct nov dec".split(),range(1,13)))
SEARCH_GROUPS = (
    ("website", "web site", "web development", "web design", "web application", "web portal",
     "web platform", "web-based", "web based", "websites", "web portals", "web applications",
     "تطوير مواقع", "تصميم مواقع", "موقع", "مواقع", "موقع الكتروني", "وێبسایت", "وێب سایت"),
    ("software", "software development", "application development", "software systems",
     "برمجيات", "برمجة", "نرمەکاڵا"),
    ("mobile app", "mobile application", "mobile applications", "mobile apps",
     "تطبيق جوال", "تطبيق موبايل", "تطبيقات موبايل", "ئەپی مۆبایل"),
)
def _reply(status="ok",rows=(),next_cursor=None,note="",**kwargs):
    return dict(rows=list(rows),next_cursor=next_cursor,status=status,note=note,**kwargs)

def _content(s):
    if not isinstance(s,str) or len(s)>1500: return ""
    s = html.unescape(s)
    if any(ord(c)<32 and c not in "\r\n\t" for c in s) or any(c in s for c in "<>") or re.search(r"(?:https?://|\b[^\s@]+@[^\s@]+\.[^\s@]+)",s,re.I):
        return ""
    return " ".join(s.split())

def _terms(s):
    s=unicodedata.normalize("NFKC",s).casefold().translate(str.maketrans({"أ":"ا","إ":"ا","آ":"ا"}))
    return " ".join(re.findall(r"[^\W_]+",s,flags=re.U))

def _matches(body,criteria):
    words=" "+_terms(body)+" "
    for value in criteria:
        q=_terms(value)
        if not q:continue
        group=next((g for g in SEARCH_GROUPS if any(_terms(x)==q for x in g)),None)
        if group:
            if not any(" "+_terms(x)+" " in words for x in group):return False
        elif not all(" "+word+" " in words for word in q.split()):
            return False
    return True

def _date(value):
    if not isinstance(value,str):return None
    m=re.fullmatch(r"(\d{1,2})-([a-zA-Z]{3})-(\d{4})",value)
    try:
        if m:return date(int(m[3]),MONTHS[m[2].lower()],int(m[1]))
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}(?:T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z)?",value):
            return date.fromisoformat(value[:10])
    except (ValueError,KeyError):pass
    return None

def _qualify(raw,country,today,criteria):
    if not isinstance(raw,dict):return None
    sid=raw.get("id"); title=_content(raw.get("bid_description"))
    if not isinstance(sid,str) or not re.fullmatch(r"OP\d{8,10}",sid):return None
    if _content(raw.get("project_ctry_name")).casefold()!=COUNTRIES[country].casefold():return None
    kind=_content(raw.get("notice_type")); status=_content(raw.get("notice_status"))
    if kind.casefold() not in TYPES or status.casefold() not in {"published","revised","updated"}: return None
    if not title or re.search(r"\b(?:cancelled|canceled|withdrawn|contract award|awarded contract)\b",title,re.I):return None
    pub,deadline=_date(raw.get("noticedate")),_date(raw.get("submission_deadline_date"))
    # Do not substitute submission_date: it can be the publication date.
    # Same-day deadline rejected: the document specifies exact local time.
    if not pub or not deadline or not pub<=today<deadline:return None
    if not _matches(title,criteria):return None
    url=PORTAL+sid
    note=f"Procurement notice — {kind}: {title[:280]}. Project market: {COUNTRIES[country]}. Check the latest original notice and timezone; applicant eligibility is unknown."
    return {"source":PROVIDER,"provider":PROVIDER,"source_id":sid,"url":url,"title":title[:210],
            "excerpt":note,"kind":"tender","country":country,"country_hint":country,
            "market_scope":"project_country_only","published_at":pub.isoformat(),"deadline":deadline.isoformat(),
            "original_verified":False,"identity_verified":False,"geography_verified":False,
            "availability":"unknown","contact_permission":"unknown","evidence":"licensed_notice_metadata",
            "attribution":CREDIT,"attribution_url":CATALOG,"license":"CC BY 4.0",
            "accessed_date":today.isoformat(),"provenance":{"provider":PROVIDER,"source_id":sid,
                "source_url":url,"dataset_url":CATALOG,"upstream_url":API,"license":"CC BY 4.0",
                "licenses":[{"name":"CC BY 4.0","url":LICENSE_URL}],"attribution":CREDIT,"accessed_date":today.isoformat()}}

def parse_page(data,spec,cursor,now):
    raw=data.get("procnotices") if isinstance(data,dict) else None
    if not isinstance(raw,list) or len(raw)>PAGE:
        return _reply("unavailable",note="World Bank notice schema unexpected. No records accepted.")
    country=spec["country"]
    today=now.astimezone(timezone(timedelta(hours=OFFSETS[country]))).date()
    criteria=[spec.get(k,"") for k in ("query","service","sector","city")]
    unique={}; rejected=set()
    for row in raw:
        if not isinstance(row,dict):continue
        sid=row.get("id")
        if not isinstance(sid,str):continue
        record=_qualify(row,country,today,criteria)
        # Contradictory or withdrawn duplicate in one page: don't publish either.
        if not record or (sid in unique and unique[sid]!=record):rejected.add(sid)
        elif sid not in rejected:unique[sid]=record
    kept=[v for k,v in unique.items() if k not in rejected]
    total=data.get("total")
    total=int(str(total)) if str(total).isascii() and str(total).isdecimal() and len(str(total))<=10 else None
    nxt=cursor+1 if len(raw)==PAGE and cursor+1<MAX_PAGES and (total is None or (cursor+1)*PAGE<total) else None
    return _reply("ok" if kept or nxt is not None else "complete",kept,nxt,
        f"World Bank: screened {len(raw)} notice metadata records; {len(kept)} scope/date matches for review. Only project market, not bidder eligibility. Filter searches titles only; no result does not prove none exist.",
        counts={"screened":len(raw),"returned":len(kept)})

def search_source(provider,spec,cursor=0):
    if provider!=PROVIDER:return _reply("unsupported",note="Unknown World Bank source.")
    if not isinstance(spec,dict) or type(cursor) is not int or cursor<0:return _reply("invalid",note="Invalid search.")
    if spec.get("kind")!="tender":return _reply("unsupported",note="World Bank data comprises procurement, never employment, a prospective buyer, or a directory.")
    country=spec.get("country") or "IQ"
    if not isinstance(country,str) or country not in COUNTRIES:return _reply("invalid",note="Select one Iraq/GCC project market.")
    if any(not isinstance(spec.get(k,""),str) or len(spec.get(k,""))>180 for k in ("query","service","sector","city")):
        return _reply("invalid",note="Invalid bounded filters.")
    if cursor>=MAX_PAGES:return _reply("complete",note="World Bank cap: four pages per run.")
    # Never send user-entered free text or personal data. Country is allowlisted.
    url=API+"?"+urlencode({"format":"json","rows":PAGE,"os":cursor*PAGE,
        "project_ctry_name_exact":COUNTRIES[country],"srt":"noticedate","order":"desc","fl":FIELDS})
    try:
        _,status,_,raw=net._public_request(url,{"search.worldbank.org"},12,known_api=True,minimum=6.0)
        if status!=200:return _reply("unavailable",note="World Bank API unavailable; not an empty result set.")
        data=net._decode_json(raw,"World Bank")
        return parse_page(data,{**spec,"country":country},cursor,datetime.now(timezone.utc))
    except net.RateLimited as exc:
        return _reply("rate_limited",note="World Bank cooldown; retry this same cursor later.",retry_after=exc.retry_after)
    except (net.SourceUnavailable,ValueError,TypeError):
        return _reply("unavailable",note="World Bank source could not be read safely; not an empty result set.")

