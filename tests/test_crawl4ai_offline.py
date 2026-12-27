import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

P = Path(__file__).resolve().parents[1] / "clientradar" / "crawl4ai_offline.py"
spec = importlib.util.spec_from_file_location("crawl4ai_offline", P)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

class FakeParser:
    calls = []
    def scrap(self, url, html, **kwargs):
        self.calls.append((url, html, kwargs))
        return SimpleNamespace(success=True, cleaned_html=html)

class OfflineReviewTests(unittest.TestCase):
    def setUp(self):
        FakeParser.calls.clear()
    def test_static_markers_only(self):
        data = "<h2>Digital marketing</h2><p>Social media. We do not offer web development.</p><a href='https://secret.invalid/'>خدمات التسويق</a><p>contact someone@example.invalid</p>".encode()
        result = m.review_html(data, "https://owner.example.invalid/services", FakeParser)
        self.assertEqual(result["status"], "review_hints_only")
        self.assertEqual(result["source_host"], "owner.example.invalid")
        self.assertEqual(result["input_sha256"], hashlib.sha256(data).hexdigest())
        self.assertEqual(result["observed_text_markers"], ["marketing", "social_media", "website"])
        self.assertEqual(result["qualification"], "unknown")
        self.assertEqual(result["website_absence"], "unknown")
        self.assertNotIn("someone@", json.dumps(result))
        url, html, cfg = FakeParser.calls[0]
        self.assertEqual(url, "https://owner.example.invalid/")
        self.assertNotIn("href", html)
        self.assertNotIn("secret.invalid", html)
        self.assertIsNone(cfg["link_preview_config"])
        self.assertTrue(cfg["exclude_all_images"])
        self.assertFalse(cfg["score_links"])
    def test_active_content_removed_before_optional_parser(self):
        raw = b"<script>website development</script><iframe src='https://evil.invalid/'>software</iframe><img src='file:///secret' alt='marketing'><p>Brand identity</p><table><tr><td>software</td></tr></table>"
        result = m.review_html(raw, "https://demo.invalid/", FakeParser)
        self.assertEqual(result["observed_text_markers"], ["brand_design"])
        _, html, _ = FakeParser.calls[0]
        self.assertNotIn("evil.invalid", html)
        self.assertNotIn("file:", html)
    def test_input_limits(self):
        for raw in (b"", b"x" * (m.MAX_HTML + 1), b"\xff", b"<script>foo</script>"):
            with self.subTest(raw_len=len(raw)):
                with self.assertRaises(m.ReviewError):
                    m.review_html(raw, "https://demo.invalid/", FakeParser)
    def test_denied_platforms_and_schemes(self):
        for url in ("http://demo.invalid/", "https://www.linkedin.com/a", "https://x.com/a", "https://instagram.com/", "https://maps.google.iq/", "https://127.0.0.1/", "https://[::1]/", "https://user@site.invalid/", "https://site.invalid/?token=x", "https://site.invalid/#foo", "https://owner.local/"):
            with self.subTest(url=url):
                with self.assertRaises(m.ReviewError):
                    m.validate_source(url)
    def test_parser_output_limit(self):
        class Large:
            def scrap(self, *_a, **_k):
                return SimpleNamespace(success=True, cleaned_html="x" * (m.MAX_HTML + 1))
        with self.assertRaises(m.ReviewError):
            m.review_html(b"<p>marketing</p>", "https://demo.invalid/", Large)
    def test_dom_bound(self):
        with self.assertRaises(m.ReviewError):
            m.passive_text("<p>x</p>" * (m.MAX_NODES // 2))
    def test_sandbox_command(self):
        args = m.sandbox_command(Path("/fake/env"), "https://demo.invalid/", "net:[123]")
        self.assertEqual(args[0], "/usr/bin/bwrap")
        self.assertIn("--unshare-all", args)
        self.assertIn("--clearenv", args)
        self.assertIn("--cap-drop", args)
        self.assertIn("/opt/parser/bin/python", args)
        self.assertIn("PYTHON_DOTENV_DISABLED", args)
        self.assertNotIn("/home", args)
        self.assertNotIn("/private-workspace", args)
    def test_missing_environment_no_fallback(self):
        with self.assertRaises(m.ReviewError):
            m.isolated_review(b"<p>marketing</p>", "https://demo.invalid/")
    def test_cli_no_authorization(self):
        run = subprocess.run([sys.executable, "-B", str(P), "--source-url", "https://demo.invalid/"], input=b"<p>marketing</p>", capture_output=True)
        self.assertEqual(run.returncode, 2)
        self.assertEqual(json.loads(run.stdout)["qualification"], "unknown")
    def test_direct_worker_refused(self):
        run = subprocess.run([sys.executable, "-B", str(P), "--worker", "--source-url", "https://demo.invalid/", "--authorized-passive-html"], input=b"<p>marketing</p>", capture_output=True)
        self.assertEqual(run.returncode, 2)
        self.assertIn("boundary", json.loads(run.stdout)["reason"])

if __name__ == "__main__":
    unittest.main()
