"""Offline provider boundary regressions. No production database or live requests."""
import unittest
from unittest.mock import patch

from clientradar.provider_metadata3 import normalize_provider_fields
from clientradar import providers3 as p


class ProviderBoundaryTests(unittest.TestCase):
    def test_unmodified_safe_application_and_restrictions(self):
        url = 'https://Join.Example.com?job_id=7#apply'
        raw = {'source': 'himalayas', 'application_link': url,
               'expiry_timestamp': '2026-12-22T03:00:00+03:00',
               'restrictions': {'countries': ['Iraq'], 'timezones': [3, 5.5]}}
        r = {'source': 'himalayas', 'application_link': 'https://join.example.com/?job_id=7'}
        normalize_provider_fields(raw, r)
        self.assertEqual(r['application_link'], url)
        self.assertEqual(r['restrictions'], raw['restrictions'])
        self.assertEqual(r['expiry_timestamp'], '2026-12-22T00:00:00+00:00')
        self.assertTrue(r['no_redistribute'])
        self.assertEqual(r['listing_state'], 'listed_unverified')
        self.assertEqual(r['attribution_url'], 'https://himalayas.app')

    def test_invalid_metadata_not_open_or_unrestricted(self):
        raw = {'source': 'himalayas', 'application_link': 'http://example.com',
               'expiry_timestamp': '2026-12-23T00:00:00Z',
               'restrictions': {'countries': ['']}}
        r = dict(raw)
        normalize_provider_fields(raw, r)
        self.assertNotIn('application_link', r)
        self.assertEqual(r['restrictions'], {'countries': None, 'timezones': None})
        with self.assertRaises(ValueError):
            normalize_provider_fields({**raw, 'expiry_timestamp': ''}, r)

    @patch('clientradar.providers3.v1.discover')
    def test_distinct_id_urls_stay_distinct_and_ambiguous_not_saved(self, discover):
        urls = ['https://example.com/jobs?job_id=1','https://example.com/jobs?job_id=2',
                'https://example.com/?session=abcdef','https://example.com/#/jobs/2']
        discover.return_value = [{'provider':'agent_reach','url': u} for u in urls]
        res = p.search_source('agent_reach', {'kind':'business','query':'shops','country':'IQ','language':'ar'})
        self.assertEqual([row['url'] for row in res['rows']], urls[:2])
        self.assertTrue(all(r['transient_only'] for r in res['rows']))

    @patch('clientradar.providers3.v1._configured_hosts', return_value={'example.com'})
    @patch('clientradar.providers3.read_approved_public_page')
    def test_original_verification_keeps_doc_identity(self, fetch, allowed):
        url = 'https://example.com/jobs?job_id=2'
        fetch.return_value = {'url':url,'title':'Observed source','status':200}
        got = p.verify_pointer({'url':url,'transient_only':True,'kind':'project'})
        self.assertEqual(fetch.call_args.args[0],url)
        self.assertEqual(got['url'],url)
        self.assertFalse(got['original_verified'])


if __name__ == '__main__':
    unittest.main()
