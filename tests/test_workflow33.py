"""Synthetic official social profile and test-only source/hint/rollback conditions; no HTTP fetch."""
import unittest,tempfile
from pathlib import Path
from datetime import date
from clientradar.campaigns3 import Campaigns
from test_agency33 import clean,P
class Integration33(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.app=Campaigns(Path(self.tmp.name)/'dev'/'synthetic.sqlite3')
        self.cid=self.app.create({'kind':'agency_fit','country':'IQ','city':'Erbil','provider':'manual','query':'Synthetic agency'})['id']
        self.base={'source':'synthetic','source_id':'a','url':P,'title':'Fictional Nebula Media','sector':'marketing'}
        self.import_(self.base)
    def import_(self,r):self.app.import_records({'id':self.cid,'records':[r]})
    def card(self):
        return next(c for c in self.app.state()['cards'] if c['campaign_id']==self.cid)
    def attest(self,**kw):
        return self.app.agency.record({'id':self.card()['id'],'reviewed':True,'observed_name':'Fictional Nebula Media','note':'Synthetic observation; current fixture only','observations':[{**{k:v for k,v in o.items() if k!='card_id'},'checked_at':date.today().isoformat()} for o in clean()],**kw})
    def test_draft_and_generic_approval_denied_for_match(self):
        self.assertEqual(self.attest()['status'],'qualified')
        self.assertEqual(self.app.state()['campaigns'][0]['agency_counts'],{'qualified':1,'pending':0,'excluded':0})
        with self.assertRaises(ValueError):self.app.draft({'id':self.card()['id']})
        with self.assertRaises(ValueError):self.app.review({'id':self.card()['id'],'stage':'approved','contact_permission':'clear','note':'test','suppression_verified_clear':True})
        self.assertFalse(self.card()['draft']);self.assertNotEqual(self.card()['assessment']['eligibility'],'eligible')
    def test_card_source_change_invalidates_not_idempotent_reimport(self):
        self.assertEqual(self.attest()['status'],'qualified')
        self.import_(self.base);self.assertEqual(self.card()['agency']['status'],'qualified')
        self.import_({**self.base,'sector':'restaurant'});self.assertEqual(self.card()['agency']['status'],'pending')
        self.assertIn('source_record_changed',self.card()['agency']['codes'])
    def test_exact_current_unowned_hint_required(self):
        hint='https://different-agency.example/about'
        self.import_({**self.base,'listed_website':hint})
        self.assertEqual(self.attest()['status'],'pending')
        valid={'url':hint,'source_url':hint,'checked_at':date.today().isoformat(),'result':'not_owned','profile_url':P,'note':'Owner name and address are for a different synthetic organization.'}
        for bad in ({**valid,'source_url':P},{**valid,'checked_at':'2001-01-01'}):
            with self.assertRaises(ValueError):self.attest(hint_checks=[bad])
        self.assertEqual(self.attest(hint_checks=[valid])['status'],'qualified')
    def test_proven_owned_hosted_site_cannot_be_deleted_to_clear(self):
        self.import_({**self.base,'identity_verified':True,'website_url':'https://sites.google.com/view/syntheticnebulaqa','website_ownership_verified':True,'website_verified_date':date.today().isoformat()})
        self.assertEqual(self.card()['agency']['status'],'excluded')
        self.import_(self.base);self.assertIn(self.attest()['status'],('excluded','pending'))
    def test_prior_service_positive_not_reset_by_reimport(self):
        self.import_({**self.base,'original_verified':True,'identity_verified':True,'excerpt':'We design websites for your business.','checked_at':date.today().isoformat()})
        self.assertEqual(self.card()['agency']['status'],'excluded')
        self.import_(self.base);self.assertNotEqual(self.attest()['status'],'qualified')
    def test_verified_market_contradiction_does_not_pass(self):
        self.import_({**self.base,'identity_verified':True,'geography_verified':True,'verified_country':'AE'})
        self.assertEqual(self.attest()['status'],'pending')
    def test_no_contact_stays_excluded(self):
        self.assertEqual(self.attest()['status'],'qualified')
        self.app.review({'id':self.card()['id'],'stage':'blocked','contact_permission':'blocked','note':'Synthetic do-not-contact'})
        self.assertEqual(self.card()['agency']['status'],'excluded')
