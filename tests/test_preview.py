import http.client
import json
from threading import Thread
import unittest

from clientradar.preview import make_server


class Preview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = make_server(0)
        cls.port = cls.server.server_port
        cls.worker = Thread(target=cls.server.serve_forever, daemon=True)
        cls.worker.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.worker.join()

    def req(self, method, route, body=None, headers=None):
        kwargs = dict(headers=headers or {})
        if body is not None:
            kwargs['body'] = json.dumps(body)
            kwargs['headers']['Content-Type'] = 'application/json'
        conn = http.client.HTTPConnection('127.0.0.1', self.port, timeout=4)
        try:
            conn.request(method, route, **kwargs)
            result = conn.getresponse()
            return result.status, result.read(), result.headers
        finally:
            conn.close()

    def test_assets_are_rtl_and_local(self):
        self.assertEqual(self.server.server_address[0], '127.0.0.1')
        status, body, headers = self.req('GET', '/')
        self.assertEqual(status, 200)
        self.assertIn(b'dir="rtl"', body)
        self.assertIn("connect-src 'self'", headers['Content-Security-Policy'])
        self.assertEqual(self.req('GET','/app.js')[0],200)
        self.assertEqual(self.req('GET','/api/sources')[0],200)
        self.assertEqual(self.req('GET','/secret')[0],404)

    def test_host_origin_and_no_external_actions(self):
        self.assertEqual(self.req('GET','/',headers={'Host':'different.invalid'})[0],403)
        self.assertEqual(self.req('POST','/api/plan',body={},headers={'Origin':'https://different.invalid'})[0],403)
        for route in ('/api/send', '/api/schedule','/api/scrape','/api/discover','/api/import-file'):
            self.assertEqual(self.req('POST',route,body={})[0],404)

    def test_plan_then_conservative_review(self):
        status, data, _ = self.req('POST','/api/plan',body={'mode':'buyer_project','countries':['IQ'],
                                                           'city':'Erbil','languages':['ckb']})
        self.assertEqual(status,200)
        result = json.loads(data)
        self.assertTrue(any('هەولێر' in q['query'] and q['source']=='reddit' for q in result))
        status, data, _ = self.req('POST','/api/review',body={'mode':'buyer_project','source':'reddit'})
        self.assertEqual(status,200)
        self.assertEqual(json.loads(data)['status'],'needs_review')

    def test_plan_page_reports_omissions_and_resume(self):
        payload = {'mode':'buyer_project','countries':['IQ','SA','AE','QA','KW','BH','OM'],'limit':7}
        status, body, _ = self.req('POST','/api/plan-page',body=payload)
        self.assertEqual(status,200)
        page=json.loads(body)
        self.assertEqual(len({q['country'] for q in page['queries']}),7)
        self.assertEqual(page['remaining'],page['total']-7)
        status, body, _ = self.req('POST','/api/plan-page',body=payload | {'cursor':page['next_cursor']})
        self.assertEqual(status,200)
        self.assertEqual(json.loads(body)['remaining'],page['remaining']-7)

    def test_workbench_safe_router_with_unchanged_external_controls(self):
        status, data, _ = self.req('GET','/api/workbench')
        self.assertEqual(status,200)
        self.assertEqual(len(json.loads(data)),5)
        self.assertTrue(all(not r['external_enabled'] for r in json.loads(data)))
        data={'action':'site_fit','inputs':{'lead':{'sector':'مطعم'},'snapshot':{}}}
        status, body, _=self.req('POST','/api/workbench',body=data)
        self.assertEqual(status,200)
        self.assertEqual(json.loads(body)['audit']['website_status'],'unknown')
        self.assertEqual(self.req('POST','/api/workbench',body={'action':'send','inputs':{}})[0],400)
        self.assertEqual(self.req('POST','/api/workbench',body={'action':'crm_preview','inputs':{'url':'https://example.com'}})[0],400)
        self.assertEqual(self.req('POST','/api/workbench',body=data,headers={'Origin':'https://different.invalid'})[0],403)


if __name__ == '__main__':
    unittest.main()
