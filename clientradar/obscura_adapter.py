"""Review an operator-provided Obscura export offline, never invoke a browser."""
from __future__ import annotations

import argparse
from datetime import date
import json
import os
from pathlib import Path
import stat
import sys
from urllib.parse import urlsplit

from .discovery import public_url
from .research import audit_public_site, _social
from .verifier34.public_website_probe import target

MAX_INPUT_BYTES = 256 * 1024
MAX_CONTENT_BYTES = 64 * 1024
FIELDS = frozenset({"url", "checked_date", "status_code", "format", "content", "blocked"})


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON field")
        result[key] = value
    return result


def _business_url(value):
    normalized = public_url(value)
    if not normalized:
        raise ValueError("Public HTTPS business URL required")
    host, path, query = target(value)
    parsed = urlsplit(value)
    if (
        value != value.strip() or parsed.fragment or query or "?" in value or "#" in value
        or "%" in path or "//" in path or "\\" in path or any(p in (".", "..") for p in path.split("/"))
        or host != urlsplit(normalized).hostname or _social(normalized)
    ):
        raise ValueError("Use an unambiguous standalone public business URL")
    # No network or DNS resolution is performed here. This is syntactic screening,
    # not a guarantee that a supplied hostname actually resolves to a public site.
    return normalized


def load_snapshot(path: Path) -> dict:
    """Read one explicitly selected regular local file, bounded before JSON parsing."""
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NONBLOCK", 0)
    flags |= getattr(os, "O_NOFOLLOW", 0)
    if not hasattr(os, "O_NOFOLLOW") and path.is_symlink():
        raise ValueError("Snapshot must be a regular file")
    fd = os.open(path, flags)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= MAX_INPUT_BYTES:
            raise ValueError("Snapshot must be a bounded regular file")
        raw = stream.read(MAX_INPUT_BYTES + 1)
    if not 0 < len(raw) <= MAX_INPUT_BYTES:
        raise ValueError("Snapshot is empty or too large")
    try:
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_pairs)
    except (UnicodeError, json.JSONDecodeError, RecursionError):
        raise ValueError("Snapshot must be a bounded UTF-8 JSON object") from None
    if not isinstance(data, dict):
        raise ValueError("Snapshot must be a JSON object")
    return data


def review_snapshot(data: dict, *, authorized: bool = False, today: date | None = None) -> dict:
    """Audit explicitly attested public evidence; no qualification or persistence."""
    if authorized is not True:
        raise ValueError("Explicit source permission attestation is required")
    if not isinstance(data, dict) or set(data) != FIELDS:
        raise ValueError("Snapshot fields must be exactly url, checked_date, status_code, format, content, blocked")

    url = data["url"]
    if not isinstance(url, str):
        raise ValueError("URL must be a string")
    source_url = _business_url(url)
    checked = data["checked_date"]
    try:
        if not isinstance(checked, str) or date.fromisoformat(checked).isoformat() != checked:
            raise ValueError
    except ValueError:
        raise ValueError("checked_date must be an ISO calendar date") from None

    status = data["status_code"]
    if type(status) is not int or not 100 <= status <= 599:
        raise ValueError("status_code must be an HTTP status integer")
    if type(data["blocked"]) is not bool:
        raise ValueError("blocked must be an explicit boolean")
    fmt = data["format"]
    if fmt not in ("html", "text"):
        raise ValueError("format must be html or text")
    content = data["content"]
    try:
        valid_content = isinstance(content, str) and len(content) <= MAX_CONTENT_BYTES and 0 < len(content.encode("utf-8")) <= MAX_CONTENT_BYTES
    except UnicodeError:
        valid_content = False
    if not valid_content:
        raise ValueError("Snapshot content must be nonempty UTF-8 text within 64 KiB")

    result = {
        "adapter": "obscura_offline_snapshot",
        "capture_provenance": "operator_supplied_export_not_verified",
        "source_url": source_url,
        "checked_date": checked,
        "format": fmt,
        "website_status": "unknown",
        "website_missing": False,
        "ownership_verified": False,
        "qualification": "not_evaluated",
        "eligible": False,
        "outreach_allowed": False,
        "new_live_evidence": False,
        "network_requests": 0,
        "browser_invocations": 0,
        "stored_records": 0,
    }
    audit_input = {
        "url": source_url,
        "checked_date": checked,
        "status_code": status,
        "public_snapshot": True,
        "blocked": data["blocked"],
        "html": content if fmt == "html" else "",
    }
    audited = audit_public_site(audit_input, today=today)
    if fmt == "html" and audited.get("result") == "observed_page":
        # Deliberately omit raw page content, title text and verified_link/identity
        # claims. Structural evidence is about the submitted snapshot only.
        result["result"] = "observed_unverified_snapshot"
        result["signals"] = audited["signals"]
        result["reason"] = "sampled_page_structure_only"
    else:
        result["result"] = "unknown"
        reason = audited.get("reason", "not_verifiable")
        result["reason"] = "text_snapshot_not_html_auditable" if fmt == "text" and reason == "missing_or_oversized_html" else reason
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, required=True)
    parser.add_argument("--confirm-source-permitted", action="store_true", required=True,
                        help="Attest that the operator lawfully obtained the public, business-only export")
    args = parser.parse_args(argv)
    try:
        result = review_snapshot(load_snapshot(args.snapshot), authorized=args.confirm_source_permitted)
    except (OSError, ValueError, TypeError, RecursionError) as exc:
        parser.exit(2, "ClientRadar Obscura snapshot: input rejected; review format, size and source permission.\n")
    print(json.dumps(result, ensure_ascii=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
