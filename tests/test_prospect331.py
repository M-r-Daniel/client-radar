import unittest
from datetime import date
from unittest.mock import patch
from clientradar.prospect331 import profile_search, software_signal, constrain
from clientradar.agency33 import qualify_agency
from test_agency33 import clean,P
from clientradar.providers3 import search_source
class ProfileSoftware331(unittest.TestCase):
 def test_index_only_fixed_profile_hosts_and_no_persistent_snippets(self):
  spec={'kind':'business','country':'IQ','city':'Baghdad','language':'en','query':'marketing agency','discovery_mode':'profile_first'}
  with patch('clientradar.providers3.v1.discover',return_value=[
    {'provider':'agent_reach','url':'https://www.linkedin.com/company/example-firm','title':'do not retain'},
    {'provider':'agent_reach','url':'https://www.linkedin.com/in/private-individual'},
    {'provider':'agent_reach','url':'https://notlinkedin.com/company/impersonator'}]) as discover:
   out=search_source('agent_reach',spec,cursor=0);self.assertEqual(out['status'],'ok');self.assertEqual(len(out['rows']),1);self.assertTrue(out['rows'][0]['transient_only']);self.assertFalse(out['rows'][0]['title']);self.assertEqual(out['next_cursor'],1);self.assertIn('site:linkedin.com/company',discover.call_args.args[0]);self.assertEqual(discover.call_count,1)
 def test_software_offers_and_third_party(self):
  for t in ('We develop custom software and ERP systems.','Our services: mobile app development','خدماتنا: نطور تطبيقات الهاتف','ئێمە ئەپ دروست دەکەین'):
   with self.subTest(t=t):self.assertEqual(software_signal(t),'offer')
  for t in ('Our partner develops custom software','We do not develop software','Hiring a mobile app developer','Graphic design and video production','نستخدم برامج محاسبة داخلية','business development and marketing','We explain software development in a course'):
   with self.subTest(t=t):self.assertNotEqual(software_signal(t),'offer')
 def test_no_sites_alone_no_longer_full_scope(self):
  obs=clean();now=date.today().isoformat()
  for o in obs:o['checked_at']=now
  a={'status':'qualified','codes':['bounded_match'],'reasons':[]}
  obs[-1].update(scope='explicit_denial',text='We do not design websites.')
  self.assertEqual(constrain(a,obs)['status'],'pending')
  obs[-1].update(scope='complete_official_list',text='Our services: custom software development, video, social media management.')
  self.assertEqual(constrain(a,obs)['status'],'excluded')
  obs[-1]['text']='Social media management, advertising and branding.'
  self.assertEqual(constrain(a,obs)['status'],'qualified')
 def test_no_inferred_software_from_sales_of_pos(self):
  for t in ('We sell POS terminals','Our clients use a CRM','We provide mobile advertising campaigns','نبيع أجهزة نقاط البيع'):
   self.assertNotEqual(software_signal(t),'offer')
