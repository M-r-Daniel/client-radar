import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from clientradar.local_verifier34 import LocalVerifier


def archive_rows():
    return [
        {'id':'R1','group':'agency','name':'Alpha Agency','city':'Erbil','status':'strong',
         'profile':'https://www.instagram.com/alphabrand/','alternate':'https://alphabrand.example.org/',
         'observation':'Public marketing list. Private phone +964 000 000 0000 email test@hidden.example.org',
         'unapproved_private':'do not retain'},
        {'id':'R2','group':'agency','name':'شرق للدعاية والاعلان','city':'Kirkuk','status':'excluded',
         'profile':'https://www.facebook.com/profile.php?id=10223','radar_replay':{'persisted':{'status':'excluded','outreach_allowed':False,'draft_empty':True}}},
        {'id':'R3','group':'school','name':'not agency','city':'Erbil','status':'pending'},
    ]


def osm_feature(ident, name='Alpha Agency', website='https://alphabrand.example.org/'):
    return {'type':'Feature','properties':{'osm_type':'node','osm_id':str(ident),'name':name,
        'city':'Erbil','country':'IQ','office':'advertising_agency','website':website,'phone':'+9640000000000'}}


class LocalVerifierTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)
        self.imports = self.root/'imports'
        self.imports.mkdir()
        self.v=LocalVerifier(self.root/'data', self.imports)
        self.archive=self.imports/'research.json'
        self.archive.write_text(json.dumps({'rows':archive_rows()}),encoding='utf-8')
        self.osm=self.imports/'osm.geojson'
        self.osm.write_text(json.dumps({'type':'FeatureCollection','features':[
            osm_feature(123),osm_feature(124),osm_feature(125, 'No link', ''),
            osm_feature(126,'Social only','https://instagram.com/signalbrand'),
            osm_feature(127, 'Ali.123'),osm_feature(128,'@handle')
        ]}),encoding='utf-8')

    def tearDown(self): self.tmp.cleanup()

    def import_archive(self):
        return self.v.import_snapshot({'filename':self.archive.name,'authorized':True})

    def import_osm(self):
        return self.v.import_osm({'filename':self.osm.name,'authorized':True,'licensed':True,'release':'2026-12-26'})

    def test_archive_index_no_source_mutation_or_campaign_write(self):
        before=self.archive.read_bytes()
        self.assertFalse(self.v.status()['datasets']['archive']['imported'])
        out=self.import_archive()
        self.assertEqual(out['indexed_agencies'],2)
        self.assertEqual(out['created_native_cards'],0)
        self.assertEqual(before,self.archive.read_bytes())
        self.assertFalse((self.root/'data'/'clientradar3.sqlite3').exists())
        rows=self.v._rows('archive')
        self.assertNotIn('hidden.example.org',json.dumps(rows))
        self.assertNotIn('000 000',json.dumps(rows))
        self.assertNotIn('unapproved_private',json.dumps(rows))
        self.assertEqual(self.v.search({'dataset':'archive','query':'https://www.facebook.com/profile.php?id=10223'})['rows'][0]['id'],'R2')
        self.assertEqual(self.v.search({'dataset':'archive','query':'كركوك اعلان'})['rows'][0]['id'],'R2')
        self.assertEqual(self.v.search({'dataset':'archive','query':'https://alphabrand.example.org/'})['rows'][0]['id'],'R1')

    def test_failed_rebuild_preserves_prior_index(self):
        self.import_archive()
        self.archive.write_text(json.dumps({'rows':[dict(archive_rows()[0],status='qualified')]}))
        with self.assertRaises(ValueError): self.import_archive()
        self.assertEqual(self.v.status()['datasets']['archive']['indexed_agencies'],2)

    def test_leaf_authorization_and_symlink_guard(self):
        for args in ({'filename':'../research.json','authorized':True},
                     {'filename':'research.json'},
                     {'filename':'https://example.org/sample.json','authorized':True}):
            with self.assertRaises(ValueError): self.v.import_snapshot(args)
        try: (self.imports/'link.json').symlink_to(self.archive)
        except (OSError,NotImplementedError): return
        with self.assertRaises(ValueError): self.v.import_snapshot({'filename':'link.json','authorized':True})

    def test_separate_osm_and_review_only_handoff(self):
        self.import_archive()
        out=self.import_osm()
        self.assertEqual(out['indexed_agencies'],4)
        self.assertEqual(out['license'],'ODbL-1.0')
        self.assertEqual(out['filename'],'osm.geojson')
        self.assertEqual(self.v.status()['datasets']['archive']['indexed_agencies'],2)
        osm=self.v._rows('osm')
        self.assertTrue(all(r['status'] in ('hold','discovery') for r in osm))
        self.assertNotIn('0000000000',json.dumps(osm))
        selected=next(r for r in osm if r['source_data']['osm_id']=='123')
        preview=self.v.handoff_preview({'id':selected['id']})
        record=preview['record']
        self.assertEqual(record['source_id'],'node/123')
        self.assertEqual(record['url'],'https://www.openstreetmap.org/node/123')
        self.assertEqual(record['provenance']['license'],'ODbL-1.0')
        self.assertNotIn('identity_verified',record)
        self.assertFalse(preview['qualified'])
        self.assertEqual(record['listed_website'],'https://alphabrand.example.org/')
        no_site=next(r for r in osm if r['source_data']['osm_id']=='125')
        self.assertNotIn('listed_website',self.v.handoff_preview({'id':no_site['id']})['record'])
        social=next(r for r in osm if r['source_data']['osm_id']=='126')
        self.assertNotIn('listed_website',self.v.handoff_preview({'id':social['id']})['record'])
        # Verify compatibility of selected public map record with native agency review.
        from clientradar.campaigns3 import Campaigns
        engine=Campaigns(self.root/'fixture.sqlite3')
        cid=engine.create({'query':'marketing','kind':'agency_fit','country':'IQ','provider':'manual'})['id']
        engine.import_records({'id':cid,'records':[record]})
        card=engine.state()['cards'][0]
        self.assertEqual(card['agency']['status'],'pending')
        self.assertEqual(card['draft'],'')

    def test_deterministic_batch_reconcile_no_qualification(self):
        self.import_archive()
        self.import_osm()
        review=self.v.batch({'dataset':'archive','all':True})
        self.assertEqual(review['qualified'],0)
        self.assertEqual(review['count'],2)
        self.assertEqual(review['decisions']['archived_native_exclusion'],1)
        self.assertTrue(all(not r['outreach_allowed'] for r in review['rows']))
        self.assertEqual(self.v.batch({'dataset':'osm'})['count'],4)
        result=self.v.reconcile({})
        self.assertEqual(len(result['duplicate_groups']),1)
        self.assertEqual(result['auto_merges'],0)
        self.assertEqual(result['qualified'],0)
        self.assertEqual(result['network_requests'],0)
        self.assertEqual(result['suggestions'][0]['auto_merge'],False)

    def test_osm_requires_licensed_and_bounded_release(self):
        with self.assertRaises(ValueError):
            self.v.import_osm({'filename':self.osm.name,'authorized':True,'release':'2026-12-26'})
        with self.assertRaises(ValueError):
            self.v.import_osm({'filename':self.osm.name,'authorized':True,'licensed':True,'release':'2999-12-26'})

    def test_no_implicit_requests(self):
        with patch('urllib.request.urlopen',side_effect=AssertionError('unexpected network')):
            self.import_archive();self.import_osm();self.v.reconcile({});self.v.batch({'dataset':'archive'})
            self.v.search({'dataset':'osm','query':'alpha'})

    def test_archive_rule_output_cannot_qualify(self):
        self.import_archive()
        fake={'status':'qualified','codes':[]}
        with patch('clientradar.agency33.qualify_agency',return_value=fake), patch('clientradar.prospect331.constrain',return_value=fake):
            result=self.v.batch({'dataset':'archive','all':True})
        self.assertEqual(result['qualified'],0)
        self.assertTrue(all(r['rule_status']!='qualified' for r in result['rows']))
        self.assertTrue(all('archive_review_required' in r['codes'] for r in result['rows']))
