"""Offline REST smoke test from the actual 3.0 HTTP routes, independent of production data."""
import json
from datetime import date
import threading
import tempfile
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from clientradar.server3 import make_server

class PublicHttpWorkflow(unittest.TestCase):
    def setUp(self):
        self.scratch=tempfile.TemporaryDirectory(prefix="CR3-offline-http-")
        self.http=make_server(0,data_dir=self.scratch.name)
        self.t=threading.Thread(target=self.http.serve_forever,daemon=True);self.t.start()
        self.url="http://127.0.0.1:%d" % self.http.server_port
    def tearDown(self):
        self.http.shutdown();self.http.server_close();self.t.join(3)
        self.scratch.cleanup()
    def req(self, route, payload=None):
        b=None if payload is None else json.dumps(payload).encode("utf-8")
        request=Request(self.url+"/api/v3/"+route,b,headers={"Content-Type":"application/json"})
        with urlopen(request,timeout=8) as response:
            return json.load(response)
    def campaign(self):
        return self.req("campaign",{"query":"Synthetic Erbil studio","kind":"project","provider":"manual",
            "country":"IQ","city":"Erbil","language":"en","sector":"","service":"website"})["id"]
    def record(self):
        now=date.today().isoformat()
        return dict(source="reviewed_manual",source_id="fixed-000",title="Offline synthetic project",
            language="en",url="https://evidence.example.org/post/fixed-000",kind="project",
            excerpt="We need a developer to build a website for our Erbil studio in Iraq. Please quote a fixed-price project.",
            country="IQ",city="Erbil",published_at=now,checked_at=now,availability="open",original_verified=True,
            identity_verified=True,geography_verified=True,eligible_from_iq=True,contact_permission="clear",
            human_reviewed=True,suppression_verified_clear=True)
    def find(self, cid):
        return [r for r in self.req("state")["cards"] if r["campaign_id"]==cid]
    def approve(self,c,clear=True):
        return self.req("review",dict(id=c,stage="approved",note="Reviewed synthetic original and identity offline.",
            contact_permission="clear" if clear else "unknown",suppression_verified_clear=clear))
    def test_human_review_dedup_stale_draft_and_cross_campaign_block(self):
        cid=self.campaign(); r=self.record()
        self.req("import",dict(id=cid,records=[r]));self.req("import",dict(id=cid,records=[r]))
        cards=self.find(cid);self.assertEqual(len(cards),1);card=cards[0]
        self.assertEqual(card["stage"],"new"); self.assertEqual(card["contact_permission"],"unknown")
        self.assertFalse(card["draft"])
        with self.assertRaises(HTTPError): self.req("draft",{"id":card["id"]})
        self.approve(card["id"]);self.req("draft",{"id":card["id"]})
        self.assertTrue(self.find(cid)[0]["draft"])
        # New evidence invalidates the old approval and draft.
        changed=dict(r,excerpt=r["excerpt"]+" We will review proposals tomorrow.")
        self.req("import",dict(id=cid,records=[changed]))
        revised=self.find(cid)[0]; self.assertFalse(revised["draft"]);self.assertNotEqual(revised["stage"],"approved")
        self.approve(card["id"]);self.req("draft",{"id":card["id"]})
        self.req("review",dict(id=card["id"],stage="blocked",contact_permission="blocked",note="Synthetic no-contact."))
        self.assertFalse(self.find(cid)[0]["draft"])
        # Identity aliases survive fresh import in another bounded campaign.
        c2=self.campaign(); alias=dict(changed,source_id="other-native-id")
        self.req("import",dict(id=c2,records=[alias]));c2card=self.find(c2)[0]
        self.assertEqual(c2card["contact_permission"],"blocked")
        with self.assertRaises(HTTPError):self.approve(c2card["id"])
        with self.assertRaises(HTTPError):self.req("draft",{"id":c2card["id"]})
