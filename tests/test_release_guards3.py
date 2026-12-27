import tempfile,unittest
from datetime import date
from pathlib import Path
from clientradar.campaigns3 import Campaigns,clean_record
from clientradar.public_workbench3 import run_workbench
class ReleaseGuards(unittest.TestCase):
    def test_across_source_block_persists(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'state.db';s=Campaigns(path);d=date.today().isoformat()
            first=s.create({'query':'shops','provider':'manual','kind':'business'})['id']
            second=s.create({'query':'shop','provider':'manual','kind':'business'})['id']
            common={'title':'Synthetic store','identity_verified':True,'website_ownership_verified':True,'website_url':'https://example-company.com','website_verified_date':d,'checked_at':d}
            a={**common,'source':'manual1','source_id':'a','url':'https://example.com/a'}
            b={**common,'source':'manual2','source_id':'b','url':'https://example.org/b'}
            s.import_records({'id':first,'records':[a]});card=s.state()['cards'][0]
            s.review({'id':card['id'],'stage':'blocked','note':'synthetic recorded hold','contact_permission':'blocked'})
            s.import_records({'id':second,'records':[b]})
            other=next(c for c in Campaigns(path).state()['cards'] if c['campaign_id']==second)
            self.assertEqual(other['contact_permission'],'blocked')
            with self.assertRaises(ValueError):s.draft({'id':other['id']})
    def test_no_public_stateless_draft_or_crm(self):
        for action in ('local_draft','crm_preview'):
            with self.assertRaises(ValueError):run_workbench(action,{})
    def test_metadata_roundtrip(self):
        url='https://Apply.example.com/Jobs?id=123#apply'
        r=clean_record({'title':'Role','source_id':'123','source':'himalayas','url':'https://himalayas.app/jobs/demo','application_link':url,'attribution_url':'https://himalayas.app','attribution':'Himalayas','restrictions':{'countries':['Iraq'],'timezones':['Asia/Baghdad']},'expiry_timestamp':'2027-01-01T00:00:00+00:00','listing_state':'listed_unverified','no_redistribute':True})
        self.assertEqual(r['application_link'],url);self.assertTrue(r['no_redistribute']);self.assertTrue(r['restrictions'])
