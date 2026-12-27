"""Optional offline HTML review hints. Never fetches URLs or qualifies prospects."""
from __future__ import annotations

import argparse
import hashlib
from html.parser import HTMLParser
import importlib.metadata
import ipaddress
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from urllib.parse import urlsplit

PIN = "0.9.7"
WHEEL_SHA256 = "467d24e60e218d1372f5d314dac0faf5e8b6983f4419a0e2a3e2732281cab949"
MAX_HTML = 512 * 1024
MAX_OUTPUT = 16 * 1024
MAX_TEXT = 64 * 1024
MAX_NODES = 20_000
WORKER_LIMIT = 15
BLOCKED_HOSTS = {
    "x.com", "twitter.com", "linkedin.com", "facebook.com", "instagram.com",
    "reddit.com", "tiktok.com", "youtube.com", "maps.google.com",
    "google.com", "goo.gl", "telegram.org", "t.me", "snapchat.com",
}
SKIP_TAGS = frozenset({
    "script", "style", "iframe", "frame", "object", "embed", "svg", "canvas",
    "audio", "video", "source", "img", "link", "meta", "base", "form", "input",
    "button", "textarea", "select", "noscript", "template", "table",
})
HINTS = {
    "marketing": ("marketing", "التسويق", "تسويق"),
    "advertising": ("advertis", "دعاية", "الدعاية", "إعلان", "اعلان"),
    "brand_design": ("branding", "brand identity", "هوية بصرية", "هوية العلامة"),
    "social_media": ("social media", "سوشيال ميديا", "التواصل الاجتماعي"),
    "website": ("website", "web development", "web design", "موقع إلكتروني", "مواقع الكترونية", "مواقع إلكترونية", "تطوير المواقع", "تصميم المواقع"),
    "software": ("software", "programming", "برمجيات", "برمجة"),
    "mobile_app": ("mobile app", "تطبيقات الجوال", "تطبيقات الهاتف", "تطبيقات الموبايل"),
}
class ReviewError(Exception):
    """A bounded, non-sensitive failure."""

def validate_source(url: str) -> str:
    if not isinstance(url, str) or len(url) > 1024 or any(ord(c) < 33 or ord(c) > 126 for c in url):
        raise ReviewError("invalid source label")
    try:
        p = urlsplit(url)
        host = p.hostname or ""
        port = p.port
    except ValueError as exc:
        raise ReviewError("invalid source label") from exc
    if (p.scheme != "https" or p.username is not None or p.password is not None or
            port not in (None, 443) or p.query or p.fragment or "\\" in url or not host or
            not re.fullmatch(r"[a-z0-9.-]+", host) or host.endswith(".") or "." not in host or
            any(not label or len(label) > 63 or label[0] == "-" or label[-1] == "-" for label in host.split("."))):
        raise ReviewError("source must be an HTTPS public-owner label, without query or credentials")
    try:
        ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        raise ReviewError("IP source labels not accepted")
    if (host.endswith((".local", ".internal", ".localhost", ".test")) or
            host.startswith("maps.google.") or
            any(host == b or host.endswith("." + b) for b in BLOCKED_HOSTS)):
        raise ReviewError("source platform not supported")
    return host

class PassiveText(HTMLParser):
    """Bounded passive text only; no attributes, links, scripts, or external data."""
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.skip: list[str] = []
        self.parts: list[str] = []
        self.size = 0
        self.events = 0
    def _tick(self) -> None:
        self.events += 1
        if self.events > MAX_NODES:
            raise ReviewError("too many HTML elements")
    def handle_starttag(self, tag, attrs):
        self._tick()
        # HTML void tags cannot open a suppressing region.
        if tag in SKIP_TAGS and tag not in {"img", "source", "link", "meta", "base", "input"}:
            self.skip.append(tag)
    def handle_endtag(self, tag):
        self._tick()
        if self.skip and tag == self.skip[-1]:
            self.skip.pop()
    def handle_startendtag(self, tag, attrs):
        self._tick()
    def handle_data(self, data):
        self._tick()
        if self.skip:
            return
        if self.size < MAX_TEXT:
            piece = data[:MAX_TEXT - self.size]
            self.parts.append(piece)
            self.size += len(piece)
    def text(self):
        return " ".join(" ".join(self.parts).split())

def passive_text(html: str) -> str:
    parser = PassiveText()
    parser.feed(html)
    parser.close()
    return parser.text()

