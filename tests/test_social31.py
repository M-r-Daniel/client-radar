"""Synthetic-only social audit rules. No external access, user data, or credentials."""
from datetime import datetime, timedelta, timezone
import unittest
from clientradar.social31 import assess_social, normalize_profile

NOW = datetime(2026, 12, 22, 12, 0, tzinfo=timezone.utc)
BASE = dict(profile_url="https://www.instagram.com/example.shop/", observed_at="2026-12-22T09:30:00Z",
            source="manual_public", access="public_visible", profile_owner_verified=True,
            evidence="The profile header displayed its explicit posts counter and a default image.")

def audit(**kw):
    return assess_social(dict(BASE, **kw), now=NOW)

class TestSocial31(unittest.TestCase):
    def assert_unknown(self, obj):
        self.assertEqual([obj[k] for k in ("posts_state", "activity_state", "logo_state")], ["unknown"]*3)
        self.assertEqual(obj["confidence"], "unknown")
        self.assertFalse(obj["authorizes_outreach"])
        self.assertFalse(obj["proves_business_has_no_logo"])

    def test_observed_zero_and_default_picture_scoped(self):
        x=audit(post_count="٠", count_basis="platform_count", avatar="default")
        self.assertEqual((x["posts_state"], x["activity_state"], x["logo_state"]), ("zero_observed","no_posts_observed","no_logo_in_profile_image"))
        self.assertEqual(x["post_count_observed"],0)
        self.assertEqual(x["confidence"],"observed")
        self.assertFalse(x["proves_business_has_no_logo"])
        self.assertFalse(x["authorizes_outreach"])

    def test_inaccessible_no_claim_even_if_record_contains_details(self):
        for access in ("private","login_required","unavailable"):
            with self.subTest(access=access):
                self.assert_unknown(audit(access=access,post_count=0,count_basis="platform_count",last_post_at="2026-12-20",avatar="logo"))

    def test_require_strict_boolean_binding(self):
        for owner in (False, 0, 1, "true", "false", None):
            with self.subTest(owner=owner): self.assert_unknown(audit(profile_owner_verified=owner,avatar="logo"))

    def test_date_provenance_note_gates(self):
        for kw in (dict(observed_at=None), dict(observed_at="2026-11-01"),dict(observed_at="2026-12-23"),
                   dict(evidence="   ")):
            with self.subTest(kw=kw): self.assert_unknown(audit(avatar="logo",**kw))

    def test_age_boundary(self):
        cutoff=NOW-timedelta(days=30)
        self.assertEqual(audit(observed_at=cutoff,avatar="logo")["logo_state"],"logo_observed")
        self.assert_unknown(audit(observed_at=cutoff-timedelta(seconds=1),avatar="logo"))

    def test_partial_or_empty_post_count_not_enough(self):
        for count,basis in [(0,None),("0","partial_view"),(None,"platform_count"),(None,None),(5,"unknown")]:
            with self.subTest(c=count,b=basis):
                self.assert_unknown(audit(post_count=count,count_basis=basis,avatar="unclear"))

    def test_posts_do_not_establish_dated_activity(self):
        x=audit(post_count=45,count_basis="platform_count",avatar="logo")
        self.assertEqual(x["posts_state"],"posts_observed")
        self.assertEqual(x["activity_state"],"unknown")
        self.assertEqual(x["confidence"],"partial")

    def test_last_visible_date_classifies_only_post_activity(self):
        for date,expected in [("2026-09-01","last_post_90d_or_more"),("2026-12-12","recent_post_observed")]:
            x=audit(last_post_at=date)
            self.assertEqual(x["activity_state"],expected)
            self.assertEqual(x["posts_state"],"posts_observed")
            self.assertEqual(x["logo_state"],"unknown")
            self.assertFalse(x["authorizes_outreach"])

    def test_activity_boundary(self):
        observed=datetime.fromisoformat(BASE["observed_at"].replace("Z","+00:00"))
        for delta, expected in [(timedelta(days=90),"last_post_90d_or_more"),(timedelta(days=90)-timedelta(seconds=1),"recent_post_observed")]:
            self.assertEqual(audit(last_post_at=observed-delta)["activity_state"],expected)

    def test_conflicting_posts_leave_posts_and_activity_unknown(self):
        for kw in [dict(post_count=0,count_basis="complete_public_view",last_post_at="2026-12-10"),
                   dict(post_count=20,count_basis="platform_count",last_post_at="2026-12-24")]:
            x=audit(avatar="logo",**kw)
            self.assertEqual((x["posts_state"],x["activity_state"],x["logo_state"]),("unknown","unknown","logo_observed"))
            self.assertIsNone(x["post_count_observed"])

    def test_photo_without_logo_evidence_not_enough(self):
        for avatar,expected in [("photo","unknown"),("unclear","unknown"),("none","no_logo_in_profile_image"),
                                ("photo_no_logo","no_logo_in_profile_image"),("logo","logo_observed")]:
            self.assertEqual(audit(avatar=avatar)["logo_state"],expected)

    def test_pointers_and_queries_not_observations(self):
        for url in ("https://instagram.com/p/postcode", "https://instagram.com/Café/reels/", "https://x.com/search?q=shop",
                    "https://x.com/example/status/1", "https://instagram.com.example.org/name", "https://instagram.com@invalid.test/brand",
                    "http://instagram.com/name","https://instagram.com/name?utm_source=tag","https://instagram.com/accounts",
                    "https://instagram.com/name#bio","https://instagram.com:8443/name","https://linkedin.com/jobs/123",
                    "https://facebook.com/profile.php?id=1&id=2","https://facebook.com/sharer.php","https://www.youtube.com/watch?v=1"):
            with self.subTest(url=url), self.assertRaises(ValueError): normalize_profile(url)

    def test_platform_binding(self):
        for a,p in [("https://linkedin.com/company/synthetic", "instagram"),("https://instagram.com/name","other")]:
            with self.assertRaises(ValueError): normalize_profile(a,p)
        for a,p in [("https://www.instagram.com/example.shop/","instagram"),("https://m.facebook.com/profile.php?id=123","facebook"),
                    ("https://x.com/example_shop","x"),("https://tiktok.com/@sample.shop","tiktok"),("https://reddit.com/user/something","reddit"),
                    ("https://youtube.com/@example","youtube"),("https://linkedin.com/company/example","linkedin"),
                    ("https://threads.com/@example","threads")]:
            self.assertEqual(normalize_profile(a)[0],p)

    def test_source_and_timestamp_format(self):
        for kw in (dict(source="indexed_snippet"),dict(source="unspecified"),dict(observed_at="tomorrow"),dict(observed_at="2026-12-22T12:00:00")):
            with self.assertRaises(ValueError): audit(**kw)
        x=audit(source="authorized_api",observed_at="2026-12-22T12:30:00+03:00",avatar="logo")
        self.assertTrue(x["fresh"])
        self.assertEqual(x["source_provenance"],"analyst_supplied_not_independently_fetched")
        self.assertEqual(x["profile_url"],normalize_profile(BASE["profile_url"])[1])

    def test_invalid_counts_rejected(self):
        for value in [True,False,-1,4.2,"five","0.4","NaN",999999999999,["0"]]:
            with self.subTest(v=value), self.assertRaises(ValueError): audit(post_count=value,count_basis="platform_count")

    def test_freshness_recalculated_on_read(self):
        obs=dict(BASE,post_count=0,count_basis="platform_count",avatar="default")
        self.assertEqual(assess_social(obs,now=NOW)["posts_state"],"zero_observed")
        self.assert_unknown(assess_social(obs,now=NOW+timedelta(days=31)))

if __name__ == "__main__":
    unittest.main()
