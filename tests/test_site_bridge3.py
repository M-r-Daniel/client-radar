import tempfile, unittest
from datetime import date
from pathlib import Path
from clientradar.campaigns3 import Campaigns
class SiteBridge(unittest.TestCase):
    def test_verified_and_unrelated_snapshots(self):
        with tempfile.TemporaryDirectory() as tmp:
            s=Campaigns(Path(tmp)/'state.db');cid=s.create({'query':'shops','kind':'business','provider':'manual','country':'IQ','sector':'retail','service':'website'})['id']
            row={'source':'manual','source_id':'demo1','title':'Sample Shop','url':'https://example.com/shop','website_url':'https://example.com/shop','identity_verified':True,'sector':'retail','country':'IQ','kind':'business','excerpt':'Sample retail business in Iraq'}
            s.import_records({'id':cid,'records':[row]});card=s.state()['cards'][0]
            d={'id':card['id'],'url':'https://other.example.com/shop','html':'<html><head><title>Sample</title></head><body><p>Store</p></body></html>','public_snapshot':True,'ownership_verified':True,'checked_date':date.today().isoformat()}
            self.assertFalse(s.site_audit(d)['updated'])
            out=s.site_audit(dict(d,url='https://example.com/shop'))
            self.assertTrue(out['updated']);self.assertIn('meta_description_not_seen_on_sampled_page',out['gaps'])
            card=s.state()['cards'][0];self.assertEqual(card['stage'],'review');self.assertFalse(card['draft'])
            self.assertNotIn('html',card['record'])