def review_html(raw: bytes, source: str, parser_factory) -> dict:
    """Only called inside isolated worker; parser_factory mocked in tests."""
    host = validate_source(source)
    if not raw or len(raw) > MAX_HTML:
        raise ReviewError("HTML byte limit exceeded or input empty")
    try:
        html = raw.decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        raise ReviewError("only UTF-8 HTML accepted") from exc
    # Strip all markup, attributes, embedded content and links before optional parser.
    # HTML escaping ensures no user token becomes executable/active markup.
    from html import escape
    text = passive_text(html)
    if not text:
        raise ReviewError("no passive text")
    clean_input = "<html><body><p>" + escape(text) + "</p></body></html>"
    if len(clean_input.encode("utf-8")) > MAX_HTML:
        raise ReviewError("sanitized HTML byte limit exceeded")
    parsed = parser_factory().scrap(
        "https://" + host + "/", clean_input, exclude_all_images=True,
        excluded_tags=sorted(SKIP_TAGS), remove_comments=True, score_links=False,
        link_preview_config=None, word_count_threshold=1,
    )
    if not getattr(parsed, "success", False):
        raise ReviewError("optional parser did not succeed")
    cleaned = getattr(parsed, "cleaned_html", None)
    if not isinstance(cleaned, str) or len(cleaned.encode("utf-8")) > MAX_HTML:
        raise ReviewError("optional parser result exceeds limit")
    final_text = passive_text(cleaned).casefold()
    labels = sorted(label for label, terms in HINTS.items() if any(t.casefold() in final_text for t in terms))
    return {
        "status": "review_hints_only", "source_host": host, "engine_version": PIN,
        "input_sha256": hashlib.sha256(raw).hexdigest(), "input_bytes": len(raw),
        "observed_text_markers": labels, "qualification": "unknown",
        "website_absence": "unknown", "service_absence": "unknown",
        "note": "Markers are not an offer, owner verification, or proof of website absence.",
    }

def approved_venv() -> Path:
    # Deliberately not shipped or created by the tool. A reviewed locked environment
    # must be provisioned separately; this feature remains unavailable otherwise.
    base = Path(__file__).resolve().parents[1] / ".crawl4ai-offline-env"
    if not base.is_dir() or base.is_symlink() or not (base / "bin/python").is_file():
        raise ReviewError("optional reviewed environment is not installed")
    try:
        approval_path = base / "APPROVAL.json"
        if approval_path.stat().st_size > 4096:
            raise ReviewError("invalid approval marker")
        approval = json.loads(approval_path.read_text(encoding="utf-8"))
        lock = base / "requirements.lock"
        if lock.stat().st_size > 256 * 1024:
            raise ReviewError("invalid dependency lock")
        digest = hashlib.sha256(lock.read_bytes()).hexdigest()
        if approval != {"version": PIN, "wheel_sha256": WHEEL_SHA256,
                        "lock_sha256": digest, "reviewed_and_approved": True}:
            raise ReviewError("reviewed locked environment unavailable")
    except (OSError, ValueError) as exc:
        raise ReviewError("reviewed locked environment unavailable") from exc
    return base

def sandbox_command(venv: Path, source: str, outer_net_ns: str) -> list[str]:
    """Immutable sandbox boundary. No home, project data, credentials or network mounted."""
    worker = Path(__file__).resolve()
    return ["/usr/bin/bwrap", "--unshare-all", "--die-with-parent", "--new-session",
            "--cap-drop", "ALL", "--clearenv", "--ro-bind", "/usr", "/usr",
            "--ro-bind-try", "/lib", "/lib", "--ro-bind-try", "/lib64", "/lib64",
            "--ro-bind-try", "/etc/ld.so.cache", "/etc/ld.so.cache", "--proc", "/proc",
            "--dev", "/dev", "--tmpfs", "/tmp", "--dir", "/opt",
            "--ro-bind", str(venv), "/opt/parser", "--ro-bind", str(worker), "/opt/worker.py",
            "--chdir", "/tmp", "--setenv", "HOME", "/tmp", "--setenv", "CRAWL4_AI_BASE_DIRECTORY", "/tmp",
            "--setenv", "PYTHON_DOTENV_DISABLED", "1", "--setenv", "OPENBLAS_NUM_THREADS", "1",
            "--setenv", "OMP_NUM_THREADS", "1", "--setenv", "LANG", "C.UTF-8",
            "--setenv", "CLIENTRADAR_OUTER_NET_NS", outer_net_ns,
            "/opt/parser/bin/python", "-I", "-B", "/opt/worker.py", "--worker", "--source-url", source,
            "--authorized-passive-html"]

