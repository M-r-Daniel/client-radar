'use strict';
(() => {
  const key='clientradar.interfaceLanguage';
  // Browser language is only a first-visit default. Explicit ar/en always wins.
  let locale=/^ar(?:-|$)/i.test(globalThis.navigator?.language||'')?'ar':'en';
  try { const saved=localStorage.getItem(key); if (saved==='ar'||saved==='en') locale=saved; } catch (_) {}
  const t=(ar,en)=>locale==='en'?en:ar;
  // Exact, field-scoped translations of application-owned server strings only.
  // Never call ownedMessage on user notes, evidence, query text or source payloads.
  const ownedMessages={
  "agency": {
    "الدليل مو مربوط بنفس بطاقة الجهة.": "The evidence is not bound to this business card.",
    "أكو دليل ناقص أو بصيغة غير صالحة.": "Some evidence is missing or invalid.",
    "أكو دليل قديم ويحتاج مراجعة جديدة.": "Some evidence is outdated and requires a fresh review.",
    "تاريخ التحقق بالمستقبل.": "The verification date is in the future.",
    "بعض الأدلة محجوبة أو غير محسومة أو متعارضة.": "Some evidence is blocked, unresolved, or conflicting.",
    "تعذّر ربط الدليل بنفس الحساب الرسمي.": "The evidence could not be linked to the same official account.",
    "الموقع الجغرافي الموثق ما يطابق نطاق البحث.": "The verified location does not match the search area.",
    "الجهة الموثقة ليست وكالة تسويق.": "The verified business is not a marketing agency.",
    "ما توثّق نشاط وكالة تسويق وبلدها ومدينتها من الحساب الرسمي.": "The official account does not verify agency activity, country and city.",
    "ما توثّق حساب عام رسمي لنفس الجهة.": "An official public account for this business has not been verified.",
    "روابط الحساب والصفحات الوسيطة ما انحسمت.": "The account links and link-page destinations remain unresolved.",
    "ما اكتمل توثيق بحث موجّه بالمدينة واسم الجهة وحسابها.": "The targeted search by city, business name and account has not been fully documented.",
    "ماكو قائمة خدمات رسمية كاملة أو نفي صريح لخدمات المواقع.": "No complete official service menu or explicit denial of website services has been documented.",
    "أكو رابط خارجي أو تحويل غير محسوم؛ يحتاج تحديد مالكه ووجهته.": "An external link or redirect remains unresolved; identify its destination and owner.",
    "نص الخدمات مبهم أو يتعارض ويا النتيجة المسجلة.": "The service text is ambiguous or conflicts with the recorded result.",
    "أكو موقع مستقل موثّق للجهة، حتى لو مستضاف مجاناً.": "An independent website has been verified for the business, even if hosted for free.",
    "الجهة تعلن تقديم تصميم أو تطوير المواقع.": "The business advertises website design or development services.",
    "وكالة تسويق؛ ما ظهر موقع مستقل ضمن الفحص الموثق، وما ظهرت خدمات مواقع ضمن الدليل الرسمي.": "Marketing agency; no independent website was observed in the documented checks, and no website services appeared in the official evidence.",
    "مستبعد من حملة وكالات التسويق.": "Excluded from the marketing agency campaign.",
    "قيد التحقق؛ مو جاهز للتواصل.": "Verification pending; not ready for contact.",
    "الجهة تعرض بناء برمجيات أو تطبيقات أو أنظمة أعمال، حتى لو لم تعرض تصميم مواقع.": "The business offers software, app or business system development, even if it does not offer website design.",
    "النص يذكر برمجيات بسياق غير محسوم؛ لا يُفسّر تلقائياً كخدمة للوكالة أو كنفي.": "The text mentions software in an unresolved context; it cannot automatically be treated as an agency service or a denial.",
    "نفي تصميم المواقع وحده لا ينفي تقديم تطوير برامج أو تطبيقات. افحص القائمة الرسمية أو تصريحاً يشمل البرمجيات.": "Denial of website design alone does not rule out software or app development. Review the official menu or a statement covering software.",
    "يلزم ربط بطاقة المنشأة بحسابها الرسمي المطابق، لا بسجل دليل أو اسم مشابه.": "Link the business card to its matching official account, not a directory listing or similar name.",
    "سجّل فحص سابق دليلاً إيجابياً على موقع أو خدمة ويب. لا تُمحى هذه النتيجة باستبدال الفحص.": "A prior review recorded positive evidence of a website or web service. Replacing the review does not erase this result.",
    "هناك دليل إيجابي مؤرخ في سجل المصدر لموقع مستقل أو لخدمات مواقع. لا يُلغى بحذف خانة من استيراد لاحق.": "The source record contains dated positive evidence of an independent website or website services. Removing a field in a later import does not cancel it.",
    "يوجد دليل إيجابي سابق غير حديث؛ يلزم إعادة التحقق قبل اعتبار الوكالة مطابقة.": "Prior positive evidence is no longer recent; verify again before treating the agency as a match.",
    "يوجد في البطاقة دليل ملكية موقع مستقل؛ تحقق من تاريخه قبل أي اعتبار للمطابقة.": "The card contains evidence of independent website ownership; verify its date before treating the agency as a match.",
    "الموقع الموثق في البطاقة يتعارض مع المراجعة الجديدة؛ تحقق من الفرع والهوية.": "The card's verified location conflicts with the new review; verify the branch and identity.",
    "تعارض في هوية المنشأة؛ البطاقة غير محسومة.": "The business identity conflicts; the card remains unresolved.",
    "موجود رابط موقع غير محسوم في البطاقة؛ افحصه وحدد مالكه قبل المطابقة.": "The card contains an unresolved website link; inspect it and identify its owner before matching.",
    "تغيّر سجل المصدر بعد توثيق الفحص؛ أعد مراجعة الهوية والخدمات والأدلة.": "The source record changed after the review was documented; check identity, services and evidence again.",
    "البطاقة مرفوضة أو عليها منع قائم؛ لا تُدرج ضمن النتائج المطابقة.": "The card is rejected or blocked; do not include it among matching results.",
    "المعايير البحثية متحققة لكن السجل يتطلب مراجعة لمنع التكرار.": "The research criteria are met, but the record requires review to prevent duplication."
  },
  "plan": {
    "الشركة والمدينة": "Business and city",
    "طابق اسم الجهة ومدينتها ونشاطها التسويقي على مصدر رسمي. تشابه الاسم أو تصنيف الخريطة وحده ما يكفي.": "Match the business name, city and marketing activity on an official source. A similar name or map category alone is insufficient.",
    "الحساب الرسمي": "Official account",
    "ثبّت أن الحساب تابع لنفس الشركة، من رابط متبادل أو وصف وموقع متطابقين مع مصدر مستقل. لا تخمّن المعرّف.": "Confirm the account belongs to the same company through reciprocal links or a description and location matched to an independent source. Do not guess the handle.",
    "روابط البايو": "Bio links",
    "افحص الروابط الظاهرة في الحساب الرسمي، بما فيها وجهات صفحة الروابط. المتجر أو البورتفوليو المستقل يحسب موقع حتى لو على استضافة مجانية. رابط تواصل أو دليل مو موقع للشركة. إذا وجهة محجوبة أو ملكيتها مو واضحة، يبقى الملف قيد التحقق.": "Inspect visible links on the official account, including destinations on link pages. An independent store or portfolio counts as a website even on free hosting. A contact or directory link is not a company website. If a destination is blocked or ownership is unclear, keep the record pending.",
    "بحث الموقع": "Website search",
    "ابحث مرة باسم الشركة ومدينتها ومرة بمعرّفها الرسمي. راجع الصفحات الأصلية ذات الصلة وسجّل الاستعلامين والروابط الفعلية، مو مقتطفات الفهرس. غياب نتائج البحث مو إثبات.": "Search once by company name and city and once by its official handle. Review relevant original pages and record both searches and actual links, not index snippets. No search results is not proof of absence.",
    "قائمة الخدمات": "Service menu",
    "اقرأ قائمة الخدمات الكاملة المنشورة من الشركة أو تصريحاً صريحاً منها. ميّز بين بيع تصميم المواقع والمتاجر وبين إعلان وظيفة مطوّر أو شغل سوّته للغير كتصوير. إذا ماكو غير نبذة مختصرة، لا تحسم.": "Read the company's complete published service menu or explicit statement. Distinguish selling websites or stores from hiring a developer or doing other client work such as photography. Do not draw a conclusion from a short bio alone.",
    "هاي خطوات تحقق، مو دليل إن الشركة بلا موقع أو بلا خدمات مواقع.": "These are verification steps, not evidence that the company has no website or website services.",
    "المصدر المحجوب أو القديم أو المتعارض يبقى قيد التحقق. لا تتجاوز تسجيل الدخول أو CAPTCHA ولا تراسل الشركة.": "Blocked, outdated or conflicting sources remain pending. Do not bypass login or CAPTCHA, and do not contact the company.",
    "المدينة والبلد مو متطابقين أو خارج نطاق الحملة؛ ثبّت السوق قبل البحث.": "City and country do not match or fall outside the campaign; confirm the market before searching.",
    "اسم تجاري علني صالح مطلوب؛ لا تستخدم هواتف أو إيميلات أو عناوين خاصة للبحث.": "A valid public business name is required; do not search using private phone numbers, email addresses or addresses.",
    "اسم الشركة والمدينة: ابحث عن حضورها الرسمي.": "Company name and city: search for its official presence.",
    "ابحث عن مصدر يثبت المدينة؛ البلد وحده ما يغطي فحص الاسم والمدينة.": "Find a source verifying the city; the country alone does not satisfy the name-and-city check.",
    "استعلام المعرّف: استخدمه بعد تأكيد أن الحساب للشركة.": "Handle query: use after confirming that the account belongs to the company.",
    "استعلام المعرّف ينتظر رابط الحساب الرسمي؛ ما أنشأنا معرّفاً من الاسم.": "The handle query awaits an official account link; no handle was invented from the name.",
    "دوّر على القائمة الرسمية، وليس فقط نتائج تذكر اسم الشركة.": "Look for the official service menu, not merely results mentioning the company."
  },
  "social": {
    "ربط الحساب بهذه الجهة غير مثبت.": "The link between this account and the business is not verified.",
    "تحقّق من ملكية حساب النشاط قبل نسب أي ملاحظة إليه.": "Verify the business's account ownership before attributing observations to it.",
    "الحساب غير متاح للفحص العام؛ تعذّر الوصول لا يُثبت غياب المنشورات أو الشعار.": "The account is unavailable for public review; inability to access it does not prove absence of posts or a logo.",
    "أعد الفحص فقط عند إتاحة مشاهدة عامة مشروعة.": "Review again only when lawful public access is available.",
    "تاريخ الفحص مفقود أو مستقبلي أو مرّ عليه أكثر من 30 يوماً.": "The review date is missing, in the future, or over 30 days old.",
    "حدّث الملاحظة بتاريخ فحص صحيح قبل اعتمادها.": "Update the observation with a valid review date before approving it.",
    "لا توجد ملاحظة دليل تشرح ما ظهر فعلياً.": "No evidence note explains what was actually visible.",
    "أضف وصفاً قصيراً لما شاهدته في رابط الحساب.": "Add a short description of what you saw at the account URL.",
    "دليل أدخله المراجع لهذا الحساب؛ ليس فحصاً آلياً مستقلاً.": "Evidence was entered by a reviewer for this account; it is not independent automated verification.",
    "تعارض في عدد المنشورات أو توقيتها؛ لم يعتمد نشاط الحساب.": "Post count or timing conflicts; account activity has not been accepted.",
    "راجع عداد الحساب وتاريخ آخر منشور ظاهر.": "Check the account counter and date of the latest visible post.",
    "عدد العناصر الظاهرة في صفحة جزئية ليس عداد الحساب.": "The number of items visible on a partial page is not the account post counter.",
    "وثّق عداد المنصة أو مشاهدة عامة كاملة بدلاً من عدّ المربعات الظاهرة.": "Document the platform counter or full public view instead of counting visible tiles.",
    "عمر أحدث منشور ظاهر وقت الفحص: 90 يوماً أو أكثر.": "The latest visible post was at least 90 days old at the review time.",
    "أحدث منشور ظاهر عمره أقل من 90 يوماً وقت الفحص.": "The latest visible post was under 90 days old at the review time.",
    "وثّق تاريخ أحدث منشور ظاهر إذا أردت تقييم نشاط النشر.": "Document the date of the latest visible post to evaluate posting activity.",
    "شعار ظاهر في صورة الحساب حسب الملاحظة.": "A logo was visible in the account image according to the observation.",
    "لا يظهر شعار في صورة هذا الحساب؛ هذا لا يثبت أن النشاط بلا شعار.": "No logo was visible in this account image; that does not establish the business has no logo.",
    "صورة عادية أو غير واضحة لا تكفي للحكم؛ تحقّق من صورة الحساب.": "An ordinary or unclear image is insufficient for a conclusion; check the account image.",
    "الملاحظات بنفس التاريخ متعارضة؛ النتيجة غير مؤكدة.": "Observations on the same date conflict; the result is unverified.",
    "راجع الحساب يدوياً وسجّل ملاحظة أحدث مؤرخة.": "Review the account manually and record a newer dated observation."
  },
  "error": {
    "حقول غير صالحة": "Invalid fields"
  }
};
  function ownedMessage(group,value) {
    if(locale!=='en'||typeof value!=='string')return value;
    if(!Object.hasOwn(ownedMessages,group))return value;
    const dictionary=ownedMessages[group];
    if(Object.hasOwn(dictionary,value))return dictionary[value];
    if(group==='social'){
      const match=/^العدد المرصود لهذا الحساب في تاريخ الفحص: (\d+)\.$/.exec(value);
      if(match)return 'Observed account post count at review time: '+match[1]+'.';
    }
    return value;
  }
  window.CRLang=Object.freeze({locale,t,ownedMessage});
  document.documentElement.lang=locale;
  document.documentElement.dir=locale==='en'?'ltr':'rtl';
  const dictionary={"ClientRadar | مركز الفرص":"ClientRadar | Opportunity center","انتقل إلى المحتوى":"Skip to content","ClientRadar الصفحة الرئيسية":"ClientRadar home","مركز الفرص · 3.4":"Opportunity center · 3.4","التنقل":"Navigation","نظرة عامة":"Overview","حملات البحث":"Search campaigns","الفهرسة بدون AI":"Indexing without AI","لوحة الفرص":"Opportunity board","المصادر":"Sources","أدوات التحليل السابقة ↗":"Previous analysis tools ↗","محلي وخاص":"Local and private","لا إرسال تلقائي. المسودات للمراجعة فقط.":"No automatic sending. Drafts are for review only.","مساحة العمل / 3.4":"Workspace / 3.4","اكتشف فرصتك التالية.":"Discover your next opportunity.","من البحث إلى قرار واضح، مع أدلة ودرجات ثقة منفصلة عن الأولوية.":"From discovery to a clear decision, with evidence and confidence scores kept separate from priority.","تحديث البيانات":"Refresh data","إحصاءات مساحة العمل":"Workspace statistics","الحملات":"Campaigns","محفوظة محلياً":"Stored locally","فرص مكتشفة":"Discovered opportunities","نتائج فريدة":"Unique results","قيد المراجعة":"Under review","تحتاج قراراً أو دليلاً":"Need a decision or evidence","معتمدة":"Approved","مراجعة محلية مكتملة":"Local review complete","01 / البحث":"01 / Search","حملة جديدة":"New campaign","حدّد نوع الفرصة والقطاع والمصدر.":"Choose the opportunity type, sector and source.","ماذا تبحث عنه؟":"What are you looking for?","مثلاً: مطاعم أربيل تحتاج منيو رقمي":"e.g. Erbil restaurants needing a digital menu","نوع الفرصة":"Opportunity type","أعمال وشركات":"Businesses and companies","وكالات تسويق: بلا موقع مستقل ولا خدمة تطوير برمجيات ضمن المصادر المفحوصة":"Marketing agencies: no independent website or software development service in the reviewed sources","مشاريع مطلوبة":"Requested projects","وظائف":"Jobs","مناقصات":"Tenders","البلد":"Country","العراق":"Iraq","السعودية":"Saudi Arabia","الإمارات":"United Arab Emirates","الكويت":"Kuwait","قطر":"Qatar","البحرين":"Bahrain","عُمان":"Oman","المدينة":"City","أربيل":"Erbil","القطاع":"Sector","مطاعم، تجارة، صحة …":"Restaurants, retail, health …","الخدمة":"Service","لغة البحث":"Search language","العربية":"Arabic","کوردی (سۆرانی)":"Kurdish (Sorani)","المصدر":"Source","بحث الويب العام":"General web search","وظائف منشورة":"Published jobs","ملف أماكن محلي":"Local places file","أماكن Overture · مركز مدينة مدعومة":"Overture places · supported city center","مناقصات البنك الدولي":"World Bank procurement","إدخال دليل عام":"Enter public evidence","اكتشاف وكالات التسويق":"Marketing agency discovery","ملفات الشركات وصفحات روابطها أولاً":"Company profiles and their link pages first","بحث ويب عام للمقارنة":"General web search for comparison","إنشاء الحملة لا يرسل رسائل؛ تشغيل البحث خطوة مستقلة.":"Creating a campaign does not send messages; running search is a separate step.","إنشاء حملة":"Create campaign","حملاتي":"My campaigns","جارٍ تحميل الحملات…":"Loading campaigns…","02 / الإدخال":"02 / Input","إضافة دليل أو ملف أماكن":"Add evidence or a places file","أضف معلومات عامة لحملة موجودة؛ لا تُعدّ مدخلاتك موثقة تلقائياً.":"Add public information to an existing campaign; your entries are not automatically verified.","إضافة سجل واحد من منشور أو موقع عام":"Add one record from a public post or website","الحملة":"Campaign","المصدر العام":"Public source","معرف المصدر الأصلي":"Original source ID","العنوان":"Title","رابط الدليل الأصلي":"Original evidence URL","البلد (كما في الدليل)":"Country (as in the evidence)","غير محسوم":"Undetermined","المدينة (كما في الدليل)":"City (as in the evidence)","تاريخ النشر":"Publication date","نمط العمل (للوظائف)":"Work arrangement (jobs)","غير معروف":"Unknown","حضوري":"On-site","هجين":"Hybrid","عن بعد":"Remote","نطاق العمل عن بعد":"Remote work scope","غير معروف / لا ينطبق":"Unknown / not applicable","عالمي":"Worldwide","دول محددة":"Specific countries","رموز دول العمل، بفواصل":"Work country codes, comma-separated","مقتطف من الدليل":"Evidence excerpt","سيُسجّل الدليل كغير محقق حتى تراجعه.":"Evidence will be marked unverified until you review it.","إضافة للمراجعة":"Add for review","استيراد ملف أماكن من مجلد imports المحلي":"Import a places file from the local imports folder","اسم الملف فقط":"Filename only","مزود البيانات":"Data provider","إصدار البيانات":"Data release","تاريخ الاطلاع":"Access date","أؤكد أن هذا ملف تصدير عام ومرخّص، وأنني ألتزم بإسناد مصدره.":"I confirm this is a licensed public export and I will credit its source.","يلزم وضع ملف التصدير بنفسك في imports. عدم وجود موقع في الملف ليس دليلاً على عدم امتلاكه.":"Place the exported file in imports yourself. A missing website field is not proof that the business has no website.","استيراد الملف":"Import file","محرك محلي · بدون AI":"Local engine · No AI","البحث والفهرسة والتحقق":"Search, indexing and verification","بيانات عامة محفوظة ومصادر خرائط مرخّصة. النتيجة مؤشر للمراجعة وليست تأهيلاً.":"Saved public data and licensed map sources. A result is a review indicator, not qualification.","جارٍ قراءة حالة الفهرس…":"Reading index status…","بناء أو تحديث فهرس بيانات عامة":"Build or update a public data index","نوع الملف":"File type","أرشيف بحث ClientRadar JSON":"ClientRadar JSON research archive","اسم الملف داخل imports":"Filename in imports","تاريخ إصدار OSM (إن استُخدم)":"OSM release date (if used)","أؤكد أن الملف بيانات أعمال عامة مرخّصة ومسموح باستخدامها":"I confirm this file contains licensed public business data authorized for use","فهرسة محلية":"Index locally","أرشيف البحث":"Research archive","اسم الجهة أو المدينة أو رابط الحساب":"Business name, city or profile URL","شركة تسويق بغداد":"Baghdad marketing company","بحث بدون AI":"Search without AI","اقتراح التكرارات":"Suggest duplicates","مراجعة بالأدلة المحفوظة":"Review saved evidence","نتائج OSM: اختر حملة عراقية من نوع وكالات التسويق، ثم أضف سجلاً واحداً للمراجعة اليدوية.":"OSM results: select an Iraqi marketing agency campaign, then add one record for manual review.","اختر حملة عراقية":"Select an Iraqi campaign","03 / القرار":"03 / Decision","افحص المصدر والسبب قبل الموافقة على أي مسودة.":"Check the source and rationale before approving any draft.","مطابقة الوكالات":"Agency fit","كل المسارات":"All tracks","الوكالات المطابقة فقط":"Matching agencies only","وكالات بانتظار أدلة":"Agencies awaiting evidence","وكالات مستبعدة":"Excluded agencies","كل الحملات":"All campaigns","الحالة":"Status","الكل":"All","جديد":"New","مراجعة":"Review","معتمد":"Approved","مرفوض":"Rejected","محظور":"Blocked","التأهيل":"Qualification","مؤهل":"Eligible","مستبعد":"Excluded","الترتيب":"Sort","الأولوية الأعلى":"Highest priority","الثقة الأعلى":"Highest confidence","تاريخ الجهة":"Business history","كل السجلات":"All records","تواصل سابق موثّق":"Verified previous contact","بحث سابق موثّق":"Verified previous research","تطابق محتمل":"Possible match","عدم التواصل":"Do not contact","دليل الحساب الاجتماعي":"Social account evidence","كل الحالات":"All statuses","صفر منشورات مرصودة":"Zero posts observed","لا شعار ظاهر في صورة الحساب":"No visible logo in the profile image","لا توجد بيانات بعد.":"No data yet.","تشغيل محلي محدود":"Limited local execution","طابور البحث ونتائج المصادر":"Search queue and source results","الطابور يبقى محفوظاً بعد الإغلاق، لكن ما يتصل بأي مصدر إلا لما تضغط تشغيل. يحترم مهلة كل مصدر، وتكدر تشغّل مصدراً آخر جاهزاً بدل تكرار نفس الطلب.":"The queue is saved after closing, but it does not contact any source until you run it. It respects source cooldowns; run another ready source instead of repeating the same request.","نتيجة كل مصدر":"Results by source","الرابط المؤقت مو عميل، وإعلان الوظيفة أو المناقصة مو طلب شراء. معدل الدقة ما نحسبه من بيانات بعد ما راجعها أحد.":"A temporary link is not a client, and a job or tender posting is not a purchase request. Accuracy is not calculated from unreviewed data.","04 / التغطية":"04 / Coverage","المصادر وحالتها":"Sources and their status","جارٍ تحميل المصادر…":"Loading sources…","النتيجة المكتشفة ليست بالضرورة مؤهلة. لا يتم تجاوز قيود المنصات أو استخدام واجهات مدفوعة تلقائياً.":"A discovered result is not necessarily eligible. Platform restrictions are never bypassed, and paid APIs are not used automatically.","سجلّك المحلي":"Your local history","استيراد تاريخ البحث والتواصل":"Import research and contact history","ضع ملف CSV في مجلد imports المحلي. المعاينة لا تغيّر السجل، والحفظ يحتاج تأكيدك. الاسم المتشابه وحده لا يثبت تواصلاً.":"Put the CSV file in the local imports folder. Preview does not change history; saving requires your confirmation. Similar names alone do not prove contact.","صيغة الملف":"File format","الأعمدة المطلوبة:":"Required columns:","أضف رابط الحساب الموثق أو معرّف المصدر لتمييز الجهات المتشابهة. في حال إضافة profile_url يجب توثيق ملكية الحساب صراحةً بوضع profile_owner_verified=true. لا تضعها لحساب غير موثّق. استخدم التاريخ بصيغة YYYY-MM-DD.":"Add the verified profile URL or source ID to distinguish similar businesses. When supplying profile_url, explicitly verify account ownership by setting profile_owner_verified=true. Do not set it for an unverified account. Use YYYY-MM-DD dates.","اسم ملف CSV محلي":"Local CSV filename","معاينة بدون حفظ":"Preview without saving","ClientRadar 3.3 · البيانات محلية · لا توجد وظيفة إرسال رسائل":"ClientRadar 3.3 · Local data · No message-sending feature","ClientRadar · محرك بحث محلي":"ClientRadar · Local search engine","رادار العملاء والفرص":"Client and opportunity radar","معاينة محلية مستقلة. لا تبحث من الإنترنت، لا تراسل، ولا تعدّل قاعدة ClientRadar.":"Independent local preview. Does not search the internet, send messages, or modify the ClientRadar database.","خطة بحث":"Search plan","المسار":"Track","أنشطة تجارية":"Businesses","مشاريع طلبها مشتري":"Buyer-requested projects","السوق":"Market","القطاع (للأنشطة)":"Sector (businesses)","مطعم":"Restaurant","الخدمة (للفرص)":"Service (opportunities)","حضّر عبارات البحث":"Prepare search queries","العبارات بالعربي والسوراني والإنجليزي. نتائج البحث العامة ليست دليل تحقق.":"Queries are in Arabic, Sorani and English. General search results are not verification evidence.","صفحة البحث التالية":"Next search page","فحص دليل منشور":"Review published evidence","ألصق بيانات المراجعة المنظمة وفق مثال الدليل، بدون أي معلومات خاصة.":"Paste structured review data using the evidence example, without private information.","دليل بصيغة JSON":"Evidence in JSON format","افحص الدليل محلياً":"Review evidence locally","ورشة تقييم الفرص":"Opportunity assessment workbench","فحص دليل موقع محفوظ، تقدير ملاءمة طلب مشتري، مسودة محلية أو معاينة CRM بدون إرسال أو مزامنة.":"Review saved website evidence, assess a buyer request, create a local draft or preview CRM without sending or syncing.","الأداة":"Tool","عرض الأدوات الخمس":"Show all five tools","تدقيق الموقع وخطوات التحقق":"Website audit and verification steps","تقييم طلب المشتري":"Buyer request assessment","دليل عام مراجع بصيغة JSON":"Reviewed public evidence in JSON format","نفّذ محلياً":"Run locally","المصادر والأدوات":"Sources and tools","بيانات الأماكن تستورد محلياً بالأمر import-poi. كل سجل يظل للمراجعة.":"Import places data locally using import-poi. Every record remains subject to review.","عرض حالة الموصلات":"Show connector status"};
  // Only translate initial HTML chrome with this walker. Server payloads, user input
  // and evidence are never visited by it.
  if(locale==='en'){
    const walker=document.createTreeWalker(document.documentElement,NodeFilter.SHOW_TEXT);
    for(let n=walker.nextNode();n;n=walker.nextNode()){
      const parent=n.parentElement;
      if(!parent||parent.closest('script,style,textarea,[data-language-switch]'))continue;
      const orig=n.nodeValue, trimmed=orig.trim();
      if(Object.hasOwn(dictionary,trimmed)){
        n.nodeValue=orig.replace(trimmed,()=>dictionary[trimmed]);
      }
    }
    for(const el of document.querySelectorAll('[aria-label],[placeholder],[title]')){
      if(el.closest('[data-language-switch]'))continue;
      for(const attr of ['aria-label','placeholder','title']){
        const value=el.getAttribute(attr);
        if(value!==null&&Object.hasOwn(dictionary,value))el.setAttribute(attr,dictionary[value]);
      }
    }
  }
  for(const el of document.querySelectorAll('[data-ui-language-note]')){
    el.textContent=t('لغة الواجهة فقط. تبقى الأدلة والنصوص الأصلية بلغتها، وقد تتوفر بعض رسائل الخادم بالعربية فقط.','Interface language only. Evidence and original text retain their language; some server messages are available only in Arabic.');
  }
  let dirty=false;
  document.addEventListener('input',e=>{if(e.target.closest?.('form'))dirty=true;});
  document.addEventListener('change',e=>{if(e.target.closest?.('form'))dirty=true;});
  for(const button of document.querySelectorAll('[data-ui-lang]')){
    const value=button.dataset.uiLang;
    button.setAttribute('aria-pressed',String(value===locale));
    button.addEventListener('click',()=>{
      if(value===locale||!['ar','en'].includes(value))return;
      if(dirty&&!window.confirm(t('تغيير لغة الواجهة يعيد تحميل الصفحة. قد تضيع تغييرات النماذج غير المحفوظة. هل تتابع؟','Changing the interface language reloads the page. Unsaved form changes may be lost. Continue?')))return;
      try { localStorage.setItem(key,value); }
      catch (_) { window.alert(t('تعذّر حفظ لغة الواجهة في المتصفح.','Could not save the interface language in this browser.')); return; }
      window.location.reload();
    });
  }
})();
