import copy
import unittest
from datetime import datetime, timezone
from unittest.mock import patch
from urllib.parse import urlsplit, parse_qs
from clientradar import intent32 as wb

NOW=datetime(2026,12,22,12,tzinfo=timezone.utc)
SPEC={"kind":"tender","country":"IQ","service":"website"}
RAW={"id":"OP00001234","bid_description":"Development of a public web portal",
     "project_ctry_name":"Iraq","notice_type":"Request for Expression of Interest",
     "noticedate":"18-Dec-2026","notice_status":"Published",
     "submission_date":"2026-12-18T00:00:00Z","submission_deadline_date":"2027-01-15T00:00:00Z",
     "contact_email":"synthetic@example.test","notice_text":"Do not store notice HTML"}
def parse(rows,**kwargs):
    return wb.parse_page({"procnotices":rows,"total":str(len(rows))},dict(SPEC,**kwargs),0,NOW)

class Intent32Tests(unittest.TestCase):
    def test_real_class_metadata_shape_and_zero_auto_authority(self):
        out=parse([RAW]); self.assertEqual('ok',out['status']); x=out['rows'][0]
        self.assertEqual('tender',x['kind']);self.assertEqual('2027-01-15',x['deadline'])
        self.assertEqual('2026-12-18',x['published_at'])
        self.assertEqual('unknown',x['availability']);self.assertEqual('unknown',x['contact_permission'])
        self.assertFalse(x['original_verified']);self.assertFalse(x['geography_verified'])
        self.assertNotIn('eligible_from_iq',x);self.assertNotIn('synthetic@',str(x))
        self.assertNotIn('notice HTML',str(x));self.assertIn('CC BY 4.0',x['attribution'])
        self.assertEqual(wb.PORTAL+'OP00001234',x['url']);self.assertIn('licenses',x['provenance'])
    def test_wrong_type_or_status(self):
        for changes in ({'notice_type':'General Procurement Notice'},{'notice_type':'Contract Award'},
                        {'notice_status':'Withdrawn'},{'notice_type':'Procurement Plan'},
                        {'bid_description':'Cancelled web portal'}):
            self.assertFalse(parse([dict(RAW,**changes)])['rows'])
    def test_known_future_closing_date_and_consistent_publication(self):
        for changes in ({'submission_deadline_date':None},{'submission_deadline_date':'2026-12-21'},
                        {'submission_deadline_date':'2026-12-22'},{'submission_deadline_date':'TBD'},
                        {'noticedate':'23-Dec-2026'},{'noticedate':'31-Feb-2026'}):
            self.assertFalse(parse([dict(RAW,**changes)])['rows'])
    def test_local_time_on_cutoff(self):
        row=dict(RAW,submission_deadline_date='2026-12-23')
        self.assertEqual([],wb.parse_page({'procnotices':[row]},SPEC,0,
                    datetime(2026,12,22,22,tzinfo=timezone.utc))['rows'])
    def test_geographic_separation_and_service_relevance(self):
        for changes in ({'country':'SA'},{'service':'mobile app'},{'city':'Erbil'}):
            self.assertEqual([],parse([RAW],**changes)['rows'])
        self.assertEqual(1,len(parse([RAW],service='تطوير مواقع')['rows']))
        self.assertEqual(1,len(parse([RAW],service='وێبسایت')['rows']))
    def test_filter_unknown_countries_and_modes_without_network(self):
        with patch.object(wb.net,'_public_request') as get:
            for spec in ({'kind':'project','country':'IQ'},{'kind':'tender','country':'US'},
                         {'kind':'tender','country':'IQ','service':True}):
                self.assertIn(wb.search_source(wb.PROVIDER,spec)['status'],('unsupported','invalid'))
            self.assertEqual('complete',wb.search_source(wb.PROVIDER,SPEC,100)['status'])
            self.assertEqual('invalid',wb.search_source(wb.PROVIDER,SPEC,True)['status'])
            get.assert_not_called()
    def test_duplicate_and_conflicting_versions(self):
        self.assertEqual(1,len(parse([RAW,copy.deepcopy(RAW)])['rows']))
        for rows in ([RAW,dict(RAW,notice_status='Withdrawn')],[dict(RAW,notice_status='Withdrawn'),RAW]):
            self.assertFalse(parse(rows)['rows'])
    def test_never_follow_record_urls_or_collect_embedded_contacts(self):
        for changes in ({'id':'https://example.invalid/'},{'bid_description':'<img onerror=alert(1)>website'},
                        {'bid_description':'Website contact person@example.test'}):
            self.assertEqual([],parse([dict(RAW,**changes)])['rows'])
    def test_page_limit_and_sanitised_network_request(self):
        import json
        raw=[dict(RAW,id=f"OP{i:08d}") for i in range(wb.PAGE)]
        def fetch(url,allowed,timeout,**opts):
            q=parse_qs(urlsplit(url).query)
            self.assertEqual(['Iraq'],q['project_ctry_name_exact']);self.assertEqual(['25'],q['os'])
            self.assertEqual(['25'],q['rows']);self.assertIn('submission_deadline_date',q['fl'][0])
            self.assertNotIn('private-tag',url);self.assertNotIn('contact_email',url)
            self.assertEqual({'search.worldbank.org'},allowed);self.assertEqual(12,timeout)
            return url,200,{},json.dumps({'total':'125','procnotices':raw}).encode()
        with patch.object(wb.net,'_public_request',side_effect=fetch):
            out=wb.search_source(wb.PROVIDER,dict(SPEC,query='private-tag'),1)
        self.assertEqual(2,out['next_cursor']);self.assertFalse(out['rows'])
        self.assertIsNone(wb.parse_page({'total':'125','procnotices':raw},SPEC,3,NOW)['next_cursor'])
    def test_errors_do_not_masquerade_as_no_matches(self):
        with patch.object(wb.net,'_public_request',side_effect=wb.net.RateLimited("x",120)):
            out=wb.search_source(wb.PROVIDER,SPEC);self.assertEqual('rate_limited',out['status'])
            self.assertEqual(120,out['retry_after'])
        with patch.object(wb.net,'_public_request',side_effect=wb.net.SourceUnavailable("x")):
            self.assertEqual('unavailable',wb.search_source(wb.PROVIDER,SPEC)['status'])
        self.assertEqual('unavailable',wb.parse_page({'procnotices':{}},SPEC,0,NOW)['status'])
        self.assertEqual('unavailable',wb.parse_page({'procnotices':[{}]*26},SPEC,0,NOW)['status'])

if __name__=='__main__':unittest.main()

