"""Independent, offline regression coverage for HTTP-date pacing and durable queues."""
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from urllib.error import HTTPError

import sources
from clientradar import business32
from clientradar.campaigns3 import Campaigns


class RetryAfter32(TestCase):
    anchor = datetime(2030, 4, 2, 9, 15, 10, 250000, tzinfo=timezone.utc)

    def parse(self, header):
        with patch.object(sources, "datetime") as clock:
            clock.now.return_value = self.anchor
            return sources._retry_after(header)

    def test_delta_date_and_bad_headers(self):
        target = (self.anchor + timedelta(seconds=241)).replace(microsecond=0)
        self.assertEqual(self.parse({"retry-after": format_datetime(target, usegmt=True)}), 241)
        self.assertEqual(self.parse({"retry-after": format_datetime(self.anchor-timedelta(days=1), usegmt=True)}), 1)
        self.assertEqual(self.parse({"retry-after":"  241  "}), 241)
        self.assertEqual(self.parse({"retry-after":"0"}), 1)
        self.assertEqual(self.parse({"retry-after":"not-a-date-and-not-a-number"}),30)
        self.assertEqual(self.parse({}),30)

    def test_queue_hold_survives_reopen_other_provider_and_duplicate_enqueues(self):
        tick=[self.anchor.timestamp()]; calls=[]
        future=(self.anchor + timedelta(seconds=241)).replace(microsecond=0)
        header={"retry-after":format_datetime(future,usegmt=True)}
        def get(provider,spec,cursor=0):
            calls.append((provider,spec["query"],cursor))
            if len(calls)==1:
                return {"status":"rate_limited","rows":[],"retry_after":self.parse(header),"next_cursor":cursor}
            return {"status":"complete","rows":[],"next_cursor":None}
        with TemporaryDirectory(prefix="cr32-cooldowns-") as tmp:
            f=Path(tmp)/"qa.sqlite3"
            def engine():
                e=Campaigns(f,search=get)
                e.search_queue.clock=lambda:tick[0]
                return e
            def add(e,p,k,n):return e.create({"query":n,"provider":p,"kind":k,"country":"IQ","language":"en"})["id"]
            e=engine(); w=add(e,"web","business","Sample A"); other=add(e,"web","business","Sample B"); jobs=add(e,"jobs","job","Sample J")
            q=e.search_queue
            q.enqueue({"id":w})
            self.assertTrue(q.enqueue({"id":w})["existing"])
            self.assertEqual(q.step(queued=True)["retry_after"],241)
            fresh=engine(); q=fresh.search_queue
            self.assertFalse(fresh.state()["queue"]["worker_active"])
            q.enqueue({"id":other});q.enqueue({"id":jobs})
            tick[0]+=240
            self.assertEqual(q.step(queued=True)["provider"],"jobs")
            waiting=q.step(queued=True)
            self.assertFalse(waiting["attempted"]);self.assertEqual(waiting["retry_after"],1)
            self.assertEqual(len(calls),2)
            tick[0]+=1;q.step(queued=True);q.step(queued=True)
            self.assertEqual(len(calls),4);self.assertEqual(q.step(queued=True)["status"],"idle")
            self.assertEqual(fresh.state()["cards"],[])
            self.assertFalse(any(row["actionable_buyers"] for row in fresh.state()["queue"]["outcomes"]))

    def test_overture_http_429_respects_source_header(self):
        e=HTTPError("https://example.org/fixture",429,"rate limited",{"Retry-After":"241"},None)
        with patch.object(business32,"_scan",side_effect=e):
            result=business32.search_source("overture_live",{"kind":"business","country":"IQ","city":"Erbil","sector":"restaurant","query":"restaurant"})
        self.assertEqual(result["status"],"rate_limited")
        self.assertEqual(result["rows"],[])
        self.assertGreaterEqual(result["retry_after"],241)

    def test_manual_resume_during_live_lease_waits_instead_of_false_idle(self):
        calls=[]
        def fake(p,s,cursor=0):
            calls.append(cursor);return {"status":"complete","rows":[],"next_cursor":None}
        with TemporaryDirectory(prefix="cr32-interrupted-") as tmp:
            db=Path(tmp)/"lease.sqlite3";tick=[1800000000.]
            first=Campaigns(db,search=fake);q=first.search_queue;q.clock=lambda:tick[0]
            cid=first.create({"query":"synthetic campaign","provider":"web","kind":"business","country":"IQ"})["id"]
            q.enqueue({"id":cid,"pages":1})
            with first.db() as c:q._reserve(c,None,True,tick[0])
            # Simulate process exit after claim and before provider call/commit.
            resumed=Campaigns(db,search=fake).search_queue;resumed.clock=lambda:tick[0]
            tick[0]+=172
            result=resumed.step(queued=True)
            self.assertEqual((result["status"],result["attempted"],result["retry_after"]),("waiting",False,8))
            self.assertEqual(calls,[])
            tick[0]+=8
            self.assertTrue(resumed.step(queued=True)["attempted"])
            self.assertEqual(calls,[0])
            self.assertEqual(resumed.step(queued=True)["status"],"idle")
