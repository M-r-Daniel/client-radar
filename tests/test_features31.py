import tempfile,unittest,json
from pathlib import Path
from datetime import date,datetime,timezone,timedelta
from clientradar.campaigns3 import Campaigns
from clientradar.extensions31 import Extensions31
class WholeSystem31(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.s=Campaigns(Path(self.tmp.name)/'db'/'state.sqlite',imports=Path(self.tmp.name)/'imports')
        self.s.imports.mkdir()
        self.c=self.s.create({'query':'Retail business','kind':'business','provider':'manual','country':'IQ','language':'en','service':'website'})['id']
        d=date.today().isoformat();self.r={'source':'reviewed_manual','source_id':'retailone','title':'Fictional retail','url':'https://fictional-retail.com/','website_url':'https://fictional-retail.com/','website_ownership_verified':True,'website_verified_date':d,'identity_verified':True,'original_verified':True,'geography_verified':True,'country':'IQ','kind':'business','checked_at':d,'sector':'retail','website_gap_verified':True,'verified_gap':'mobile viewport not seen on inspected page','excerpt':'Fictional shop in Iraq','profile_url':'https://instagram.com/fictionalretail/','profile_owner_verified':True}
        self.s.import_records({'id':self.c,'records':[self.r]});self.cid=self.s.state()['cards'][0]['id']
    def card(self):return next(c for c in self.s.state()['cards'] if c['id']==self.cid)
    def history(self,event):
        return self.s.features.record_history({'id':self.cid,'event_type':event,'occurred_at':date.today().isoformat(),'evidence':'synthetic manually confirmed record','source':'QA fixture'})
    def approve(self):
        self.s.review({'id':self.cid,'stage':'approved','contact_permission':'clear','suppression_verified_clear':True,'note':'Synthetic positive authorization check'})
    def test_past_contact_but_not_opt_out_and_no_stale_draft(self):
        self.assertEqual(self.card()['history']['status'],'unknown')
        self.approve();self.s.draft({'id':self.cid});self.assertTrue(self.card()['draft'])
        h=self.history('contacted')['history']
        self.assertTrue(h['hold_draft']);self.assertFalse(h['blocked'])
        self.assertNotEqual(self.card()['stage'],'blocked');self.assertFalse(self.card()['draft'])
        with self.assertRaises(ValueError):self.approve()
        self.history('do_not_contact');h=self.card()['history'];self.assertTrue(h['blocked']);self.assertEqual(self.card()['stage'],'blocked')
    def test_cross_campaign_sighting_is_not_contact(self):
        c2=self.s.create({'query':'Shop','kind':'business','provider':'manual'})['id']
        self.s.import_records({'id':c2,'records':[self.r]})
        self.assertEqual(self.card()['history']['other_campaigns_seen'],1)
        self.assertIsNone(self.card()['history']['previously_contacted'])
    def test_unlinked_profile_and_inaccessible(self):
        obs={'profile_url':'https://instagram.com/anotherbrand','profile_owner_verified':True,'access':'public_visible','observed_at':date.today().isoformat(),'source':'manual_public','evidence':'Account header inspected','post_count':0,'count_basis':'platform_count','avatar':'photo_no_logo','owner_source_url':self.r['url']}
        with self.assertRaises(ValueError):self.s.features.social({'id':self.cid,'observation':obs})
        obs.update(profile_url=self.r['profile_url'])
        self.assertEqual(self.s.features.social({'id':self.cid,'observation':obs})['observation']['posts_state'],'zero_observed')
        self.s.features.social({'id':self.cid,'observation':dict(obs,access='login_required',observed_at=datetime.now(timezone.utc).isoformat())})
        so=self.card()['social'][0];self.assertEqual(so['posts_state'],'unknown');self.assertEqual(so['logo_state'],'unknown');self.assertFalse(so['authorizes_outreach'])
    def test_same_date_disagreement_never_promotes(self):
        obs={'profile_url':self.r['profile_url'],'profile_owner_verified':True,'access':'public_visible','observed_at':date.today().isoformat(),'source':'manual_public','evidence':'Synthetic profile capture','post_count':2,'count_basis':'platform_count','avatar':'logo'}
        self.s.features.social({'id':self.cid,'observation':obs})
        self.s.features.social({'id':self.cid,'observation':dict(obs,post_count=4)})
        so=self.card()['social'][0];self.assertEqual(so['confidence'],'unknown');self.assertIsNone(so['post_count_observed'])
    def test_preview_confirm_is_separate(self):
        n='history.csv';(self.s.imports/n).write_text('name,event_type,occurred_at,source,evidence,record_source,source_id\nFictional retail,contacted,'+date.today().isoformat()+',QA,past reply,reviewed_manual,retailone\n',encoding='utf8')
        pre=self.s.features.preview_history({'filename':n});self.assertEqual(pre['valid_rows'],1)
        self.assertIsNone(self.card()['history']['previously_contacted'])
        with self.assertRaises(ValueError):self.s.features.commit_history({'filename':n,'preview_id':pre['preview_id']})
        self.s.features.commit_history({'filename':n,'preview_id':pre['preview_id'],'confirm':True})
        self.assertTrue(self.card()['history']['hold_draft'])
        with self.assertRaises(ValueError):self.s.features.preview_history({'filename':'../history.csv'})
