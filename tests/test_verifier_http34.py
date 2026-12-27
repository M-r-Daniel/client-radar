import json,tempfile,threading,unittest
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from clientradar.server3 import make_server

class UnifiedVerifierHTTP(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.imp=self.root/'imports';self.imp.mkdir()
  archive={'rows':[{'group':'agency','id':'A1','name':'Sample Agency','city':'Baghdad','status':'pending','profile':'https://example.org/'}]}
  osm={'type':'FeatureCollection','features':[{'properties':{'osm_type':'node','osm_id':'123','office':'advertising_agency','name':'Sample Agency','country':'IQ','city':'Baghdad','website':'https://example.org/'}}]}
  (self.imp/'archive.json').write_text(json.dumps(archive));(self.imp/'osm.geojson').write_text(json.dumps(osm))
  self.server=make_server(0,data_dir=self.root/'data');self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
  self.base=f'http://127.0.0.1:{self.server.server_port}'
 def tearDown(self):
  self.server.shutdown();self.server.server_close();self.thread.join();self.tmp.cleanup()
 def req(self,path,data=None,origin=None):
  headers={'Content-Type':'application/json'} if data is not None else {}
  if origin:headers['Origin']=origin
  req=Request(self.base+path,data=json.dumps(data).encode() if data is not None else None,headers=headers)
  return json.load(urlopen(req,timeout=5))
 def test_unified_import_search_handoff(self):
  p='/api/v3/local-verifier/'
  self.assertEqual(self.req('/api/v3/state')['release'],'3.4.0')
  with urlopen(self.base+'/') as r:self.assertIn('local-verifier',r.read().decode())
  self.assertFalse(self.req(p+'status')['datasets']['archive']['imported'])
  self.assertEqual(self.req(p+'import',{'filename':'archive.json','authorized':True})['indexed_agencies'],1)
  self.assertEqual(self.req(p+'import-osm',{'filename':'osm.geojson','authorized':True,'licensed':True,'release':'2026-12-26'})['indexed_agencies'],1)
  result=self.req(p+'search',{'dataset':'osm','query':'https://example.org/','limit':20})
  self.assertEqual(result['count'],1)
  self.assertEqual(result['qualified'],0)
  rec=self.req(p+'reconcile',{})
  self.assertFalse(rec['auto_merges'])
  self.assertEqual(rec['suggestions'][0]['suggested_audit_id'],'A1')
  cid=self.req('/api/v3/campaign',{'query':'Iraqi marketing','kind':'agency_fit','country':'IQ','provider':'manual'})['id']
  item=result['rows'][0]['id']
  with self.assertRaises(HTTPError):self.req(p+'handoff',{'id':item,'campaign_id':cid,'confirmed':False})
  self.assertEqual(self.req(p+'handoff',{'id':item,'campaign_id':cid,'confirmed':True})['counts']['inserted'],1)
  cards=self.req('/api/v3/state')['cards'];self.assertEqual(len(cards),1)
  self.assertEqual(cards[0]['agency']['status'],'pending');self.assertFalse(cards[0]['agency']['outreach_allowed']);self.assertFalse(cards[0]['draft'])
 def test_cross_origin_and_path_guards(self):
  p='/api/v3/local-verifier/'
  with self.assertRaises(HTTPError) as e:self.req(p+'status',origin='https://evil.example')
  self.assertEqual(e.exception.code,403)
  with self.assertRaises(HTTPError) as e:self.req(p+'import',{'filename':'../archive.json','authorized':True})
  self.assertEqual(e.exception.code,400)
if __name__=='__main__':unittest.main()
