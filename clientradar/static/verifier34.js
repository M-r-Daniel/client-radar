'use strict';
(() => {
  const $ = id => document.getElementById(id);
  const section = $('local-verifier');
  if (!section) return;
  let active = false;
  const out = $('lv-results');
  const status = $('lv-status');
  function row(tag, value, cls) {
    const e = document.createElement(tag);
    e.textContent = value == null ? '' : String(value);
    if (cls) e.className = cls;
    return e;
  }
  async function api(path, data) {
    const o = {method:data===undefined?'GET':'POST',cache:'no-store',credentials:'same-origin',headers:{Accept:'application/json'}};
    if(data!==undefined){o.headers['Content-Type']='application/json';o.body=JSON.stringify(data);}
    const r=await fetch('/api/v3/local-verifier/'+path,o);
    const j=await r.json();
    if(!r.ok||j.error)throw new Error(window.CRLang.ownedMessage('error',j.error)||window.CRLang.t('تعذر تنفيذ العملية المحلية',"Could not complete local operation"));
    return j;
  }
  function show(v) {out.replaceChildren(row('pre',JSON.stringify(v,null,2),'muted'));}
  async function refresh() {
    const s=await api('status');
    status.textContent=window.CRLang.t('الأرشيف: ',"Archive: ")+(s.datasets?.archive?.indexed_agencies||0)+window.CRLang.t(' سجل · خرائط OSM: '," records · OSM maps: ")+(s.datasets?.osm?.indexed_agencies||0)+window.CRLang.t(' عنصر · لا AI ولا تأهيل تلقائي'," objects · No AI or automatic qualification");
    const r=await fetch('/api/v3/state',{cache:'no-store',credentials:'same-origin'});
    if(!r.ok)return;
    const d=await r.json(),sel=$('lv-campaign'),prior=sel.value;
    sel.replaceChildren();
    const def=row('option',window.CRLang.t('اختر حملة عراقية',"Select an Iraqi campaign"));def.value='';sel.append(def);
    for(const c of Array.isArray(d.campaigns)?d.campaigns:[]){
      if(c.kind==='agency_fit'&&c.country==='IQ'){const opt=row('option',c.query||c.id);opt.value=c.id;sel.append(opt);}
    }
    if([...sel.options].some(o=>o.value===prior))sel.value=prior;
  }
  async function run(fn) {
    if(active)return;
    active=true;section.querySelectorAll('button').forEach(b=>b.disabled=true);
    try{await fn();}catch(e){out.replaceChildren(row('p',e.message,'muted'));}
    finally{active=false;section.querySelectorAll('button').forEach(b=>b.disabled=false);}
  }
  $('lv-import').addEventListener('submit',e=>{
    e.preventDefault();run(async()=>{
      const f=e.currentTarget, data=Object.fromEntries(new FormData(f)),osm=data.dataset==='osm';
      if(!f.elements.authorized.checked)throw new Error(window.CRLang.t('أكّد صلاحية البيانات العامة أولاً',"Confirm authorization to use public data first"));
      const result=await api(osm?'import-osm':'import',osm?{filename:data.filename,authorized:true,licensed:true,release:data.release}:{filename:data.filename,authorized:true});
      show(result);await refresh();
    });
  });
  $('lv-search').addEventListener('submit',e=>{
    e.preventDefault();run(async()=>{
      const d=Object.fromEntries(new FormData(e.currentTarget));
      const r=await api('search',{dataset:d.dataset,query:d.query,limit:50});
      out.replaceChildren();
      for(const x of Array.isArray(r.rows)?r.rows:[]){
        const div=row('div',null,'list-item');
        div.append(row('strong',x.name),row('p',(x.city||window.CRLang.t('مدينة غير مؤكدة',"Unverified city"))+' · '+(x.research_status||window.CRLang.t('مراجعة فقط',"For review only")),'muted'));
        if(d.dataset==='osm'){
          const b=row('button',window.CRLang.t('إضافة للمراجعة فقط',"Add for review only"),'secondary');b.type='button';
          b.addEventListener('click',()=>run(async()=>{
            const id=$('lv-campaign').value;
            if(!id)throw new Error(window.CRLang.t('اختر حملة عراقية أولاً',"Select an Iraqi campaign first"));
            const j=await api('handoff',{id:x.id,campaign_id:id,confirmed:true});
            show(j);await refresh();
          }));div.append(b);
        }
        out.append(div);
      }
      if(!out.childNodes.length)out.append(row('p',window.CRLang.t('لا نتائج في الفهرس المحلي.',"No results in the local index."),'empty'));
    });
  });
  $('lv-reconcile').addEventListener('click',()=>run(async()=>show(await api('reconcile',{}))));
  $('lv-batch').addEventListener('click',()=>run(async()=>{
    const dataset=$('lv-search').elements.dataset.value;const r=await api('batch',{dataset,all:dataset==='osm'});
    const summary={...r};delete summary.rows;show(summary);
  }));
  $('refresh').addEventListener('click',()=>refresh().catch(()=>{}));
  refresh().catch(()=>{status.textContent=window.CRLang.t('الفهرس المحلي غير متاح بعد',"Local index not available yet");});
})();
