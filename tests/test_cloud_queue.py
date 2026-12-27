import hashlib
import json
import multiprocessing as mp
import os
import secrets
import tempfile
import time
import unittest
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from clientradar.cloud_queue import SharedQueue, QueueError, safe_url

def claim_worker(pair):
    path,i=pair
    return SharedQueue(Path(path)).claim(f'a{i}',{'request_key':'claim','lease_seconds':60})

class QueueTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.clock=[100]
        self.queue=SharedQueue(Path(self.tmp.name), lambda:self.clock[0])
    def enqueue(self,key='e',query='Agency'):
        return self.queue.enqueue('planner',{'request_key':key,'campaign':'Iraq','kind':'agency_discovery','country':'IQ','city':'Baghdad','query':query})
    def claim(self,agent='a',key='c'):
        return self.queue.claim(agent,{'request_key':key,'lease_seconds':30})
    def evidence(self):
        return {'name':'Agency','city':'Baghdad','source_url':'https://agency.org/about','observation':'Business advertising service','status':'pending'}
    def complete(self,c,key='d',agent='a',items=None):
        return self.queue.complete(agent,{'request_key':key,'task_id':c['task_id'],'lease_token':c['lease_token'],'evidence':[self.evidence()] if items is None else items})
    def test_seven_processes_and_durable(self):
        for i in range(7):self.enqueue(str(i),f'query {i}')
        with ProcessPoolExecutor(max_workers=7) as pool:
            out=list(pool.map(claim_worker,[(self.tmp.name,i) for i in range(7)]))
        self.assertEqual(7,len({r['task_id'] for r in out}))
        self.assertEqual({'leased':7},SharedQueue(Path(self.tmp.name)).status()['queue'])
    def test_duplicate_enqueue(self):
        first=self.enqueue()
        self.assertEqual(first,self.enqueue())
        self.assertEqual(first['task_id'],self.enqueue('different','agency')['task_id'])
        with self.assertRaises(QueueError):self.enqueue('e','different')
    def test_fencing_and_reclaim(self):
        self.enqueue()
        first=self.claim()
        with self.assertRaises(QueueError):self.complete(first,agent='b')
        self.clock[0]+=30
        with self.assertRaises(QueueError):self.complete(first)
        second=self.claim('b','c2')
        self.assertEqual(first['task_id'],second['task_id'])
        self.assertNotEqual(first['lease_token'],second['lease_token'])
        with self.assertRaises(QueueError):self.complete(first)
        self.assertEqual('completed',self.complete(second,agent='b')['status'])
    def test_complete_idempotency_duplicates_and_conflict(self):
        self.enqueue()
        c=self.claim()
        self.assertEqual('already_claimed',self.claim()['status'])
        one=self.complete(c)
        self.assertEqual(one,self.complete(c))
        self.assertEqual(one,self.complete(c,'new'))
        with self.assertRaises(QueueError):self.complete(c,'newer',items=[])
        self.enqueue('e2','new query')
        c2=self.claim(agent='b',key='c2')
        two=self.complete(c2,'d2',agent='b',items=[self.evidence(),{**self.evidence(),'status':'hold'}])
        self.assertEqual(two['new_evidence'],1)
        self.assertEqual(self.queue.status()['evidence_rows'],2)
        self.assertEqual(self.queue.status()['provisional_name_city_groups'],1)
        page=self.queue.evidence_page({'after':'','limit':1})
        self.assertEqual(1,len(page['rows']))
        self.assertIsNotNone(page['next_after'])
    def test_invalid_inputs(self):
        for url in ['file:///etc/passwd','https://127.0.0.1/a','https://a.local/a','https://u:p@domain.com','https://domain.com/a?token=secret','https://[::1]/','https://domain.com:8080/','https://localhost/','https://evil.com\\@local.com']:
            with self.subTest(url=url),self.assertRaises(QueueError):safe_url(url)
        self.enqueue()
        c=self.claim()
        with self.assertRaises(QueueError):self.complete(c,items=[{**self.evidence(),'status':'qualified'}])
        self.assertEqual({'leased':1},self.queue.status()['queue'])
