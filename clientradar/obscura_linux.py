"""Optional experimental Linux renderer for explicitly authorized passive HTML only."""
from __future__ import annotations

import argparse
import hashlib
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import platform
import re
import signal
import stat
import subprocess
import sys
import tempfile
from urllib.parse import quote

from .obscura_adapter import load_snapshot, review_snapshot

VERSION = "0.2.9"
PINNED = {
    "obscura": (81525848, "60854148589163010259b991b2170c56413bb8f8a97420ac429ab6005fe4a2da"),
    "obscura-worker": (76377168, "295f2aed2c2f1d7930fe541cb4ed1af22b82cf479eadca3fdb2b7de504f46e87"),
}
MAX_DATA_URI = 96 * 1024
MAX_OUTPUT = 1024 * 1024
TIMEOUT = 22
TOOLS = ("/usr/bin/unshare", "/usr/bin/bwrap", "/usr/bin/prlimit", "/usr/bin/python3")
TAGS = frozenset("html head title meta body main header footer article section div span h1 h2 h3 h4 h5 h6 p ul ol li dl dt dd table thead tbody tr th td br hr strong em b i small code pre blockquote".split())
ATTRS = frozenset(("lang", "dir", "class", "id", "role", "aria-label"))


class _PassiveMarkup(HTMLParser):
    """Extra conservative input boundary; process isolation remains authoritative."""

    def handle_starttag(self, tag, attrs):
        if tag not in TAGS:
            raise ValueError("Only passive markup is allowed")
        names = [key for key, _ in attrs]
        if len(names) != len(set(names)):
            raise ValueError("Duplicate HTML attribute")
        for key, value in attrs:
            if key in ATTRS and isinstance(value, str) and len(value) <= 512:
                continue
            if tag == "meta" and key in ("charset", "name", "content") and isinstance(value, str) and len(value) <= 512:
                continue
            raise ValueError("Only passive attributes are allowed")
        if tag == "meta":
            a = dict(attrs)
            if not (
                set(a) == {"charset"} and a["charset"].lower() == "utf-8"
                or set(a) == {"name", "content"} and a["name"].lower() in ("description", "viewport")
            ):
                raise ValueError("Only passive metadata is allowed")

    def handle_endtag(self, tag):
        if tag not in TAGS:
            raise ValueError("Only passive markup is allowed")

    def handle_decl(self, decl):
        if decl.lower().strip() != "doctype html":
            raise ValueError("Only HTML doctype is allowed")

    def unknown_decl(self, data):
        raise ValueError("Unsupported markup declaration")

    def handle_pi(self, data):
        raise ValueError("Processing instructions are unsupported")

    def handle_comment(self, data):
        raise ValueError("HTML comments are unsupported by this static renderer")


def prepare_snapshot(snapshot, *, authorized=False, today=None):
    audit = review_snapshot(snapshot, authorized=authorized, today=today)
    if snapshot["format"] != "html" or audit["result"] != "observed_unverified_snapshot":
        raise ValueError("Renderer requires a fresh, complete, authorized HTML snapshot")
    html = snapshot["content"]
    parser = _PassiveMarkup(convert_charrefs=True)
    parser.feed(html)
    parser.close()
    uri = "data:text/html;charset=utf-8," + quote(html, safe="", encoding="utf-8", errors="strict")
    if len(uri.encode("ascii")) > MAX_DATA_URI:
        raise ValueError("Encoded HTML exceeds renderer input limit")
    return html.encode("utf-8")


def _platform_guard():
    if sys.platform != "linux" or platform.machine().lower() not in ("x86_64", "amd64"):
        raise RuntimeError("Renderer requires Linux x86_64")
    if os.geteuid() == 0 or os.getgid() == 0:
        raise RuntimeError("Renderer refuses root or root group")
    for path in TOOLS + ("/usr", "/lib", "/lib64"):
        if not Path(path).exists():
            raise RuntimeError("Required isolation tool is unavailable")
    if not hasattr(os, "O_NOFOLLOW"):
        raise RuntimeError("Required no-follow file control unavailable")


