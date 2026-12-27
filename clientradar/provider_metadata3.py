"""Provider-specific durable metadata for local display; no network, no grants."""
from __future__ import annotations

import math
import re
import unicodedata
from datetime import datetime, timezone
from urllib.parse import urlsplit

from .discovery import public_url


def _apply_url(s):
    # An Apply link belongs to the API provider. It must survive byte-for-byte,
    # including any query and fragment. Do not "repair" an unsafe link.
    if not isinstance(s, str) or not (0 < len(s) <= 1200) or s != s.strip():
        return None
    if any(c.isspace() or c == chr(92) or unicodedata.category(c) in ('Cc', 'Cf') for c in s):
        return None
    try:
        p = urlsplit(s)
        if p.scheme != 'https' or p.username is not None or p.password is not None or p.port is not None or not public_url(s):
            return None
    except (UnicodeError, ValueError):
        return None
    return s


def _restrictions(value, category):
    # Distinguish "missing/unusable" from an explicitly empty list. Do not
    # truncate a long array into an apparently authoritative subset.
    if not isinstance(value, list) or len(value) > 260:
        return None
    safe = []
    for item in value:
        if category == 'timezones' and type(item) in (int, float):
            if not math.isfinite(item) or not -12 <= item <= 14:
                return None
            safe.append(item)
        elif isinstance(item, str) and 1 <= len(item) <= 90 and all(not unicodedata.category(c).startswith('C') for c in item):
            safe.append(item.strip())
            if not safe[-1]:
                return None
        else:
            return None
    return safe


def normalize_provider_fields(raw, r):
    """Update sanitized record with attributed listed metadata, not qualification."""
    if (r.get('source') or '').casefold() != 'himalayas':
        return
    r['source'] = 'himalayas'
    r['attribution'] = 'Himalayas'
    r['attribution_url'] = 'https://himalayas.app'
    r['no_redistribute'] = True
    r['listing_state'] = 'listed_unverified'
    app = _apply_url(raw.get('application_link'))
    if app is None:
        r.pop('application_link', None)
    else:
        r['application_link'] = app
    rs = raw.get('restrictions')
    r['restrictions'] = {k: _restrictions(rs.get(k), k) if isinstance(rs, dict) else None for k in ('countries', 'timezones')}
    # Store UTC for lexicographic expiry checks. Earliest coherent evidence
    # wins; an open-looking local status cannot remove expiry. Explicit offset mandatory.
    exp = raw.get('expiry_timestamp')
    if not isinstance(exp, str) or len(exp) > 40:
        raise ValueError('Himalayas rows require the exact provider expiry timestamp')
    try:
        dt = datetime.fromisoformat(exp.replace('Z', '+00:00'))
        if dt.utcoffset() is None:
            raise ValueError('missing UTC offset')
        dt = dt.astimezone(timezone.utc)
    except (ValueError, OverflowError):
        raise ValueError('Invalid Himalayas expiry timestamp') from None
    r['expiry_date'] = dt.date().isoformat()
    r['expiry_timestamp'] = dt.isoformat(timespec='seconds')
