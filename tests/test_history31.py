"""Pure history unit tests using fictional records in isolated transactions."""
import csv
import sqlite3
import tempfile
import unittest
from pathlib import Path
from clientradar.history31 import History31, EVENTS

DAY='2020-07-01'
def card(s='manual',ids='a',title='Sample Studio',city='Erbil',**kwargs):
    return {'source':s,'source_id':ids,'title':title,'city':city,'country':'IQ',**kwargs}
class History31Test(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:')
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup);self.addCleanup(self.db.close)
        self.folder=Path(self.tmp.name);self.h=History31(self.db,self.folder)
    def mark(self,r,event='contacted',day=DAY,proof='Owner-reported dated chat note',source='synthetic contact log'):
        return self.h.record(r,event,day,proof,source)
    def csv(self,rows,name='history.csv'):
        base={'name':'Sample Studio','event_type':'contacted','occurred_at':DAY,'source':'Owner log','evidence':'Test message observed'}
        rows=[{**base,**r} for r in rows]; fields=list(dict.fromkeys(k for r in rows for k in r))
        with (self.folder/name).open('w',encoding='utf-8-sig',newline='') as f:
            writer=csv.DictWriter(f,fields);writer.writeheader();writer.writerows(rows)
        return name
    def test_unknown_is_not_never_contacted(self):
        x=self.h.summary(card());self.assertEqual('unknown',x['status']);self.assertIsNone(x['previously_contacted'])
    def test_review_or_draft_not_contact(self):
        self.mark(card(),'researched');self.mark(card(),'drafted')
        x=self.h.summary(card());self.assertTrue(x['researched']);self.assertFalse(x['hold_draft']);self.assertIsNone(x['previously_contacted'])
    def test_retry_no_duplicate_and_hold(self):
        self.mark(card());x=self.mark(card())
        self.assertEqual(1,x['exact_count']);self.assertTrue(x['hold_draft']);self.assertTrue(x['previously_contacted']);self.assertFalse(x['blocked'])
    def test_explicit_optout_sticky(self):
        self.mark(card(),'do_not_contact');self.mark(card(),'researched','2021-07-01')
        self.assertTrue(self.h.summary(card())['blocked']);self.assertEqual('do_not_contact',self.h.summary(card())['status'])
    def test_optional_verified_profile_join(self):
        self.mark(card(profile_url='https://www.instagram.com/sample.studio/',identity_verified=True,profile_owner_verified=True),'declined')
        new=card('provider2','b','Different Display Name',url='https://instagram.com/Sample.Studio',identity_verified=True,original_verified=True)
        self.assertEqual('exact',self.h.summary(new)['match']);new['identity_verified']=False
        self.assertEqual('none',self.h.summary(new)['match'])
    def test_canonical_platform_profile_keys(self):
        def entry(url,n):
            return card('manual',n,'Entity '+n,profile_url=url,identity_verified=True,profile_owner_verified=True)
        self.mark(entry('https://www.reddit.com/u/OfficialSample','a'))
        self.assertEqual('exact',self.h.summary(entry('https://reddit.com/user/officialsample','b'))['match'])
        self.mark(entry('https://www.youtube.com/channel/UCxABC7','c'))
        self.assertNotEqual('exact',self.h.summary(entry('https://youtube.com/channel/UCXabc7','d'))['match'])
        self.mark(entry('https://m.facebook.com/profile.php?id=12345','e'))
        self.assertEqual('exact',self.h.summary(entry('https://www.facebook.com/profile.php?id=12345','f'))['match'])
        self.assertNotEqual('exact',self.h.summary(entry('https://www.facebook.com/profile.php?id=34567','g'))['match'])
    def test_unverified_profile_ref_never_creates_cross_org_exact_or_hold(self):
        p='https://www.instagram.com/shared.example/'
        self.mark(card(profile_url=p,identity_verified=True,profile_owner_verified=False),'do_not_contact')
        other=card('provider2','b','Different Entity',profile_url=p,identity_verified=True,profile_owner_verified=True)
        self.assertFalse(self.h.summary(other)['hold_draft'])
        self.assertEqual(1,len(self.h.legacy_holds()))  # only its own exact source id
        f=self.csv([{'profile_url':p}]);self.assertEqual(1,self.h.preview(f)['invalid_count'])
        f=self.csv([{'profile_url':p,'profile_owner_verified':'true'}]);self.assertEqual(0,self.h.preview(f)['invalid_count'])
    def test_weak_match_honors_two_known_cities(self):
        self.mark(card(city='Erbil'),'contacted')
        self.assertEqual('none',self.h.summary(card('m2','b',city='Basra'))['match'])
        self.assertEqual('possible',self.h.summary(card('m2','b',city=''))['match'])
        self.mark(card('m3','c',city=''),'contacted')
        self.assertEqual('possible',self.h.summary(card('m2','b',city='Basra'))['match'])
    def test_no_global_profile_match_via_shared_website_or_name_only(self):
        self.mark(card(profile_url='https://instagram.com/explore',identity_verified=True),'do_not_contact')
        r=card('provider2','b','Other Studio',url='https://instagram.com/explore',identity_verified=True)
        self.assertFalse(self.h.summary(r)['hold_draft'])
        x=self.h.summary(card('provider2','b'));self.assertEqual('possible',x['match']);self.assertFalse(x['blocked'])
        self.assertTrue(x['possible_hold']);self.assertEqual([],x['events']);self.assertEqual('unknown',x['status'])
    def test_verified_owner_but_not_shared_domain_or_unverified(self):
        v={'website_url':'https://sample-business.example/','identity_verified':True,'website_ownership_verified':True,'website_verified_date':DAY}
        self.mark(card(**v));other=card('else','b','Other Display',**v)
        self.assertEqual('exact',self.h.summary(other)['match'])
        other['website_ownership_verified']=False;self.assertEqual('none',self.h.summary(other)['match'])
    def test_bad_inputs(self):
        for e,dt,proof in [('never_contacted',DAY,'x'),('contacted','2999-01-01','x'),('contacted','not a date','x'),('contacted',DAY,'')]:
            with self.assertRaises(ValueError):self.mark(card(),e,dt,proof)
    def test_persistent_holds_only_use_exact_aliases(self):
        self.mark(card(),'contacted')
        self.assertEqual(1,len(self.h.legacy_holds()));self.assertEqual([],self.h.legacy_holds(only_optouts=True))
        self.mark(card(),'do_not_contact')
        self.assertEqual(self.h.legacy_holds(), self.h.legacy_holds(only_optouts=True))
    def test_dry_run_explicit_then_commit_idempotent(self):
        f=self.csv([{'record_source':'manual','source_id':'a'}]*2)
        p=self.h.preview(f); self.assertEqual((2,1,1),(p['valid_rows'],p['duplicates'],p['new_rows']))
        self.assertIsNone(self.h.summary(card())['previously_contacted'])
        with self.assertRaises(ValueError):self.h.commit(f,'nonexistentvalidtoken')
        x=self.h.commit(f,p['preview_id']);self.assertEqual(1,x['inserted']);self.assertEqual(1,x['duplicates'])
        self.assertTrue(self.h.commit(f,p['preview_id'])['replayed']);self.assertTrue(self.h.summary(card())['previously_contacted'])
        self.assertEqual(1,self.db.execute('SELECT count(*) FROM history31_import').fetchone()[0])
    def test_changed_file_rejects(self):
        f=self.csv([{'record_source':'manual','source_id':'a'}]);p=self.h.preview(f)
        self.csv([{'record_source':'manual','source_id':'a','event_type':'do_not_contact'}])
        with self.assertRaises(ValueError):self.h.commit(f,p['preview_id'])
        self.assertIsNone(self.h.summary(card())['previously_contacted'])
    def test_invalid_row_blocks_whole_batch(self):
        f=self.csv([{'record_source':'manual','source_id':'a'},{'record_source':'manual','source_id':'','event_type':'contacted'}])
        p=self.h.preview(f);self.assertEqual(1,p['invalid_count']);self.assertIsNone(p['preview_id'])
        self.assertEqual(0,self.db.execute('SELECT count(*) FROM history31_event').fetchone()[0])
    def test_name_locality_csv_quarantine(self):
        f=self.csv([{'city':'Erbil','country':'IQ','event_type':'do_not_contact'}]);p=self.h.preview(f)
        self.assertEqual(1,p['weak_only']);self.h.commit(f,p['preview_id'])
        x=self.h.summary(card());self.assertEqual('possible',x['match']);self.assertFalse(x['blocked']);self.assertTrue(x['hold_draft']);self.assertEqual([],self.h.legacy_holds())
    def test_reject_paths_and_spreadsheet_formats(self):
        for filename in ('../outside.csv','C:/contact.csv','a.xlsx','\\\\remote\\history.csv','nul.csv','weird:alternate.csv'):
            with self.assertRaises(ValueError):self.h.preview(filename)
    def test_no_unanchored_profile_or_owner(self):
        for row in ({'profile_url':'https://instagram.com/p/foo/'},{'profile_url':'https://x.com/intent'},
                    {'owner_url':'https://some.example/'},{'owner_url':'https://www.linkedin.com/company/test','owner_verified_date':DAY}):
            p=self.h.preview(self.csv([row]));self.assertEqual(1,p['invalid_count'])
    def test_preview_token_for_another_file_rejected(self):
        f=self.csv([{'city':'Test'}]);p=self.h.preview(f)
        with self.assertRaises(ValueError):self.h.commit('other.csv',p['preview_id'])

