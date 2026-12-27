"""Bounded local ClientRadar 3.x source adapters; search hits are not leads.

No account, credentials, scraping of restricted platforms, paid fallback or outreach.
Only the operator-selected open extract (never an HTTP-supplied path) may be imported.
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import re
from urllib.parse import urlencode, urlsplit
from pathlib import Path

import sources as v1
from .discovery import COUNTRIES, LANGS, MODE_SOURCES, plan_page, source_match, terms, public_url
from .poi import import_places

HIMALAYAS = "https://himalayas.app"
HIM_SEARCH = HIMALAYAS + "/jobs/api/search"
HIM_CREDIT = HIMALAYAS
MAX_INDEX_PAGES = 12
MAX_JOB_PAGES = 4
MAX_POI_ROWS = 500
INDEX_PAGE_SIZE = 5
POI_PAGE_SIZE = 25
MODES = {"business": "business", "project": "buyer_project", "job": "employment", "tender": "tender",
         "buyer_project": "buyer_project", "employment": "employment"}
ROUTES = {"business": "business", "buyer_project": "project", "employment": "job", "tender": "tender"}
# Country hints are search scope, NOT evidence of business location or eligibility.

def _out(rows=(), next_cursor=None, status="ok", note="", **meta):
    return {"rows": list(rows), "next_cursor": next_cursor, "status": status, "note": note, **meta}

def _spec(spec, cursor):
    if not isinstance(spec, dict) or type(cursor) is not int or not 0 <= cursor <= MAX_POI_ROWS:
        raise ValueError("invalid source spec or cursor")
    mode=MODES.get(spec.get("kind"))
    country=spec.get("country") or "IQ"
    language=spec.get("language") or "ar"
    if language == "ku":
        language="ckb"
    if mode not in ROUTES or country not in COUNTRIES or language not in LANGS:
        raise ValueError("invalid track, Iraq/GCC market or language")
    return mode, country, language, terms(spec.get("query") or "", bound=90), terms(spec.get("city") or ""), terms(spec.get("sector") or ""), terms(spec.get("service") or "website")

def _row(source, source_id, kind, **extra):
    return {"source":source,"source_id":source_id,"title":"","url":"","excerpt":"",
            "country":"","city":"","published_at":None,"kind":kind,"original_verified":False,
            "geography_verified":False,"identity_verified":False,"contact_permission":"unknown",**extra}

def _index_url(source, value):
    """Keep approved public identifier queries intact or skip ambiguous pointers.

    Dropping a job/post identifier silently verifies a *different* document.
    Unknown, token-like or user-identifying queries are not followed or retained.
    """
    if not source_match(source, value):
        return ''
    p = urlsplit(value)
    if p.fragment:
        return ''  # includes hash-routed documents; never fetch their home page
    if not p.query:
        return public_url(value)
    fields = p.query.split('&')
    if len(fields) > 5:
        return ''
    for field in fields:
        name, sep, data = field.partition('=')
        if not sep or name.lower() not in {
            'id','p','page_id','post','postid','post_id','job','jobid','job_id',
            'notice','noticeid','notice_id','project','projectid','project_id',
            'listing','listingid','listing_id','item','itemid','item_id','reqid'
        } or not re.fullmatch(r'[A-Za-z0-9_-]{1,90}', data):
            return ''
    return public_url(value) + '?' + p.query


def _index(spec,cursor,fields):
    mode,country,language,query,city,sector,service=fields
    if cursor >= MAX_INDEX_PAGES:
        return _out(status="complete",note="Index campaign call cap reached.")
    target=spec.get("index_source")
    chosen=(target,) if target else MODE_SOURCES[mode]
    # Existing planner validates target, city-country, languages and sanitizes public text.
    # Custom public terms augment the subject rather than permit arbitrary search operators.
    translations = spec.get("languages")
    if translations is None:
        translations = (language,)
    elif not isinstance(translations,(list,tuple)) or not 1 <= len(translations) <= 3:
        raise ValueError("invalid language list")
    translations = tuple("ckb" if x=="ku" else x for x in translations)
    page=plan_page(mode,(country,),city=city,sector=sector,service=service,
                  languages=translations,sources=chosen,cursor=cursor,max_plans=1)
    if not page["queries"]:
        return _out(status="complete",note="Search plan exhausted; no further request made.")
    q=page["queries"][0]
    search=(q.query + (' ' + query if query else ''))[:225]
    found=v1.discover(search,limit=INDEX_PAGE_SIZE,provider="agent_reach",timeout=14)
    rows=[]
    seen=set()
    for r in found[:INDEX_PAGE_SIZE]:
        if not isinstance(r,dict) or r.get("provider")!="agent_reach":
            continue
        url=_index_url(q.source,r.get("url"))
        if not url or url in seen:
            continue
        seen.add(url)
        # The upstream anonymous web-index terms permit transient discovery only:
        # do not persist or redistribute its result snippets/title. Pointer needs a
        # separate permitted original source verification before storage/qualification.
        rows.append(_row(q.source,hashlib.sha256(url.encode()).hexdigest(),ROUTES[mode],
                         url=url,country_hint=q.country,city_hint=q.city,
                         language=q.language,transient_only=True,
                         provider="agent_reach",evidence="index_pointer"))
    next_cursor=page["next_cursor"]
    if next_cursor is not None and next_cursor>=MAX_INDEX_PAGES:
        next_cursor=None
    return _out(rows,next_cursor,note="Index pointers only; not verified or persistent evidence.",transient_only=True,counts={"screened":len(found)})

def _timestamp(value):
    if type(value) is not int or value<=0:
        return None
    try:
        return datetime.fromtimestamp(value,tz=timezone.utc)
    except (ValueError,OverflowError,OSError):
        return None

def _valid_application_url(value):
    # Never navigate or request the application URL. Keep the API link unchanged
    # for an explicit operator click where safe syntax passes. Avoid query stripping.
    if not isinstance(value,str) or len(value)>2000 or re.search(r"[\x00-\x20\x7f\\]",value):
        return False
    try:
        p=urlsplit(value)
        return p.scheme=="https" and p.username is None and p.password is None and p.port is None and bool(public_url(value))
    except ValueError:
        return False

def _jobs(spec,cursor,fields):
    mode,country,language,query,city,sector,service=fields
    if mode!="employment":
        return _out(status="unsupported",note="Himalayas is employment, never a project-buyer source.")
    if city:
        return _out(status="unsupported",note="Himalayas is remote employment; city-specific search is not supported.")
    if cursor>=MAX_JOB_PAGES:
        return _out(status="complete",note="Job-search page cap reached.")
    params={"q":query or service,"country":country,"sort":"recent","page":cursor+1,"ai_training":"hide"}
    # Sorani is a query language, not a supported ISO-639-1 API language filter.
    _,status,_,raw=v1._public_request(HIM_SEARCH+"?"+urlencode(params),{"himalayas.app"},14,
                                       known_api=True,minimum=3.0)
    if status!=200:
        raise v1.SourceUnavailable("Himalayas returned unexpected HTTP status.")
    data=v1._decode_json(raw,"Himalayas")
    jobs=data.get("jobs")
    if not isinstance(jobs,list) or len(jobs)>20:
        raise v1.SourceUnavailable("Himalayas job payload shape or size unexpected.")
    now=datetime.now(timezone.utc)
    seen=set()
    rows=[]
    for job in jobs:
        if not isinstance(job,dict):
            continue
        url=source_match("himalayas",job.get("guid"))
        title=job.get("title")
        app=job.get("applicationLink")
        expires=_timestamp(job.get("expiryDate"))
        updated=_timestamp(job.get("pubDate"))
        if (not url or url in seen or not isinstance(title,str) or not title.strip() or
                not _valid_application_url(app) or not expires or expires<=now or
                not updated or updated>now):
            continue
        seen.add(url)
        rows.append(_row("himalayas",hashlib.sha256(url.encode()).hexdigest(),"job",
                         url=url,title=" ".join(title.split())[:240],country_hint=country,
                         company_name=" ".join(str(job.get("companyName") or "").split())[:150],
                         provider="himalayas", evidence="authorized_listed_job",
                         listed_at=updated.date().isoformat(),expiry_date=expires.date().isoformat(),
                         expiry_timestamp=expires.isoformat(),application_link=app,
                         attribution_url=HIM_CREDIT, attribution="Himalayas",
                         no_redistribute=True, listing_state="listed_unverified",
                         work_arrangement="remote", verified_role=None,
                         restrictions={"countries":job.get("locationRestrictions") if isinstance(job.get("locationRestrictions"),list) else None,
                                       "timezones":job.get("timezoneRestrictions") if isinstance(job.get("timezoneRestrictions"),list) else None},
                         language=language))
    nxt=cursor+1 if jobs and cursor+1<MAX_JOB_PAGES else None
    return _out(rows,nxt,note="Remote jobs from Himalayas; country search is not employer location. Link and expiry are metadata, not confirmation that job remains open.",counts={"screened":len(jobs)})

def _poi(spec,cursor,fields,provider):
    mode,country,language,query,city,sector,service=fields
    if mode!="business":
        return _out(status="unsupported",note="Open-place extracts are business discovery only.")
    if cursor>=MAX_POI_ROWS:
        return _out(status="complete",note="Local extract cap reached.")
    # This root must be supplied ONLY by trusted operator/local CLI setting.
    # Server MUST NOT expose it as request parameter; bind a selected import directory.
    root=spec.get("extract_root")
    name=spec.get("extract_filename")
    if not isinstance(root,(str,Path)) or not isinstance(name,str):
        return _out(status="needs_config",note="Select a local, licensed extract first.")
    bound=min(cursor+POI_PAGE_SIZE+1,MAX_POI_ROWS)
    found=import_places(root,name,provider=provider,release=spec.get("extract_release"),
                        accessed_date=spec.get("extract_accessed_date"),countries=(country,),
                        city=city,category=sector,limit=bound,
                        public_licensed_extract=spec.get("public_licensed_extract") is True)
    candidates=found["candidates"]
    rows=[]
    for item in candidates[cursor:cursor+POI_PAGE_SIZE]:
        source=item["source"]
        rows.append(_row(provider,source["source_id"],"business",title=item["name"],
                     url=source["url"],country=item["country"],city=item["city"],
                     sector=item["sector"],language=language,
                     provider=provider,listed_website=item["listed_website"],
                     website_status=item["website_status"],provenance=source,
                     evidence="licensed_place_record"))
    nxt=cursor+POI_PAGE_SIZE if len(candidates)>cursor+POI_PAGE_SIZE and cursor+POI_PAGE_SIZE<MAX_POI_ROWS else None
    return _out(rows,nxt,note="Licensed places only; listed website is unverified, a missing field is unknown.",counts=found["counts"])

def search_source(provider, spec, cursor=0):
    """Execute one bounded source step. Cursor is reused on transient failure."""
    try:
        fields=_spec(spec,cursor)
        if provider=="agent_reach":
            if spec.get('discovery_mode')=='bound_lookup' and fields[0]=='business':
                from .receipts331 import perform
                return perform(spec,cursor,fields)
            if spec.get('discovery_mode')=='profile_first' and fields[0]=='business':
                from .prospect331 import profile_search
                return profile_search(spec,cursor,fields)
            return _index(spec,cursor,fields)
        if provider=="himalayas":
            return _jobs(spec,cursor,fields)
        if provider in ("overture","osm"):
            return _poi(spec,cursor,fields,provider)
        return _out(status="unsupported",note="Source is not an enabled, authorized connector.")
    except v1.RateLimited as exc:
        return _out(next_cursor=cursor,status="rate_limited",note=str(exc),retry_after=exc.retry_after)
    except v1.SourceUnavailable as exc:
        return _out(next_cursor=cursor,status="unavailable",note=str(exc))
    except (ValueError,TypeError,RuntimeError,OSError,AttributeError):
        return _out(status="invalid",note="Source input or extract could not be validated; no automatic fallback.")

def read_approved_public_page(url, *, approved_host):
    """One read of an exact operator-approved business host. No authorization claims.

    Social/job portals are excluded even if a user supplied their hostname;
    job sources and approved APIs remain separate. Never infer ownership from HTTP 200.
    """
    from urllib.parse import urlsplit
    manual_hosts=("reddit.com","upwork.com","freelancer.com","ungm.org","himalayas.app",
                  "remotive.com","kaasb.com","maps.app.goo.gl","google.com","google.iq","g.page")
    try:
        if not isinstance(approved_host,str):
            raise v1.SourceUnavailable("No exact host was approved.")
        host=v1._host(approved_host)
        if any(host==block or host.endswith("."+block) for block in manual_hosts):
            raise v1.SourceUnavailable("Use the approved API or manually provided native evidence for this platform.")
        result=v1.verify_url(url,allowed_hosts={host},timeout=14)
        return {k:result[k] for k in ("url","title","excerpt","checked_at","status","provider")}
    except (ValueError,TypeError):
        raise v1.SourceUnavailable("Public host approval was invalid.") from None

def verify_pointer(pointer):
    """Read at most one exact operator-allowlisted original URL, without promotion.

    This is a new independent HTTP observation; no provider title/snippet is copied.
    Return None on a denied/unavailable source and preserve unknown status.
    """
    if not isinstance(pointer,dict) or not pointer.get("transient_only"):
        return None
    url=_index_url("public_web",pointer.get("url"))
    if not url:
        return None
    host=urlsplit(url).hostname
    if host not in v1._configured_hosts():
        return None
    try:
        seen=read_approved_public_page(url,approved_host=host)
    except v1.SourceUnavailable:
        return None
    actual=_index_url("public_web",seen.get("url"))
    if not actual or urlsplit(actual).hostname!=host:
        return None
    return _row("public_http",hashlib.sha256(actual.encode()).hexdigest(),pointer.get("kind","business"),
                title=seen.get("title",""),url=actual,excerpt=seen.get("excerpt",""),
                checked_at=seen.get("checked_at"),evidence="independent_public_http",
                provider="public_http",http_status=seen.get("status"),
                country_hint=pointer.get("country_hint"),city_hint=pointer.get("city_hint"),
                language=pointer.get("language"))
