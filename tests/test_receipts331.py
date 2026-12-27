"""No live network. Server-created, card-bound receipts via the real queue and SQLite."""
import tempfile,unittest
from pathlib import Path
from datetime import date
from unittest.mock import patch
from clientradar.campaigns3 import Campaigns
from clientradar.receipts331 import add
from test_agency33 import clean,P
class Receipts331(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.path=Path(self.tmp.name)/'local.sqlite3';self.app=Campaigns(self.path);self.app.search_queue.spacing={'web':0}
  self.cid=self.app.create({'kind':'agency_fit','provider':'manual','city':'Erbil','country':'IQ','query':'Synthetic isolated'})['id']
  self.rec={'source':'test','source_id':'sample','title':'Fictional Nebula Media','url':P,'country':'IQ','city':'Erbil'}
  self.app.import_records({'id':self.cid,'records':[self.rec]})
  self.id=self.app.state()['cards'][0]['id'];self.original='https://unrelated-firm.example/about'
 def schedule(self):return add(self.app.agency,{'id':self.id,'public_company_confirmed':True})
 def run_pairs(self,empty=False):
  self.schedule()
  with patch('clientradar.providers3.v1.discover',return_value=[] if empty else [{'url':self.original,'provider':'agent_reach','title':'Never retained'}]) as mock:
   for i in range(2):self.app.search_queue.step(queued=True)
  self.assertEqual(mock.call_count,2);self.assertNotEqual(mock.call_args_list[0].args[0],mock.call_args_list[1].args[0])
  v=self.app.state()['cards'][0]['agency']['lookups'];return v
 def payload(self,receipts):
  obs=[{**{k:v for k,v in o.items() if k!='card_id'},'checked_at':date.today().isoformat()} for o in clean()]
  obs[3].update(source_url=self.original,checked_urls=[P,self.original],lookup_ids=[r['id'] for r in receipts],queries=[r['query'] for r in receipts],note='I opened the original business page and verified its corporate identity and country were unrelated to this synthetic agency.')
  return {'id':self.id,'reviewed':True,'observed_name':'Fictional Nebula Media','note':'Current operator-reviewed synthetic evidence.','observations':obs}
 def test_failed_unrelated_and_unsupported_are_not_proof(self):
  r=self.run_pairs(empty=True);d=self.payload(r)
  with self.assertRaises(ValueError):self.app.agency.record(d)
  d['observations'][3]['lookup_ids']=['0'*32,'1'*32];d['observations'][3]['_inspected_from_receipt']=True
  with self.assertRaises(ValueError):self.app.agency.record(d)
 def test_query_card_org_evidence_persists_but_pointers_do_not(self):
  r=self.run_pairs();d=self.payload(r);res=self.app.agency.record(d);self.assertEqual(res['status'],'qualified')
  other=Campaigns(self.path);c=other.state()['cards'][0];self.assertEqual(c['agency']['status'],'qualified');self.assertFalse(other.ram)
  self.assertTrue(all(not row['pointers'] for row in c['agency']['lookups']))
  with self.app.db() as db:
   self.assertEqual(db.execute('SELECT count(*) FROM agency331_receipt').fetchone()[0],2)
   self.assertNotIn(self.original,repr([tuple(x) for x in db.execute('SELECT * FROM agency331_receipt')]))
   db.execute("UPDATE agency331_receipt SET completed='2020-01-02T00:00:00+00:00'")
  self.assertEqual(other.state()['cards'][0]['agency']['status'],'pending')
 def test_two_successes_do_not_authorize_any_url_or_another_card(self):
  r=self.run_pairs();d=self.payload(r);o=d['observations'][3];o['source_url']='https://not-a-returned-site.example/';o['checked_urls']=[P,o['source_url']]
  with self.assertRaises(ValueError):self.app.agency.record(d)
  d=self.payload(r);self.app.import_records({'id':self.cid,'records':[{**self.rec,'excerpt':'Material update'}]})
  with self.assertRaises(ValueError):self.app.agency.record(d)
 def test_idempotence_cooldown_and_permanent_draft_barrier(self):
  first=self.schedule();self.assertEqual(first['queued'],self.schedule()['queued'])
  self.app.search_queue.spacing={'web':20}
  with patch('clientradar.providers3.v1.discover',return_value=[{'url':self.original,'provider':'agent_reach'}]) as m:
   self.app.search_queue.step(queued=True);self.app.search_queue.step(queued=True);self.assertEqual(m.call_count,1)
  self.assertEqual(len(self.app.state()['campaigns']),1)
  with self.assertRaises(ValueError):self.app.draft({'id':self.id})