def stage_verified_binaries(source: Path, destination: Path, *, expected=None):
    """Copy exact verified regular files into fresh private staging, no archive extraction."""
    pins = PINNED if expected is None else expected  # injected only by local unit tests
    for filename, (size, digest) in pins.items():
        src = source / filename
        flags = os.O_RDONLY | os.O_NOFOLLOW | getattr(os, "O_NONBLOCK", 0)
        fd = os.open(src, flags)
        with os.fdopen(fd, "rb") as stream, (destination / filename).open("xb") as out:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_size != size or info.st_mode & 0o6000:
                raise ValueError("Pinned binary file size/type differs")
            h = hashlib.sha256()
            remaining = size
            while remaining:
                chunk = stream.read(min(1024 * 1024, remaining))
                if not chunk:
                    raise ValueError("Pinned binary truncated while copying")
                remaining -= len(chunk)
                h.update(chunk)
                out.write(chunk)
            if stream.read(1) or h.hexdigest() != digest:
                raise ValueError("Pinned binary hash differs")
        (destination / filename).chmod(0o500)


# This fixed, reviewed helper runs *inside* bubblewrap; no shell, user argv,
# external URL, credentials, network permissions, or output file destination.
_HELPER = r'''
import hashlib,json,os,struct,subprocess,sys
from pathlib import Path
from urllib.parse import quote
def fail(): raise SystemExit(2)
uid=int(sys.argv[1]); gid=int(sys.argv[2])
if uid<=0 or gid<=0 or os.geteuid()!=uid or os.getegid()!=gid: fail()
status=dict(line.split(":",1) for line in Path("/proc/self/status").read_text().splitlines() if ":" in line)
if int(status.get("CapEff","1").strip(),16)!=0 or status.get("NoNewPrivs","0").strip()!="1": fail()
interfaces=[line.split(":",1)[0].strip() for line in Path("/proc/net/dev").read_text().splitlines()[2:] if ":" in line]
if interfaces!=["lo"]: fail()
routes=Path("/proc/net/route").read_text().splitlines()
if routes and (len(routes)!=1 or not routes[0].startswith("Iface")): fail()
if any(Path(p).exists() for p in ("/home/agent","/workspace","/etc")): fail()
raw=sys.stdin.buffer.read(65537)
if not raw or len(raw)>65536: fail()
uri="data:text/html;charset=utf-8,"+quote(raw.decode("utf-8"),safe="")
if len(uri)>98304: fail()
with open("/tmp/renderer.out","xb") as out,open("/tmp/renderer.err","xb") as err:
    p=subprocess.run(["/app/obscura","fetch",uri,"--screenshot","/tmp/render.png","--dump","html","--timeout","5","--wait","0","--quiet"],
        stdin=subprocess.DEVNULL,stdout=out,stderr=err,timeout=12,check=False,close_fds=True,
        env={"HOME":"/tmp","PATH":"/app:/usr/bin","LANG":"C.UTF-8"})
if p.returncode: fail()
with open("/tmp/render.png","rb") as f: png=f.read(1048577)
if not 24<=len(png)<=1048576 or png[:8]!=b"\x89PNG\r\n\x1a\n" or png[12:16]!=b"IHDR": fail()
w,h=struct.unpack(">II",png[16:24])
if not (1<=w<=4096 and 1<=h<=4096): fail()
print(json.dumps({"png_bytes":len(png),"width":w,"height":h,"png_sha256":hashlib.sha256(png).hexdigest()}))
'''


