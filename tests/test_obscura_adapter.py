from datetime import date
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from clientradar.obscura_adapter import MAX_INPUT_BYTES, load_snapshot, review_snapshot

DAY = date(2026, 12, 27)
HTML = '<html lang="en"><head><title>Fictional customer</title><meta name="viewport" content="width=device-width"></head><body><h1>Synthetic</h1><script>throw new Error("do not execute")</script><form></form></body></html>'


def snapshot(**extra):
    return dict(url="https://business.example.org/services", checked_date=DAY.isoformat(),
                status_code=200, format="html", content=HTML, blocked=False) | extra


class ObscuraOffline(unittest.TestCase):
    def test_structural_signals_without_network_or_qualification(self):
        with patch("socket.getaddrinfo", side_effect=AssertionError("no DNS")), \
             patch("socket.create_connection", side_effect=AssertionError("no network")), \
             patch("subprocess.Popen", side_effect=AssertionError("no process")):
            out = review_snapshot(snapshot(), authorized=True, today=DAY)
        self.assertEqual(out["result"], "observed_unverified_snapshot")
        self.assertEqual(out["signals"]["h1_count"], 1)
        self.assertEqual(out["website_status"], "unknown")
        self.assertEqual(out["qualification"], "not_evaluated")
        for flag in ("eligible", "ownership_verified", "website_missing", "outreach_allowed", "new_live_evidence"):
            self.assertIs(out[flag], False)
        for key in ("network_requests", "browser_invocations", "stored_records"):
            self.assertEqual(out[key], 0)
        self.assertNotIn("Fictional customer", json.dumps(out))
        self.assertNotIn("do not execute", json.dumps(out))

    def test_permission_and_exact_fields(self):
        for obj, auth in ((snapshot(), False), (snapshot(verified_link={}), True), (snapshot(blocked=None), True),
                          (snapshot(status_code=True), True), (snapshot(content=""), True),
                          (snapshot(checked_date="20261227"), True), (snapshot(content="é" * 32769), True),
                          (snapshot(format="javascript"), True), (snapshot(content="\ud800"), True)):
            with self.subTest(auth=auth):
                with self.assertRaises(ValueError):
                    review_snapshot(obj, authorized=auth, today=DAY)

    def test_unsafe_and_platform_urls_rejected(self):
        for url in (
            "http://business.example.org/", "https://127.0.0.1/", "https://192.168.1.1/",
            "https://localhost/", "https://example.internal/", "https://example.test/",
            "https://[::1]/", "https://user:pass@example.org/", "https://business.example.org:444/",
            "https://business.example.org/../secret", "https://business.example.org/%2e%2e/secret",
            "https://business.example.org/?token=secret", "https://business.example.org/#",
            "https://facebook.com/example", "https://linktr.ee/example", "https://yelp.com/biz/example",
            "https://www.google.co.uk/maps/place/example", "https://business.example.org/\n"
        ):
            with self.subTest(url=url):
                with self.assertRaises(ValueError):
                    review_snapshot(snapshot(url=url), authorized=True, today=DAY)

    def test_unknown_stays_unknown(self):
        for obj in (
            snapshot(status_code=403), snapshot(blocked=True), snapshot(status_code=404),
            snapshot(checked_date="2026-11-01"), snapshot(checked_date="2026-12-28"),
            snapshot(content="<html><title>Just a moment</title><body>Challenge</body></html>"),
            snapshot(format="text", content="Marketing and website design")
        ):
            with self.subTest(obj=obj):
                out = review_snapshot(obj, authorized=True, today=DAY)
                self.assertEqual(out["result"], "unknown")
                self.assertEqual(out["website_status"], "unknown")
                self.assertFalse(out["website_missing"])
                self.assertFalse(out["eligible"])

    def test_bounded_file_and_duplicate_fields(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "fixture.json"
            p.write_text(json.dumps(snapshot()), encoding="utf-8")
            self.assertEqual(load_snapshot(p), snapshot())
            p.write_text('{"url":"https://first.example.org","url":"https://second.example.org"}')
            with self.assertRaises(ValueError):
                load_snapshot(p)
            p.write_bytes(b"x" * (MAX_INPUT_BYTES + 1))
            with self.assertRaises(ValueError):
                load_snapshot(p)
            with self.assertRaises((OSError, ValueError)):
                load_snapshot(Path(d))
            symlink = Path(d) / "link.json"
            try:
                symlink.symlink_to(p)
            except (OSError, NotImplementedError):
                return
            with self.assertRaises((OSError, ValueError)):
                load_snapshot(symlink)


if __name__ == "__main__":
    unittest.main()
