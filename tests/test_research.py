from datetime import date
import json
import unittest

from clientradar.research import (audit_public_site, buyer_fit, categories, crm_plan, local_draft,
                                  research_fit, run_workbench, stable_identity)
from test_portable import request

DAY=date(2026,12,22)
HTML='<html lang="ar"><head><title>Fixture brand</title></head><body><h1>Business Example</h1></body></html>'


def snapshot(**kw):
    return {'url':'https://synthetic.wixsite.com/brand','status_code':200,
            'checked_date':DAY.isoformat(),'public_snapshot':True,'html':HTML} | kw


def company(**kw):
    return {'mode':'business','name':'Fictional Co','provider':'osm','source_id':'node/123',
            'verified_country':'IQ','website_ownership_verified':True,'website_url':'https://fixture.example.com/path',
            'source_url':'https://openstreetmap.org/node/123','checked_date':DAY.isoformat(),
            'human_reviewed':True,'public_business_verified':True,'suppression_verified_clear':True} | kw


class SiteResearch(unittest.TestCase):
    def test_absence_blocking_and_errors_never_mean_no_website(self):
        cases=({},snapshot(status_code=403),snapshot(status_code=404),snapshot(blocked=True),snapshot(html=''),
               snapshot(html='<html><title>Just a moment</title><body>Stub</body></html>'),
               snapshot(html='<html><title>Test</title><meta http-equiv="refresh"><body>Stub</body></html>'),
               snapshot(checked_date='2026-12-25'),snapshot(checked_date='2026-11-01'),
               snapshot(url='https://username:password@example.com/'))
        for row in cases:
            with self.subTest(row=row):
                out=audit_public_site(row,today=DAY)
                self.assertEqual(out['website_status'],'unknown')
                self.assertEqual(out['qualification'],'not_evaluated')

    def test_observed_hosted_brand_and_limited_gaps(self):
        out=audit_public_site(snapshot(),today=DAY)
        self.assertEqual(out['result'],'observed_page')
        self.assertEqual(out['signals']['h1_count'],1)
        self.assertNotIn('Fixture brand',json.dumps(out))
        lead={'sector':'زێڕنگەری','provider':'osm','source_id':'node/123','verified_country':'IQ',
              'website_ownership_verified':True,'website_url':'https://synthetic.wixsite.com/brand',
              'website_verified_date':DAY.isoformat()}
        fit=research_fit(lead,out,today=DAY)
        self.assertEqual(fit['category']['matches'],['jewelry'])
        self.assertEqual(fit['next_checks'],[])
        self.assertIn('meta_description_not_seen_on_sampled_page',fit['observed_gaps'])
        self.assertEqual(audit_public_site(snapshot(url='https://linktr.ee/example'),today=DAY)['result'],'social_pointer')

    def test_directory_and_bio_hub_are_pointers(self):
        for url in ('https://www.google.com/maps/place/example','https://www.google.co.uk/maps',
                    'https://maps.app.goo.gl/example','https://bio.site/store','https://www.bing.com/maps',
                    'https://goo.gl/maps/example','https://www.google.com/%6daps/example','https://www.yelp.com/biz/example'):
            with self.subTest(url=url):
                result=audit_public_site(snapshot(url=url),today=DAY)
                self.assertEqual(result['result'],'social_pointer')
                self.assertEqual(result['website_status'],'unknown')
        self.assertEqual(audit_public_site(snapshot(url='https://synthetic.wixsite.com/brand'),today=DAY)['result'],
                         'observed_page')

    def test_unrelated_and_stale_pages_do_not_attribute_gaps(self):
        original={'sector':'retail','provider':'osm','source_id':'node/123','verified_country':'IQ',
                  'website_ownership_verified':True,'website_url':'https://synthetic.wixsite.com/brand',
                  'website_verified_date':DAY.isoformat()}
        examples=[
            (original,snapshot(url='https://unrelated.example.org/')),
            (original,snapshot(url='https://synthetic.wixsite.com/brand-new')),
            (original,snapshot(url='https://synthetic.wixsite.com/brand/../other')),
            (original,snapshot(url='https://synthetic.wixsite.com/brand?shop=other')),
            (dict(original,website_verified_date='2026-11-01'),snapshot()),
        ]
        for lead,data in examples:
            with self.subTest(lead=lead,data=data):
                observed=audit_public_site(data,today=DAY)
                self.assertEqual(observed['result'],'observed_page')
                fit=research_fit(lead,observed,today=DAY)
                self.assertEqual(fit['source_binding'],'unlinked')
                self.assertEqual(fit['observed_gaps'],[])
                self.assertIn('bind_sampled_page_to_current_verified_business_identity',fit['next_checks'])
        child=audit_public_site(snapshot(url='https://synthetic.wixsite.com/brand/about'),today=DAY)
        self.assertEqual(research_fit(original,child,today=DAY)['source_binding'],'verified')

    def test_verified_root_url_binds_its_root_and_clean_child(self):
        lead={'provider':'osm','source_id':'node/123','verified_country':'IQ','sector':'retail',
              'website_ownership_verified':True,'website_url':'https://fixture.example.org/',
              'website_verified_date':DAY.isoformat()}
        for url in ('https://fixture.example.org/','https://fixture.example.org/about'):
            audit=audit_public_site(snapshot(url=url),today=DAY)
            self.assertEqual(research_fit(lead,audit,today=DAY)['source_binding'],'verified')

    def test_explicit_link_requires_exact_current_namespaced_identity(self):
        linked={'identity_verified':True,'provider':'osm','source_id':'node/123',
                'source_url':'https://synthetic.wixsite.com/brand','checked_date':DAY.isoformat()}
        lead={'sector':'retail','provider':'osm','source_id':'node/123','verified_country':'IQ'}
        linked_audit=audit_public_site(snapshot(verified_link=linked),today=DAY)
        self.assertEqual(research_fit(lead,linked_audit,today=DAY)['source_binding'],'verified')
        self.assertEqual(research_fit(dict(lead,source_id='node/777'),linked_audit,today=DAY)['source_binding'],'unlinked')
        stale=audit_public_site(snapshot(verified_link=dict(linked,checked_date='2026-11-01')),today=DAY)
        self.assertEqual(research_fit(lead,stale,today=DAY)['source_binding'],'unlinked')
        mismatched=audit_public_site(snapshot(verified_link=dict(linked,source_url='https://example.org/')),today=DAY)
        self.assertEqual(research_fit(lead,mismatched,today=DAY)['source_binding'],'unlinked')

    def test_categories_and_identity_do_not_assume_ascii_or_name_merges(self):
        self.assertEqual(categories('وكالة إعلانات')['matches'],['marketing'])
        self.assertEqual(categories('چێشتخانە')['matches'],['restaurant'])
        self.assertEqual(categories('صيانة سيارات')['status'],'review')
        self.assertNotEqual(stable_identity('osm','node/123'),stable_identity('overture','node/123'))
        self.assertIsNone(stable_identity('osm','unnamespaced'))
        self.assertIsNone(stable_identity('reviewed_manual','https://other.example/path'))

