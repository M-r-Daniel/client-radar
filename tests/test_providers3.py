from datetime import datetime, timedelta, timezone
from pathlib import Path
import json
import unittest
from unittest.mock import patch

from clientradar import providers3 as p

def spec(kind="business",**fields):
    return {"kind":kind,"country":"IQ","language":"ar","city":"","sector":"restaurant","service":"website",**fields}

class Source3Tests(unittest.TestCase):
    @patch("clientradar.providers3.v1.discover")
    def test_web_pointer_no_retention_and_target(self,discover):
        discover.return_value=[{"url":"https://example.com/menu","title":"Do not retain","excerpt":"Do not retain","provider":"agent_reach"}]
        out=p.search_source("agent_reach",spec(city="Erbil",languages=["ar","ckb","en"]))
        self.assertEqual(out["status"],"ok")
        self.assertEqual(out["next_cursor"],1)
        row=out["rows"][0]
        self.assertTrue(row["transient_only"])
        self.assertEqual(row["title"],"")
        self.assertEqual(row["excerpt"],"")
        self.assertEqual(row["country"],"")
        self.assertFalse(row["original_verified"])
        self.assertFalse(row["geography_verified"])
        self.assertEqual(row["contact_permission"],"unknown")
        self.assertEqual(discover.call_args.kwargs["provider"],"agent_reach")
        self.assertEqual(discover.call_args.kwargs["limit"],5)

    @patch("clientradar.providers3.v1.discover")
    def test_social_index_never_fetches_social_native(self,discover):
        discover.return_value=[{"provider":"agent_reach","url":"https://x.com/public/status/123"},{"provider":"agent_reach","url":"https://example.com/post"}]
        out=p.search_source("agent_reach",spec("project",index_source="x"))
        self.assertEqual(len(out["rows"]),1)
        self.assertEqual(out["rows"][0]["source"],"x")
        self.assertEqual(out["rows"][0]["kind"],"project")
        self.assertTrue(discover.call_args.args[0].startswith("site:x.com "))

    @patch("clientradar.providers3.v1.discover")
    def test_guard_rejects_invalid_input_and_wrong_track_source(self,discover):
        for case in (spec(query="test@example.com"),spec(country="US"),spec(index_source="x"),spec(city="Riyadh")):
            self.assertEqual(p.search_source("agent_reach",case)["status"],"invalid")
        self.assertEqual(p.search_source("google_maps",spec())["status"],"unsupported")
        discover.assert_not_called()

    @patch("clientradar.providers3.v1.discover")
    def test_rate_limit_retries_same_cursor(self,discover):
        discover.side_effect=p.v1.RateLimited("wait",22)
        out=p.search_source("agent_reach",spec(languages=["ar","en"]),cursor=1)
        self.assertEqual((out["status"],out["next_cursor"],out["retry_after"]),("rate_limited",1,22))

    @patch("clientradar.providers3.v1.discover")
    def test_provider_caps(self,discover):
        self.assertEqual(p.search_source("agent_reach",spec(),cursor=p.MAX_INDEX_PAGES)["status"],"complete")
        discover.assert_not_called()

    @patch("clientradar.providers3.v1.verify_url")
    @patch("clientradar.providers3.v1._configured_hosts",return_value={"example.com","reddit.com","upwork.com"})
    def test_verification_explicit_allowed_host_only(self,allowed,verify):
        for url in ("https://reddit.com/r/x/comments/abc","https://upwork.com/jobs/test","https://not-allowed.com/","https://127.0.0.1/"):
            self.assertIsNone(p.verify_pointer({"url":url,"transient_only":True}))
        verify.assert_not_called()
        verify.return_value={"url":"https://example.com/menu","title":"Observed page","excerpt":"Observed facts","checked_at":"2026-12-22","status":200,"provider":"public_http"}
        row=p.verify_pointer({"url":"https://example.com/menu","kind":"business","transient_only":True})
        self.assertEqual(row["source"],"public_http")
        self.assertFalse(row["original_verified"])
        self.assertFalse(row["identity_verified"])
        self.assertEqual(row["contact_permission"],"unknown")
        self.assertNotIn("transient_only",row)
        verify.assert_called_once_with("https://example.com/menu",allowed_hosts={"example.com"},timeout=14)

    @patch("clientradar.providers3.v1.verify_url")
    @patch("clientradar.providers3.v1._configured_hosts",return_value={"example.com"})
    def test_verification_drops_redirect_to_unapproved_host(self,allowed,verify):
        verify.return_value={"url":"https://other.com/menu","title":"Observed page","excerpt":"Observed facts","checked_at":"2026-12-22","status":200,"provider":"public_http"}
        self.assertIsNone(p.verify_pointer({"url":"https://example.com/menu","kind":"business","transient_only":True}))

    @patch("clientradar.providers3.v1._public_request")
    def test_job_metadata_and_expired_omitted(self,request):
        now=datetime.now(timezone.utc)
        fresh=int((now-timedelta(days=1)).timestamp())
        future=int((now+timedelta(days=5)).timestamp())
        old=int((now-timedelta(days=2)).timestamp())
        one={"title":"React Engineer","guid":"https://himalayas.app/companies/example/jobs/react-engineer",
             "companyName":"Example","pubDate":fresh,"expiryDate":future,
             "applicationLink":"https://himalayas.app/companies/example/jobs/react-engineer?apply=1",
             "description":"not exported","locationRestrictions":[],"timezoneRestrictions":[3]}
        expired={**one,"guid":"https://himalayas.app/companies/example/jobs/expired","expiryDate":old}
        request.return_value=("",200,{},json.dumps({"jobs":[one,expired,one]}).encode())
        out=p.search_source("himalayas",spec("job",query="react engineer",city=""))
        self.assertEqual(out["status"],"ok")
        self.assertEqual(len(out["rows"]),1)
        row=out["rows"][0]
        self.assertEqual(row["application_link"],one["applicationLink"])
        self.assertEqual(row["published_at"],None)
        self.assertFalse(row["original_verified"])
        self.assertEqual(row["kind"],"job")
        self.assertEqual(row["country_hint"],"IQ")
        self.assertTrue(row["no_redistribute"])
        self.assertEqual(row["attribution_url"],p.HIM_CREDIT)
        self.assertEqual(row["excerpt"],"")
        self.assertIn("country=IQ",request.call_args.args[0])
        self.assertEqual(p.search_source("himalayas",spec("project"))["status"],"unsupported")
        self.assertEqual(p.search_source("himalayas",spec("job",city="Erbil"))["status"],"unsupported")
        self.assertEqual(p.search_source("himalayas",spec("job"),cursor=p.MAX_JOB_PAGES)["status"],"complete")

    def test_import_provenance_missing_site_not_false_no_site(self):
        root=Path(__file__).resolve().parents[1]/"examples"
        out=p.search_source("overture",spec(sector="",extract_root=str(root),extract_filename="synthetic-places.csv",
            extract_release="synthetic",extract_accessed_date=datetime.now(timezone.utc).date().isoformat(),public_licensed_extract=True))
        self.assertEqual(out["status"],"ok")
        self.assertTrue(out["rows"])
        for row in out["rows"]:
            self.assertTrue(row["provenance"]["licenses"])
            self.assertIn(row["website_status"],("unknown","listed_unverified"))
            self.assertFalse(row["identity_verified"])
        self.assertEqual(p.search_source("overture",spec())["status"],"needs_config")
        self.assertEqual(p.search_source("overture",spec(extract_root=str(root),extract_filename="../other.csv",public_licensed_extract=True))["status"],"invalid")

if __name__=="__main__":
    unittest.main()
