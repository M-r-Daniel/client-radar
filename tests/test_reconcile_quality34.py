"""Conservative review-only matching regressions (synthetic scenarios)."""
import unittest
from clientradar.verifier34.reconcile import match


def row(i,name,city,profile='',alternate='',website='',observation='',access='opened',evidence=''):
    return {'id':i,'group':'agency','name':name,'city':city,'profile':profile,
            'alternate':alternate,'evidence':evidence,'website':website,
            'observation':observation,'access':access}


class ReconcileQuality(unittest.TestCase):
    def test_domain_and_city_single_character_typo_is_review_only(self):
        # Long Arabic company name with one omitted character.
        m=row('m','المجرة التجريبية لتكنلوجيا المعلومات والتسويق الالكتروني','الرمادي',
              alternate='https://nebula-fixture.example.org/')
        a=row('a','المجرة التجريبية لتكنولوجيا المعلومات والتسويق الالكتروني','Ramadi',
              profile='https://nebula-fixture.example.org/')
        x=match([m],[a])[0]
        self.assertEqual(x['suggested_audit_id'],'a')
        self.assertEqual(x['match_kind'],'domain_typo_review')
        self.assertFalse(x['location_conflict'])
        self.assertFalse(x['qualified'])
        self.assertFalse(x['auto_merge'])
        # Independent domain, alternate/evidence-only pointer, or different city
        # must not promote a fuzzy name to an identity candidate.
        for mutated in (
            dict(a,profile='https://other-example.com/'),
            dict(a,city='Baghdad'),
            dict(a,profile='',alternate='https://nebula-fixture.example.org/'),
            dict(a,profile='',evidence='https://nebula-fixture.example.org/'),
        ):
            self.assertIsNone(match([m],[mutated])[0]['suggested_audit_id'])

    def test_domain_typo_rejects_collisions_and_generic_hosts(self):
        m=row('m','sample technologies marketing group','Baghdad',alternate='https://example.org')
        a=row('a','sample technolgies marketing group','Baghdad',profile='https://example.org')
        duplicate=row('b','separate business','Basra',evidence='https://example.org')
        self.assertIsNone(match([m],[a,duplicate])[0]['suggested_audit_id'])
        self.assertIsNone(match([dict(m,alternate='https://dexxoo.com/a')],
                                [dict(a,profile='https://dexxoo.com/b')])[0]['suggested_audit_id'])

    def test_branch_review_preserves_distinct_locations(self):
        m=row('m','Sample Group Duhok','دهۆک',alternate='https://samplegroup.example.org/en')
        a=row('a','Sample Group','Erbil',profile='https://www.linkedin.com/company/samplegroup',
              website='samplegroup.example.org declared by both company profile and directory, direct inaccessible',
              observation='Company has its HQ in Erbil whereas directory lists Duhok branch.')
        x=match([m],[a])[0]
        self.assertEqual(x['match_kind'],'branch_review')
        self.assertEqual(x['suggested_audit_id'],'a')
        self.assertTrue(x['location_conflict'])
        self.assertEqual(x['map_city'],'دهۆک')
        self.assertEqual(x['audit_city'],'Erbil')
        self.assertFalse(x['qualified'])
        self.assertFalse(x['auto_merge'])
        # Require a structured owner declaration, owner profile, and positive
        # explicit branch mention. Never bind a namesake based on a domain.
        for mutated in (
            dict(a,website='samplegroup.example.org declared by directory only'),
            dict(a,observation='Company has HQ in Erbil'),
            dict(a,observation='Not a branch; this is a different company in Duhok'),
            dict(a,website='samplegroup.example.org declared by both company profile and directory but unrelated'),
            dict(a,profile=''),
            dict(a,access='blocked'),
            dict(a,name='Another Group'),
        ):
            self.assertIsNone(match([m],[mutated])[0]['suggested_audit_id'])

    def test_branch_rejects_missing_city_suffix_or_shared_domain(self):
        m=row('m','Sample Group','Duhok',alternate='https://samplegroup.example.org')
        a=row('a','Sample Group','Erbil',profile='https://www.linkedin.com/company/samplegroup',
              website='samplegroup.example.org declared by both company profile and directory, direct inaccessible',
              observation='Directory lists Duhok branch.')
        self.assertIsNone(match([m],[a])[0]['suggested_audit_id'])
        duplicate=row('b','Other Group','Najaf',profile='https://samplegroup.example.org')
        self.assertIsNone(match([dict(m,name='Sample Group Duhok')],[a,duplicate])[0]['suggested_audit_id'])


if __name__=='__main__':
    unittest.main()
