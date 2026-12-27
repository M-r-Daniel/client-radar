"""Regression for flattened first-party service lists; synthetic observations only."""
import unittest

from clientradar.agency33 import _service_text, advertises_web_services, qualify_agency

P='https://www.instagram.com/fictional.nebula.qa'
NOW='2026-12-22'


def observations(text, source=P, owner=P, claimed='offers_web'):
    return [
        dict(card_id='T1',kind='identity',result='marketing_agency',
             source_url=P,country='IQ',city='Erbil',checked_at=NOW),
        dict(card_id='T1',kind='profile',result='official',
             source_url=P,checked_at=NOW),
        dict(card_id='T1',kind='services',result=claimed,source_url=source,
             profile_url=owner,scope='complete_official_list',text=text,checked_at=NOW)
    ]


def evaluate(rows):
    return qualify_agency(rows,card_id='T1',now=NOW,country='IQ',city='Erbil')


class ExactServiceMenu(unittest.TestCase):
    def test_actual_regression_labels_and_flattened_menu(self):
        phrases=(
            'Web & App development',
            'Web / App development',
            'Web/App development',
            'Branding Social Media Content Creation Web Design',
            'Branding, Social Media, Content Creation, Web Design',
            'Branding • Social Media • Web Design',
            'Branding\nSocial Media\nWeb Design',
        )
        for text in phrases:
            with self.subTest(text=text):
                self.assertEqual(_service_text(text),'offer')
                self.assertEqual(evaluate(observations(text))['status'],'excluded')
                # Still not a general automatic source-of-ownership hint.
                self.assertFalse(advertises_web_services(text))

    def test_uncertain_context_stays_nonoffer(self):
        phrases=(
            'Hiring Web & App development',
            'Branding ... Web Design',
            'Branding … Web Design',
            "We don't offer Web & App development",
            'Partner: Web & App development',
            'Our client provides Web Design',
            'Branding Social Media Content Creation Web Design?',
            'Branding then we may outsource Web Design',
            'Not only Web Design',
            'Case study Web Design',
            'Web Design training',
            'Branding Social Media Content Creation Web Design for clients',
            'Web & App development not offered',
            'Branding WhatsApp Web Design',
            'Brandingweb design',
            'Web Design, not offered',
        )
        for text in phrases:
            with self.subTest(text=text):
                self.assertNotEqual(_service_text(text),'offer')
                self.assertEqual(evaluate(observations(text))['status'],'pending')

    def test_no_cross_owner_or_negative_qualification(self):
        for text in ('Web & App development',
                     'Branding Social Media Content Creation Web Design'):
            with self.subTest(text=text):
                self.assertEqual(evaluate(observations(
                    text,source='https://instagram.com/other.agency'))['status'],'pending')
                self.assertEqual(evaluate(observations(
                    text,owner='https://instagram.com/other.agency'))['status'],'pending')
                self.assertEqual(evaluate(observations(
                    text,claimed='no_web_services'))['status'],'pending')


if __name__=='__main__':
    unittest.main()
