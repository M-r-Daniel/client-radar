'use strict';
(() => {
const $ = (id) => document.getElementById(id);
const text = (v) => v == null ? '' : typeof v === 'string' ? v : String(v);
const obj = (v) => v && typeof v === 'object' && !Array.isArray(v) ? v : {};
const rows = (v) => Array.isArray(v) ? v : [];
const idOf = (v) => text(v);
const el = (tag, content, klass) => {
  const node = document.createElement(tag);
  if (content !== undefined && content !== null) node.textContent = text(content);
  if (klass) node.className = klass;
  return node;
};
const labels = {agency_fit:window.CRLang.t('وكالات تسويق: بلا موقع أو خدمة تطوير برمجيات في المصادر المفحوصة',"Marketing agencies: no website or software development service in reviewed sources"),
  overture_live:window.CRLang.t('أماكن Overture',"Overture places"),worldbank_procurement:window.CRLang.t('مناقصات البنك الدولي',"World Bank procurement"),business:window.CRLang.t('أعمال وشركات',"Businesses and companies"), project:window.CRLang.t('طلب مشروع',"Project request"), job:window.CRLang.t('وظيفة',"Job"), tender:window.CRLang.t('مناقصة',"Tender"), seller:window.CRLang.t('مقدم خدمات',"Service provider"), unknown:window.CRLang.t('غير محسوم',"Undetermined"),
  new:window.CRLang.t('جديد',"New"), review:window.CRLang.t('قيد المراجعة',"Under review"), approved:window.CRLang.t('معتمد',"Approved"), rejected:window.CRLang.t('مرفوض',"Rejected"), blocked:window.CRLang.t('محظور',"Blocked"),
  eligible:window.CRLang.t('مؤهل',"Eligible"), excluded:window.CRLang.t('مستبعد',"Excluded"), clear:window.CRLang.t('مسموح للمراجعة المحلية',"Clear for local review"), pending:window.CRLang.t('بانتظار التشغيل',"Awaiting execution"), done:window.CRLang.t('مكتملة',"Complete"), complete:window.CRLang.t('مكتملة',"Complete"), completed:window.CRLang.t('مكتملة',"Complete"), ready:window.CRLang.t('جاهزة',"Ready"), running:window.CRLang.t('قيد التنفيذ',"Running"), paused:window.CRLang.t('متوقفة مؤقتاً',"Paused"), error:window.CRLang.t('خطأ',"Error"), failed:window.CRLang.t('تعذر التشغيل',"Execution failed"),
  IQ:window.CRLang.t('العراق',"Iraq"),SA:window.CRLang.t('السعودية',"Saudi Arabia"),AE:window.CRLang.t('الإمارات',"United Arab Emirates"),KW:window.CRLang.t('الكويت',"Kuwait"),QA:window.CRLang.t('قطر',"Qatar"),BH:window.CRLang.t('البحرين',"Bahrain"),OM:window.CRLang.t('عُمان',"Oman"),ar:window.CRLang.t('العربية',"Arabic"),ku:window.CRLang.t('کوردی',"Kurdish"),en:'English',
  web:window.CRLang.t('بحث الويب العام',"General web search"),jobs:window.CRLang.t('وظائف منشورة',"Published jobs"),places:window.CRLang.t('ملف أماكن محلي',"Local places file"),manual:window.CRLang.t('إدخال يدوي',"Manual entry"),live_search:window.CRLang.t('بحث مباشر',"Live search"),live_jobs:window.CRLang.t('وظائف مباشرة',"Live jobs"),local_import:window.CRLang.t('استيراد محلي',"Local import"),manual_evidence:window.CRLang.t('دليل يدوي',"Manual evidence")
};
const reasonLabels = {"contact_block_or_identity_conflict":window.CRLang.t("تواصل محظور أو تعارض في الهوية","Contact blocked or identity conflict"),"seller_promotion_or_job_seeker":window.CRLang.t("إعلان خدمات أو طالب عمل وليس عميلًا","Service advertisement or job seeker, not a buyer"),"intent_ambiguous_or_not_observed":window.CRLang.t("نوع الطلب غير محسوم","Request intent is unclear"),"source_identity_or_public_original_missing":window.CRLang.t("ينقص رابط أصلي عام أو هوية المصدر","Missing original public link or source identity"),"verified_original_excerpt_required":window.CRLang.t("مطلوب مقتطف أصلي موثوق","Verified original excerpt required"),"publishing_identity_unverified":window.CRLang.t("هوية صاحب المنشور غير موثقة","Publisher identity not verified"),"fresh_evidence_check_required":window.CRLang.t("مطلوب إعادة فحص الدليل بتاريخ حديث","Fresh evidence check required"),"search_pointer_only":window.CRLang.t("رابط استكشاف فقط","Discovery pointer only"),"market_unverified":window.CRLang.t("سوق الفرصة غير موثق","Opportunity market not verified"),"outside_target_market":window.CRLang.t("خارج السوق المحدد","Outside the target market"),"target_city_unverified":window.CRLang.t("مدينة الحملة غير موثقة","Campaign city not verified"),"outside_target_city":window.CRLang.t("خارج المدينة المحددة","Outside the target city"),"publication_missing_future_or_inconsistent":window.CRLang.t("تاريخ النشر ناقص أو متعارض","Publication date missing or inconsistent"),"outside_30_day_recency":window.CRLang.t("المنشور أقدم من 30 يومًا","Posting is older than 30 days"),"closed_or_expired":window.CRLang.t("الفرصة مغلقة أو منتهية","Opportunity closed or expired"),"current_opening_not_verified":window.CRLang.t("لم يتم التأكد من بقاء الفرصة متاحة","Current availability not verified"),"invalid_explicit_deadline":window.CRLang.t("موعد نهائي غير صحيح","Invalid deadline"),"deadline_before_publication":window.CRLang.t("الموعد النهائي يسبق النشر","Deadline precedes publication"),"deadline_expired":window.CRLang.t("انتهى الموعد النهائي","Deadline expired"),"same_day_deadline_time_unverified":window.CRLang.t("الفرصة تنتهي اليوم دون إثبات توقيت الإغلاق","Opportunity ends today without verified closing time"),"tender_deadline_required":window.CRLang.t("موعد المناقصة النهائي مطلوب","Tender deadline required"),"applicant_from_iraq_ineligible":window.CRLang.t("المتقدم من العراق غير مؤهل","Applicants from Iraq are ineligible"),"applicant_from_iraq_eligibility_unverified":window.CRLang.t("أهلية المتقدم من العراق لم تتحقق","Iraqi applicant eligibility not verified"),"marketplace_payout_unverified":window.CRLang.t("لم يتم إثبات صلاحية الدفع عبر المنصة","Platform payout eligibility not verified"),"employment_arrangement_unverified":window.CRLang.t("نمط العمل غير موثق","Work arrangement not verified"),"remote_work_geography_unverified":window.CRLang.t("نطاق العمل عن بعد غير موثق","Remote work geography not verified"),"remote_work_from_iraq_not_served":window.CRLang.t("العمل عن بعد لا يشمل العراق","Remote work does not include Iraq"),"remote_scope_unverified_or_conflicting":window.CRLang.t("نطاق العمل عن بعد غير محسوم أو متعارض","Remote scope unclear or conflicting"),"onsite_remote_scope_conflict":window.CRLang.t("تعارض بين العمل الحضوري والعمل عن بعد","On-site and remote scope conflict"),"onsite_work_country_unverified":window.CRLang.t("بلد العمل الحضوري غير موثق","On-site work country not verified"),"onsite_job_market_not_served":window.CRLang.t("العمل الحضوري خارج السوق المستهدف","On-site work outside target market"),"target_service_unlinked_negated_or_unknown":window.CRLang.t("لا يوجد طلب مؤكد للخدمة المستهدفة","No confirmed request for target service"),"direct_service_request":window.CRLang.t("طلب مباشر للخدمة","Direct request for service"),"business_gap_not_yet_verified":window.CRLang.t("الحاجة للتحسين غير موثقة بعد","Need for improvement not yet verified"),"verified_gap_observed":window.CRLang.t("فجوة تجارية موثقة","Verified business gap"),"target_service_relevance_unverified":window.CRLang.t("صلة الفرصة بالخدمة غير موثقة","Target service relevance not verified"),"wrong_campaign_track":window.CRLang.t("الفرصة من نوع آخر غير نوع الحملة","Opportunity belongs to another campaign track"),"manual_hold":window.CRLang.t("موقوفة بمراجعة يدوية","Held for manual review")};
const suggestions = {"project":window.CRLang.t("راجع الطلب الأصلي وجهّز عرضًا محليًا مخصصًا.","Review the original request and prepare a tailored local proposal."),"business":window.CRLang.t("راجع الفجوة المرصودة؛ لا تستنتج غياب الموقع من حقل فارغ.","Review the observed gap; do not infer website absence from an empty field."),"job":window.CRLang.t("راجع رابط التقديم الرسمي ونطاق العمل والأهلية؛ لا تستخدم مسودة مبيعات.","Review the official application link, work scope and eligibility; do not use a sales draft."),"tender":window.CRLang.t("راجع وثائق المناقصة الرسمية والموعد والأهلية؛ لا تستخدم مسودة مبيعات.","Review official tender documents, deadline and eligibility; do not use a sales draft."),"seller":window.CRLang.t("لا تعامل إعلان مقدم الخدمات أو طالب العمل كعميل.","Do not treat a service provider or job seeker as a buyer."),"unknown":window.CRLang.t("تحقق من القصد والدليل الأصلي قبل الترتيب.","Verify intent and original evidence before ranking.")};
const label = (v) => labels[v] || text(v) || '—';
const badge = (v) => el('span',label(v),'badge '+(['approved','eligible','clear','complete','done','completed'].includes(v)?'good':['blocked','excluded','rejected','error','failed'].includes(v)?'bad':'warn'));
let state = {campaigns:[],cards:[],providers:[],pointers:[],queue:{}};
let busy = false;
function notice(message,kind='') {
  $('notice').hidden = false;
  $('notice').textContent = message;
  $('notice').className = 'notice'+(kind?' '+kind:'');
}
function button(c, onClick, secondary=false) {
  const n = el('button',c,secondary?'secondary':undefined);
  n.type='button'; n.disabled=busy;
  n.addEventListener('click',onClick);
  return n;
}
function safeLink(url,title,httpsOnly=false) {
  try {
    const u = new URL(text(url));
    if (!['http:','https:'].includes(u.protocol) || (httpsOnly && u.protocol!=='https:') || !u.hostname || u.username || u.password) return el('span',window.CRLang.t('رابط غير متاح',"Link unavailable"),'muted');
    const a = el('a', title || u.hostname);
    a.href=u.href; a.target='_blank'; a.rel='noopener noreferrer'; a.referrerPolicy='no-referrer'; a.dir='auto';
    return a;
  } catch (_) { return el('span',window.CRLang.t('رابط غير متاح',"Link unavailable"),'muted'); }
}
function formData(form) { return Object.fromEntries(new FormData(form).entries()); }
async function request(path,data) {
  const options={method: data===undefined?'GET':'POST',cache:'no-store',credentials:'same-origin',headers:{Accept:'application/json'}};
  if (data!==undefined) {options.headers['Content-Type']='application/json';options.body=JSON.stringify(data);}
  let response;
  try { response=await fetch(path,options); }
  catch (_) {throw new Error(window.CRLang.t('تعذر الاتصال بالخادم المحلي. تحقق من تشغيل ClientRadar.',"Could not reach the local server. Check whether ClientRadar is running."));}
  let body;
  try {body=await response.json();} catch (_) {throw new Error(window.CRLang.t('رد غير متوقع من الخادم (',"Unexpected server response (")+response.status+').');}
  if (!response.ok || body.error) throw new Error(text(window.CRLang.ownedMessage('error',body.error) || (window.CRLang.t('خطأ ',"Error ")+response.status)));
  return obj(body);
}
function setBusy(v) {
  busy=v;
  document.querySelectorAll('button').forEach(b=>{
    if(v){b.dataset.beforeBusy=b.disabled?'1':'0';b.disabled=true;}
    else if('beforeBusy' in b.dataset){b.disabled=b.dataset.beforeBusy==='1';delete b.dataset.beforeBusy;}
  });
  // Buttons created during a refresh are created disabled; render again when leaving busy.
  if(!v) render();
}
async function reload(){const result = await request('/api/v3/state');state={campaigns:rows(result.campaigns),cards:rows(result.cards),providers:rows(result.providers),pointers:rows(result.pointers),queue:obj(result.queue)};render();}
async function act(path,data,ok) {
  if(busy)return;
  setBusy(true); notice(window.CRLang.t('جارٍ التنفيذ…',"Working…"),'pending');
  let response, error;
  try {response=await request('/api/v3/'+path,data);}
  catch(e){error=e;}
  try {await reload();} catch(e){notice((error?error.message+' · ':'')+window.CRLang.t('تعذر تحديث البيانات: ',"Could not refresh data: ")+e.message,'error');setBusy(false);return;}
  setBusy(false);
  if(error){notice(error.message,'error');return;}
  const msg=typeof ok==='function'?ok(response):ok;
  notice(msg||window.CRLang.t('تم.',"Done."),response?.status==='error'||response?.status==='failed'?'error':'');
}
function selection(select,items,all) {
  const value=select.value;select.replaceChildren();
  if(all)select.append(new Option(all,''));
  if(!all&&!items.length)select.append(new Option(window.CRLang.t('أنشئ حملة أولاً',"Create a campaign first"),''));
  for(const item of items)select.append(new Option(text(item.query)||window.CRLang.t('حملة',"Campaign"),idOf(item.id)));
  if([...select.options].some(o=>o.value===value))select.value=value;
}
function campaignOptions(){
  for(const select of document.querySelectorAll('.campaign-select')){
    const selective=select.classList.contains('places-select')?state.campaigns.filter(c=>c.provider==='places'):state.campaigns;
    selection(select,selective);
  }
  selection($('campaign-filter'),state.campaigns,window.CRLang.t('كل الحملات',"All campaigns"));
}
function renderCampaigns() {
  const list=$('campaign-list');list.replaceChildren();
  if(!state.campaigns.length){list.append(el('p',window.CRLang.t('أنشئ حملة بحث للبدء.',"Create a search campaign to begin."),'empty'));return;}
  for(const c of state.campaigns){
    const card=el('article',null,'campaign'), line=el('div',null,'campaign-line'), info=el('div',null,'text');
    info.append(el('strong',c.query),el('small',[label(c.kind),label(c.country),text(c.city),text(c.sector),label(c.language),label(c.provider)].filter(Boolean).join(' · ')),badge(c.status));
    if(c.seen!==undefined)info.append(el('span',window.CRLang.t('نتائج فُحصت: ',"Results reviewed: ")+text(c.seen),'badge'));
    if(c.agency_counts)info.append(el('p',window.CRLang.t('مطابقة: ',"Matched: ")+c.agency_counts.qualified+window.CRLang.t(' · انتظار: '," · Pending: ")+c.agency_counts.pending+window.CRLang.t(' · مستبعدة: '," · Excluded: ")+c.agency_counts.excluded,'review-result'));
    if(c.note)info.append(el('small',c.note));
    line.append(info);
    if(['web','jobs'].includes(c.provider)) {
      const run=button(window.CRLang.t('تنفيذ دفعة بحث',"Run search batch"),()=>act('run',{id:c.id},r=>window.CRLang.t('نتيجة الدفعة: ',"Batch result: ")+text(r.note || label(r.status)||window.CRLang.t('اكتملت',"Complete"))+(r.added!==undefined?window.CRLang.t(' · مضاف: '," · Added: ")+text(r.added):'')));
      if(['done','completed','complete','running'].includes(c.status)||c.cursor===null)run.disabled=true;
      line.append(run);
    } else line.append(el('small',window.CRLang.t('استخدم قسم إضافة الدليل أو ملف الأماكن.',"Use the Add evidence or places file section.")));
    card.append(line);
    if(c.provider!=='manual' && c.status!=='complete' && (c.provider!=='places'||c.extract)){
      const j=rows(state.queue.jobs).find(x=>x.campaign_id===c.id && ['queued','waiting','running'].includes(x.status));
      card.append(j?button(window.CRLang.t('إلغاء من الطابور',"Cancel from queue"),()=>act('queue/cancel',{id:c.id},window.CRLang.t('تم إلغاء الدفعات التالية.',"Remaining batches cancelled.")),true):button(window.CRLang.t('أضف دفعتين للطابور',"Add two batches to queue"),()=>act('queue/add',{id:c.id,pages:2},window.CRLang.t('انضافت الحملة. التشغيل فقط عند طلبك.',"Campaign queued. It will run only at your request.")),true));
      if(!j&&c.provider==='overture_live')card.append(button(window.CRLang.t('أضف حتى ١٠٠ سجل دليل (٤ دفعات)',"Add up to 100 evidence records (4 batches)"),()=>act('queue/add',{id:c.id,pages:4},window.CRLang.t('انضافت أربع دفعات بحد أقصى. شغّل جلسة البحث عندما تكون جاهزاً.',"Up to four batches queued. Run the search session when ready.")),true));
    }
    const pointers=state.pointers.filter(p=>idOf(p.campaign_id)===idOf(c.id));
    if(pointers.length){
      const d=el('details');d.append(el('summary',window.CRLang.t('روابط استكشاف غير مؤكدة (',"Unverified discovery links (")+pointers.length+')'),el('p',window.CRLang.t('هذه مؤشرات مؤقتة وليست فرصاً موثقة. افتح المصدر الأصلي بنفسك ثم أدخل ما تحققت منه في قسم إضافة الأدلة.',"These are temporary pointers, not verified opportunities. Open the original source yourself, then enter what you verified in Add evidence."),'muted'));
      const ul=el('ul',null,'reasons');for(const p of pointers){const li=el('li');li.append(safeLink(p.url,p.title||window.CRLang.t('افتح المصدر الأصلي',"Open original source")));ul.append(li);}d.append(ul);card.append(d);
    }
    list.append(card);
  }
}
function metric(title,value,confidence=false){
  const n=Number.isFinite(Number(value))&&value!==''&&value!=null?Math.max(0,Math.min(100,Number(value))):null;
  const box=el('div',null,'score'+(confidence?' confidence':''));
  box.append(el('small',title),el('strong',n==null?'—':Math.round(n)+'/100'));
  if(n!==null){const meter=el('meter',null,'meter');meter.min=0;meter.max=100;meter.value=n;meter.setAttribute('aria-label',title);box.append(meter);}
  return box;
}
function field(form,title,name,value,opts={}){
  const wrapper=el('label',null,opts.wide?'wide':null);wrapper.append(el('span',title));let input;
  if(opts.options){input=el('select');for(const [v,l] of opts.options)input.append(new Option(l,v));}
  else if(opts.area){input=el('textarea');input.rows=opts.rows||3;input.maxLength=opts.max||3000;}
  else {input=el('input');input.type=opts.type||'text';if(['text','url'].includes(input.type))input.maxLength=opts.max||1000;}
  input.name=name;input.value=text(value);if(opts.required)input.required=true;if(opts.placeholder)input.placeholder=opts.placeholder;
  wrapper.append(input);form.append(wrapper);return input;
}
function check(group,title,name,value){const l=el('label');const i=el('input');i.type='checkbox';i.name=name;i.checked=value===true;l.append(i,document.createTextNode(title));group.append(l);}
function review(card,record,assessment) {
  const body=el('details'); body.append(el('summary',window.CRLang.t('مراجعة إثباتات المصدر وحالة التواصل',"Review source evidence and contact status")));
  const form=el('form',null,'review-form');
  field(form,window.CRLang.t('حالة المراجعة',"Review status"),'stage',card.stage || 'new',{options:['new','review','approved','rejected','blocked'].map(v=>[v,label(v)])});
  field(form,window.CRLang.t('حالة التواصل',"Contact status"),'contact_permission',card.contact_permission||record.contact_permission||'unknown',{options:[['unknown',window.CRLang.t('غير معروف / لا مسودة',"Unknown / no draft")],['blocked',window.CRLang.t('محظور',"Blocked")],['clear',window.CRLang.t('مسموح بحسب التحقق اليدوي',"Clear after manual verification")]]});
  field(form,window.CRLang.t('الرابط الأصلي',"Original link"),'url',record.url,{type:'url',wide:true,max:1200}).readOnly=true;
  field(form,window.CRLang.t('معرف المصدر الأصلي',"Original source ID"),'source_id',record.source_id,{max:350}).readOnly=true;
  field(form,window.CRLang.t('تاريخ النشر (الموثق)',"Verified publication date"),'published_at',text(record.published_at).slice(0,10),{type:'date'});
  field(form,window.CRLang.t('تاريخ الاطلاع / التحقق',"Access / verification date"),'checked_at',text(record.checked_at||record.accessed_date).slice(0,10),{type:'date'});
  field(form,window.CRLang.t('البلد (الموثق)',"Verified country"),'country',record.country||'',{options:[['',window.CRLang.t('غير محسوم',"Undetermined")],...['IQ','SA','AE','KW','QA','BH','OM'].map(v=>[v,label(v)])]});
  field(form,window.CRLang.t('المدينة (الموثقة)',"Verified city"),'city',record.city,{max:65});
  field(form,window.CRLang.t('القطاع (الموثق)',"Verified sector"),'sector',record.sector,{max:120});
  field(form,window.CRLang.t('المنشور مفتوح أو مغلق؟',"Posting open or closed?"),'availability',record.availability||'unknown',{options:[['unknown',window.CRLang.t('غير معروف',"Unknown")],['open',window.CRLang.t('مفتوح ومتاح',"Open and available")],['closed',window.CRLang.t('مغلق / منتهٍ',"Closed / expired")]]});
  field(form,window.CRLang.t('الموعد النهائي (إن وجد)',"Deadline (if any)"),'deadline',text(record.deadline).slice(0,10),{type:'date'});
  if(['job','project','tender'].includes(assessment.kind)||['job','project','tender'].includes(record.kind)){
    field(form,window.CRLang.t('أهلية المتقدم من العراق',"Eligibility for applicants from Iraq"),'eligible_from_iq',record.eligible_from_iq===true?'yes':record.eligible_from_iq===false?'no':'',{options:[['',window.CRLang.t('غير معروف',"Unknown")],['yes',window.CRLang.t('مؤهل بحسب المصدر',"Eligible according to source")],['no',window.CRLang.t('غير مؤهل بحسب المصدر',"Ineligible according to source")]]});
  }
  if(assessment.kind==='job'||record.kind==='job'){
    field(form,window.CRLang.t('نمط العمل',"Work arrangement"),'work_arrangement',record.work_arrangement||'',{options:[['',window.CRLang.t('غير معروف',"Unknown")],['onsite',window.CRLang.t('حضوري',"On-site")],['hybrid',window.CRLang.t('هجين',"Hybrid")],['remote',window.CRLang.t('عن بعد',"Remote")]]});
    field(form,window.CRLang.t('نطاق العمل عن بعد',"Remote work scope"),'remote_scope',record.remote_scope||'',{options:[['',window.CRLang.t('غير معروف / لا ينطبق',"Unknown / not applicable")],['worldwide',window.CRLang.t('عالمي',"Worldwide")],['countries',window.CRLang.t('دول محددة',"Specific countries")]]});
    field(form,window.CRLang.t('رموز دول العمل (ISO) بفواصل',"Work country codes (ISO), comma-separated"),'work_countries',rows(record.work_countries).join(', '),{max:72});
  }
  field(form,window.CRLang.t('مقتطف أصلي يدعم الادعاء',"Original excerpt supporting the claim"),'excerpt',record.excerpt,{area:true,wide:true,rows:4,max:3000});
  const group=el('div',null,'wide checklist');
  check(group,window.CRLang.t('تحققت من الأصل',"I verified the original source"),'original_verified',record.original_verified);
  check(group,window.CRLang.t('تحققت من هوية صاحب الفرصة',"I verified the opportunity owner's identity"),'identity_verified',record.identity_verified);
  check(group,window.CRLang.t('تحققت من الموقع الجغرافي',"I verified the geographic location"),'geography_verified',record.geography_verified);
  check(group,window.CRLang.t('تحققت من القطاع المطلوب',"I verified the required sector"),'sector_verified',record.sector_verified);
  check(group,window.CRLang.t('راجعت سجل التواصل والتحقق من عدم وجود منع أو اعتراض',"I checked contact history and verified there is no block or objection"),'suppression_verified_clear',false);
  if(['job','project','tender'].includes(assessment.kind)||['job','project','tender'].includes(record.kind))check(group,window.CRLang.t('تحققت من وقت الإغلاق إن كان الموعد اليوم',"I verified closing time if the deadline is today"),'deadline_time_verified',record.deadline_time_verified);
  if(assessment.kind==='project'||record.kind==='project')check(group,window.CRLang.t('تحققت من صلاحية الدفع إن كانت منصة وسيطة',"I verified payout eligibility if this is an intermediary platform"),'payout_verified',record.payout_verified);
  if(assessment.kind==='business'||record.kind==='business')check(group,window.CRLang.t('تحققت من حاجة الموقع الإلكتروني بدليل مستقل',"I verified the need for website work using independent evidence"),'website_gap_verified',record.website_gap_verified);
  form.append(group);
  if(assessment.kind==='business'||record.kind==='business'){
    field(form,window.CRLang.t('موقع العمل (إن كان موثقًا)',"Work location (if verified)"),'website_url',record.website_url,{type:'url',wide:true,max:1200});
    field(form,window.CRLang.t('رابط دليل الفجوة',"Business gap evidence URL"),'gap_source_url',record.gap_source_url||record.website_gap_source_url,{type:'url',wide:true,max:1200});
    field(form,window.CRLang.t('تاريخ تحقق الفجوة',"Gap verification date"),'gap_checked_at',text(record.gap_checked_at||record.website_gap_checked_at).slice(0,10),{type:'date'});
    field(form,window.CRLang.t('الفجوة المثبتة (لا تستنتج من غياب الرابط)',"Verified gap (do not infer absence from a missing link)"),'verified_gap',record.verified_gap,{wide:true,area:true,max:360});
  }
  field(form,window.CRLang.t('ملاحظة المراجع (سبب القرار؛ مطلوبة عند الاعتماد)',"Reviewer note (reason for the decision; required for approval)"),'note',card.review_note||'',{wide:true,area:true,max:650});
  const foot=el('div',null,'wide form-foot');const b=el('button',window.CRLang.t('حفظ المراجعة',"Save review"));b.type='submit';b.disabled=busy;foot.append(el('small',window.CRLang.t('لا تغيّر أي ادعاء أو خانة تحقق إذا لم تتأكد بنفسك من الدليل العام. الاعتماد لا يرسل رسالة.',"Do not change claims or verification boxes unless you personally checked the public evidence. Approval does not send a message.")),b);form.append(foot);
  form.addEventListener('submit',e=>{
    e.preventDefault();const data=formData(form);
    if((['approved','rejected','blocked'].includes(data.stage)||data.contact_permission!=='unknown')&&!text(data.note).trim()){notice(window.CRLang.t('أضف ملاحظة مراجعة توضح الدليل قبل الاعتماد.',"Add a review note explaining the evidence before approval."),'error');return;}
    for(const n of ['original_verified','identity_verified','geography_verified','website_gap_verified','sector_verified','suppression_verified_clear','deadline_time_verified','payout_verified']){
      const input=form.elements.namedItem(n);if(input)data[n]=input.checked;
    }
    if(data.contact_permission==='clear'&&!data.suppression_verified_clear){notice(window.CRLang.t('أكد بعد مراجعة سجل التواصل أنه لا يوجد منع أو اعتراض.',"Confirm after reviewing contact history that there is no block or objection."),'error');return;}
    if(data.eligible_from_iq==='yes')data.eligible_from_iq=true;
    else if(data.eligible_from_iq==='no')data.eligible_from_iq=false;
    else if(record.eligible_from_iq===true||record.eligible_from_iq===false)data.eligible_from_iq=null;
    else delete data.eligible_from_iq;
    if('work_countries' in data){
      data.work_countries=data.work_countries.split(',').map(s=>s.trim().toUpperCase()).filter(Boolean);
      if(data.work_countries.some(s=>!/^[A-Z]{2}$/.test(s))){notice(window.CRLang.t('استخدم رموز الدول ذات الحرفين كما في IQ, AE.',"Use two-letter country codes such as IQ, AE."),'error');return;}
    }
    delete data.source_id;delete data.url;
    data.id=card.id;
    act('review',data,window.CRLang.t('تم تحديث المراجعة. راجع نتيجة التأهيل بعد التحديث.',"Review updated. Check the qualification result after the update."));
  });body.append(form);return body;
}
function siteAudit(card,record){
  const d=el('details');d.append(el('summary',window.CRLang.t('تحليل موقع موثق محلياً (HTML)',"Analyze verified website locally (HTML)")));
  d.append(el('p',window.CRLang.t('أدخل نسخة HTML عامة ومسموح باستخدامها من الموقع المؤكد لنفس النشاط. لا يقوم هذا التحليل بجلب الموقع من الإنترنت، ولا يحفظ HTML الخام. لن ينتقل ادعاء إلى البطاقة إن لم يتطابق المصدر مع النشاط، وأي دليل جديد يلغي اعتماد المسودة حتى تعيد مراجعته.',"Enter an authorized public HTML copy of the confirmed site belonging to this business. The analysis does not fetch the site from the internet or store raw HTML. Claims will not enter the card unless the source matches the business. New evidence invalidates draft approval until reviewed again."),'muted'));
  const form=el('form',null,'review-form');
  field(form,window.CRLang.t('رابط الصفحة العامة',"Public page URL"),'url',record.website_url||record.url,{type:'url',wide:true,max:1200,required:true});
  field(form,window.CRLang.t('تاريخ الاطلاع',"Access date"),'checked_date','',{type:'date',required:true});
  field(form,window.CRLang.t('محتوى HTML العام',"Public HTML content"),'html','',{area:true,wide:true,max:45000,rows:5,required:true});
  const group=el('div',null,'wide checklist');
  check(group,window.CRLang.t('أؤكد أن هذه نسخة عامة ومسموح بفحصها',"I confirm this public copy is authorized for analysis"),'public_snapshot',false);
  check(group,window.CRLang.t('تحققت من أن الموقع مملوك لهذا النشاط التجاري',"I verified this website belongs to this business"),'ownership_verified',false);
  form.append(group);
  const b=el('button',window.CRLang.t('تحليل الأدلة محلياً',"Analyze evidence locally"));b.type='submit';b.disabled=busy;form.append(b);
  form.addEventListener('submit',e=>{
    e.preventDefault();const data=formData(form);data.id=card.id;
    data.public_snapshot=form.elements.namedItem('public_snapshot').checked;data.ownership_verified=form.elements.namedItem('ownership_verified').checked;
    if(!data.public_snapshot||!data.ownership_verified){notice(window.CRLang.t('تحقق من ملكية الموقع وإذن استخدام النسخة العامة، ثم أكّد الخانتين.',"Verify site ownership and authorization to use the public copy, then confirm both boxes."),'error');return;}
    act('site-audit',data,r=>r.updated?window.CRLang.t('تم ربط ',"Linked ")+rows(r.gaps).length+window.CRLang.t(' ملاحظة مثبتة بالبطاقة. أعد المراجعة قبل إنشاء المسودة.'," verified observations to the card. Review again before drafting."):r.binding!=='verified'?window.CRLang.t('لم يثبت ارتباط الموقع بالنشاط؛ لم تُحدّث البطاقة.',"Site ownership was not proven; the card was not updated."):window.CRLang.t('لم تظهر فجوات مؤكدة؛ لم تُحدّث البطاقة.',"No verified gaps appeared; the card was not updated."));
  });
  d.append(form);return d;
}

const histLabels={none:window.CRLang.t('لا يوجد تطابق مثبت',"No verified match"),unknown:window.CRLang.t('غير معلوم',"Unknown"),researched:window.CRLang.t('بحث سابق',"Previously researched"),drafted:window.CRLang.t('مسودة سابقة',"Previous draft"),contacted:window.CRLang.t('سبق التواصل',"Previously contacted"),replied:window.CRLang.t('ورد رد',"Response received"),declined:window.CRLang.t('رفض سابق',"Previously rejected"),do_not_contact:window.CRLang.t('عدم التواصل',"Do not contact"),possible:window.CRLang.t('تطابق محتمل',"Possible match"),exact:window.CRLang.t('تطابق موثّق',"Verified match")};
function historyPanel(card){
 const h=obj(card.history),panel=el('details',null,'history-panel'),st=histLabels[h.status]||window.CRLang.t('غير معلوم',"Unknown");
 panel.append(el('summary',window.CRLang.t('تاريخ هذه الجهة: ',"History for this business: ")+st),el('p',h.match==='exact'?window.CRLang.t('تطابق موثّق مع سجل سابق.',"Verified match with a prior record."):h.match==='possible'?window.CRLang.t('تشابه محتمل فقط؛ لا يثبت أن هذه الجهة تمت مراسلتها.',"Possible similarity only; it does not prove this business was contacted."):window.CRLang.t('لا يوجد سجل مطابق موثّق. هذا لا يثبت عدم التواصل.',"No verified matching record. This does not prove no contact."),'muted'));
 if(Number(h.other_campaigns_seen)>0)panel.append(el('p',window.CRLang.t('ظهر سجل هذه الجهة في حملات أخرى: ',"This business record appeared in other campaigns: ")+text(h.other_campaigns_seen)+window.CRLang.t('. هذا لا يُثبت أن أحداً بحثها يدوياً أو تواصل معها.',". This does not prove manual research or contact."),'muted'));
 if(h.hold_draft||h.blocked)panel.append(el('p',window.CRLang.t('المسودة موقوفة حسب السجل.',"Draft blocked by history."),'badge warn'));
 const timeline=el('ol',null,'timeline');
 for(const ev of rows(h.events)){const li=el('li');li.append(el('strong',histLabels[ev.event_type]||ev.event_type),el('span',[ev.occurred_at||ev.date,ev.source].filter(Boolean).join(' · ')),el('p',ev.evidence));timeline.append(li);}
 panel.append(timeline);
 const f=el('form',null,'review-form hist-form');field(f,window.CRLang.t('الحدث الموثّق',"Verified event"),'event_type','',{options:[['',window.CRLang.t('اختر الحدث',"Select event")],...['researched','drafted','contacted','replied','declined','do_not_contact'].map(v=>[v,histLabels[v]])],required:true});
 field(f,window.CRLang.t('تاريخ الحدث',"Event date"),'occurred_at','',{type:'date',required:true});field(f,window.CRLang.t('مصدر السجل',"Record source"),'source','',{required:true});field(f,window.CRLang.t('ما الذي يثبت الحدث؟',"What proves the event?"),'evidence','',{area:true,wide:true,required:true,max:500});const b=el('button',window.CRLang.t('سجّل الحدث محلياً',"Record event locally"));b.type='submit';f.append(b,el('small',window.CRLang.t('تسجيل حدث سابق فقط. لا تُرسل رسالة ولا تُمنح صلاحية تواصل.',"Record historical events only. No message is sent and no contact permission is granted.")));
 f.onsubmit=e=>{e.preventDefault();act('history/record',{id:card.id,...formData(f)},window.CRLang.t('تم تسجيل الحدث محلياً.',"Event recorded locally."));};panel.append(f);return panel;
}
const socialNames={unknown:window.CRLang.t('غير معلوم',"Unknown"),unclear:window.CRLang.t('غير واضح',"Unclear"),logo:window.CRLang.t('شعار مرئي',"Logo visible"),photo:window.CRLang.t('صورة عادية (وجود شعار فيها غير محسوم)',"Regular image (logo unclear)"),photo_no_logo:window.CRLang.t('صورة راجعتها ولا يظهر فيها شعار',"Image reviewed; no logo visible"),none:window.CRLang.t('لا صورة',"No image"),default:window.CRLang.t('صورة افتراضية',"Default image"),public_visible:window.CRLang.t('عام ومرئي',"Public and visible"),private:window.CRLang.t('خاص',"Private"),login_required:window.CRLang.t('يتطلب تسجيل دخول',"Login required"),unavailable:window.CRLang.t('غير متاح',"Unavailable"),platform_count:window.CRLang.t('عداد المنصة',"Platform counter"),complete_public_view:window.CRLang.t('عرض عام كامل',"Full public view"),manual_public:window.CRLang.t('ملاحظة عامة يدوية',"Manual public observation"),authorized_api:window.CRLang.t('واجهة مصرّح بها',"Authorized API")};
const optionsFor=(ids,first=window.CRLang.t('غير معروف',"Unknown"))=>[['',first],...ids.map(v=>[v,socialNames[v]])];
function socialPanel(card){
 const panel=el('details',null,'social-panel');panel.append(el('summary',window.CRLang.t('ملاحظات الحساب الاجتماعي',"Social account observations")),el('p',window.CRLang.t('سجّل فقط ما أمكن رؤيته على هذا الحساب. عدم ظهور المنشورات أو الشعار بحساب خاص لا يعني عدم وجودها.',"Record only what was visible on this account. Hidden posts or logos on a private account do not prove absence."),'muted'));
 for(const s of rows(card.social)){const box=el('article',null,'social-note');box.append(safeLink(s.profile_url,window.CRLang.t('فتح الحساب',"Open account")),el('small',[s.observed_at,s.source&&socialNames[s.source]].filter(Boolean).join(' · ')));
 for(const [k,v] of [[window.CRLang.t('المنشورات',"Posts"),s.posts_state],[window.CRLang.t('الصورة والشعار',"Image and logo"),s.logo_state],[window.CRLang.t('النشاط',"Activity"),s.activity_state]])if(v)box.append(el('p',k+': '+(socialStates[v]||socialNames[v]||v)));
 if(s.fresh===false)box.append(el('p',window.CRLang.t('ملاحظة تاريخية منتهية؛ يلزم تحقق حديث.',"Expired historical observation; fresh verification required."),'badge warn'));if(s.confidence)box.append(el('small',window.CRLang.t('قوة الدليل: ',"Evidence strength: ")+(socialStates[s.confidence]||window.CRLang.t('غير محسومة',"Undetermined"))));if(s.evidence)box.append(el('p',s.evidence));for(const msg of [s.reasons_ar,s.followup_ar].flat())if(typeof msg==='string'&&msg)box.append(el('small',window.CRLang.ownedMessage('social',msg)));panel.append(box);}
 const f=el('form',null,'review-form social-form');
 field(f,window.CRLang.t('الرابط العام للحساب',"Public account URL"),'profile_url','',{type:'url',wide:true,required:true});
 field(f,window.CRLang.t('رابط دليل ملكية الحساب (صفحة الجهة التي تربطه بها)',"Account ownership evidence URL (business page linking to the account)"),'owner_source_url',obj(card.record).website_url||obj(card.record).url||'',{type:'url',wide:true});
 field(f,window.CRLang.t('وقت الرصد (بالتوقيت المحلي)',"Observation time (local time)"),'observed_at','',{type:'datetime-local',required:true});
 field(f,window.CRLang.t('مصدر الملاحظة',"Observation source"),'source','manual_public',{options:optionsFor(['manual_public','authorized_api']),required:true});
 field(f,window.CRLang.t('حالة الوصول',"Access status"),'access','',{options:optionsFor(['public_visible','private','login_required','unavailable'],window.CRLang.t('اختر حالة الوصول',"Select access status")),required:true});
 field(f,window.CRLang.t('دليل العدد',"Count evidence"),'count_basis','',{options:optionsFor(['platform_count','complete_public_view'],window.CRLang.t('لم أتحقق من العدد',"I did not verify the count"))});
 const count=field(f,window.CRLang.t('عدد المنشورات المرصود (اختياري)',"Observed post count (optional)"),'post_count','',{type:'number'});count.min='0';count.step='1';
 field(f,window.CRLang.t('وقت أحدث منشور (اختياري)',"Time of latest post (optional)"),'last_post_at','',{type:'datetime-local'});
 field(f,window.CRLang.t('الصورة المرئية في الحساب',"Visible account image"),'avatar','unclear',{options:optionsFor(['logo','photo','photo_no_logo','default','none','unclear'])});
 field(f,window.CRLang.t('وصف الدليل (بدون معلومات خاصة)',"Evidence description (no private information)"),'evidence','',{area:true,wide:true,required:true,max:500});const g=el('div',null,'wide checklist');check(g,window.CRLang.t('تحققت من أن الحساب يعود لهذه الجهة',"I verified the account belongs to this business"),'profile_owner_verified',false);f.append(g);
 const save=el('button',window.CRLang.t('حفظ الملاحظة فقط',"Save observation only"));save.type='submit';f.append(save);
 f.onsubmit=e=>{e.preventDefault();const d=formData(f);d.profile_owner_verified=f.elements.profile_owner_verified.checked;
 if(d.post_count!==''){if(!d.count_basis||d.access!=='public_visible'){notice(window.CRLang.t('يلزم عرض عام واضح ومصدر للعدد. اتركه فارغاً إذا لم تتحقق.',"A clear public view and count source are required. Leave it blank if unverified."),'error');return;}d.post_count=Number(d.post_count);}else{delete d.post_count;delete d.count_basis;}
 for(const k of ['observed_at','last_post_at']){if(d[k])d[k]=new Date(d[k]).toISOString();else delete d[k];}
 act('social',{id:card.id,observation:d},window.CRLang.t('تم حفظ الملاحظة لهذا الحساب فقط.',"Observation saved for this account only."));};panel.append(f);return panel;
}
const socialStates={zero_observed:window.CRLang.t('رُصد صفر منشورات',"Zero posts observed"),posts_observed:window.CRLang.t('رُصدت منشورات',"Posts observed"),logo_observed:window.CRLang.t('ظهر شعار في صورة الحساب',"Logo visible in account image"),no_logo_in_profile_image:window.CRLang.t('لم يظهر شعار في صورة الحساب فقط',"No logo visible in this account image only"),no_posts_observed:window.CRLang.t('لم تُرصد منشورات في هذا الحساب',"No posts observed on this account"),recent_post_observed:window.CRLang.t('رُصد منشور حديث',"Recent post observed"),last_post_90d_or_more:window.CRLang.t('آخر منشور مرصود منذ 90 يوماً أو أكثر',"Last observed post is 90+ days old"),observed:window.CRLang.t('ملاحظة مباشرة',"Direct observation"),partial:window.CRLang.t('دليل جزئي',"Partial evidence"),unknown:window.CRLang.t('غير محسوم',"Undetermined")};
const histForm=$('history-import-form'),previewBox=$('history-preview-result');
let previewSeq=0;histForm.elements.filename.addEventListener('input',()=>{previewSeq++;previewBox.replaceChildren();});
histForm.addEventListener('submit',async e=>{
 e.preventDefault();const filename=histForm.elements.filename.value.trim(),seq=++previewSeq;previewBox.replaceChildren();
 if(!/^[^/\\:]+\.csv$/i.test(filename)||filename.startsWith('.')){notice(window.CRLang.t('اكتب اسم ملف CSV فقط، بدون مسار.',"Enter only the CSV filename, without a path."),'error');return;}
 try{const r=await request('/api/v3/history/preview',{filename});if(seq!==previewSeq)return;const info=el('div',null,'preview-info');info.append(el('strong',window.CRLang.t('معاينة فقط: ',"Preview only: ")+filename));for(const [key,value] of Object.entries(r)){if(typeof value==='number')info.append(el('span',(previewNames[key]||key)+': '+value));}const sample=el('ol',null,'timeline');for(const row of rows(r.rows).slice(0,25)){sample.append(el('li',[row.name,histLabels[row.event_type]||row.event_type,row.occurred_at,row.identity==='anchored'?window.CRLang.t('سجل بمعرّف أو رابط',"Record with ID or link"):window.CRLang.t('تشابه محتمل فقط',"Possible similarity only")].filter(Boolean).join(' · ')));}if(sample.children.length){info.append(el('small',window.CRLang.t('عينة الصفوف المعروضة (حتى 25):',"Sample rows shown (up to 25):")),sample);}const issues=el('ul',null,'reasons');for(const er of rows(r.errors).slice(0,25)){issues.append(el('li',window.CRLang.t('الصف ',"Row ")+text(er.row)+': '+text(er.reason)));}if(issues.children.length)info.append(issues);previewBox.append(info);
 if(!r.preview_id){notice(window.CRLang.t('لا توجد معاينة قابلة للحفظ.',"No preview available to save."),'error');return;}const consent=el('label',null,'commit-consent');const cb=el('input');cb.type='checkbox';consent.append(cb,document.createTextNode(window.CRLang.t('راجعت المعاينة وأوافق على إضافة هذه السجلات المحلية.',"I reviewed the preview and agree to add these local records.")));const go=button(window.CRLang.t('تأكيد الاستيراد',"Confirm import"),async()=>{if(!cb.checked||seq!==previewSeq||filename!==histForm.elements.filename.value.trim())return;previewSeq++;previewBox.replaceChildren();await act('history/commit',{filename,preview_id:r.preview_id,confirm:true},out=>window.CRLang.t('سجلات مضافة: ',"Records added: ")+text(out.inserted||0)+window.CRLang.t('؛ مكررة: ',"; duplicates: ")+text(out.duplicates||0)+'.');});go.disabled=true;cb.onchange=()=>{go.disabled=!cb.checked;};previewBox.append(consent,go);
 }catch(err){if(seq===previewSeq)notice(err.message,'error');}});
const previewNames={valid_rows:window.CRLang.t('صفوف صالحة',"Valid rows"),invalid_count:window.CRLang.t('صفوف غير صالحة',"Invalid rows"),new_rows:window.CRLang.t('صفوف جديدة',"New rows"),weak_only:window.CRLang.t('مطابقة محتملة فقط',"Possible match only"),rows:window.CRLang.t('صفوف',"Rows"),total:window.CRLang.t('الإجمالي',"Total"),valid:window.CRLang.t('صالحة',"Valid"),invalid:window.CRLang.t('غير صالحة',"Invalid"),duplicate:window.CRLang.t('مكررة',"Duplicates"),duplicates:window.CRLang.t('مكررة',"Duplicates"),accepted:window.CRLang.t('مقبولة',"Accepted"),skipped:window.CRLang.t('متجاهلة',"Skipped"),count:window.CRLang.t('العدد',"Count"),possible:window.CRLang.t('تطابق محتمل',"Possible match"),exact:window.CRLang.t('تطابق موثّق',"Verified match")};

function renderCard(card){
  const record=obj(card.record),assessment=obj(card.assessment);const shell=el('article',null,'opportunity');
  const head=el('div',null,'card-head'),title=el('div');title.append(el('h3',record.title||window.CRLang.t('فرصة بدون عنوان',"Untitled opportunity")),el('p',[record.source,label(record.country),record.city,record.published_at].filter(Boolean).map(text).join(' · '),'source'));
  head.append(title);const tags=el('div');tags.append(badge(assessment.kind||'unknown'),badge(card.stage||'new'),badge(assessment.eligibility||'review'));head.append(tags);shell.append(head);
  const src=el('p',null,'source');src.append(safeLink(record.url,window.CRLang.t('افتح الدليل الأصلي ↗',"Open original evidence ↗")));
  if(record.application_link){src.append(document.createTextNode(' · '),safeLink(record.application_link,window.CRLang.t('رابط التقديم ↗',"Application link ↗"),true));}
  if(record.attribution)src.append(document.createTextNode(' · '+text(record.attribution)));
  else if(text(record.source).toLowerCase().includes('himalayas'))src.append(document.createTextNode(window.CRLang.t(' · بيانات الوظائف: Himalayas'," · Job data: Himalayas")));
  shell.append(src);
  const licenses=rows(obj(record.provenance).licenses);
  if(licenses.length){
    const rights=el('details');rights.append(el('summary',window.CRLang.t('نَسب البيانات وترخيص المصدر',"Data attribution and source license")));
    for(const item of licenses){
      const row=el('p',null,'source');row.append(document.createTextNode([item.dataset,item.attribution,item.license||item.name].filter(Boolean).join(' · ')+' '));
      if(item.attribution_url)row.append(safeLink(item.attribution_url,window.CRLang.t('المصدر',"Source"),true),document.createTextNode(' '));
      if(item.license_url||item.url)row.append(safeLink(item.license_url||item.url,window.CRLang.t('الترخيص',"License"),true));rights.append(row);
    }
    shell.append(rights);
  }
  if(card.agency){shell.append(window.renderAgency33(card,{el,field,check,act,historyPanel,safeLink}));return shell;}
  const scores=el('div',null,'score-row');scores.append(metric(window.CRLang.t('الأولوية التجارية',"Business priority"),assessment.priority),metric(window.CRLang.t('قوة الدليل',"Evidence strength"),assessment.confidence,true));shell.append(scores);
  const perm=el('p',window.CRLang.t('إذن التواصل: ',"Contact permission: ")+label(card.contact_permission||record.contact_permission||'unknown'),'source');shell.append(perm);
  if(record.excerpt)shell.append(el('div',record.excerpt,'excerpt'));
  if(rows(assessment.reasons).length){const ul=el('ul',null,'reasons');for(const reason of assessment.reasons){ul.append(el('li',typeof reason==='string'?(reasonLabels[reason]||reason):JSON.stringify(reason)));}shell.append(ul);}
  if(assessment.suggestion)shell.append(el('p',window.CRLang.t('اقتراح الخطوة التالية: ',"Suggested next step: ")+text(suggestions[assessment.kind]||assessment.suggestion),'review-result'));
  if(rows(assessment.evidence).length){const d=el('details');d.append(el('summary',window.CRLang.t('تفاصيل الأدلة (',"Evidence details (")+assessment.evidence.length+')'));for(const e of assessment.evidence){const p=el('p',null,'source');p.append(safeLink(e.url,window.CRLang.t('الدليل',"Evidence")),document.createTextNode(' · '+text(e.date||e.checked_at||window.CRLang.t('غير مؤرخ',"Undated"))));if(e.excerpt)p.append(el('span',text(e.excerpt),'excerpt'));d.append(p);}shell.append(d);}
  if(card.review_note)shell.append(el('div',window.CRLang.t('ملاحظة المراجعة: ',"Review note: ")+text(card.review_note),'review-result'));
  shell.append(historyPanel(card),socialPanel(card),review(card,record,assessment));
  if(assessment.kind==='business'||record.kind==='business')shell.append(siteAudit(card,record));
  const footer=el('div',null,'card-foot'),draftBtn=button(window.CRLang.t('إنشاء مسودة محلية فقط',"Create local draft only"),()=>act('draft',{id:card.id},r=>r.draft?window.CRLang.t('تم إنشاء المسودة المحلية. لم تُرسل.',"Local draft created. It was not sent."):window.CRLang.t('لا تتوفر مسودة لهذه الفرصة.',"No draft available for this opportunity.")));
  const allowDraft=!obj(card.history).hold_draft&&!obj(card.history).blocked&&card.stage==='approved'&&assessment.eligibility==='eligible'&&card.contact_permission==='clear'&&['business','project'].includes(assessment.kind);
  if(!allowDraft)draftBtn.disabled=true;
  footer.append(draftBtn,el('small',allowDraft?window.CRLang.t('للمراجعة فقط؛ لا يوجد زر إرسال.',"For review only; there is no send button."):window.CRLang.t('المسودة متاحة لفرصة تجارية مؤهلة ومعتمدة وإذن تواصل واضح فقط.',"Drafts are available only for eligible, approved business opportunities with clear contact permission.")));shell.append(footer);
  if(card.draft&&allowDraft){const t=el('textarea',null,'draft-text');t.readOnly=true;t.rows=4;t.value=text(card.draft);t.setAttribute('aria-label',window.CRLang.t('مسودة محلية محفوظة',"Saved local draft"));shell.append(el('p',window.CRLang.t('مسودة محفوظة محلياً',"Draft saved locally"),'source'),t);}
  return shell;
}
function renderCards(){
  const campaign=$('campaign-filter').value,stage=$('stage-filter').value,eligibility=$('eligibility-filter').value,sort=$('sort-filter').value;
  const his=$('history-filter').value,social=$('social-filter').value;
  function historyFits(c){const h=obj(c.history);if(!his)return true;if(his==='contact')return h.match==='exact'&&h.previously_contacted===true;if(his==='researched')return h.match==='exact'&&rows(h.events).some(e=>e.event_type==='researched');if(his==='possible')return h.match==='possible'||h.possible_count>0;if(his==='blocked')return h.blocked===true;return !h.match||h.match==='none'||h.status==='unknown';}
  function socialFits(c){return !social||rows(c.social).some(s=>s.fresh===true&&(social==='zero'?s.posts_state==='zero_observed':s.logo_state==='no_logo_in_profile_image'));}
  const fit=$('agency-filter').value;const filtered=state.cards.filter(c=>(!fit||c.agency?.status===fit)&&historyFits(c)&&socialFits(c)&&(!campaign||idOf(c.campaign_id)===campaign)&&(!stage||(c.stage||'new')===stage)&&(!eligibility||(obj(c.assessment).eligibility||'review')===eligibility));
  filtered.sort((a,b)=>(Number(obj(b.assessment)[sort])||0)-(Number(obj(a.assessment)[sort])||0));
  const list=$('opportunity-list');list.replaceChildren();$('filter-count').textContent=window.CRLang.t('عرض ',"Showing ")+filtered.length+window.CRLang.t(' من '," of ")+state.cards.length+window.CRLang.t(' فرصة'," opportunities");
  if(!filtered.length)list.append(el('p',window.CRLang.t('لا توجد فرص مطابقة. جرّب تغيير الفلاتر أو إضافة دليل أصلي.',"No matching opportunities. Change filters or add original evidence."),'empty'));
  else for(const c of filtered)list.append(renderCard(c));
}
function renderProviders(){
  const list=$('providers');list.replaceChildren();
  if(!state.providers.length){list.append(el('p',window.CRLang.t('لا توجد معلومات حالة المصادر بعد.',"No source status information yet."),'empty'));return;}
  for(const p of state.providers){
    const box=el('article',null,'provider'),details=el('div');
    details.append(el('strong',labels[p.id]||p.label||p.id));if(p.note||p.description)details.append(el('p',p.note||p.description));box.append(details,el('span',label(p.mode||p.status||window.CRLang.t('غير محدد',"Unspecified")),'badge'));list.append(box);
  }
}
let queueRefresh=null;
function renderQueue32(){
  const q=state.queue||{},toolbar=$('q32-buttons'),jobs=$('q32-jobs'),metrics=$('q32-metrics');
  const qlabels={queued:window.CRLang.t('بالانتظار',"Queued"),waiting:window.CRLang.t('ينتظر مهلة المصدر',"Waiting for source cooldown"),complete:window.CRLang.t('مكتمل',"Complete"),cancelled:window.CRLang.t('ملغى',"Cancelled"),running:window.CRLang.t('جاري',"Running"),failed:window.CRLang.t('توقف',"Stopped"),rate_limited:window.CRLang.t('حد طلبات',"Rate limit"),unavailable:window.CRLang.t('المصدر غير متاح',"Source unavailable"),invalid:window.CRLang.t('إدخال غير مناسب',"Invalid input"),unsupported:window.CRLang.t('غير مدعوم',"Unsupported"),ready:window.CRLang.t('توجد دفعة أخرى',"Another batch ready"),idle:window.CRLang.t('لا توجد دفعات',"No batches")};
  const qlabel=(v)=>qlabels[v]||label(v);
  toolbar.replaceChildren();jobs.replaceChildren();metrics.replaceChildren();
  toolbar.append(button(window.CRLang.t('شغّل الدفعة الجاهزة التالية',"Run next ready batch"),()=>act('queue/next',{},r=>qlabel(r.status)+(r.next_at?' · '+new Date(r.next_at).toLocaleTimeString():''))),button(window.CRLang.t('شغّل جلسة قصيرة (٤ دفعات كحد أقصى)',"Run a short session (up to 4 batches)"),()=>act('queue/start',{max_steps:4,max_seconds:90},window.CRLang.t('بدأت جلسة البحث المحدودة.',"Limited search session started.")),true),button(window.CRLang.t('أوقف الجلسة',"Stop session"),()=>act('queue/pause',{},window.CRLang.t('توقفت الدفعات التالية.',"Remaining batches stopped.")),true));
  for(const j of rows(q.jobs)){const c=state.campaigns.find(x=>x.id===j.campaign_id);jobs.append(el('p',(c?.query||window.CRLang.t('حملة',"Campaign"))+' · '+qlabel(j.status)+window.CRLang.t(' · المتبقي '," · Remaining ")+j.pages_left+(j.next_at && new Date(j.next_at)>new Date()?window.CRLang.t(' · بعد '," · After ")+new Date(j.next_at).toLocaleTimeString():'')));}
  if(!rows(q.jobs).length)jobs.append(el('p',window.CRLang.t('الطابور فارغ. أضف حملة من بطاقتها.',"The queue is empty. Add a campaign from its card."),'muted'));
  const box=(name,body)=>{const v=el('article',null,'provider');v.append(el('strong',name),el('p',body));metrics.append(v);};
  for(const m of rows(q.runs))box(label(m.provider),window.CRLang.t('دفعات ',"Batches ")+m.batches+window.CRLang.t(' · سجلات المصدر المفحوصة '," · Source records screened ")+(m.source_screened==null?window.CRLang.t('غير متاح',"Unavailable"):m.source_screened)+window.CRLang.t(' · نتائج بعد فلتر المصدر '," · Results after source filter ")+m.retrieved+window.CRLang.t(' · روابط مؤقتة '," · Temporary links ")+m.transient_pointers+window.CRLang.t(' · بطاقات أضيفت '," · Cards added ")+m.inserted+window.CRLang.t(' · مكرر '," · Duplicates ")+m.duplicates+window.CRLang.t(' · زمن الدفعات '," · Batch time ")+(m.elapsed_ms/1000).toFixed(2)+window.CRLang.t(' ث · حد طلبات '," s · Rate limits ")+m.rate_limited+window.CRLang.t(' · تعذر '," · Failed ")+m.failed);
  for(const o of rows(q.outcomes))box(text(o.source),window.CRLang.t('بطاقات حالية ',"Current cards ")+o.cards+window.CRLang.t(' · مستوفية الدليل '," · Evidence eligible ")+o.evidence_eligible+window.CRLang.t(' · اعتمدها شخص '," · Human approved ")+o.human_approved+window.CRLang.t(' · عملاء جاهزون حسب الشروط '," · Actionable buyers under criteria ")+o.actionable_buyers+window.CRLang.t(' · قيد المراجعة/الحظر '," · Held/blocked ")+o.held_or_unknown+window.CRLang.t(' · مستبعد '," · Excluded ")+o.excluded);
  if(!rows(q.runs).length&&!rows(q.outcomes).length)metrics.append(el('p',window.CRLang.t('لا توجد نتائج مقاسة بعد.',"No measured results yet."),'muted'));
  if(queueRefresh!==null){clearTimeout(queueRefresh);queueRefresh=null;}
  if(q.worker_active)queueRefresh=setTimeout(()=>{if(!busy)reload().catch(()=>{});},1600);
}
function render(){
  $('stat-campaigns').textContent=state.campaigns.length;
  $('stat-cards').textContent=state.cards.length;
  $('stat-review').textContent=state.cards.filter(c=>['new','review'].includes(c.stage||'new')&&!['excluded'].includes(obj(c.assessment).eligibility)).length;
  $('stat-approved').textContent=state.cards.filter(c=>c.stage==='approved'&&obj(c.assessment).eligibility==='eligible').length;
  campaignOptions();renderCampaigns();renderCards();renderProviders();renderQueue32();
  $('manual-form').querySelector('button').disabled=busy||!state.campaigns.length;
  $('places-form').querySelector('button').disabled=busy||!state.campaigns.some(c=>c.provider==='places');
}
function syncProviders(){const kind=$('campaign-form').elements.namedItem('kind').value;const provider=$('provider-select');for(const opt of provider.options){opt.disabled=(opt.value==='jobs'&&kind!=='job')||(['places','overture_live'].includes(opt.value)&&!['business','agency_fit'].includes(kind))||(opt.value==='worldbank_procurement'&&kind!=='tender');}if(provider.selectedOptions[0]?.disabled)provider.value='web';$('profile-mode-label').hidden=kind!=='agency_fit'||provider.value!=='web';}
$('campaign-form').elements.namedItem('kind').addEventListener('change',syncProviders);$('provider-select').addEventListener('change',syncProviders);syncProviders();
$('campaign-form').addEventListener('submit',e=>{e.preventDefault();act('campaign',formData(e.currentTarget),window.CRLang.t('تم إنشاء الحملة. نفّذ دفعة البحث من قائمة حملاتي.',"Campaign created. Run a search batch from My campaigns."));});
$('manual-form').addEventListener('submit',e=>{
  e.preventDefault();const d=formData(e.currentTarget),id=d.id;delete d.id;
  // Manual evidence never carries auto-verified flags or a clear permission.
  d.original_verified=false;d.identity_verified=false;d.geography_verified=false;d.contact_permission='unknown';
  const c=state.campaigns.find(x=>idOf(x.id)===id);
  d.kind=c?.kind||'unknown';
  if(d.work_countries){
    d.work_countries=d.work_countries.split(',').map(s=>s.trim().toUpperCase()).filter(Boolean);
    if(d.work_countries.some(s=>!/^[A-Z]{2}$/.test(s))){notice(window.CRLang.t('استخدم رموز الدول ذات الحرفين كما في IQ, AE.',"Use two-letter country codes such as IQ, AE."),'error');return;}
  } else delete d.work_countries;
  act('import',{id,records:[d]},r=>window.CRLang.t('تمت معالجة الدليل: ',"Evidence processed: ")+text(r.note||window.CRLang.t('راجع لوحة الفرص.',"Review the opportunity board."))+(r.added!==undefined?window.CRLang.t(' · مضاف: '," · Added: ")+text(r.added):''));
});
$('places-form').addEventListener('submit',e=>{
  e.preventDefault();const d=formData(e.currentTarget);
  if(!/^[^/\\:]+\.(csv|geojson|json|parquet)$/i.test(d.filename)||d.filename.startsWith('.')){notice(window.CRLang.t('اكتب اسم الملف وحده، دون مسار.',"Enter the filename only, without a path."),'error');return;}
  d.licensed=e.currentTarget.elements.namedItem('licensed').checked;
  if(!d.licensed){notice(window.CRLang.t('أكّد ترخيص ملف البيانات أولًا.',"Confirm the data file license first."),'error');return;}
  act('places',d,r=>window.CRLang.t('تمت معالجة الملف: ',"File processed: ")+text(r.note||window.CRLang.t('راجع لوحة الفرص.',"Review the opportunity board."))+(r.added!==undefined?window.CRLang.t(' · مضاف: '," · Added: ")+text(r.added):''));
});
for(const id of ['campaign-filter','stage-filter','eligibility-filter','sort-filter','history-filter','social-filter','agency-filter'])$(id).addEventListener('change',renderCards);
$('refresh').addEventListener('click',async()=>{if(busy)return;setBusy(true);try{await reload();notice(window.CRLang.t('تم التحديث.',"Updated."));}catch(e){notice(e.message,'error');}finally{setBusy(false);}});
reload().catch(e=>notice(e.message,'error'));
})();