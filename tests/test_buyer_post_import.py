"""Entirely synthetic public URL fixtures; no external post is requested."""
import copy
from datetime import date, timedelta
import json
import subprocess
import sys
import tempfile
import threading
import unittest
from urllib.request import Request, urlopen, ProxyHandler, build_opener
from pathlib import Path
from unittest.mock import patch

from clientradar.buyer_post_import import preview_post
from clientradar.campaigns3 import Campaigns, clean_record
from clientradar.server3 import make_server

NOW = date(2026, 12, 27)
BASE = dict(
    source='x', url='https://x.com/examplebuyer/status/1234567890123456789',
    direct_status='public_original', source_permission_attested=True,
    nonpersonal_excerpt_attested=True, first_person_original_attested=True,
    published_date='2026-12-26', checked_date='2026-12-27',
    excerpt='We need to build a website for our shop in Baghdad. Looking for a freelance project with fixed-price deliverables.',
    publisher_role='buyer', target_country='IQ', service='website',
    market_scope='country', market_country='IQ', availability='open',
)

def review(**changes): return preview_post({**BASE, **changes}, today=NOW)

class BuyerPostTests(unittest.TestCase):
    def test_preview_exact_evidence_native_shape_no_authority(self):
        with patch('socket.create_connection', side_effect=AssertionError('no network')):
            out=review()
        self.assertEqual('preview_ready', out['status'])
        self.assertEqual('buyer_request_review_only', out['classification'])
        self.assertEqual([out['record']],out['records'])
        self.assertFalse(out['mutated']); self.assertFalse(out['sent'])
        r=out['record']
        self.assertEqual(BASE['url'],r['url']);self.assertEqual(BASE['excerpt'], r['excerpt'])
        self.assertEqual(BASE['published_date'],r['published_at'])
        self.assertFalse(r['original_verified']);self.assertFalse(r['identity_verified'])
        self.assertFalse(r['geography_verified']);self.assertNotIn('eligible_from_iq',r)
        self.assertEqual('unknown',r['availability'])
        self.assertEqual('unknown',r['contact_permission'])
        self.assertEqual(r,clean_record(r))

    def test_linkedin_exact_post_and_host_alias(self):
        a=review(source='linkedin',url='https://www.linkedin.com/posts/synthetic-buyer_activity-12345678901234567-SYNTH/')
        b=review(source='linkedin',url='https://linkedin.com/feed/update/urn:li:activity:12345678901234567')
        self.assertEqual('preview_ready',a['status'])
        self.assertEqual(a['record']['source_id'], b['record']['source_id'])
        self.assertNotEqual(a['record']['url'],b['record']['url'])
        c=review(url='https://twitter.com/examplebuyer/status/1234567890123456789')
        self.assertEqual(review()['record']['source_id'],c['record']['source_id'])

    def test_bad_original_links_and_permissions(self):
        urls=[
            'https://evil.example.org/posts/test_activity-1234567890-a',
            'https://x.com.evil.example.org/examplebuyer/status/1234567890123456789',
            'https://x.com/examplebuyer/status/1234567890123456789?token=x',
            'https://x.com/examplebuyer/status/1234567890123456789#secret',
            'http://x.com/examplebuyer/status/1234567890123456789',
            'https://user:pw@x.com/examplebuyer/status/1234567890123456789',
            'https://x.com/examplebuyer/status/%31',
            'https://x.com:443/examplebuyer/status/1234567890123456789',
            'https://x.com/examplebuyer',
            'https://linkedin.com/jobs/view/1234567890',
            'https://www.linkedin.com/posts/person',
            'https://www.linkedin.com/posts/x_activity-1234567890_activity-1234567891-Z',
        ]
        for u in urls:
            with self.subTest(url=u):
                o=review(source='linkedin' if 'linkedin' in u else 'x',url=u)
                self.assertEqual('held',o['status']); self.assertEqual([],o['records'])
        for fields in [
            {'direct_status':'unavailable'},
            {'source_permission_attested':False},
            {'nonpersonal_excerpt_attested':False},
            {'first_person_original_attested':False},
            {'contact_email':'private@example.invalid'},
        ]:
            o=review(**fields);self.assertEqual('held',o['status']);self.assertEqual([],o['records'])
            self.assertNotIn(BASE['excerpt'],json.dumps(o))

    def test_reject_private_and_unsafe_excerpt(self):
        for ending in [' Contact @private', ' Mail test@example.invalid',
                       ' Phone +964 770 123 4567', ' See https://example.invalid', ' <tag>',
                       '\u200b', '   extra', ' URL www.example.invalid']:
            o=review(excerpt=BASE['excerpt']+ending)
            self.assertEqual('held',o['status']);self.assertEqual([],o['records'])

    def test_distinguish_employment_seller_procurement_closed_stale(self):
        samples=[
          (dict(excerpt='We are hiring a full-time website developer for our Baghdad team.',publisher_role='employer'),'employment'),
          (dict(excerpt='I offer website development services in Baghdad. Hire me for your project.',publisher_role='seller'),'vendor_or_job_seeker'),
          (dict(excerpt='We need a website tender in Baghdad. Request for proposals for a website.',publisher_role='procurer'),'procurement'),
          (dict(published_date='2026-10-01'),'stale'),
          (dict(availability='closed'),'closed'),
        ]
        for changes, expected in samples:
            o=review(**changes);self.assertEqual('excluded',o['status']);self.assertEqual(expected,o['classification']);self.assertEqual([],o['records'])

    def test_uncertain_and_wrong_service_never_import(self):
        for fields in [
            {'excerpt':'My friend needs to build a website for our Baghdad shop. Looking for a freelance project.'},
            {'excerpt':'Looking for a freelance project to build a website for our Baghdad shop.'},
            {'excerpt':'We do not need a website for our Baghdad shop. No website redesign project.'},
            {'service':'mobile_app'},
            {'published_date':'2028-01-01'},
            {'checked_date':'2026-12-20'},
            {'publisher_role':'unknown'},
            {'market_country':['IQ']},
            {'market_scope':'unknown','market_country':None},
        ]:
            o=review(**fields);self.assertEqual('held',o['status']);self.assertEqual([],o['records'])

    def test_market_scope_and_remote_restrictions(self):
        mismatch=review(target_country='AE')
        self.assertEqual('out_of_market',mismatch['classification'])
        remote=review(excerpt='We need a fixed-price project to build a website for our shop. Remote worldwide freelancers welcome.',
                      market_scope='remote_worldwide',market_country=None)
        self.assertEqual('preview_ready',remote['status'])
        self.assertEqual('worldwide',remote['record']['remote_scope'])
        self.assertFalse(remote['record']['geography_verified'])
        self.assertNotIn('eligible_from_iq',remote['record'])
        limited=review(excerpt='We need a fixed-price project to build a website for our shop. Remote contractors in Iraq and UAE.',
                       market_scope='remote_countries',market_country=None,remote_countries=['IQ','AE'])
        self.assertEqual('preview_ready',limited['status'])
        self.assertEqual(['IQ','AE'],limited['record']['work_location_countries'])
        out=review(excerpt='We need to build a website for our shop. Remote worldwide except Iraq. Fixed-price project.',
                    market_scope='remote_worldwide',market_country=None)
        self.assertEqual('held',out['status'])

    def test_adversarial_context_and_contact_fail_closed(self):
        examples=[
            'We need a website built in Dubai, not Baghdad. Looking for a fixed-price project.',
            'We need a website built in Dubai and Baghdad. Looking for a fixed-price project.',
            BASE['excerpt']+' This is an old project that has been closed.',
            BASE['excerpt']+' Website completed yesterday.',
            BASE['excerpt']+' For a friend in Iraq.',
            BASE['excerpt']+' Fictional example for class.',
            BASE['excerpt']+' Broker request by another client.',
            BASE['excerpt']+' Project by John Smith, contact at john dot smith at example dot org.',
            BASE['excerpt']+' john dot smith at example dot org',
            BASE['excerpt']+' رقم التواصل صفر سبعة سبعة واحد اثنين ثلاثة أربعة خمسة ستة.',
            'نحتاج مستقل لتنفيذ مشروع تطوير موقع إلكتروني لمتجرنا في دبي وليس بغداد بسعر ثابت.',
            'نحتاج مستقل لتنفيذ مشروع تطوير موقع إلكتروني لمتجرنا في بغداد بسعر ثابت. تم التنفيذ.',
            'نحتاج مستقل لتنفيذ مشروع تطوير موقع إلكتروني لمتجرنا في بغداد بسعر ثابت. لصديق.',
        ]
        for excerpt in examples:
            with self.subTest(excerpt=excerpt):
                o=review(excerpt=excerpt)
                self.assertIn(o['status'], ('held','excluded'))
                self.assertEqual([],o['records'])
                self.assertNotIn(excerpt,json.dumps(o))
        for excerpt,scope,remote in [
            ('We need a website built for our shop. Remote worldwide but only UAE. Fixed-price project.', 'remote_worldwide',None),
            ('We need a website built for our shop. Remote contractors Iraq and UAE and Qatar. Fixed-price project.', 'remote_countries',['IQ','AE']),
        ]:
            o=review(excerpt=excerpt,market_scope=scope,market_country=None,remote_countries=remote)
            self.assertEqual('held',o['status'])
            self.assertEqual([],o['records'])

    def test_arabic_buyer_without_auto_qualification(self):
        o=review(excerpt='نحتاج مستقل لتنفيذ مشروع تطوير موقع إلكتروني لمتجرنا في بغداد بسعر ثابت.')
        self.assertEqual('preview_ready',o['status']);self.assertFalse(o['record']['geography_verified'])

    def test_native_campaign_storage_and_local_http_preview(self):
        live=date.today();row={**BASE,'published_date':live.isoformat(),'checked_date':live.isoformat()}
        out=preview_post(row,today=live);self.assertEqual('preview_ready',out['status'])
        with tempfile.TemporaryDirectory(prefix='buyer-post-synthetic-') as root:
            p=Path(root)/'data';store=Campaigns(p/'clientradar3.sqlite3',imports=Path(root)/'imports')
            cid=store.create({'query':'Synthetic buyer post','kind':'project','provider':'manual','country':'IQ','service':'website','language':'en'})['id']
            # Native Python import and duplicate behavior.
            self.assertEqual({'inserted':1},store.import_records({'id':cid,'records':out['records']})['counts'])
            self.assertEqual({'unchanged':1},store.import_records({'id':cid,'records':out['records']})['counts'])
            with make_server(0,store=store) as http:
                th=threading.Thread(target=http.serve_forever,daemon=True);th.start()
                opener=build_opener(ProxyHandler({}))
                try:
                    def req(route, body=None):
                        u=f'http://127.0.0.1:{http.server_port}/api/v3/{route}'
                        req=Request(u,None if body is None else json.dumps(body).encode(),headers={'Content-Type':'application/json'})
                        with opener.open(req,timeout=5) as response:return json.load(response)
                    self.assertEqual({'unchanged':1},req('import',{'id':cid,'records':out['records']})['counts'])
                    cards=[c for c in req('state')['cards'] if c['campaign_id']==cid]
                    self.assertEqual(1,len(cards));card=cards[0]
                    self.assertEqual('unknown',card['contact_permission'])
                    self.assertEqual('review',card['assessment']['eligibility'])
                    self.assertEqual('new',card['stage']);self.assertFalse(card['draft'])
                finally:
                    http.shutdown();th.join(3)

    def test_cli_dispatch_and_invalid_input_no_echo(self):
        now=date.today().isoformat();data={**BASE,'published_date':now,'checked_date':now}
        p=subprocess.run([sys.executable,'-m','clientradar','social-buyer-preview'],
                         input=json.dumps(data).encode(),capture_output=True,timeout=5)
        self.assertEqual(0,p.returncode,p.stderr)
        self.assertEqual('preview_ready',json.loads(p.stdout)['status'])
        bad=subprocess.run([sys.executable,'-m','clientradar.buyer_post_import'],
                           input=b'{"source":"PRIVATE","source":"x"}',capture_output=True,timeout=5)
        self.assertEqual(2,bad.returncode);self.assertNotIn(b'PRIVATE',bad.stderr+bad.stdout)

if __name__ == '__main__':unittest.main()
