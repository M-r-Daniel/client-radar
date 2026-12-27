// Run from repository root: node tests/test_i18n_owned.js
'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const path=require('node:path');
const cp=require('node:child_process');
const staticPath=path.join(__dirname,'..','clientradar','static');
const langScript=fs.readFileSync(path.join(staticPath,'i18n.js'),'utf8');
const agencyScript=fs.readFileSync(path.join(staticPath,'agency33.js'),'utf8');
const salesScript=fs.readFileSync(path.join(staticPath,'sales.js'),'utf8');
const fixture=JSON.parse(cp.execFileSync(process.env.PYTHON||'python',['-c',`
import json
from datetime import datetime,timezone
from clientradar.agency33 import REASONS,qualify_agency
from clientradar.agency_tasks33 import verification_plan
from clientradar.social31 import assess_social
record={'title':'مكتب المثال','url':'https://instagram.com/example_studio/'}
agency=qualify_agency([],country='IQ',city='Baghdad')
agency['verification_plan']=verification_plan(record,{'country':'IQ','city':'Baghdad','language':'ar'})
agency['anchor']=''
agency['observations']=[{'kind':'identity','checked_at':'2026-12-26','source_url':'https://example.org','text':REASONS['card_binding'],'note':'ملاحظة أصلية'}]
social=assess_social(dict(profile_url='https://www.instagram.com/example.studio/',observed_at='2026-12-22T09:30:00Z',source='manual_public',access='public_visible',profile_owner_verified=True,evidence=REASONS['card_binding'],post_count=45,count_basis='platform_count',avatar='logo'),now=datetime(2026,12,22,12,tzinfo=timezone.utc))
print(json.dumps({'agency':agency,'record':record,'social':social,'reasons':list(REASONS.values())}))
`],{cwd:path.join(__dirname,'..'),encoding:'utf8'}));
function node(tag,text='',cls=''){
 const item={tag,textContent:text==null?'':String(text),className:cls,children:[],dataset:{},attrs:{},value:'',
 append(...children){this.children.push(...children)},
 setAttribute(k,v){this.attrs[k]=v},
 addEventListener(k,f){this[k]=f},
 closest(){return null},
 getAttribute(k){return this.attrs[k]??null}};
 return item;
}
function boot(language,saved,storageFails=false){
 const note=node('p'),buttons=['ar','en'].map(uiLang=>{const e=node('button');e.dataset.uiLang=uiLang;return e});
 const example={parentElement:node('h1'),nodeValue:'اكتشف فرصتك التالية.'};
 const listeners={};let savedValue=saved,reload=0,confirm=false;
 const document={documentElement:{},createTreeWalker(){let used=false;return{nextNode(){if(used)return null;used=true;return example}}},
 querySelectorAll(s){return s==='[data-ui-lang]'?buttons:s==='[data-ui-language-note]'?[note]:[]},addEventListener(k,f){listeners[k]=f}};
 const window={confirm:()=>confirm,alert(){},location:{reload(){reload++}}};
 const context=vm.createContext({document,window,navigator:{language},NodeFilter:{SHOW_TEXT:4},localStorage:{getItem(){if(storageFails)throw Error();return savedValue},setItem(k,v){savedValue=v}}});
 vm.runInContext(langScript,context); vm.runInContext(agencyScript,context);
 return {window,context,document,buttons,note,example,listeners,saved:()=>savedValue,reload:()=>reload,allow(){confirm=true}};
}
const ar=boot('ar-IQ'),en=boot('en-US'),ckb=boot('ckb-IQ'),explicitAr=boot('en-US','ar'),explicitEn=boot('ar-IQ','en');
for(const a of [ar,explicitAr]){assert.equal(a.document.documentElement.lang,'ar');assert.equal(a.document.documentElement.dir,'rtl');assert.equal(a.buttons[0].attrs['aria-pressed'],'true')}
for(const a of [en,ckb,explicitEn,boot('fr-FR','invalid'),boot('en-US',null,true)]){assert.equal(a.document.documentElement.lang,'en');assert.equal(a.document.documentElement.dir,'ltr');assert.equal(a.buttons[1].attrs['aria-pressed'],'true')}
en.listeners.input({target:{closest:()=>true}});en.buttons[0].click();assert.equal(en.reload(),0);
en.allow();en.buttons[0].click();assert.equal(en.saved(),'ar');assert.equal(en.reload(),1);
ar.buttons[1].click();assert.equal(ar.saved(),'en');
assert.equal(ar.example.nodeValue,'اكتشف فرصتك التالية.');assert.equal(en.example.nodeValue,'Discover your next opportunity.');
function textTree(n){return typeof n==='string'?n:n.textContent+'\n'+n.children.map(textTree).join('\n')}
const original=JSON.stringify(fixture);
const api={el:node,historyPanel:()=>node('section',''),safeLink:(url,title)=>node('a',title)};
const arTree=textTree(ar.window.renderAgency33(fixture,api)),enTree=textTree(en.window.renderAgency33(fixture,api));
assert.match(enTree,/Awaiting evidence/); assert.match(enTree,/Verification pending; not ready for contact/);
assert.match(enTree,/Business and city/);assert.match(enTree,/Match the business name, city and marketing activity/);
assert.match(arTree,/قيد التحقق؛ مو جاهز للتواصل/);
assert.ok(enTree.includes(fixture.agency.observations[0].text)); // even exact match to a system reason remains raw in evidence
assert.ok(enTree.includes(fixture.agency.observations[0].note));
assert.ok(enTree.includes(fixture.agency.verification_plan.queries[0].query)); // query unchanged
for(const reason of fixture.reasons){assert.notEqual(en.window.CRLang.ownedMessage('agency',reason),reason);assert.equal(ar.window.CRLang.ownedMessage('agency',reason),reason)}
for(const msg of [...fixture.social.reasons_ar,...fixture.social.followup_ar]){assert.notEqual(en.window.CRLang.ownedMessage('social',msg),msg);assert.equal(ar.window.CRLang.ownedMessage('social',msg),msg)}
assert.equal(en.window.CRLang.ownedMessage('social','العدد المرصود لهذا الحساب في تاريخ الفحص: 45.'),'Observed account post count at review time: 45.');
assert.equal(en.window.CRLang.ownedMessage('social','العدد المرصود لهذا الحساب في تاريخ الفحص: 45. ملاحظة أخرى'),'العدد المرصود لهذا الحساب في تاريخ الفحص: 45. ملاحظة أخرى');
assert.equal(en.window.CRLang.ownedMessage('invalid',fixture.reasons[0]),fixture.reasons[0]);
assert.equal(en.window.CRLang.ownedMessage('error','حقول غير صالحة'),'Invalid fields');
assert.equal(en.window.CRLang.ownedMessage('error','custom error'),'custom error');
assert.match(salesScript,/el\('small',window\.CRLang\.ownedMessage\('social',msg\)\)/);
assert.equal(JSON.stringify(fixture),original);
console.log('PASS: browser defaults, saved choices, RTL/LTR, switch cancellation, live backend agency/social messages, dynamic count, raw evidence & query preservation, known error, unknown fallback.');
