from dataclasses import replace
from datetime import date
import csv
import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from clientradar.discovery import COUNTRIES, plan, plan_page, find_pointers, find_pointers_page, review_opportunity, source_match
from clientradar.poi import import_places, FIELDS
from clientradar.registry import catalog

DAY = date(2026, 12, 22)


def request(**kw):
    return dict({'mode': 'buyer_project', 'source': 'reddit',
                 'url': 'https://reddit.com/r/forhire/comments/e3s1/fixture/',
                 'evidence': 'manual_public_native', 'verified_role': 'buyer',
                 'excerpt': 'Looking for a freelance web developer to build a website. Project budget confirmed.',
                 'published_date': '2026-12-20', 'checked_date': DAY.isoformat(), 'availability': 'open',
                 'target_country': 'IQ', 'verified_country': 'IQ', 'eligible_countries': ['IQ']}, **kw)


class Plans(unittest.TestCase):
    def test_languages_market_and_vertical(self):
        result = plan('business', ('IQ',), city='Erbil', sector='restaurant')
        self.assertEqual(len(result), 3)
        self.assertEqual(len(plan('business', ('IQ', 'QA'))), 6)
        self.assertIn('مطعم', result[0].query)
        self.assertIn('هەولێر', result[1].query)
        self.assertIn('restaurant', result[2].query)
        self.assertEqual(plan('business', sector='Swimming coaches')[0].sector, 'Swimming coaches')

    def test_scope_bounds(self):
        for kw in ({'countries': ('US',)}, {'languages': ('tr',)}, {'city': '7201234567'},
                   {'sector': 'client@example.org'}, {'countries': ('QA',), 'city': 'Baghdad'}, {'city': 'Iraq site:bad.com'}, {'max_plans': 0}):
            with self.subTest(kw=kw), self.assertRaises(ValueError):
                plan('business', **kw)
        with self.assertRaises(ValueError):
            plan('tender', sources=('reddit',))
        self.assertEqual(len(plan('buyer_project', max_plans=2)), 2)

    def test_index_only_and_bounded(self):
        calls = []
        def fixture(query, *, limit, provider):
            calls.append((query, limit, provider))
            return [
                {'provider': 'agent_reach', 'url': 'https://x.com/name/status/123?track=1', 'excerpt': 'Never persisted'},
                {'provider': 'agent_reach', 'url': 'https://x.com/name/status/123'},
                {'provider': 'agent_reach', 'url': 'https://x.com/freelancer'},
                {'provider': 'other', 'url': 'https://x.com/name/status/321'},
                {'provider': 'agent_reach', 'url': 'https://x.com.evil.com/name/status/421'},
            ]
        q = plan('buyer_project', sources=('x',))
        items = find_pointers(q, fixture)
        self.assertEqual(len(calls), 1)
        self.assertEqual(items, [{'mode': 'buyer_project', 'source': 'x', 'country_hint': 'IQ',
                                 'url': 'https://x.com/name/status/123', 'evidence': 'index_pointer',
                                 'transient_only': True, 'status': 'needs_review'}])
        with self.assertRaises(ValueError):
            find_pointers([replace(q[0], query='arbitrary external request')], fixture)

    def test_balanced_pagination_full_coverage(self):
        options = {'countries':tuple(COUNTRIES), 'languages':('ar','ckb','en'), 'max_plans':7}
        first = plan_page('buyer_project', **options)
        self.assertEqual({q.country for q in first['queries']}, set(COUNTRIES))
        self.assertEqual({q.language for q in first['queries']}, {'ar','ckb','en'})
        self.assertGreaterEqual(len({q.source for q in first['queries']}), 5)
        self.assertEqual(first['remaining'], first['total'] - 7)
        page, combined = first, list(first['queries'])
        while page['next_cursor'] is not None:
            page = plan_page('buyer_project', **options, cursor=page['next_cursor'])
            combined.extend(page['queries'])
        self.assertEqual(len(set(combined)), first['total'])
        self.assertEqual(len(combined), first['total'])
        self.assertEqual(page['remaining'], 0)
        self.assertTrue(any(q.source == 'kaasb' for q in combined))
        self.assertFalse(any(q.country != 'IQ' for q in combined if q.source == 'kaasb'))

    def test_single_call_resume_visits_x_then_reddit(self):
        calls = []
        def provider(query, *, limit, provider):
            calls.append((query, limit, provider))
            return []
        queries = plan('buyer_project', sources=('x','reddit'))
        first = find_pointers_page(queries, provider)
        second = find_pointers_page(queries, provider, cursor=first['next_cursor'])
        self.assertEqual([first['attempted_source'], second['attempted_source']], ['x','reddit'])
        self.assertEqual(len(calls), 2)
        self.assertTrue(calls[0][0].startswith('site:x.com '))
        self.assertTrue(calls[1][0].startswith('site:reddit.com '))
        self.assertEqual(second['remaining'], len(queries)-2)
        with self.assertRaises(ValueError):
            find_pointers(queries, provider, max_calls=2)
        def provider_rate_limit(*_, **__):
            raise RuntimeError('provider asked to back off')
        with self.assertRaisesRegex(RuntimeError, 'back off'):
            find_pointers_page(queries, provider_rate_limit, cursor=1)
        self.assertEqual(len(calls), 2)

    def test_canonical_context(self):
        self.assertEqual(source_match('x', 'https://x.com/name/status/123/photo/1'), '')
        self.assertEqual(source_match('reddit', 'https://reddit.com/user/a'), '')
        self.assertEqual(source_match('reddit', 'https://reddit.com@evil.com/r/a/comments/44'), '')
        self.assertEqual(source_match('kaasb', 'https://kaasb.com/en/services/gig'), '')
        self.assertEqual(source_match('kaasb', 'https://kaasb.com/en/jobs'), '')
        self.assertTrue(source_match('kaasb', 'https://kaasb.com/en/jobs/00000000-0000-0000-0000-000000000000'))

    def test_catalog_distinguishes_reference_from_readers(self):
        modes = {x['id']: x['status'] for x in catalog()}
        self.assertEqual(modes['google_maps_scraper'], 'reference_only')
        self.assertEqual(modes['overture'], 'implemented_local')
        self.assertTrue(modes['xdk'].startswith('off'))
        self.assertTrue(modes['praw'].startswith('off'))


