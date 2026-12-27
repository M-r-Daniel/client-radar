import tempfile,unittest,threading,time
from pathlib import Path
from unittest.mock import patch
from clientradar.campaigns3 import Campaigns
from clientradar.queue32 import SearchQueue
class QueueChecks(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.path=Path(self.tmp.name)/'db'/'sample'
        self.now=[1800000000.0];self.calls=[]
        def source(p,s,cursor=0):
            self.calls.append((p,cursor))
            return {'status':'ok','next_cursor':cursor+1 if cursor==0 else None,'rows':[{'title':'Synthetic public business','source':'sample','source_id':'demo','url':'https://example.org/sampleshop','kind':'business','country':'IQ','excerpt':'Fictional retail business'}],'counts':{'screened':7},'note':'synthetic'}
        self.source=source;self.e=self.engine();self.a=self.campaign(self.e,'a');self.b=self.campaign(self.e,'b')
    def engine(self):
        e=Campaigns(self.path,search=self.source);e.search_queue.clock=lambda:self.now[0];e.search_queue.spacing={'web':12,'jobs':3};return e
    def campaign(self,e,name,provider='web',kind='business'):
        return e.create({'query':name,'provider':provider,'kind':kind,'country':'IQ','language':'en','service':'website'})['id']
    def test_persist_queue_rate_and_audit(self):
        q=self.e.search_queue;q.enqueue({'id':self.a,'pages':2})
        self.assertTrue(q.enqueue({'id':self.a,'pages':2})['existing'])
        self.assertTrue(q.step(queued=True)['attempted'])
        other=self.engine();res=other.search_queue.step(queued=True)
        self.assertEqual(res['status'],'waiting');self.assertFalse(res['attempted']);self.assertEqual(len(self.calls),1)
        self.now[0]+=13
        res=other.search_queue.step(queued=True);self.assertTrue(res['attempted']);self.assertEqual(len(self.calls),2)
        state=other.state();stats=state['queue']['runs'][0];self.assertEqual(stats['batches'],2);self.assertEqual(stats['source_screened'],14)
        self.assertEqual(stats['inserted'],1);self.assertEqual(stats['duplicates'],1);self.assertEqual(state['queue']['outcomes'][0]['actionable_buyers'],0)
    def test_shared_host_wait_does_not_block_other_provider(self):
        q=self.e.search_queue;q.enqueue({'id':self.a});q.step(queued=True);q.enqueue({'id':self.b})
        c=self.campaign(self.e,'job','jobs','job');q.enqueue({'id':c})
        self.assertEqual(q.step(queued=True)['provider'],'jobs');self.assertEqual(len(self.calls),2)
        self.assertEqual(q.step(queued=True)['status'],'waiting')
    def test_read_against_provider_retry_after_no_early_call(self):
        self.e.search=lambda *a,**kw:{'status':'rate_limited','next_cursor':0,'rows':[],'retry_after':130,'note':'synthetic source wait'}
        q=self.e.search_queue;q.enqueue({'id':self.a});res=q.step(queued=True);self.assertEqual(res['retry_after'],130)
        self.now[0]+=70;res=q.step(queued=True);self.assertFalse(res['attempted']);self.assertEqual(res['retry_after'],60)
        self.assertEqual(self.e.state()['queue']['runs'][0]['rate_limited'],1)
    def test_cancel_and_startup_quiet(self):
        q=self.e.search_queue;q.enqueue({'id':self.a});other=self.engine();self.assertFalse(other.state()['queue']['worker_active'])
        self.assertEqual(self.calls,[]);q.cancel({'id':self.a});self.assertEqual(q.step(queued=True)['status'],'idle')
    def test_reservation_crash_recovery_no_replay_of_committed_page(self):
        q=self.e.search_queue;q.enqueue({'id':self.a,'pages':2})
        with self.e.db() as db:
            m=q._reserve(db,None,True,self.now[0]);self.assertIsInstance(m,tuple)
            db.execute('UPDATE campaigns SET cursor=1 WHERE id=?',(self.a,))
        self.now[0]+=181;r=q.step(queued=True);self.assertEqual(self.calls,[('agent_reach',1)])
        j=self.e.state()['queue']['jobs'][0];self.assertEqual(j['status'],'complete')
        self.assertIn('interrupted',[x['status'] for x in self.e.state()['queue']['recent']])
    def test_session_budget_no_outreach(self):
        q=self.e.search_queue;q.spacing={};q.enqueue({'id':self.a,'pages':2})
        with self.assertRaises(ValueError):q.start({'max_steps':100})
        res=q.start({'max_steps':1,'max_seconds':1});q.worker.join(3)
        self.assertEqual(len(self.calls),1);self.assertFalse(self.e.state()['queue']['worker_active']);self.assertFalse(self.e.state()['cards'][0]['draft'])
    def test_pacing_for_manual_calls_and_input(self):
        q=self.e.search_queue;self.e.run({'id':self.a});res=self.e.run({'id':self.b})
        self.assertFalse(res['attempted']);self.assertEqual(len(self.calls),1)
        with self.assertRaises(ValueError):q.enqueue({'id':self.a,'pages':0})
    def test_budget_persists_after_restart(self):
        e=self.e;q=e.search_queue;q.enforce_network_budget=True
        with e.db() as db:
            for _ in range(12):db.execute("INSERT INTO search32_run(cid,provider,started,elapsed_ms,status,seen,pointers,inserted,updated,duplicates,attempted,note) VALUES(?,'web',?,1,'ready',0,0,0,0,0,1,'')",(self.a,self.now[0]))
        self.assertFalse(q.step({'id':self.b})['attempted']);self.assertEqual(self.calls,[])
