"""Synthetic evidence only. No real agency, network call, or persisted state."""
from copy import deepcopy
import unittest

from clientradar.agency33 import qualify_agency
P='https://www.instagram.com/fictional.nebula.qa'
Q='https://www.google.com/search?q=fictional+nebula+media+erbil'
NOW='2026-12-22'
def obs(kind,result,source_url=P,**kwargs):
    return dict(card_id='T1',kind=kind,result=result,source_url=source_url,checked_at=NOW,**kwargs)
def clean():
    return [obs('identity','marketing_agency',country='Iraq',city='Erbil'),
            obs('profile','official'),obs('links','no_standalone',profile_url=P,inspected_urls=[P]),
            obs('search','no_official_site',Q,profile_url=P,queries=['Fictional Nebula Media Erbil','fictional.nebula.qa official website'],checked_urls=[P,Q]),
            obs('services','no_web_services',profile_url=P,scope='complete_official_list',text='Photography, branding, social media management and video production.')]
def result(rows,**kw):
    return qualify_agency(rows,card_id=kw.pop('card_id','T1'),now=kw.pop('now',NOW),country=kw.pop('country','IQ'),city=kw.pop('city','Erbil'),**kw)
class AgencyStrict(unittest.TestCase):
    def test_no_data_no_match(self):
        for data in (None,{},'',[],[{},{}], [None], [42], [True], [{}]*201):
            with self.subTest(data=str(data)[:12]):self.assertEqual(result(data)['status'],'pending')
    def test_clean_snapshot_is_bounded_not_automatic(self):
        d=result(clean())
        self.assertEqual(d['status'],'qualified');self.assertTrue(all(d['checks'].values()))
        self.assertEqual(d['codes'],['bounded_match']);self.assertIn('ضمن',d['summary'])
    def test_order_and_duplicates(self):
        rows=clean(); self.assertEqual(result(rows),result(list(reversed(rows))+rows))
    def test_each_independent_check_is_required(self):
        for i in range(5):
            with self.subTest(missing=i):self.assertEqual(result(clean()[:i]+clean()[i+1:])['status'],'pending')
    def test_country_city_aliases_and_scope(self):
        rows=clean(); rows[0].update(country='العراق',city='هەولێر')
        self.assertEqual(result(rows)['status'],'qualified')
        for country,city in [('AE','Erbil'),('IQ','Baghdad')]:
            with self.subTest(country=country,city=city):self.assertEqual(result(rows,country=country,city=city)['status'],'pending')
    def test_no_cross_card_or_profile(self):
        for i in range(5):
            rows=clean();rows[i]['card_id']='other';self.assertEqual(result(rows)['status'],'pending')
        for value in (None,'','x'*300,True):
            self.assertEqual(result(clean(),card_id=value)['status'],'pending')
        rows=clean();rows[-1]['profile_url']='https://instagram.com/syntheticnebulaqa2';self.assertEqual(result(rows)['status'],'pending')
    def test_identity_conflicts(self):
        for change in ({'city':'Duhok'},{'country':'QA'},{'result':'not_marketing_agency'}):
            rows=clean(); rows.append(dict(rows[0],**change));self.assertEqual(result(rows)['status'],'pending')
        self.assertEqual(result([clean()[1],obs('identity','not_marketing_agency',country='Iraq',city='Erbil')])['status'],'excluded')
    def test_date_validation_and_ttl(self):
        for stamp in (None,'',True,'2026-21-22','2026-12-23','2021-02-01','2026-12-22T04:00:00','2026-12-22T00:00:01Z'):
            rows=clean(); rows[-1]['checked_at']=stamp
            with self.subTest(stamp=stamp):self.assertEqual(result(rows)['status'],'pending')
        self.assertEqual(result(clean(),now='oops')['status'],'pending')
        for stamp,expected in [('2026-09-23','qualified'),('2026-09-22','pending')]:
            rows=clean();rows[-1]['checked_at']=stamp
            self.assertEqual(result(rows)['status'],expected)
    def test_no_blocked_stale_fake_endorsements(self):
        for result_word in ('blocked','unknown','conflict','incomplete','unavailable','bad','qualified'):
            rows=clean();rows.append(dict(rows[4],result=result_word))
            self.assertEqual(result(rows)['status'],'pending')
        rows=clean()+[obs('standalone','confirmed','https://syntheticnebulaqa.site',profile_url=P,note='Verified company website')]
        rows[-1]['checked_at']='2019-03-10';self.assertEqual(result(rows)['status'],'pending')
    def test_reject_non_profile_and_unsafe_urls(self):
        for u in ('https://instagram.com/','https://instagram.com/accounts/login','https://instagram.com/p/post123','https://instagram.com/explore','https://instagram.com/fictional.nebula.qa?next=bad','https://instagram.com.evil.com/syntheticnebulaqa','https://127.0.0.1/test','https://test.internal/test','https://u:p@instagram.com/syntheticnebulaqa','http://instagram.com/syntheticnebulaqa','javascript:example','https://instagram.com/syntheticnebulaqa/../syntheticnebulaqa','https://instagram.com/syntheticnebulaqa%2Fname'):
            rows=clean();rows[0]['source_url']=u;rows[1]['source_url']=u
            self.assertEqual(result(rows)['status'],'pending',u)
    def test_search_coverage_and_sources(self):
        for changes in ({'queries':['one']},{'queries':[]},{'queries':['Nebula QA Erbil','Nebula QA Erbil']},{'queries':['Fictional Nebula Media Erbil','web design']},{'queries':['fictional.nebula.qa','Fictional Nebula Media Baghdad']},{'checked_urls':[P]},{'checked_urls':[P,P]},{'checked_urls':[P,None,Q]},{'checked_urls':[Q]},{'source_url':P}):
            rows=clean();rows[3].update(changes)
            self.assertEqual(result(rows)['status'],'pending',changes)
    def test_not_just_link_in_bio(self):
        hub='https://linktr.ee/fictional.nebula.qa';rows=clean()
        rows[4]['source_url']=hub;self.assertEqual(result(rows)['status'],'pending')
        rows[2]['inspected_urls'].append(hub)
        self.assertEqual(result(rows)['status'],'qualified')
        rows[2]['inspected_urls'].append('https://syntheticnebulaqa-agency.vercel.app')
        self.assertEqual(result(rows)['status'],'pending')
    def test_no_arbitrary_sources_or_redirects(self):
        for url in ('https://x.com/other','https://www.instagram.com/other','https://bit.ly/syntheticnebulaqa','https://l.instagram.com/?u=some-url','https://facebook.com/l.php?u=syntheticnebulaqa','https://www.instagram.com/fictional.nebula.qa?url=elsewhere','https://syntheticnebulaqa.github.io/'):
            rows=clean();rows[-1]['source_url']=url;rows[2]['inspected_urls'].append(url)
            self.assertEqual(result(rows)['status'],'pending',url)
    def test_confirmed_hosted_sites_count(self):
        for url in ('https://example.com/agency','https://syntheticnebulaqa.github.io/agency','https://sites.google.com/view/syntheticnebulaqa','https://syntheticnebulaqa.wixsite.com/home','https://syntheticnebulaqa.wordpress.com','https://syntheticnebulaqa.vercel.app','https://syntheticnebulaqa.blogspot.com','https://syntheticnebulaqa.carrd.co'):
            rows=clean()+[obs('standalone','confirmed',url,profile_url=P,note='Official profile names this as the agency website.')]
            self.assertEqual(result(rows)['status'],'excluded',url)
    def test_not_every_entry_is_standalone(self):
        for url in (P,'https://facebook.com/syntheticnebulaqa','https://linktr.ee/syntheticnebulaqa','https://www.google.com/maps/place/syntheticnebulaqa','https://github.com/syntheticnebulaqa','https://www.google.com','https://sites.google.com','https://wa.me/123','https://github.io'):
            rows=clean()+[obs('standalone','confirmed',url,profile_url=P,note='Claimed official website here')]
            self.assertEqual(result(rows)['status'],'pending',url)
    def test_affirmative_web_offerings_multilingual(self):
        for txt in ('Our services: web design and development.', 'We build websites.', 'Landing page design','تصميم وتطوير المواقع الإلكترونية','نصمم مواقع إلكترونية','برمجة المتاجر الالكترونية','دروستکردنی ماڵپەڕ','دیزاینی وێبسایت'):
            rows=clean();rows[-1].update(result='offers_web',text=txt)
            self.assertEqual(result(rows)['status'],'excluded',txt)
    def test_negation_and_mentions_not_automatic_seller(self):
        for txt in ('We do not provide website design.', 'Our partner offers web design.', 'Looking for a web designer.', 'We do not design logos and build websites.', 'Our client builds websites.', 'We need website development.','نبحث عن شركة تصميم مواقع','شريكنا يقدم خدمة تصميم المواقع','لا نقدم خدمة تصميم المواقع','پێویستمان بە دروستکردنی ماڵپەڕە'):
            rows=clean();rows[-1].update(result='offers_web',text=txt)
            self.assertEqual(result(rows)['status'],'pending',txt)
    def test_explicit_first_party_denial(self):
        for txt in ("We don't offer website design.",'We do not provide website development.', 'ما نقدم خدمة تصميم المواقع', 'لا نصمم المواقع الإلكترونية','دیزاینی ماڵپەڕ پێشکەش ناکەین'):
            rows=clean();rows[-1].update(scope='explicit_denial',text=txt)
            self.assertEqual(result(rows)['status'],'qualified',txt)
    def test_unknown_partial_or_double_claims_never_match(self):
        for scope,text in (('complete_official_list','No data'),('explicit_denial','Photography and social media.'),('complete_official_list','Photography and more'),('complete_official_list','Photography. We build websites.'),('explicit_denial','We do not design logos and build websites.'),('explicit_denial','We do not build websites, but we offer landing page design.'),('unknown','Photography and social media.'),('complete_official_list','Looking for a web developer.')):
            rows=clean();rows[-1].update(scope=scope,text=text);self.assertEqual(result(rows)['status'],'pending',(scope,text))
    def test_standalone_binds_owner_and_needs_note(self):
        for change in ({'profile_url':'https://instagram.com/someoneelse'},{'card_id':'X'},{'note':''},{'checked_at':'2019-01-01'}):
            row=obs('standalone','confirmed','https://syntheticnebulaqa.site',profile_url=P,note='First-party profile verifies this brand site.');row.update(change)
            self.assertEqual(result(clean()+[row])['status'],'pending')
    def test_rerun_does_not_mutate_inputs(self):
        rows=clean();saved=deepcopy(rows);one=result(rows);self.assertEqual(result(rows),one);self.assertEqual(rows,saved)
    def test_search_source_must_correspond_to_entity(self):
        for url,queries in [
            (Q,['Unrelated Burger Erbil','fictional.nebula.qa official website']),
            (Q,['Different Media Erbil','fictional.nebula.qa official website']),
            (Q,['Plumage Erbil','fictional.nebula.qa official website']),
            ('https://directory.org/not-a-search',['Fictional Nebula Media Erbil','fictional.nebula.qa official website']),
            ('https://google.com/search?q=Wrong+Agency',['Fictional Nebula Media Erbil','fictional.nebula.qa official website']),
            ('https://google.com/maps/place/syntheticnebulaqa',['Fictional Nebula Media Erbil','fictional.nebula.qa official website']),
        ]:
            rows=clean();rows[3].update(source_url=url,queries=queries,checked_urls=[P,url])
            self.assertEqual(result(rows)['status'],'pending',(url,queries))
    def test_linked_hub_for_different_owner_is_not_services_proof(self):
        rows=clean();other='https://linktr.ee/other.agency'
        rows[2]['inspected_urls']+=[other];rows[4]['source_url']=other
        self.assertEqual(result(rows)['status'],'pending')
    def test_original_copy_positive_hint_is_asymmetric(self):
        from clientradar.agency33 import advertises_web_services
        for txt in ('We offer custom websites.', 'Our services: website development.', 'We design websites for our clients.', 'نصمم مواقع إلكترونية'):
            self.assertTrue(advertises_web_services(txt),txt)
        for txt in ('Website development','Are you interested in web design?', 'Our clients offer web design.', 'What is website design?', 'Web design tutorial for beginners','We offer photography: tips on web design','هل تقدمون خدمة تصميم المواقع؟'):
            self.assertFalse(advertises_web_services(txt),txt)
    def test_contradictory_site_ownership_note_is_not_confirmed(self):
        for note in ('This is not their official website.','Possible third-party website.','Unknown if this is their site.','هذا مو موقعهم الرسمي'):
            rows=clean()+[obs('standalone','confirmed','https://example.com/brand',profile_url=P,note=note)]
            self.assertEqual(result(rows)['status'],'pending',note)
    def test_placeholder_city_unverified(self):
        for city in ('unknown city','غير محدد','1234','N/A'):
            rows=clean();rows[0]['city']=city
            self.assertEqual(result(rows,city=city)['status'],'pending',city)