def build_command(staged: Path, uid: int, gid: int):
    return [
        "/usr/bin/unshare", "--user", "--map-current-user", "--net",
        "/usr/bin/bwrap", "--unshare-all", "--share-net", "--die-with-parent", "--new-session",
        "--uid", str(uid), "--gid", str(gid), "--cap-drop", "ALL",
        "--ro-bind", "/usr", "/usr", "--ro-bind", "/lib", "/lib", "--ro-bind", "/lib64", "/lib64",
        "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp",
        "--ro-bind", str(staged), "/app", "--dir", "/work", "--chdir", "/work",
        "--clearenv", "--setenv", "HOME", "/tmp", "--setenv", "PATH", "/app:/usr/bin",
        "--", "/usr/bin/prlimit", "--cpu=14:14", "--fsize=1048576:1048576",
        "--nofile=128:128", "--core=0:0", "--", "/usr/bin/python3", "-I", "-S", "-c", _HELPER,
        str(uid), str(gid),
    ]


def _run_sandbox(command, content, *, directory):
    with tempfile.TemporaryFile(dir=directory) as out, tempfile.TemporaryFile(dir=directory) as err:
        proc = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=out, stderr=err,
                                cwd=directory, env={"PATH":"/usr/bin"}, close_fds=True, start_new_session=True)
        try:
            proc.communicate(input=content, timeout=TIMEOUT)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait(timeout=3)
            raise RuntimeError("Isolated renderer timed out") from None
        if proc.returncode != 0:
            raise RuntimeError("Isolation or static rendering unavailable")
        out.seek(0)
        raw = out.read(1025)
        if not 0 < len(raw) <= 1024:
            raise RuntimeError("Invalid bounded renderer response")
    try:
        result = json.loads(raw)
    except (ValueError, UnicodeError):
        raise RuntimeError("Invalid renderer response") from None
    return _validate_result(result)


def _validate_result(result):
    if not isinstance(result, dict) or set(result) != {"png_bytes","width","height","png_sha256"}:
        raise RuntimeError("Unexpected renderer response fields")
    if not all(type(result[k]) is int for k in ("png_bytes","width","height")):
        raise RuntimeError("Invalid renderer metadata")
    if not (24 <= result["png_bytes"] <= MAX_OUTPUT and 1 <= result["width"] <= 4096 and 1 <= result["height"] <= 4096):
        raise RuntimeError("Renderer limits exceeded")
    if not isinstance(result["png_sha256"], str) or re.fullmatch(r"[0-9a-f]{64}", result["png_sha256"]) is None:
        raise RuntimeError("Invalid renderer digest")
    return result


def render_snapshot(snapshot, binary_dir: Path, *, authorized=False, today=None):
    content = prepare_snapshot(snapshot, authorized=authorized, today=today)
    _platform_guard()
    with tempfile.TemporaryDirectory(prefix="clientradar-obscura-static-") as temporary:
        root = Path(temporary)
        staged = root / "bin"
        staged.mkdir(mode=0o700)
        stage_verified_binaries(binary_dir, staged)
        metadata = _run_sandbox(build_command(staged, os.geteuid(), os.getgid()), content, directory=root)
    return {
        "renderer": "obscura_standard_linux_" + VERSION,
        "result": "rendered_unverified_local_snapshot",
        "capture_provenance": "operator_supplied_snapshot_not_verified",
        "network_requests": 0,
        "browser_invocations": 1,
        "stored_records": 0,
        "website_status": "unknown",
        "ownership_verified": False,
        "website_missing": False,
        "qualification": "not_evaluated",
        "eligible": False,
        "outreach_allowed": False,
        "new_live_evidence": False,
        "render_metadata": metadata,
    }


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--snapshot", required=True, type=Path)
    p.add_argument("--binary-dir", required=True, type=Path)
    p.add_argument("--confirm-source-permitted", action="store_true", required=True)
    a = p.parse_args(argv)
    try:
        result = render_snapshot(load_snapshot(a.snapshot), a.binary_dir, authorized=a.confirm_source_permitted)
    except (OSError, ValueError, RuntimeError, TypeError, RecursionError, subprocess.SubprocessError):
        p.exit(2, "ClientRadar: local Obscura renderer refused or unavailable; no fallback or network access.\n")
    print(json.dumps(result, ensure_ascii=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
