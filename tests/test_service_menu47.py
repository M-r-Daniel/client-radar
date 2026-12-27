"""Synthetic service-menu grammar regressions and adversarial context tests."""
import unittest

from clientradar.agency33 import (
    _service_text, advertises_web_services, qualify_agency,
)

P='https://www.instagram.com/fictional.nebula.qa'
NOW='2026-12-22'


def evaluate(text, source=P, scope='explicit_offer', result='offers_web'):
    return qualify_agency([
        dict(card_id='T1', kind='identity', result='marketing_agency',
             source_url=P, country='IQ', city='Erbil', checked_at=NOW),
        dict(card_id='T1', kind='profile', result='official',
             source_url=P, checked_at=NOW),
        dict(card_id='T1', kind='services', result=result,
             source_url=source, profile_url=P, scope=scope,
             text=text, checked_at=NOW)
    ], card_id='T1', country='IQ', city='Erbil', now=NOW)


class ServiceMenu47(unittest.TestCase):
    def test_synthetic_cases_and_general_variants(self):
        phrases=(
            'تصميم وبرمجة المواقع الإلكترونية، وصيانة وتطوير مواقع الويب.',
            'بناء المواقع، وتطوير المتاجر الإلكترونية.',
            'نطور المواقع، ونصمم صفحات الهبوط.',
            'responsive website design, ecommerce platforms',
            'responsive web development, e-commerce platform',
            'mobile-first web design • content creation',
            'Web Development: Web sites and web apps created as business tools, not brochures.',
            'Responsive web design: Websites and web apps developed as products, not a brochure',
        )
        for text in phrases:
            with self.subTest(text=text):
                self.assertEqual(_service_text(text), 'offer')
                self.assertEqual(evaluate(text)['status'], 'excluded')

    def test_arabic_denial_hiring_third_party_and_detached_conjunction(self):
        phrases=(
            'وتطوير وصيانة الويب سايت',
            'نحتاج موظفين، وتصميم المواقع.',
            'نبحث عن شركة، وتصميم المواقع.',
            'نبحث عن شركة برمجة وتصميم المواقع، وتطوير وصيانة الويب سايت.',
            'شريكنا يقدم خدمة برمجة المواقع، وتطوير وصيانة الويب سايت.',
            'لا نقدم خدمة تصميم المواقع، وتطوير وصيانة الويب سايت.',
            'تصميم المواقع، ولا نطور مواقع إلكترونية.',
            'برمجة وتصميم المواقع والتطبيقات، مثال، وتطوير وصيانة الويب سايت.',
            'تصميم وبرمجة المواقع الإلكترونية، وصيانة وتطوير مواقع الويب؟',
            'تصميم المواقع، وتطوير المواقع يتم عن طريق شركة أخرى.',
            'تصميم المواقع، وتطوير المواقع غير متوفر حاليا.',
            'تصميم المواقع، وتصميم المواقع غير مقدم من قبلنا.',
            'تصميم المواقع، وتصميم المواقع نريد موظف.',
            'تصميم وبرمجة المواقع الإلكترونية، وصيانة وتطوير مواقع الويب هو عمل وكالة اخرى.',
            'تصميم المواقع، وتطوير المواقع لا.',
            'تصميم المواقع، وتطوير المواقع متوقف.',
            'تصميم المواقع، وتطوير المواقع خدمة خارجية.',
            'تصميم المواقع، وتطوير المواقع مثال فقط.',
            'تصميم المواقع، وتطوير المواقع مطلوب مصمم.',
            'تصميم المواقع غير متوفر حاليا، وتطوير المواقع',
            'تصميم المواقع يتم عن طريق شركة أخرى، وتطوير المواقع',
            'تصميم المواقع نريد موظف، وتطوير المواقع',
            'تصميم المواقع ليس عملنا، وتطوير المواقع',
            'تصميم المواقع لا، وتطوير المواقع',
            'تصميم المواقع تعليم فقط، وتطوير المواقع',
            'تصميم المواقع، تطوير المواقع غير متوفر، وصيانة وتطوير المواقع',
            'تصميم المواقع، وتطوير المواقع، هذه الخدمات ليست لنا',
            'تصميم المواقع، وتطوير المواقع، لا نقدمها حالياً',
            'تصميم المواقع، وتطوير المواقع، غير متاحة حالياً',
            'تصميم المواقع، وتطوير المواقع، خدمات شريكنا',
            'تصميم المواقع، وتطوير المواقع، نبحث عن شريك',
            'تصميم المواقع، وتطوير المواقع، نحتاج موظفين',
            'تصميم المواقع؛ وتطوير المواقع؛ مثال سابق',
            'تصميم المواقع، وتطوير المواقع،',
            'تصميم المواقع، وتطوير المواقع. ليست خدمتنا',
            'تصميم المواقع، وتطوير المواقع..',
        )
        for text in phrases:
            with self.subTest(text=text):
                self.assertNotEqual(_service_text(text), 'offer')
                self.assertEqual(evaluate(text)['status'], 'pending')

    def test_bare_categories_modifiers_and_english_negative_context(self):
        phrases=(
            'e-commerce platforms',
            'responsive websites',
            'mobile-first websites',
            'Responsive web pages, sample catalogues and ways to place requests.',
            'Websites and web apps; Mobile apps',
            'responsive web design tutorial, e-commerce platforms',
            'Hiring responsive website design, ecommerce platforms',
            'Partner: responsive website design, ecommerce platforms',
            'Our client provides responsive website design, ecommerce platforms',
            'responsive website design, ecommerce platforms not offered',
            'responsive website design, ecommerce platforms?',
        )
        for text in phrases:
            with self.subTest(text=text):
                self.assertNotEqual(_service_text(text), 'offer')
                self.assertEqual(evaluate(text)['status'], 'pending')

    def test_generic_not_remains_actual_denial_or_uncertainty(self):
        phrases=(
            'Website Development: Websites and web platforms built as products, not websites.',
            'Website Development: We do not build sites, not brochures.',
            'Website Development: Websites built as products, not brochures or websites.',
            'Website Development: not brochures',
            'Website Development: We train staff, not brochures.',
            'Website Development: Partner builds websites as products, not brochures.',
            'Website Development: Web platforms built as products, not only brochures.',
            'Website Development: Web platforms built as products, not brochures?',
            'Website Development: Web platforms built as products, not brochures, previously.',
        )
        for text in phrases:
            with self.subTest(text=text):
                self.assertNotEqual(_service_text(text), 'offer')
                self.assertEqual(evaluate(text)['status'], 'pending')

    def test_source_binding_remains_strict(self):
        phrases=(
            'تصميم وبرمجة المواقع الإلكترونية، وصيانة وتطوير مواقع الويب.',
            'responsive website design, ecommerce platforms',
            'Web Development: Web sites and web apps created as business tools, not brochures.',
        )
        for text in phrases:
            with self.subTest(text=text):
                self.assertEqual(evaluate(text,source='https://instagram.com/other')['status'], 'pending')
                self.assertEqual(evaluate(text,scope='complete_official_list',result='no_web_services')['status'], 'pending')


if __name__=='__main__':
    unittest.main()
