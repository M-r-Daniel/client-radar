"""Integration tests using only isolated temp data and deterministic public fixtures."""
import json, tempfile, unittest
from datetime import date,timedelta
from pathlib import Path
from threading import Thread
from urllib import request,error
from clientradar.campaigns3 import Campaigns
from clientradar.server3 import make_server
def sample(sid='t1',title='Sample request'):
    d=date.today().isoformat()
    return {'source':'public_web','source_id':sid,'title':title,'url':'https://example.com/request/'+sid,'excerpt':'We need a website for our store and are looking for a freelancer to build a website for our shop.','country':'IQ','city':'Erbil','kind':'project','published_at':d,'checked_at':d,'original_verified':True,'identity_verified':True,'geography_verified':True,'eligible_from_iq':True,'availability':'open'}
class Flow(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'d'/'clientradar3.sqlite3'
        self.calls=[]
        def search(p,s,cursor=0):
            self.calls.append(cursor)
            return {'rows':[sample()],'next_cursor':1 if cursor==0 else None,'status':'ok','note':'fixture'}
        self.store=Campaigns(self.path,search=search)
        self.c=self.store.create({'query':'website projects','kind':'project','provider':'web','country':'IQ','language':'en','city':'Erbil','service':'website'})['id']
    def test_restart_continuation_and_dedup(self):
        self.store.run({'id':self.c})
        reopened=Campaigns(self.path,search=self.store.search);self.assertEqual(reopened.state()['campaigns'][0]['cursor'],1)
        reopened.run({'id':self.c});reopened.run({'id':self.c})
        self.assertEqual(self.calls,[0,1]);self.assertEqual(len(reopened.state()['cards']),1)
    def test_human_draft_and_revocation(self):
        self.store.import_records({'id':self.c,'records':[sample()]})
        c=self.store.state()['cards'][0];self.assertEqual(c['assessment']['eligibility'],'eligible');self.assertEqual(c['contact_permission'],'unknown')
        with self.assertRaises(ValueError):self.store.draft({'id':c['id']})
        with self.assertRaises(ValueError):self.store.review({'id':c['id'],'stage':'approved','contact_permission':'clear','note':'manual source'})
        self.store.review({'id':c['id'],'stage':'approved','contact_permission':'clear','note':'verified in synthetic test only','suppression_verified_clear':True})
        self.assertFalse(self.store.draft({'id':c['id']})['sent'])
        self.assertTrue(self.store.state()['cards'][0]['draft'])
        self.store.import_records({'id':self.c,'records':[{**sample(),'excerpt':'We have filled this project.','availability':'closed'}]})
        now=self.store.state()['cards'][0]
        self.assertFalse(now['draft']);self.assertNotEqual(now['stage'],'approved')
    def test_block_across_campaigns_and_external_aliases(self):
        row=sample();self.store.import_records({'id':self.c,'records':[row]});c=self.store.state()['cards'][0]
        c2=self.store.create({'query':'2','kind':'project','provider':'manual','country':'IQ','service':'website'})['id']
        self.store.import_records({'id':c2,'records':[dict(row,source_id='another',suppression_status='opted_out')]})
        for card in self.store.state()['cards']:
            self.assertEqual(card['contact_permission'],'blocked')
        with self.assertRaises(ValueError):self.store.review({'id':c['id'],'stage':'approved','note':'no','contact_permission':'clear','suppression_verified_clear':True})
    def test_pointer_not_written_and_query_ids_distinct(self):
        memory_url='https://example.com/tempointer'
        self.store.search=lambda *a,**kw:{'rows':[{'url':memory_url,'transient_only':True}],'next_cursor':None,'status':'ok'}
        self.store.run({'id':self.c})
        self.assertEqual(self.store.state()['pointers'][0]['url'],memory_url);self.assertEqual(Campaigns(self.path).state()['pointers'],[])
        self.assertNotIn(memory_url.encode(),self.path.read_bytes())
        q=sample();r=sample('p2');q['url']='https://example.com/post?id=1';r['url']='https://example.com/post?id=2'
        self.store.import_records({'id':self.c,'records':[q,r]});self.assertEqual(len(self.store.state()['cards']),2)
    def test_import_atomic_and_expired_provider_removed(self):
        with self.assertRaises(ValueError):self.store.import_records({'id':self.c,'records':[sample(),{'source':'x'}]})
        self.assertEqual(self.store.state()['cards'],[])
        self.store.import_records({'id':self.c,'records':[dict(sample(),source='himalayas',expiry_timestamp='2000-01-01T00:00:00+00:00')]})
        self.assertEqual(self.store.state()['cards'],[])
    def test_retry_after_source_error(self):
        self.store.search=lambda *a,**kw:{'rows':[],'status':'rate_limited','next_cursor':0,'note':'wait'}
        self.assertEqual(self.store.run({'id':self.c})['status'],'rate_limited')
        self.assertEqual(self.store.state()['campaigns'][0]['cursor'],0)
    def test_http_routes_same_origin(self):
        with make_server(0,store=self.store) as s:
            thread=Thread(target=s.serve_forever,daemon=True);thread.start()
            url=f'http://127.0.0.1:{s.server_port}'
            try:
                def post(path,data,**headers):
                    req=request.Request(url+path,data=json.dumps(data).encode(),headers={'Content-Type':'application/json',**headers})
                    with request.urlopen(req,timeout=5) as f:return json.load(f)
                self.assertIn(b'dir="rtl"',request.urlopen(url).read())
                self.assertIn(b'/api/v3/',request.urlopen(url+'/sales.js').read())
                self.assertEqual(post('/api/v3/run',{'id':self.c})['counts'],{'inserted':1})
                self.assertEqual(json.load(request.urlopen(url+'/api/v3/state'))['cards'][0]['assessment']['kind'],'project')
                self.assertEqual(request.urlopen(url+'/api/workbench').status,200)
                with self.assertRaises(error.HTTPError) as caught:post('/api/v3/run',{'id':self.c},Origin='https://example.com')
                self.assertEqual(caught.exception.code,403)
            finally:s.shutdown();thread.join()
