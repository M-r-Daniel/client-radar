import hashlib, json, os, secrets, tempfile, time, unittest
from pathlib import Path
from starlette.testclient import TestClient
from clientradar.cloud_service import build_app, load_tokens
from clientradar.cloud_queue import SharedQueue
from clientradar.cloud_admin import import_intake, export_archive
from clientradar.local_verifier34 import _archive_rows

class ServiceTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.queue=SharedQueue(self.root/'db')
        self.a=secrets.token_urlsafe(32)
        self.b=secrets.token_urlsafe(32)
        self.exp=secrets.token_urlsafe(32)
        tokens=[{'agent':name,'sha256':hashlib.sha256(token.encode()).hexdigest(),'scopes':scopes,'expires':int(time.time())+expiry}
          for name,token,scopes,expiry in [('a',self.a,['enqueue','status','evidence_page'],300),('b',self.b,['claim','complete'],300),('expired',self.exp,['status'],-1)]]
        tokenfile=self.root/'tokens.json'
        tokenfile.write_text(json.dumps(tokens));tokenfile.chmod(0o600)
        self.client=TestClient(build_app(self.queue,load_tokens(tokenfile),8765),base_url='http://127.0.0.1:8765')
        self.client.__enter__()
        self.addCleanup(self.client.__exit__,None,None,None)
    def headers(self,token):
        return {'authorization':'Bearer '+token,'accept':'application/json, text/event-stream'}
    def rpc(self,method,params,token):
        r=self.client.post('/mcp',headers=self.headers(token),json={'jsonrpc':'2.0','id':1,'method':method,'params':params})
        self.assertEqual(200,r.status_code,r.text)
        return r.json()['result']
    def payload(self):
        return {'request_key':'i','campaign':'IQ','kind':'agency_discovery','country':'IQ','city':'Baghdad','query':'marketing'}
    def test_protocol_and_shared_queue(self):
        init=self.rpc('initialize',{'protocolVersion':'2025-11-25','capabilities':{},'clientInfo':{'name':'test','version':'1'}},self.a)
        self.assertEqual('2025-11-25',init['protocolVersion'])
        names={t['name'] for t in self.rpc('tools/list',{},self.a)['tools']}
        self.assertEqual({'radar_enqueue','radar_claim','radar_complete','radar_status','radar_evidence_page'},names)
        self.assertEqual(200,self.client.post('/api/v1/queue/enqueue',headers=self.headers(self.a),json=self.payload()).status_code)
        res=self.rpc('tools/call',{'name':'radar_claim','arguments':{'request_key':'c','lease_seconds':30}},self.b)
        self.assertFalse(res['isError'])
        claim=json.loads(res['content'][0]['text'])
        receipt=self.client.post('/api/v1/queue/claim',headers=self.headers(self.b),json={'request_key':'c2','lease_seconds':30}).json()
        self.assertEqual(claim['task_id'],receipt['task_id'])
        self.assertNotIn('lease_token',receipt)
        evidence={'name':'Example Advertising','city':'Baghdad','source_url':'https://agency.org/about','observation':'Commercial advertising','status':'pending'}
        res=self.client.post('/api/v1/queue/complete',headers=self.headers(self.b),json={'request_key':'d','task_id':claim['task_id'],'lease_token':claim['lease_token'],'evidence':[evidence]})
        self.assertEqual(200,res.status_code,res.text)
        p=self.rpc('tools/call',{'name':'radar_evidence_page','arguments':{'after':'','limit':5}},self.a)
        self.assertIn('Example Advertising',p['content'][0]['text'])
    def test_auth_and_bounds(self):
        path='/api/v1/queue/status'
        for token in ('unauthorizedunknownsecret123456789000000000',self.exp):
            self.assertEqual(401,self.client.get(path,headers=self.headers(token)).status_code)
        self.assertEqual(401,self.client.get(path).status_code)
        self.assertEqual(403,self.client.get(path,headers=self.headers(self.b)).status_code)
        self.assertEqual(403,self.client.get(path,headers={**self.headers(self.a),'Origin':'https://evil.org'}).status_code)
        self.assertEqual(421,self.client.get(path,headers={**self.headers(self.a),'Host':'evil.org'}).status_code)
        self.assertEqual(413,self.client.post('/api/v1/queue/enqueue',headers=self.headers(self.a),content=b'x'*65537).status_code)
        res=self.rpc('tools/call',{'name':'radar_claim','arguments':{'request_key':'f','lease_seconds':30}},self.a)
        self.assertTrue(res['isError'])
        self.assertEqual(405,self.client.get('/mcp',headers=self.headers(self.a)).status_code)
    def test_import_repeat(self):
        path=self.root/'fixture.json'
        path.write_text(json.dumps({'records':[{'intake_tier':'broad_named','record_id':'CR-1','name':'Brand Agency','city':'Baghdad','business_source':'https://agency.org/'},{'intake_tier':'weak','name':'weak'}]}))
        self.assertEqual(1,import_intake(self.queue,path)['inserted'])
        self.assertEqual(0,import_intake(self.queue,path)['inserted'])
        self.assertEqual(1,self.queue.status()['evidence_rows'])
        self.assertEqual(1,self.queue.status()['queue']['queued'])
        self.assertEqual(1,len(_archive_rows(export_archive(self.queue))))
        self.assertEqual('CR-1',self.queue.claim('worker',{'request_key':'x','lease_seconds':30})['task']['archive_id'])