class Review(unittest.TestCase):
    def review(self, **kw):
        return review_opportunity(request(**kw), today=DAY)

    def test_human_evidence_ready_not_qualification(self):
        r = self.review()
        self.assertEqual(r['status'], 'evidence_ready')
        self.assertEqual(r['qualification'], 'not_evaluated')

    def test_unverified_index_keeps_pending_even_with_attestation_fields(self):
        r = self.review(evidence='index_pointer')
        self.assertEqual(r['status'], 'needs_review')
        self.assertIn('verified_original_public_post_required', r['reasons'])

    def test_seller_employment_and_tender_not_buyer(self):
        for changes in ({'verified_role': 'seller'}, {'excerpt': 'I offer website design. Hire me.'},
                        {'excerpt': 'Looking for full-time frontend developer. Project budget. Join our team.'},
                        {'excerpt': 'Looking for offers: tender for a project.'}):
            with self.subTest(changes=changes):
                self.assertEqual(self.review(**changes)['status'], 'excluded')

    def test_date_and_region_fail_closed(self):
        self.assertEqual(self.review(published_date='2027-01-08')['status'], 'needs_review')
        self.assertEqual(self.review(published_date='2026-01-08')['status'], 'excluded')
        self.assertEqual(self.review(checked_date='2026-12-18')['status'], 'needs_review')
        self.assertEqual(self.review(verified_country='AE')['status'], 'excluded')
        self.assertEqual(self.review(eligible_countries=['AE'])['status'], 'excluded')
        self.assertEqual(self.review(eligible_countries=['WORLDWIDE'])['status'], 'needs_review')
        self.assertEqual(self.review(eligible_countries=[])['status'], 'needs_review')
        self.assertEqual(self.review(deadline_date=DAY.isoformat())['status'], 'needs_review')
        self.assertEqual(self.review(deadline_date='2026-12-21')['status'], 'excluded')

    def test_employment_market_work_location_and_applicant_separated(self):
        job = dict(mode='employment', source='himalayas', verified_role='employer',
                   url='https://himalayas.app/companies/fictional/jobs/engineer',
                   excerpt='Full-time frontend developer. Join our team.')
        checks = [
            ({}, 'needs_review', 'work_geography_unverified'),
            ({'work_arrangement':'onsite','work_countries':['US']}, 'excluded', 'employment_market_not_served'),
            ({'work_arrangement':'onsite','work_countries':['IQ'],'target_country':None},
             'needs_review','searched_employment_market_unverified'),
            ({'work_arrangement':'hybrid','work_countries':['IQ'],'eligible_countries':['US']},
             'excluded','applicant_country_not_eligible'),
            ({'work_arrangement':'onsite','work_countries':['IQ'],'remote_scope':'worldwide'},
             'needs_review','contradictory_remote_geography'),
            ({'work_arrangement':'remote','remote_scope':'countries','work_countries':['AE'],'target_country':'AE'},
             'excluded','remote_applicant_work_location_not_served'),
            ({'work_arrangement':'remote','remote_scope':'countries','work_countries':['IQ','AE'],'target_country':'AE'},
             'evidence_ready',None),
            ({'work_arrangement':'remote','remote_scope':'worldwide','work_countries':['US']},
             'needs_review','contradictory_remote_geography'),
            ({'work_arrangement':'remote','remote_scope':'worldwide','eligible_countries':None},
             'needs_review','applicant_country_eligibility_unverified'),
            ({'work_arrangement':'remote','remote_scope':'worldwide'}, 'evidence_ready',None),
        ]
        for patch, status, code in checks:
            with self.subTest(patch=patch):
                result = self.review(**(job | patch))
                self.assertEqual(result['status'], status)
                if code:
                    self.assertIn(code, result['reasons'])

    def test_fulltime_agency_is_industry_not_employment(self):
        quote = 'Looking for a freelancer to build a fixed-price website for our full-time employment agency.'
        self.assertEqual(self.review(excerpt=quote)['status'],'evidence_ready')
        result = self.review(excerpt=quote+' Also join our team in a permanent position.')
        self.assertEqual(result['status'],'needs_review')
        self.assertIn('conflicting_project_and_hiring_or_tender_signals', result['reasons'])

    def test_malformed_and_contradictory_deadline_stay_pending(self):
        for bad in ('2026-02-30', '', 'next week', ['2026-12-30']):
            with self.subTest(bad=bad):
                item = self.review(deadline_date=bad)
                self.assertEqual(item['status'],'needs_review')
                self.assertIn('invalid_explicit_deadline_date',item['reasons'])
        item = self.review(deadline_date='2026-12-19')
        self.assertEqual(item['status'],'needs_review')
        self.assertIn('deadline_before_publication',item['reasons'])

    def test_kaasb_open_badge_not_sufficient(self):
        values = {'source':'kaasb', 'url':'https://kaasb.com/jobs/00000000-0000-0000-0000-000000000000',
                  'payout_verified':True}
        self.assertEqual(self.review(**values)['status'], 'needs_review')
        self.assertEqual(self.review(**values, availability='not_accepting')['status'], 'excluded')
        self.assertEqual(self.review(**values, accepting_proposals_verified=True)['status'], 'evidence_ready')
        del values['payout_verified']
        self.assertIn('marketplace_payout_unverified',
                      self.review(**values, accepting_proposals_verified=True)['reasons'])

    def test_employment_and_procurement_independent(self):
        values = {'mode':'employment','source':'himalayas', 'verified_role':'employer',
                  'url':'https://himalayas.app/companies/fictional/jobs/engineer',
                  'excerpt':'Full-time frontend developer. Join our team.',
                  'work_arrangement':'onsite','work_countries':['IQ']}
        self.assertEqual(self.review(**values)['status'], 'evidence_ready')
        values = {'mode':'tender','source':'ungm', 'verified_role':'procurer',
                  'url':'https://www.ungm.org/Public/Notice/123', 'excerpt':'RFQ for redevelopment.'}
        self.assertEqual(self.review(**values)['status'], 'needs_review')
        self.assertEqual(self.review(**values, deadline_date='2026-12-29')['status'], 'evidence_ready')