def _limits() -> None:
    import resource
    resource.setrlimit(resource.RLIMIT_FSIZE, (MAX_OUTPUT, MAX_OUTPUT))
    resource.setrlimit(resource.RLIMIT_CPU, (10, 10))
    resource.setrlimit(resource.RLIMIT_AS, (1536 * 1024 * 1024, 1536 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

def isolated_review(raw: bytes, source: str) -> dict:
    validate_source(source)
    if not raw or len(raw) > MAX_HTML:
        raise ReviewError("HTML byte limit exceeded or input empty")
    if sys.platform != "linux" or os.geteuid() == 0 or os.getgid() == 0 or not Path("/usr/bin/bwrap").is_file():
        raise ReviewError("non-root Linux network-isolation sandbox unavailable; no unsafe fallback")
    venv = approved_venv()
    outer_ns = os.readlink("/proc/self/ns/net")
    # No unbounded pipe capture. This anonymous temporary file is closed automatically.
    with tempfile.TemporaryFile() as out:
        try:
            result = subprocess.run(sandbox_command(venv, "https://" + validate_source(source) + "/", outer_ns),
                                    input=raw, stdout=out, stderr=subprocess.DEVNULL,
                                    timeout=WORKER_LIMIT, check=False, preexec_fn=_limits)
        except (OSError, subprocess.SubprocessError) as exc:
            raise ReviewError("isolated parser failed or timed out; no unsafe fallback") from exc
        if result.returncode != 0:
            raise ReviewError("isolated parser unavailable or failed; no unsafe fallback")
        out.seek(0)
        data = out.read(MAX_OUTPUT + 1)
    if len(data) > MAX_OUTPUT:
        raise ReviewError("isolated parser result exceeded limit")
    try:
        value = json.loads(data)
    except ValueError as exc:
        raise ReviewError("isolated parser returned invalid output") from exc
    if not isinstance(value, dict) or value.get("status") != "review_hints_only":
        raise ReviewError("unexpected isolated parser result")
    # Reconstruct a strict output allowlist; do not trust third-party stdout.
    markers = value.get("observed_text_markers")
    if not isinstance(markers, list) or len(markers) > len(HINTS) or any(not isinstance(m, str) or m not in HINTS for m in markers):
        raise ReviewError("invalid marker result")
    return {"status":"review_hints_only", "source_host":validate_source(source), "engine_version":PIN,
            "input_sha256":hashlib.sha256(raw).hexdigest(),"input_bytes":len(raw),
            "observed_text_markers":sorted(set(markers)),"qualification":"unknown",
            "website_absence":"unknown","service_absence":"unknown",
            "note":"Markers are not an offer, owner verification, or proof of website absence."}

def worker_review(raw: bytes, source: str) -> dict:
    # Refuse direct execution, including ordinary host invocation.
    if (sys.platform != "linux" or os.geteuid() == 0 or os.getgid() == 0 or Path.home() != Path("/tmp") or
            not os.environ.get("CLIENTRADAR_OUTER_NET_NS") or
            os.readlink("/proc/self/ns/net") == os.environ["CLIENTRADAR_OUTER_NET_NS"]):
        raise ReviewError("isolated worker boundary not established")
    interfaces = {line.split(":", 1)[0].strip() for line in Path("/proc/net/dev").read_text().splitlines()[2:] if ":" in line}
    if interfaces - {"lo"} or sys.executable != "/opt/parser/bin/python" or Path("/home").exists():
        raise ReviewError("isolated worker filesystem or network boundary not established")
    # Fail closed if process privileges or routing contradict the isolation claim.
    status = dict(line.split(":", 1) for line in Path("/proc/self/status").read_text().splitlines() if ":" in line)
    routes = Path("/proc/net/route").read_text().splitlines()
    if (int(status.get("CapEff", "1").strip(), 16) != 0 or
            status.get("NoNewPrivs", "0").strip() != "1" or
            (routes and (len(routes) != 1 or not routes[0].startswith("Iface")))):
        raise ReviewError("isolated worker privileges or route boundary not established")
    if importlib.metadata.version("Crawl4AI") != PIN:
        raise ReviewError("optional parser version mismatch")
    from crawl4ai import LXMLWebScrapingStrategy
    return review_html(raw, source, LXMLWebScrapingStrategy)

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-url", required=True, help="HTTPS owner page label; never fetched")
    parser.add_argument("--authorized-passive-html", action="store_true", help="explicit permission assertion for already-fetched HTML")
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    try:
        if not args.authorized_passive_html:
            raise ReviewError("explicitly authorized, already-fetched passive HTML required")
        raw = sys.stdin.buffer.read(MAX_HTML + 1)
        result = worker_review(raw, args.source_url) if args.worker else isolated_review(raw, args.source_url)
        print(json.dumps(result, ensure_ascii=False, separators=(",", ":")))
        return 0
    except (ReviewError, importlib.metadata.PackageNotFoundError) as exc:
        print(json.dumps({"status":"unavailable","reason":str(exc),"qualification":"unknown"}, ensure_ascii=False))
        return 2
if __name__ == "__main__":
    raise SystemExit(main())
