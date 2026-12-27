import unittest
from datetime import date
from unittest.mock import patch
from uuid import UUID
from clientradar import business32 as b

def row(i=1,**change):
    return {'id':str(UUID(int=i)),'names':{'primary':'Registered Test Cafe'},
        'bbox':{'xmin':44.009,'xmax':44.009,'ymin':36.191,'ymax':36.191},
        'taxonomy':{'primary':'coffee_shop'},'basic_category':'cafe',
        'addresses':[{'country':'IQ','locality':'Erbil'}],'websites':[],
        'sources':[{'dataset':'meta','license':'CDLA-Permissive-2.0'},
                   {'dataset':'Overture','license':'CDLA-Permissive-2.0'}],**change}

class Business32(unittest.TestCase):
    spec={'kind':'business','country':'IQ','city':'Erbil','sector':'restaurant'}
    def norm(self,**kw):
        return b._record(row(**kw),'erbil','2026-12-22')
    def test_attribution_and_unknown(self):
        self.assertIsNotNone(self.norm())
        _,r=self.norm()
        self.assertEqual(r['source'],'overture')
        self.assertEqual(r['contact_permission'],'unknown')
        self.assertFalse(r['original_verified'])
        self.assertEqual(r['website_status'],'unknown')
        self.assertEqual([x['dataset'] for x in r['provenance']['licenses']],['meta','Overture'])
        self.assertTrue(all(x['license_url'] for x in r['provenance']['licenses']))
        self.assertEqual(self.norm(websites=['https://instagram.com/example'])[1]['website_status'],'unknown')
        self.assertEqual(self.norm(websites=['https://cafe.example.org/'])[1]['website_status'],'listed_unverified')
    def test_country_city_geofence(self):
        self.assertIsNone(self.norm(addresses=[{'country':'SA','locality':'Erbil'}]))
        self.assertIsNone(self.norm(addresses=[{'country':'IQ','locality':'Mosul'}]))
        self.assertIsNone(self.norm(addresses=[{'country':'IQ'}]))
        self.assertIsNone(self.norm(bbox={'xmin':42,'xmax':42,'ymin':36,'ymax':36}))
        self.assertIsNone(self.norm(bbox=None))
    def test_multiple_sources_fail_closed(self):
        for bad in ([{'dataset':'meta'}],[{'dataset':'Overture','license':'CDLA-Permissive-2.0'}],
                [{'dataset':'meta','license':'CC0-1.0'}],[{'dataset':'unknown','license':'CDLA-Permissive-2.0'}],
                [{'dataset':'Foursquare','license':'Apache-2.0'}]):
            self.assertIsNone(self.norm(sources=bad))
        good=[{'dataset':'meta','license':'CDLA-Permissive-2.0'},{'dataset':'AllThePlaces','license':'CC0-1.0'}]
        self.assertEqual(len(self.norm(sources=good)[1]['provenance']['licenses']),2)
        self.assertIsNone(self.norm(sources=good+[{'dataset':'unknown','license':'CC0-1.0'}]))
    def test_only_listed_businesses(self):
        self.assertIsNone(self.norm(operating_status='permanently_closed'))
        self.assertIsNone(self.norm(taxonomy={'primary':'mountain'},basic_category='landmark'))
        self.assertIsNone(self.norm(names={'primary':'Test 0123456789'}))
    @patch.object(b,'_scan')
    def test_city_mismatch_invalid_cursor_no_network(self,m):
        for s,c in (({**self.spec,'city':''},0),({**self.spec,'country':'SA'},0),
                    ({**self.spec,'kind':'job'},0),(self.spec,1),(self.spec,True),
                    ({**self.spec,'sector':'totally-unrecognized'},0)):
            self.assertNotEqual(b.search_source('overture_live',s,c)['status'],'ok')
        m.assert_not_called()
    @patch.object(b,'_scan')
    def test_pages_and_sector_scope(self,m):
        m.return_value=([b._record(row(i),'erbil',date.today().isoformat()) for i in range(1,112)],{})
        first=b.search_source('overture_live',self.spec)
        self.assertEqual((len(first['rows']),first['next_cursor']),(25,25))
        self.assertTrue(first['counts']['truncated'])
        last=b.search_source('overture_live',self.spec,75)
        self.assertEqual((len(last['rows']),last['next_cursor']),(25,None))
        self.assertTrue(set(x['source_id'] for x in first['rows']).isdisjoint(x['source_id'] for x in last['rows']))
        self.assertFalse(b.search_source('overture_live',{**self.spec,'sector':'jewelry'})['rows'])
        self.assertFalse(b.search_source('overture_live',{**self.spec,'query':'unlisted business name'})['rows'])
    @patch.object(b,'_scan',side_effect=b.Budget('Small geographic budget exceeded.'))
    def test_no_full_fallback(self,m):
        page=b.search_source('overture_live',self.spec)
        self.assertEqual((page['status'],page['rows']),('unavailable',[]))
        self.assertEqual(m.call_count,1)
    @patch.object(b,'_scan',side_effect=ImportError('pyarrow'))
    def test_optional_dependency(self,m):
        self.assertEqual(b.search_source('overture_live',self.spec)['status'],'needs_config')

    def test_footer_budget(self):
        class File:
            def __init__(self,n,magic): self.n,self.magic=n,magic
            def size(self): return 20*1024*1024
            def read_at(self,count,pos):
                assert (count,pos)==(8,self.size()-8)
                return self.n.to_bytes(4,'little')+self.magic
        b._footer_guard(File(77777,b'PAR1'))
        for f in (File(9*1024*1024,b'PAR1'),File(999,b'FAKE'),File(0,b'PAR1')):
            with self.assertRaises(b.Budget): b._footer_guard(f)

