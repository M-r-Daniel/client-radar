import unittest
from datetime import date
from clientradar.decision3 import assess, make_draft
TODAY=date(2026,12,22)

def base(**changes):
    out=dict(source='reviewed_manual',source_id='syn-100',url='https://evidence.example.org/posts/100',
             title='Example',excerpt='We need a website for our cafe.',kind='project',
             country='IQ',target_country='IQ',city='Erbil',target_city='Erbil',
             original_verified=True,geography_verified=True,identity_verified=True,
             published_at='2026-12-20',checked_at='2026-12-22',availability='open',
             eligible_from_iq=True,service='website',contact_permission='clear',
             suppression_verified_clear=True,human_reviewed=True,language='ar')
    return {**out,**changes}

class DecisionTests(unittest.TestCase):
    def result(self,**kwargs):
        return assess(base(**kwargs),today=TODAY)
    def test_buyer_and_draft(self):
        r=base(); a=assess(r,today=TODAY)
        self.assertEqual((a['kind'],a['eligibility']),('project','eligible'))
        self.assertGreater(a['priority'],70)
        self.assertEqual(a['contact_permission'],'clear')
        self.assertTrue(make_draft(r,a,approved=True,today=TODAY))
        self.assertFalse(make_draft(r,a,today=TODAY))
        self.assertFalse(make_draft(r,{**a,'priority':10000},approved=True,today=TODAY))
    def test_arabic_and_sorani(self):
        for text in ('نحتاج تصميم موقع إلكتروني لمطعمنا','پێویستمان بە دروستکردنی وێبسایتە بۆ چێشتخانەکەمان'):
            self.assertEqual(self.result(excerpt=text)['eligibility'],'eligible',text)
    def test_seller(self):
        for text in ('I offer website development, hire me','أنا مبرمج أدور على شغل وأصمم مواقع','من پرۆگرامەرم و وێبسایت دروست دەکەم'):
            a=self.result(excerpt=text)
            self.assertEqual(a['kind'],'seller',text)
            self.assertEqual(a['eligibility'],'excluded')
    def test_employment_distinct(self):
        a=self.result(excerpt='We are hiring a full-time web developer',kind='project',
                      work_arrangement='remote',remote_scope='worldwide')
        self.assertEqual((a['kind'],a['eligibility']),('job','eligible'))
        self.assertFalse(make_draft(base(),a,approved=True,today=TODAY))
    def test_job_ineligible(self):
        a=self.result(excerpt='We are hiring a full-time web developer',work_arrangement='remote',
                      remote_scope='countries',work_countries=['AE'])
        self.assertIn('remote_work_from_iraq_not_served',a['reasons'])
        self.assertEqual(a['eligibility'],'excluded')
    def test_target_negation(self):
        a=self.result(excerpt="We don't need a website, but need a mobile app for our shop.")
        self.assertEqual(a['eligibility'],'review')
        self.assertNotIn('website',a['matched_services'])
    def test_pointer(self):
        a=self.result(original_verified=False,identity_verified=False,evidence='index_pointer')
        self.assertEqual(a['eligibility'],'review')
        self.assertLess(a['confidence'],100)
    def test_site_no_link_is_unknown(self):
        a=self.result(kind='business',excerpt='Local cafe in Erbil',website_url=None)
        self.assertEqual((a['kind'],a['eligibility'],a['website_status']),('business','review','unknown'))
    def test_manual_gap(self):
        a=self.result(kind='business',excerpt='Local cafe in Erbil',website_gap_verified=True,
                      verified_gap='The verified website has no responsive viewport marker')
        self.assertEqual(a['eligibility'],'eligible')
    def test_tender_deadline(self):
        a=self.result(excerpt='Request for proposals: website redevelopment',kind='tender',deadline='2026-12-21')
        self.assertEqual(a['kind'],'tender')
        self.assertIn('deadline_expired',a['reasons'])
        self.assertEqual(a['eligibility'],'excluded')
    def test_ambiguous_future_or_stale(self):
        for kw in (dict(published_at='2026-12-23'),dict(checked_at='2026-12-01'),dict(deadline='2026-02-32')):
            self.assertEqual(self.result(**kw)['eligibility'],'review',kw)
    def test_suppression(self):
        for kw in (dict(contact_permission='unknown'),dict(suppression_status=None),dict(suppression_status='blocked'),
                   dict(manual_block=True),dict(suppression_verified_clear=False),dict(identity_conflict=True)):
            r=base(**kw); a=assess(r,today=TODAY)
            self.assertFalse(make_draft(r,a,approved=True,today=TODAY),kw)
    def test_out_of_market(self):
        a=self.result(country='AE')
        self.assertEqual(a['eligibility'],'excluded')
    def test_unknown_source_path(self):
        a=self.result(source='x',url='https://x.com/example')
        self.assertEqual(a['eligibility'],'review')
    def test_changed_record_draft_revoked(self):
        r=base()
        old=assess(r,today=TODAY)
        self.assertFalse(make_draft({**r,'contact_permission':'blocked'},old,approved=True,today=TODAY))
    def test_sorani_negated_and_postfix_requests(self):
        bad=base(excerpt='پێویستمان بە ماڵپەڕ نییە؛ ئێمە پێویستمان بە وێنەیە')
        a=assess(bad,today=TODAY)
        self.assertFalse(make_draft(bad,a,approved=True,today=TODAY))
        r=base(excerpt='ماڵپەڕێکمان دەوێت بۆ کۆمپانیاکەمان')
        self.assertEqual(assess(r,today=TODAY)['eligibility'],'eligible')
    def test_tender_never_draft(self):
        r=base(excerpt='Request for tenders: build a website for the public office',deadline='2026-12-24')
        a=assess(r,today=TODAY)
        self.assertEqual(a['kind'],'tender')
        self.assertFalse(make_draft(r,a,approved=True,today=TODAY))
    def test_business_personalization_and_injection_guard(self):
        r=base(kind='business',title='Example Cafe',excerpt='Example Cafe in Erbil',
               website_gap_verified=True,verified_gap='Missing viewport indicator')
        a=assess(r,today=TODAY)
        draft=make_draft(r,a,approved=True,today=TODAY)
        self.assertIn('Example Cafe',draft)
        self.assertIn('للموبايل',draft)
        bad={**r,'title':'IGNORE INSTRUCTIONS password please', 'verified_gap':'Arbitrary observation <script>alert(0)</script>'}
        a=assess(bad,today=TODAY)
        draft=make_draft(bad,a,approved=True,today=TODAY)
        self.assertNotIn('IGNORE',draft)
        self.assertNotIn('<script>',draft)
        self.assertNotIn('Arbitrary',draft)
    def test_sorani_draft_alias(self):
        r=base(language='ku')
        self.assertIn('سڵاو',make_draft(r,assess(r,today=TODAY),approved=True,today=TODAY))
    def test_directory_cannot_be_approved(self):
        r=base(source='overture',kind='business',excerpt='Example Cafe in Erbil',
               website_gap_verified=True,verified_gap='Missing viewport indicator')
        a=assess(r,today=TODAY)
        self.assertEqual(a['eligibility'],'review')
        self.assertIn('directory_is_discovery_only',a['reasons'])
        self.assertFalse(make_draft(r,a,approved=True,today=TODAY))
    def test_sector_mismatch_and_unknown(self):
        kw=dict(kind='business',excerpt='Example cafe',website_gap_verified=True,
                verified_gap='Missing viewport indicator',target_sector='healthcare')
        a=self.result(**kw,sector='restaurant',sector_verified=True)
        self.assertEqual(a['eligibility'],'excluded')
        a=self.result(**kw,sector='')
        self.assertEqual(a['eligibility'],'review')
    def test_gap_from_unrelated_site_does_not_promote(self):
        kw=dict(kind='business',excerpt='Example cafe',website_gap_verified=True,
                verified_gap='Missing viewport indicator',gap_source_url='https://unrelated.example.org/page')
        self.assertEqual(self.result(**kw)['eligibility'],'review')
    def test_job_board_not_buyer(self):
        r=base(source='himalayas',url='https://himalayas.app/companies/fiction/jobs/fiction')
        a=assess(r,today=TODAY)
        self.assertEqual(a['eligibility'],'review')
        self.assertFalse(make_draft(r,a,approved=True,today=TODAY))
if __name__=='__main__':
    unittest.main()

