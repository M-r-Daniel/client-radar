# معاينة طلبات العملاء من LinkedIn و X داخل ClientRadar (محلياً)

هذه الوحدة تراجع منشوراً عاماً محدداً، جلبه المشغل بشكل مصرح به وتحقق من حق استخدام المقتطف في المراجعة المحلية. ليست أداة سحب أو تصفح آلي ولا اتصال بحساب LinkedIn/X. لا تثبيت لمهارات خارجية أو API مدفوع أو اشتراكات أو حفظ كوكيز ومفاتيح. لا رسائل ولا متابعات ولا طلبات اتصال. كلفة الوحدة الإضافية صفر. تمت مراجعة Linked-API/linkedin-skills و stickerdaniel/linkedin-mcp-server دون تثبيت أو تفعيل أي منهما؛ ترخيص الكود لا يعني إذن المنصة ولا توجد موافقة على أي اشتراك أو ربط خارجي.

رؤية منشور علني لا تعني السماح بنسخه وحفظه لأغراض تجارية. استخدم مقتطفاً أصلياً قصيراً ودقيقاً بعد التحقق من الإذن، بدون أسماء أشخاص أو تفاصيل اتصال أو روابط إضافية أو نصوص خاصة أو مقتطفات ناقصة من نتائج البحث. الرابط العام الدقيق للمنشور فقط هو دليل المصدر. لا تستخدم رسائل خاصة أو منشورات مقيدة أو منقولة عن شخص آخر.

**مثال اصطناعي للاختبار فقط، ليس منشوراً حقيقياً ولا يُزار رابطه:**

```json
{
  "source": "linkedin",
  "url": "https://www.linkedin.com/feed/update/urn:li:activity:12345678901234567",
  "direct_status": "public_original",
  "source_permission_attested": true,
  "nonpersonal_excerpt_attested": true,
  "first_person_original_attested": true,
  "published_date": "2026-12-26",
  "checked_date": "2026-12-27",
  "excerpt": "نحتاج مستقل لتنفيذ مشروع تطوير موقع إلكتروني لمتجرنا في بغداد بسعر ثابت.",
  "publisher_role": "buyer",
  "target_country": "IQ",
  "service": "website",
  "market_scope": "country",
  "market_country": "IQ",
  "availability": "open"
}
```

أدخل تاريخ النشر الحقيقي وتاريخ المعاينة الفعلية، ولا تخترع تاريخاً أو بلد عميل. إذا لم يتوفر المنشور الأصلي، ضع direct_status: "unavailable" فتُعلّق النتيجة ولا تُحفظ كعميل. تأكيد الإذن والمقتطف غير الشخصي شرط إلزامي. أقصى عمر 30 يوماً، ومعاينة خلال يومين، مقتطف سطر واحد حتى 1500 حرف، JSON حتى 32 KiB. تُرفض الحقول الإضافية وإشارات الاتصال الواضحة. قواعد النص تقريبية ولا تضمن كشف أسماء الأشخاص أو بيانات الاتصال المموهة أو كل التناقضات والسياقات المنقولة. لذلك تأكيد المشغل ومراجعة المنشور الأصلي شرط أساسي؛ امتنع عن إدخال أي مقتطف مشكوك فيه.

اختيار السوق: country (بلد market_country محدد في النص)، remote_worldwide (عمل عن بعد من أي دولة مذكور بشكل صريح، احذف market_country)، remote_countries (حدد remote_countries بقائمة بلدان العراق/الخليج المذكورة فعلاً في النص، واحذف market_country)، unknown (معلق). اختر الدور buyer أو employer أو seller أو procurer أو unknown، والحالة open أو closed أو unknown. لا يفترض النظام الأهلية لمقيم عراقياً.

داخل مجلد المشروع:

```sh
python -m clientradar social-buyer-preview < reviewed-post.json > preview.json
```
أو:
```sh
python -m clientradar.buyer_post_import < reviewed-post.json > preview.json
```

في Windows CMD استخدم التحويلات أعلاه. النتيجة تعرض حالة المراجعة وتصنيف الطلب، وتحتوي record وrecords فقط عند توفر إشارة طلب عميل قابلة للمراجعة. يُفصل طلب المشروع عن التوظيف ومقدم الخدمات والمناقصات والمنشورات القديمة أو المغلقة أو الملتبسة. لا يتم تأهيل العميل تلقائياً ولا إضافة أي سجل تلقائياً. يبقى التحقق من الهوية والموقع والأهلية وإتاحة الطلب منفصلاً.

**الإضافة اليدوية ضمن النظام:** راجع ملف preview.json أولاً ووافق على حفظ الدليل، ثم استخدم الحملة اليدوية من نوع project والسجل record. يمكن تعبئة الحقول في واجهة الدليل اليدوي، أو لاستيراد السجل الكامل مع دليل المصدر استخدم API الاستيراد المحلي الحالي /api/v3/import مع معرف الحملة ومصفوفة records. لا ترسل غلاف المعاينة بالكامل كسجل، ولا تختر حملة أخرى. لا يوجد اتصال بالمنصة. يبقى السجل قيد المراجعة دون مسودة أو تواصل. تم اختبار التوافق بعينات اصطناعية وقاعدة بيانات مؤقتة وواجهة HTTP محلية، بدون أي طلب فعلي إلى LinkedIn/X.

الربط المباشر مستقبلاً يحتاج موافقة المنصة وأذونات API الرسمية وموافقة صاحب النظام على التكلفة والتخزين؛ يبقى معطلاً الآن.

المصادر:
https://www.linkedin.com/legal/user-agreement
https://www.linkedin.com/help/linkedin/answer/a1341387
https://learn.microsoft.com/en-us/linkedin/shared/authentication/getting-access
https://docs.x.com/x-api/getting-started/pricing
https://github.com/Linked-API/linkedin-skills
https://github.com/stickerdaniel/linkedin-mcp-server
https://linkedapi.io/pricing

