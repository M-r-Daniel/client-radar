'use strict';
// Render only the strict agency track. No fetches: the host owns local same-origin POST and reload.
window.renderAgency33=function(card,api){
 const {el,field,check,act,historyPanel,safeLink}=api, a=card.agency, rec=card.record;
 const captions={qualified:window.CRLang.t('مطابقة ضمن المصادر المفحوصة',"Matches in reviewed sources"),pending:window.CRLang.t('بانتظار أدلة',"Awaiting evidence"),excluded:window.CRLang.t('مستبعدة',"Excluded")};
 const d=el('div',null,'agency-detail');
 d.append(el('h4',captions[a.status]||captions.pending),el('p',window.CRLang.ownedMessage('agency',a.summary)||window.CRLang.t('لا نستنتج غياب الموقع من خانة فارغة.',"Do not infer website absence from an empty field."),'review-result'));
 const titles={identity:window.CRLang.t('هوية الوكالة والسوق',"Agency identity and market"),profile:window.CRLang.t('الحساب الرسمي',"Official profile"),links:window.CRLang.t('روابط الحساب وصفحة الروابط',"Profile and link-page URLs"),search:window.CRLang.t('بحث مستقل عن موقع مملوك',"Independent search for owned website"),services:window.CRLang.t('الخدمات التي تعلنها الوكالة',"Services advertised by the agency"),standalone:window.CRLang.t('دليل موقع مستقل',"Independent website evidence")};
 const ul=el('ul',null,'reasons');for(const [k,v] of Object.entries(a.checks||{})){ul.append(el('li',(v===true?'✓ ':'○ ')+(titles[k]||k)));}d.append(ul);
 for(const reason of (a.reasons||[])){if(reason!==a.summary)d.append(el('p',window.CRLang.ownedMessage('agency',reason),'source'));}
 for(const fact of (a.source_facts||[])){const p=el('p',(fact.signal==='owned_site'?window.CRLang.t('موقع موثق',"Verified website"):window.CRLang.t('عرض تطوير مواقع أو برمجيات موثق',"Verified website or software development offer"))+' · '+(fact.day||window.CRLang.t('تاريخ غير معروف',"Unknown date"))+' · ','source');p.append(safeLink(fact.value,window.CRLang.t('المصدر ↗',"Source ↗")));d.append(p);}
 const plan=el('details');plan.append(el('summary',window.CRLang.t('خطة التحقق: ماذا أفتح وما الذي أوثقه؟',"Verification plan: what to open and document?")));
 for(const t of (a.verification_plan?.tasks||[]))plan.append(el('p',[t.label_ar,t.instruction_ar].filter(Boolean).map(v=>window.CRLang.ownedMessage('plan',v)).join(': ')));
 for(const q of (a.verification_plan?.queries||[]))if(q.query)plan.append(el('p',q.query,'excerpt'));
 d.append(plan);
 if(a.observations?.length){const old=el('details');old.append(el('summary',window.CRLang.t('الأدلة المحفوظة (',"Saved evidence (")+a.observations.length+')'));for(const o of a.observations){const p=el('p',(titles[o.kind]||o.kind)+' · '+o.checked_at+' · ');p.append(safeLink(o.source_url,window.CRLang.t('المصدر ↗',"Source ↗")));p.append(el('span',[o.text,o.note].filter(Boolean).join(' · '),'excerpt'));old.append(p);}d.append(old);}
 d.append(historyPanel(card));
 if(!a.anchor){d.append(el('p',window.CRLang.t('هذا سجل اكتشاف فقط. لإكمال الفحص، أضف بطاقة مستقلة باسم المنشأة ورابط حسابها العام الرسمي في الحملة نفسها. لا تنقل اعتماداً من بطاقة أخرى.',"This is a discovery record only. To complete verification, add a separate card with the business name and official public profile URL in the same campaign. Do not transfer approval from another card."),'muted'));return d;}
 const searchLog=el('details');searchLog.append(el('summary',window.CRLang.t('بحثان موثّقان لهذه الوكالة عن موقع أو خدمات برمجية',"Two documented searches for this agency's website or software services")));
 const lks=a.lookups||[];
 for(const x of lks){for(const u of (x.pointers||[])){const line=el('p',null,'source');line.append(safeLink(u,new URL(u).hostname+' ↗'));searchLog.append(line);}searchLog.append(el('p',x.query+' · '+(x.completed?(window.CRLang.t('اكتمل: ',"Complete: ")+x.completed+window.CRLang.t('؛ مؤشرات: ',"; pointers: ")+x.returned):window.CRLang.t('بانتظار تشغيل الطابور',"Awaiting queue execution")),'source'));}
 const addLookup=el('button',window.CRLang.t('أضف بحث الاسم والمدينة وبحث المعرّف إلى الطابور',"Queue the name/city search and profile-handle search"));addLookup.type='button';addLookup.addEventListener('click',()=>{if(window.confirm(window.CRLang.t('سيُرسل الاسم التجاري والمدينة ومعرّف الحساب العام إلى فهرس الويب عند تشغيل الطابور فقط. تؤكد أنها بيانات شركة عامة وليست شخصاً؟',"The business name, city and public profile handle will be sent to the web index only when the queue runs. Confirm these are public business details, not a person's?")))act('agency/lookups',{id:card.id,public_company_confirmed:true,refresh:true},window.CRLang.t('تم تسجيل البحثين. شغّل الطابور ثم افتح النتائج الأصلية وسجّل ما راجعته.',"Both searches recorded. Run the queue, open the original results and record what you reviewed."));});
 searchLog.append(addLookup);d.append(searchLog);
 const valid=lks.filter(x=>x.completed&&x.returned>0),pair=['name','handle'].map(slot=>valid.filter(x=>x.slot===slot).slice(-1)[0]);
 const edit=el('details');edit.append(el('summary',window.CRLang.t('سجّل فحص المصادر لهذه الوكالة',"Record source checks for this agency")));
 const form=el('form',null,'form grid'), existing=new Map((a.observations||[]).map(o=>[o.kind,o]));
 const name=field(form,window.CRLang.t('اسم الوكالة كما تحقّقت منه',"Agency name as verified"),'observed_name','',{required:true,max:210});
 form.append(el('p',window.CRLang.t('الحساب المربوط بهذه البطاقة: ',"Profile linked to this card: ")+a.anchor,'source'));
 const defs=[
 ['identity',[['marketing_agency',window.CRLang.t('وكالة تسويق في السوق المحدَّد',"Marketing agency in the target market")],['not_marketing_agency',window.CRLang.t('ليست وكالة تسويق',"Not a marketing agency")]]],
 ['profile',[['official',window.CRLang.t('حساب علني رسمي تأكدت من صاحبه',"Verified official public profile")]]],
 ['links',[['no_standalone',window.CRLang.t('فحصت كل الروابط ولم أجد موقعاً مستقلاً مملوكاً',"I checked all links and found no independently owned website")]]],
 ['search',[['no_official_site',window.CRLang.t('بحثت بالاسم والمكان وبالمعرّف ولم أجد موقعاً رسمياً',"I searched the name, location and profile handle and found no official website")]]],
 ['services',[['no_web_services',window.CRLang.t('لا تعرض القائمة بناء مواقع أو تطبيقات أو برمجيات',"The service list does not offer websites, apps or software development")],['offers_web',window.CRLang.t('تعلن الوكالة تقديم خدمة بناء مواقع أو تطبيقات أو برمجيات',"The agency advertises website, app or software development")]]],
 ['standalone',[['confirmed',window.CRLang.t('تأكدت أن الموقع المستقل مملوك للوكالة',"I verified the independent site belongs to the agency")]]]
 ];
 const controls=[];
 for(const [k,results] of defs){
   const prior=existing.get(k)||{}, group=el('fieldset',null,'wide');group.append(el('legend',titles[k]));
   const sel=field(group,window.CRLang.t('نتيجة هذا الفحص',"Result of this check"),k+'_result',prior.result||'',{options:[['',window.CRLang.t('لم أفحص / لا تسجّل',"Not checked / do not record")],...results,['blocked',window.CRLang.t('يتطلب دخولاً / محجوب',"Login required / blocked")],['incomplete',window.CRLang.t('فحص جزئي',"Partial check")],['conflict',window.CRLang.t('دليل متعارض',"Conflicting evidence")],['unknown',window.CRLang.t('غير محسوم',"Undetermined")]]});
   const source=field(group,window.CRLang.t('رابط الصفحة التي فحصتها',"URL of page checked"),k+'_source',prior.source_url||(['profile','identity','links','services'].includes(k)?a.anchor:''),{type:'url'});
   const date=field(group,window.CRLang.t('تاريخ الفحص الفعلي',"Actual check date"),k+'_date',(prior.checked_at||'').slice(0,10),{type:'date'});
   const extra={};
   const add=(n,t,v,opts={})=>extra[n]=field(group,t,k+'_'+n,v||'',opts);
   if(k==='identity'){add('country',window.CRLang.t('رمز بلد الوكالة كما تأكدت منه، مثلاً IQ',"Verified agency country code, e.g. IQ"),prior.country);add('city',window.CRLang.t('المدينة كما وردت في المصدر',"City as stated in source"),prior.city);}
   if(k==='links')add('inspected_urls',window.CRLang.t('جميع الروابط المفحوصة، واحد بكل سطر (أدرج الحساب عند عدم وجود روابط)',"All links checked, one per line (include the profile if no links exist)"),(prior.inspected_urls||[]).join('\n'),{area:true});
   if(k==='search'){add('queries',window.CRLang.t('عبارات البحث الفعلية، واحدة بكل سطر',"Actual search queries, one per line"),(prior.queries||[]).join('\n'),{area:true});add('checked_urls',window.CRLang.t('الصفحات أو النتائج المفحوصة، واحدة بكل سطر',"Pages or results checked, one per line"),(prior.checked_urls||[]).join('\n'),{area:true});}
   if(k==='search'&&pair.every(Boolean)){
     check(group,window.CRLang.t('استخدم إيصالَي بحث البرنامج. راجعت النتائج ذات الصلة بنفسي؛ أدرج الحساب ومصدراً أصلياً ذا صلة على نطاق آخر، وضع رابط هذا المصدر في خانة المصدر وفسّر النتيجة في ملاحظة.',"Use both program search receipts. I reviewed relevant results myself; include the profile and one relevant original source on a different domain, enter that URL in the source field, and explain the result in a note."),'use_pair',Boolean(prior.lookup_ids));
     const use=group.querySelector('[name=use_pair]');use.addEventListener('change',()=>{if(use.checked)extra.queries.value=pair.map(x=>x.query).join('\n');});
   }
   if(k==='services'){add('scope',window.CRLang.t('نطاق إثبات الخدمات',"Scope of service evidence"),prior.scope,{options:[['',window.CRLang.t('غير محدد',"Unspecified")],['complete_official_list',window.CRLang.t('قائمة الخدمات الرسمية الكاملة',"Complete official service list")],['explicit_denial',window.CRLang.t('الوكالة تنفي تقديم تطوير الويب والبرمجيات صراحة',"Agency explicitly denies web and software development services")]]});add('text',window.CRLang.t('النص الحرفي من إعلان الخدمات أو نص النفي',"Exact text of the service offer or denial"),prior.text,{area:true,max:1000});}
   add('note',window.CRLang.t('ماذا شاهدت؟ (دوّن سبب ربط الموقع بالوكالة عند وجوده)',"What did you observe? (Explain any website ownership link.)"),prior.note,{max:480});form.append(group);controls.push({k,sel,source,date,extra});
 }
 const hintForms=[];
 for(const url of (a.site_hints||[])){
   const prev=(a.hint_checks||[]).find(x=>x.url===url)||{}, group=el('fieldset',null,'wide');group.append(el('legend',window.CRLang.t('حل رابط موقع مذكور في السجل',"Resolve a website link mentioned in the record")),safeLink(url,window.CRLang.t('افتح الرابط وتأكد من مالكه ↗',"Open link and verify ownership ↗")));
   const sel=field(group,window.CRLang.t('ما نتيجة فحص هذا الرابط بالتحديد؟',"What is the result of checking this exact link?"),'hint_result',prev.result||'',{options:[['',window.CRLang.t('غير محسوم؛ يبقى بانتظار التحقق',"Undetermined; remains pending verification")],['not_owned',window.CRLang.t('الصفحة تخص جهة أخرى، وتأكدت لماذا',"The page belongs to another business, and I verified why")]]});
   const date=field(group,window.CRLang.t('تاريخ فحص الرابط نفسه',"Date this exact link was checked"),'hint_date',prev.checked_at,{type:'date'}), note=field(group,window.CRLang.t('الجهة التي يخصها الرابط ودليل اختلافها عن الوكالة',"Business the link belongs to and evidence it is distinct"),'hint_note',prev.note,{max:480});
   form.append(group);hintForms.push({url,sel,date,note});
 }
 const note=field(form,window.CRLang.t('ملاحظة تلخص الفحص الجديد',"Note summarizing the new checks"),'note','',{required:true,wide:true,max:480});
 check(form,window.CRLang.t('فحصت هذه المصادر فعلاً لهذه الوكالة، وأوافق على استبدال ملخص الفحص الحالي دون محو سجل الأدلة السابق.',"I actually checked these sources for this agency and agree to replace the current verification summary without deleting previous evidence history."),'reviewed',false);
 const b=el('button',window.CRLang.t('احفظ الأدلة واحسب المطابقة',"Save evidence and calculate match"));b.type='submit';form.append(b);
 form.addEventListener('submit',evt=>{evt.preventDefault();if(!form.reportValidity()||!form.elements.reviewed.checked)return;
   const observations=[];for(const {k,sel,source,date,extra} of controls){if(!sel.value)continue;const o={kind:k,result:sel.value,source_url:source.value.trim(),checked_at:date.value};if(!['identity','profile'].includes(k))o.profile_url=a.anchor;
     for(const [n,input] of Object.entries(extra)){if(input.value.trim())o[n]=['queries','inspected_urls','checked_urls'].includes(n)?input.value.split(/\r?\n/).map(v=>v.trim()).filter(Boolean):input.value.trim();}
     if(k==='search'&&form.elements.use_pair?.checked&&pair.every(Boolean))o.lookup_ids=pair.map(x=>x.id);observations.push(o);}
   act('agency/evidence',{id:card.id,observed_name:name.value.trim(),reviewed:true,note:note.value.trim(),observations,hint_checks:hintForms.filter(h=>h.sel.value).map(h=>({url:h.url,source_url:h.url,profile_url:a.anchor,result:h.sel.value,checked_at:h.date.value,note:h.note.value.trim()}))},r=>window.CRLang.t('نتيجة الفحص: ',"Verification result: ")+(captions[r.status]||captions.pending));
 });
 edit.append(form);d.append(edit,el('small',window.CRLang.t('يُعاد تقييم الفحص عند العرض. أدلة الفحص صالحة ٩٠ يوماً كحد أقصى، ونفي ملكية الرابط ٣٠ يوماً. المطابقة تخص المصادر والتاريخ المذكورين، وليست طلب شراء أو إذناً للتواصل.',"Verification is re-evaluated when displayed. Evidence remains valid for at most 90 days; link ownership denial for 30 days. A match applies to the specified sources and date; it is not a purchase request or permission to contact.")));return d;
};
