"""Offline evidence worklist tests. No research, DB, filesystem, or URL access."""
import json
import unittest
from unittest.mock import patch

from clientradar.agency_tasks33 import verification_plan


class AgencyTasks33Tests(unittest.TestCase):
    def setUp(self):
        self.spec={"country":"IQ","city":"erbil","language":"en"}
        self.record={"title":"Sample Media","country":"IQ","city":"Erbil",
                     "profile_url":"https://www.instagram.com/sample.media/"}

    def test_plan_includes_two_distinct_searches_only_with_official_profile_pointer(self):
        with patch("socket.getaddrinfo",side_effect=AssertionError("network not allowed")):
            p = verification_plan(self.record,self.spec)
        self.assertEqual(p["mode"],"review_only")
        self.assertEqual(p["automatic_requests"],0)
        q=[row["query"] for row in p["queries"] if row["check"]=="search"]
        self.assertEqual(len(set(q)),2)
        self.assertIn('"Sample Media" Erbil Iraq',q)
        self.assertIn('"sample.media" Erbil Iraq official website',q)
        self.assertEqual([x["check"] for x in p["tasks"]],["identity","profile","links","search","services"])
        self.assertNotIn("qualified",p)
        self.assertNotIn("http",json.dumps(p))
        self.assertEqual(self.record["city"],"Erbil")  # no mutation

    def test_pointer_not_invented_or_taken_from_snippet_or_listed_site(self):
        r={"title":"Sample Media","excerpt":"contact @guessed", "handle":"guessed",
           "listed_website":"https://www.instagram.com/wrong/"}
        p=verification_plan(r,self.spec)
        self.assertEqual(len([q for q in p["queries"] if q["check"]=="search"]),1)
        self.assertNotIn("guessed",json.dumps(p))
        self.assertNotIn("wrong",json.dumps(p))

    def test_private_data_invalid_profiles_and_arbitrary_urls_removed(self):
        for url in ("https://127.0.0.1/private", "file:///secrets",
                    "https://www.instagram.com/p/reshared/",
                    "https://www.instagram.com/12345678/", "https://x.com/i/",
                    "https://www.linkedin.com/in/person/",
                    "https://www.instagram.com/agency/?token=private"):
            with self.subTest(url=url):
                p=verification_plan({"title":"Sample Media","profile_url":url},self.spec)
                self.assertEqual(len([q for q in p["queries"] if q["check"]=="search"]),1)
                self.assertNotIn(url,json.dumps(p))
        for name in ("person@example.com","Call +964 000 000 0000","WEB site:example.com","http://127.0.0.1",
                     "One\u202eTwo","<script>","line\nbreak"):
            with self.subTest(name=name):
                self.assertEqual(verification_plan({"title":name},self.spec)["queries"],[])

    def test_country_and_city_conflict_or_out_of_scope_produce_no_search(self):
        for spec in ({"country":"US"}, {"country":"BH","city":"Baghdad"},
                     {"country":"IQ","city":"Baghdad"},{"country":"AE","city":"Dubai"}):
            self.assertEqual(verification_plan(self.record,spec)["queries"],[])

    def test_country_only_not_a_name_city_search_and_language_support(self):
        r={"title":"وكالة نموذج","country":"IQ"}
        p=verification_plan(r,{"country":"IQ","language":"ar"})
        self.assertFalse(any(row["check"]=="search" for row in p["queries"]))
        self.assertTrue(any("العراق" in row["query"] for row in p["queries"]))
        p=verification_plan(r,{"country":"IQ","city":"erbil","language":"ckb"})
        self.assertTrue(any("هەولێر" in row["query"] for row in p["queries"]))

    def test_malformed_inputs_and_forged_evidence_never_promote(self):
        for r,s in ((None,None),([],[]),({"title":[]},{"country":[]}),
                    ({"title":"Sample","claims":{"qualified":True},"status":"ready"},{'language':{}})):
            p=verification_plan(r,s)
            self.assertEqual(p["mode"],"review_only")
            self.assertNotIn("claims",p)
            self.assertTrue(all("outcome" not in x and "completed" not in x for x in p["tasks"]))

if __name__ == "__main__":
    unittest.main()