class Intent(unittest.TestCase):
    def test_buyer_and_seller_separated_in_arabic_sorani_english(self):
        yes=[
            'أحتاج مستقل لتنفيذ مشروع موقع إلكتروني لمتجري',
            'پێویستمان بە فریلانسەر بۆ دروستکردنی ماڵپەڕ بۆ پڕۆژەکەمان',
            'Looking for a freelancer to build a website for our project.',
        ]
        no=[
            'أبحث عن عمل، أنا مصمم مستقل، أقدم خدمات تصميم موقع إلكتروني.',
            'گەڕان بۆ کار؛ خزمەتگوزارییەکانم دروستکردنی ماڵپەڕ بۆ پڕۆژە.',
            'Hire me for your next freelance website project.',
        ]
        for quote in yes:
            with self.subTest(quote=quote):
                r=buyer_fit(request(excerpt=quote),'website',today=DAY)
                self.assertEqual(r['status'],'evidence_ready',r)
                self.assertGreaterEqual(r['score'],60)
        for quote in no:
            with self.subTest(quote=quote):
                self.assertIsNone(buyer_fit(request(excerpt=quote),'website',today=DAY)['score'])
        for kw in ({'excerpt':'مطلوب مستقل'}, {'excerpt':'Looking for a full-time frontend developer'},
                   {'verified_country':'US'}, {'published_date':'2026-12-30'}, {'evidence':'index_pointer'}):
            with self.subTest(kw=kw):
                self.assertIsNone(buyer_fit(request(**kw),'website',today=DAY)['score'])

    def test_multilingual_negated_service_is_never_scored_or_drafted(self):
        examples=[
            'Looking for a freelancer to build a mobile app. We do not need a website. Fixed-price project.',
            'نحتاج مستقل لتنفيذ مشروع تطبيق موبايل لمتجرنا. لا نحتاج إلى موقع إلكتروني.',
            'پێویستمان بە فریلانسەر بۆ دروستکردنی ئەپڵیکەیشنی مۆبایل بۆ پڕۆژەکەمان. پێویستمان بە ماڵپەڕ نییە.',
            'Looking for a freelancer to build a mobile app for our website. Fixed-price project.',
            'Looking for a freelancer to build a website. A website is not needed. Fixed-price project.',
        ]
        for quote in examples:
            with self.subTest(quote=quote):
                data=request(excerpt=quote,suppression_verified_clear=True,suppression_status='clear')
                r=buyer_fit(data,'website',today=DAY)
                self.assertEqual(r['status'],'needs_review',r)
                self.assertIsNone(r['score'])
                self.assertEqual(local_draft(data,'website',confirmed=True,today=DAY)['status'],'held')
        english=request(excerpt=examples[0])
        self.assertGreaterEqual(buyer_fit(english,'mobile_app',today=DAY)['score'],60)

    def test_suppression_state_unknown_unavailable_conflict_and_negated_boolean_hold(self):
        valid=request(suppression_verified_clear=True,
                      excerpt='Looking for a freelancer to build a website. Fixed-price project.')
        self.assertEqual(local_draft(valid,'website',confirmed=True,today=DAY)['status'],'local_draft_only')
        explicit=valid | {'suppression_status':' CLEAR '}
        self.assertEqual(local_draft(explicit,'website',confirmed=True,today=DAY)['status'],'local_draft_only')
        for status in ('BLOCKED','do_not_contact','unknown','unavailable','','opted_out',None,False):
            with self.subTest(status=status):
                row=valid | {'suppression_status':status}
                self.assertEqual(local_draft(row,'website',confirmed=True,today=DAY)['status'],'held')
                self.assertEqual(crm_plan([company(suppression_status=status)],today=DAY)['companies'],[])
        self.assertEqual(local_draft(explicit | {'suppression_verified_clear':False},'website',confirmed=True,today=DAY)['status'],'held')
        self.assertEqual(crm_plan([company(suppression_verified_clear=False,suppression_status='clear')],today=DAY)['companies'],[])

    def test_no_assumed_currency_or_conversion(self):
        fixture='Looking for a freelancer to build a website; project budget '
        base={'budget_verified':True,'budget_currency':'IQD'}
        unknown=buyer_fit(request(excerpt=fixture+'35,000',**base),'website',today=DAY)
        mismatch=buyer_fit(request(excerpt=fixture+'35,000 USD',**base),'website',today=DAY)
        verified=buyer_fit(request(excerpt=fixture+'35,000 IQD',**base),'website',today=DAY)
        self.assertIsNone(unknown['budget_currency'])
        self.assertIsNone(mismatch['budget_currency'])
        self.assertEqual(verified['budget_currency'],'IQD')
        self.assertEqual(verified['score']-unknown['score'],20)

    def test_draft_holds_unconfirmed_suppressed_and_irrelevant(self):
        valid=request(suppression_verified_clear=True,excerpt='Looking for a freelancer to build a website. Budget fixed-price.')
        self.assertEqual(local_draft(valid,'website',today=DAY)['status'],'held')
        self.assertEqual(local_draft(valid,'erp',confirmed=True,today=DAY)['status'],'held')
        blocked=valid | {'suppression_status':'blocked'}
        self.assertEqual(local_draft(blocked,'website',confirmed=True,today=DAY)['status'],'held')
        result=local_draft(valid,'website',confirmed=True,today=DAY)
        self.assertEqual(result['status'],'local_draft_only')
        self.assertFalse(result['sent'])
        self.assertIn('الموقع الإلكتروني',result['draft'])

