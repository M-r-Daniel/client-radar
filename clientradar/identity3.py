"""Exact, historical *negative-only* first-party ownership matching. Never merges or approves."""
from datetime import date, datetime, timezone
from hashlib import sha256
from urllib.parse import urlsplit
import re
from .discovery import public_url
from .research import _social

# These origins identify a shared service, not the company on the page.
_SHARED = set("""google.com google.iq google.ae google.com.sa google.com.qa goo.gl g.page
himalayas.app upwork.com freelancer.com ungm.org linkedin.com github.com reddit.com
indeed.com glassdoor.com openstreetmap.org overturemaps.org foursquare.com yelp.com
yellowpages.com tripadvisor.com notion.so notion.site medium.com behance.net
breezy.hr greenhouse.io lever.co myworkdayjobs.com smartrecruiters.com linktr.ee bit.ly""".split())
_HOSTING = set("""github.io wixsite.com wordpress.com blogspot.com webflow.io squarespace.com
vercel.app netlify.app pages.dev sites.google.com workers.dev firebaseapp.com replit.app""".split())
def owner_alias(r):
    """Return a conservative hold key, never a positive evidence/permission signal.

    Permit historical ownership for holds; an old opt-out must not silently expire.
    No name matching or public-suffix collapsing; preserve exact owned path scopes.
    """
    if (not isinstance(r,dict) or r.get('identity_verified') is not True or
        r.get('website_ownership_verified') is not True or r.get('identity_conflict') is True or
        not r.get('source') or not r.get('source_id') or r.get('provenance')): return None
    raw=r.get('website_url')
    normalized=public_url(raw)
    if not normalized or raw!=raw.strip() or '?' in raw or '#' in raw:return None
    stamp=r.get('website_verified_date')
    try:
        when=date.fromisoformat(stamp)
        if when.isoformat()!=stamp or when>datetime.now(timezone.utc).date():return None
        url=urlsplit(normalized)
        host=(url.hostname or '').removeprefix('www.')
        if (_social(normalized) or any(host==s or host.endswith('.'+s) for s in _SHARED)
            or re.search(r'(?:^|\.)google\.[a-z]+(?:\.[a-z]+)?$',host)
            or host in _HOSTING):return None
        path=url.path or '/'
        if (any(bad in path for bad in ('%','//','\\')) or
            any(x in ('.','..') for x in path.split('/'))):return None
        if not re.fullmatch(r'(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,63}',host):return None
    except (TypeError,ValueError,UnicodeError):return None
    scope=host+'|'+(path.rstrip('/') or '/')
    return 'owner:'+sha256(scope.encode('utf-8')).hexdigest()