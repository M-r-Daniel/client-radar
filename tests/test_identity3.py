import unittest
from datetime import date,timedelta
from clientradar.identity3 import owner_alias

class OwnerHoldTests(unittest.TestCase):
    def row(self, url='https://www.acme-example.com/', **kw):
        return {'source':'manual','source_id':'a','website_url':url,
                'identity_verified':True,'website_ownership_verified':True,
                'website_verified_date':date.today().isoformat(),**kw}
    def test_across_post_ids(self):
        original=self.row(); later=self.row('http://acme-example.com',source='external',source_id='b')
        self.assertIsNotNone(owner_alias(original));self.assertEqual(owner_alias(original),owner_alias(later))
    def test_exact_scopes(self):
        a=owner_alias(self.row('https://tenant-example.com/shop/A'));b=owner_alias(self.row('https://tenant-example.com/shop/B'))
        self.assertTrue(a and b);self.assertNotEqual(a,b)
        self.assertEqual(a,owner_alias(self.row('https://tenant-example.com/shop/A/')))
    def test_shared_origins_and_uncertainty(self):
        for url in ('https://www.google.iq/maps/foo','https://www.reddit.com/r/x','https://goo.gl/c','https://github.com/org','https://b.example.wordpress.com/?identity=3','https://wixsite.com/'):
            self.assertIsNone(owner_alias(self.row(url)),url)
        for changes in ({'identity_verified':False},{'website_ownership_verified':False},{'identity_conflict':True},
                        {'website_verified_date':None},{'website_verified_date':(date.today()+timedelta(days=2)).isoformat()},
                        {'provenance':{'source':'directory'}}):
            self.assertIsNone(owner_alias(self.row(**changes)))
    def test_historical_negative_hold(self):
        self.assertEqual(owner_alias(self.row(website_verified_date='2020-01-01')),owner_alias(self.row()))
    def test_reject_ambiguous_path(self):
        for suffix in ('/a/../b','//shop','/s%2Fhop','/shop?ref=x','/shop#one'):
            self.assertIsNone(owner_alias(self.row('https://acme-example.com'+suffix)))

class PersistentOwnerHoldTests(unittest.TestCase):
    def test_opt_out_applies_across_campaigns_sources_and_posts_only_for_same_owner(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from clientradar.campaigns3 import Campaigns
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/'synthetic.sqlite3'
            engine=Campaigns(path)
            a,b=(engine.create({'query':'synthetic','provider':'manual'})['id'] for _ in range(2))
            def row(src,i,site):
                return dict(source=src,source_id=i,title='Synthetic business',
                    url='https://bulletin-example.com/listing/'+i,website_url=site,
                    identity_verified=True,website_ownership_verified=True,
                    website_verified_date=date.today().isoformat())
            engine.import_records({'id':a,'records':[row('a','first','https://acme-example.com/')]})
            card=engine.state()['cards'][0]
            engine.review({'id':card['id'],'stage':'blocked','contact_permission':'blocked','note':'synthetic opt-out'})
            engine.import_records({'id':b,'records':[row('b','second','http://www.acme-example.com/'),row('b','third','https://different-example.com/')]})
            # Verify the real storage-backed decision after a restart, not just matching hashes.
            resumed=Campaigns(path)
            by_id={c['record']['source_id']:c for c in resumed.state()['cards']}
            self.assertEqual(by_id['second']['stage'],'blocked')
            self.assertEqual(by_id['second']['draft'],'')
            self.assertNotEqual(by_id['third']['stage'],'blocked')