class WorkspaceBridge(unittest.TestCase):
    def test_crm_mapping_omits_private_data_and_unknown_domains(self):
        r=crm_plan([company(email='private@example.com',draft='private notes',website_ownership_verified=False)],today=DAY)
        self.assertEqual(r['companies'][0]['company'],{'name':'Fictional Co'})
        self.assertNotIn('private',json.dumps(r))
        self.assertFalse(r['mutated'])

    def test_crm_dedupe_and_suppression_conflict_fail_closed(self):
        c=company()
        same=crm_plan([c,c.copy()],today=DAY)
        self.assertEqual(len(same['companies']),1)
        self.assertEqual(same['companies'][0]['company']['domainName']['primaryLinkUrl'],'https://fixture.example.com')
        for second in (dict(c,suppression_verified_clear=False),dict(c,suppression_status='blocked'),
                       dict(c,name='Conflicting name'),dict(c,source_id='node/456')):
            with self.subTest(second=second):
                self.assertEqual(crm_plan([c,second],today=DAY)['companies'],[])
        self.assertEqual(crm_plan([dict(c,checked_date='2026-11-01')],today=DAY)['companies'],[])

    def test_held_or_incomplete_second_identity_blocks_shared_verified_domain(self):
        a=company()
        for b in (company(source_id='node/456',suppression_status='BLOCKED'),
                  company(source_id='node/456',suppression_status='unavailable'),
                  company(source_id='node/456',human_reviewed=False),
                  company(source_id='node/456',identity_conflict=True)):
            with self.subTest(second=b):
                r=crm_plan([a,b],today=DAY)
                self.assertEqual(r['companies'],[])
                self.assertIn('canonical_identity_or_domain_collision',[e['reason'] for e in r['skipped']])
                self.assertEqual(crm_plan([b,a],today=DAY)['companies'],[])
        other=company(source_id='node/456',website_url='https://other.example.org/',suppression_status='BLOCKED')
        self.assertEqual(len(crm_plan([a,other],today=DAY)['companies']),1)

    def test_unified_facade_limits_operations(self):
        self.assertEqual(len(run_workbench('catalog',{})),5)
        for action,inputs in [('send',{}),('schedule',{}),('crm_preview',{'url':'https://target.example'}),
                              ('site_fit',{'method':'POST'})]:
            with self.assertRaises(ValueError):run_workbench(action,inputs)
        r=run_workbench('site_fit',{'lead':{'sector':'retail'},'snapshot':{}})
        self.assertEqual(r['audit']['website_status'],'unknown')