class Places(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.d = Path(self.tmp.name)
        self.params = dict(provider='overture', release='fixture', accessed_date='2026-12-01',
                           public_licensed_extract=True)

    def csv_fixture(self, rows):
        with (self.d / 'poi.csv').open('w', newline='', encoding='utf-8') as handle:
            writer = csv.writer(handle)
            writer.writerow(FIELDS)
            writer.writerows(rows)

    def test_csv_audit_and_strict_no_false_no_website(self):
        row = ('row-a','مطعم تجريبي','IQ','Erbil','restaurant','','Meta|Foursquare')
        self.csv_fixture([row, row, ('b','Fixture B','IQ','هەولێر','restaurant',
                                     'https://business.example.org/?utm_tracking=x','Microsoft'),
                          ('c','Wrong country','SA','Erbil','restaurant','','Meta'),
                          ('d','Unknown license','IQ','Erbil','restaurant','','Unrecognized'),
                          ('e','Missing name','IQ','Erbil','','','Meta'),
                          ('f','Social only','IQ','أربيل','restaurant','https://www.instagram.com/a/','Meta')])
        r = import_places(self.d, 'poi.csv', city='هەولێر', category='restaurant', **self.params)
        self.assertEqual(r['counts'], {'read':7, 'duplicate':1,'out_of_scope':1,'unreadable':1,'unknown_license':1})
        self.assertEqual(r['qualified'], 0)
        a,b,c = r['candidates']
        self.assertEqual(a['website_status'], 'unknown')
        self.assertEqual(b['website_status'], 'listed_unverified')
        self.assertEqual(b['listed_website'], 'https://business.example.org/')
        self.assertEqual(c['website_status'], 'unknown')
        self.assertEqual(a['source']['licenses'][1]['license'], 'Apache-2.0')

    def test_geofabrik_csv(self):
        self.csv_fixture([('node/101','محل نظارات','IQ','بغداد','optician','', 'OpenStreetMap')])
        r = import_places(self.d, 'poi.csv', **dict(self.params, provider='osm'))
        source = r['candidates'][0]['source']
        self.assertEqual(source['url'], 'https://www.openstreetmap.org/node/101')
        self.assertEqual(source['licenses'][0]['license'], 'ODbL-1.0')

    def test_overture_native_json_and_missing_address(self):
        data = {'type':'FeatureCollection','features':[
            {'type':'Feature', 'id':'overture-fixture-a', 'properties':{
                'names':{'primary':'Jewelry Fixture'}, 'addresses':[{'country':'IQ','locality':'Erbil'}],
                'basic_category':'jewelry_store', 'sources':[{'dataset':'meta'}],
                'websites':['https://wa.me/1234','https://site.example.org/'],
                'emails':['should-not-import@example.org']}},
            {'type':'Feature', 'id':'overlap', 'properties':{
                'names':{'primary':'Overlap'}, 'addresses':[{'country':'IQ'},{'country':'AE'}],
                'taxonomy':{'primary':'jewelry_store'}, 'sources':[{'dataset':'meta'}]}},
        ]}
        (self.d / 'p.geojson').write_text(json.dumps(data), encoding='utf-8')
        r = import_places(self.d, 'p.geojson', **self.params)
        self.assertEqual(len(r['candidates']), 1)
        self.assertEqual(r['counts']['unreadable'], 1)
        self.assertNotIn('should-not-import', json.dumps(r))

    def test_mixed_or_missing_overture_provenance_is_quarantined(self):
        def make(i, sources):
            return {'id':str(i), 'type':'Feature','properties':{
                'names':{'primary':'Fixture'}, 'basic_category':'retail', 'sources':sources,
                'addresses':[{'country':'IQ','locality':'Erbil'}]}}
        known = {'dataset':'Meta'}
        sources = [[known, {}], [known, None], [known, {'dataset':''}], [known, {'dataset':' '}],
                   [known, {'dataset':'Meta|Foursquare'}], [known, {'dataset':'Unknown'}], [], [known]]
        (self.d / 'p.geojson').write_text(json.dumps({'type':'FeatureCollection',
            'features':[make(i,s) for i,s in enumerate(sources)]}))
        result = import_places(self.d, 'p.geojson', **self.params)
        self.assertEqual([r['id'] for r in result['candidates']], ['overture:7'])
        self.assertEqual(result['counts']['incomplete_provenance'], 6)
        self.assertEqual(result['counts']['unknown_license'], 1)
        self.csv_fixture([('b','Fixture','IQ','Erbil','retail','','Meta|'),
                          ('c','Fixture','IQ','Erbil','retail','','|Meta'),
                          ('d','Fixture','IQ','Erbil','retail','','Meta|   |Foursquare')])
        result = import_places(self.d,'poi.csv',**self.params)
        self.assertEqual(result['counts']['incomplete_provenance'],3)
        self.assertEqual(result['candidates'],[])

    def test_file_boundary_and_authorization(self):
        self.csv_fixture([('a','Fixture','IQ','Erbil','retail','','Meta')])
        with self.assertRaises(ValueError):
            import_places(self.d, '../poi.csv', **self.params)
        with self.assertRaises(ValueError):
            import_places(self.d, 'poi.csv', **dict(self.params, public_licensed_extract=False))
        with self.assertRaises(ValueError):
            import_places(self.d, 'poi.csv', **dict(self.params, provider='google'))
        with self.assertRaises(ValueError):
            import_places(self.d, '*.parquet', **self.params)

    @unittest.skipUnless(importlib.util.find_spec('duckdb'), 'optional DuckDB not installed')
    def test_actual_parquet(self):
        import duckdb
        db = duckdb.connect()
        db.execute("""CREATE TABLE fixture(id VARCHAR,name VARCHAR,country VARCHAR,city VARCHAR,
                    category VARCHAR,website VARCHAR,dataset VARCHAR)""")
        db.execute("INSERT INTO fixture VALUES ('a','Fixture','IQ','Erbil','retail','','Meta')")
        db.execute("COPY fixture TO ? (FORMAT PARQUET)", [str(self.d / 'poi.parquet')])
        db.close()
        r = import_places(self.d, 'poi.parquet', **self.params)
        self.assertEqual(r['candidates'][0]['name'], 'Fixture')


if __name__ == '__main__':
    unittest.main()
