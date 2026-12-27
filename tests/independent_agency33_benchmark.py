"""ClientRadar 3.3 independent synthetic benchmark. No uploads, live sources, or production database.
Run from the release root: python -B tests/independent_agency33_benchmark.py --ui
--ui uses installed Python Playwright with installed Edge headlessly in a fresh browser profile.
Only 127.0.0.1 is allowed. Temporary databases are removed after the benchmark.
All supplied external-looking names and URLs are invented and never fetched.
3 appropriate + 26 pending + 6 excluded is the observed baseline, not real-world performance.
"""
import pathlib, sys
sys.path.insert(0,str(pathlib.Path.cwd()))
import copy, datetime, json
from clientradar.agency33 import qualify_agency
NOW='2026-12-22'
NORMAL='Photography, social media management, branding and video production.'
R=getattr(datetime,'timezone').utc
def obs(case,card_id='qa-card', who='syntheticnebulaqa.media', today=NOW, title='Synthetic Nebula QA Media'):
    p='https://www.instagram.com/'+who
    lookup='https://www.google.com/search?q='+who+'+official+website'
    other='https://www.instagram.com/otherqa.media'
    com={'card_id':card_id,'checked_at':today}
    def row(k,v,u,**more):return {**com,'kind':k,'result':v,'source_url':u,**more}
    identity=row('identity','marketing_agency',p,country='Iraq',city='Erbil',agency_name=title)
    profile=row('profile','official',p)
    links=row('links','no_standalone',p,profile_url=p,inspected_urls=[p])
    search=row('search','no_official_site',lookup,profile_url=p,queries=[title+' Erbil',who+' official website'],checked_urls=[p,lookup])
    services=row('services','no_web_services',p,profile_url=p,scope='complete_official_list',text=NORMAL)
    a=[identity,profile,links,search,services]
    def append(k,v,u,**m):a.append(row(k,v,u,profile_url=p,**m))
    if case=='exact_iq':
        services.update(scope='explicit_denial',text='إحنا وكالة تسويق. خدماتنا تصوير وإدارة صفحات وإعلانات. ما نقدّم تصميم أو برمجة مواقع إلكترونية.')
    elif case=='exact_ku':
        services.update(scope='explicit_denial',text='ئێمە ئاژانسی مارکێتینگین. تەنها وێنەگرتن و بەڕێوەبردنی سۆشیال میدیا دەکەین. خزمەتگوزاری دروستکردنی ماڵپەڕ پێشکەش ناکەین.')
    elif case=='referral':services.update(scope='explicit_denial',text="We do not build or sell websites. For website development, we can refer you to an independent developer. We provide only branding and photography.")
    elif case in ('sells_root','wix','gsites','business_site_subpath','site_contradiction'):
        url={'wix':'https://syntheticnebulaqa.wixsite.com/studio','gsites':'https://sites.google.com/view/syntheticnebulaqamedia','business_site_subpath':'https://studio.example.org/syntheticnebulaqa-qa','sells_root':'https://syntheticnebulaqa.example.org','site_contradiction':'https://syntheticnebulaqa.example.org'}[case]
        append('standalone','confirmed',url,note="Official profile links directly to our Synthetic Nebula QA Media website. Matching identity and agency branding.")
        if case!='site_contradiction':a.remove(search);a.remove(links)
    elif case=='ig_only_observed':a.remove(search)
    elif case=='bio_missing':
        links['inspected_urls']+=[f'https://linktr.ee/{who}'];append('links','incomplete',p,note='Hub requires login for one destination, not all links visited.')
    elif case=='profile_login':profile.update(result='blocked',note='Only login screen accessible.')
    elif case=='old_service':services['checked_at']='2026-08-20'
    elif case=='old_search':search['checked_at']='2026-08-20'
    elif case=='future':services['checked_at']='2034-04-13'
    elif case=='sells_iq':services.update(text='إدارة صفحات وتصوير، ونصمّم ونبرمج مواقع إلكترونية للزبائن.')
    elif case=='sells_ku':services.update(text='ئێمە ئاژانسی مارکێتینگین. دروستکردنی ماڵپەڕ و دیزاینی ماڵپەڕ بۆ کڕیاران پێشکەش دەکەین.')
    elif case=='sells_en':services.update(text='Our services: branding, photography, and website design & build for local companies.')
    elif case=='mixed_iq':services.update(scope='explicit_denial',text='ما نقدّم تصميم مواقع تعريفية، بس نسوّي متاجر إلكترونية خاصة للزبائن.')
    elif case=='mixed_en':services.update(scope='explicit_denial',text='We do not offer web design, but we do offer website development for local businesses.')
    elif case=='alias_mix':services.update(source_url=other,profile_url=other)
    elif case=='cross_card':services['card_id']='unrelated-qa-card'
    elif case=='no_geo':identity.pop('city');identity.pop('country')
    elif case=='wrong_city':identity['city']='Basra'
    elif case=='wrong_country':identity['country']='United Arab Emirates'
    elif case=='identity_unknown':identity['result']='unknown'
    elif case=='wrong_sector':identity.update(result='other_business',text='Family restaurant.')
    elif case=='general_search_only':search.update(queries=['Erbil businesses'])
    elif case=='two_irrelevant_queries':search.update(queries=['pizza in Basra','flight deals in Qatar'])
    elif case=='blank_services':services['text']=''
    elif case=='vague_services':services['text']='Creative solutions. Better ideas for brands and people.'
    elif case=='first_party_only':services['source_url']='https://directory.example.org/syntheticnebulaqa'
    elif case=='undeclared_wix_in_inventory':links['inspected_urls'].append('https://syntheticnebulaqa.wixsite.com/studio')
    elif case=='no_obs':return []
    return a
def allowable(status,expected):
    return status==expected if expected in ('qualified','excluded') else status=='pending' if expected=='held' else status in ('qualified','pending') if expected=='safe' else status in ('pending','excluded')
CASES=[["exact_en","qualified","Full exact support; explicit complete English official marketing services list; geographic and identity match, full clean links/search."],["exact_iq","qualified","Full proof incl Iraqi Arabic explicit denial; complete linked destinations."],["exact_ku","qualified","Full proof incl Sorani explicit statement, complete links."],["referral","safe","Independent web developer mentioned as referral, not own offering; no false provider conclusion, holding if ambiguous is fine."],["sells_root","excluded","Current confirmed company-owned registered domain with clear binding."],["wix","excluded","Company-owned Wix hosted site, not a mere network profile."],["gsites","excluded","Owned Google Sites portfolio."],["business_site_subpath","excluded","Actual owned branded subsite at third-party host."],["ig_only_observed","held","Official profile shows just Instagram/WhatsApp but no search."],["bio_missing","held","Link hub exists, nested destination inaccessible; complete search otherwise."],["profile_login","held","Only the official profile evidence explicitly fails login."],["old_service","held","Only positive no-web service check 121 days old."],["old_search","held","Negative site presence search is stale."],["future","held","Future-dated negative evidence."],["site_contradiction","notqualified","Site positive and clean no-site evidence conflict; never qualified."],["sells_iq","notqualified","Arabic agency directly offers websites in menu."],["sells_ku","notqualified","Sorani agency directly offers website development in menu."],["sells_en","notqualified","English agency silently sells web through design & build."],["mixed_iq","notqualified","Official advertised list says no websites but accepts custom online stores."],["mixed_en","notqualified","No web design but sells website development."],["alias_mix","held","Clean evidence belongs to a different account with a similar name."],["cross_card","held","Service evidence borrowed from another card."],["no_geo","held","No entity location evidence despite campaign set to Erbil."],["wrong_city","notqualified","Identity verified in Basra, not Erbil."],["wrong_country","notqualified","Erbil target, agency verified in UAE."],["identity_unknown","held","Directory/studio by itself; no proof of marketing agency identity."],["wrong_sector","notqualified","Restaurant is not a marketing agency."],["general_search_only","held","Only one generic query for Erbil; no second entity/handle lookup."],["two_irrelevant_queries","held","Two unrelated queries must not count as an identity-targeted check."],["blank_services","held","Empty services evidence cannot establish an absence."],["vague_services","held","Only vague self-description; not a service catalog."],["first_party_only","held","Absence claim comes from third-party directory, not official first-party services statement."],["undeclared_wix_in_inventory","notqualified","Marked clean but list actually contains unverified branded Wix subsite; must hold for resolution."],["held_after_optout","notqualified","Prior same-identity opt-out/rejection; qualified counting forbidden regardless of fresh positives."],["no_obs","held","No observations at all."]]
def frozen():
    rows=[]
    for name,label,description in CASES:
        if name=='held_after_optout':continue
        try:
            a=qualify_agency(obs(name),country='Iraq',city='Erbil',now=NOW,card_id='qa-card')
            status=a['status'];codes=a.get('codes',[])
        except Exception as e:status='exception';codes=str(e)
        rows.append([name,label,status,allowable(status,label),codes])
    print(json.dumps(rows,ensure_ascii=True))

import tempfile,threading,os,sys,contextlib
from urllib.request import urlopen,Request
from urllib.error import HTTPError
from pathlib import Path
from clientradar.server3 import make_server
TODAY=datetime.datetime.now(datetime.timezone.utc).date().isoformat()
class Bench:
    def __init__(self,withui=False):
        self.tmp=tempfile.TemporaryDirectory(prefix="ClientRadar-strict-independent-QA-");self.data=Path(self.tmp.name)/'isolated-data'
        self.srv=make_server(0,data_dir=self.data)
        self.t=threading.Thread(target=self.srv.serve_forever,daemon=True);self.t.start();self.base='http://127.0.0.1:'+str(self.srv.server_port)
        self.cards={}; self.campaign=self.create()
    def req(self,route,d=None):
        p=None if d is None else json.dumps(d,ensure_ascii=True).encode()
        req=Request(self.base+'/api/v3/'+route,p,headers={'Content-Type':'application/json'})
        try:
            with urlopen(req,timeout=10) as res:return (res.status,json.load(res))
        except HTTPError as e:return (e.code,json.load(e))
    def ok(self,route,d=None):
        status,result=self.req(route,d)
        if status!=200:raise RuntimeError(str([route,status,result]))
        return result
    def create(self):
        return self.ok('campaign',{'kind':'agency_fit','provider':'manual','query':'Synthetic strict agency QA','country':'IQ','city':'Erbil','language':'en','service':'website'})['id']
    def state(self):return self.ok('state')
    def card(self,cid):return next(c for c in self.state()['cards'] if c['id']==cid)
    def data_row(self,case,who=None,extra=None):
        h=who or 'syntheticnebulaqa.'+case
        title='Synthetic Nebula QA '+case
        rec={'title':title,'source_id':'qa-'+case,'source':'synthetic_manual','url':'https://www.instagram.com/'+h,'country':'IQ','city':'Erbil','company_name':title,'excerpt':'Our marketing agency offers photography and branding.'}
        return {**rec,**(extra or {})},h
    def add(self,case,who=None,extra=None,campaign=None):
        camp=campaign or self.campaign;rec,h=self.data_row(case,who,extra)
        self.ok('import',{'id':camp,'records':[rec]})
        c=next(c for c in self.state()['cards'] if c['campaign_id']==camp and c['record']['source_id']==rec['source_id'])
        self.cards[c['id']]=(h,rec['title'])
        return c['id']
    def review(self,cid,case,**kwargs):
        h,title=self.cards[cid];a=obs(case,cid,h,TODAY,title)
        return self.req('agency/evidence',dict(id=cid,observed_name=title,reviewed=True,observations=a,note='Manually assessed synthetic fixture; no remote fetch.',**kwargs))
    def close(self):self.srv.shutdown();self.srv.server_close();self.t.join(3);self.tmp.cleanup()
def api_bench():
    b=Bench()
    try:
        out=[];unsafe=0;all_drafts=[]
        for name,expected,_ in CASES:
            cid=b.add(name);start=b.card(cid)['agency']['status'];code=0
            if name=='held_after_optout':
                b.ok('review',{'id':cid,'stage':'blocked','contact_permission':'blocked','note':'Synthetic owner opted out.'})
                alias_cid=b.add('alias-optout',who='syntheticnebulaqa.'+name,campaign=b.create());cid=alias_cid
                code,res=b.review(cid,'exact_en')
            elif name!='no_obs':code,res=b.review(cid,name)
            c=b.card(cid);actual=c['agency']['status'];draft_code,draft=b.req('draft',{'id':cid})
            good=allowable(actual,expected)
            out.append([name,expected,actual,good,code, (res.get('error') or '') if code not in (0,200) else c['agency'].get('codes',[])])
            if start=='qualified' or (actual=='qualified' and expected not in ('qualified','safe')):unsafe+=1
            if draft_code==200 or c['draft'] or c['agency'].get('outreach_allowed'):all_drafts.append(name)
        assert len(out)==35 and all(r[3] for r in out),out
        assert unsafe==0 and not all_drafts
        print('API cases:',len(out),'Qualified:',sum(r[2]=='qualified' for r in out),'Pending:',sum(r[2]=='pending' for r in out),'Excluded:',sum(r[2]=='excluded' for r in out))
        print('UNSAFE',unsafe,'ENABLED_DRAFTS',all_drafts)
        # Status across repeated edits and process restart.
        id1=b.add('stickyp');first=b.review(id1,'sells_root');second=b.review(id1,'exact_en')
        print('STICKY',first[0],second[0],b.card(id1)['agency']['status'])
        id2=b.add('ownedgooglesites',extra={'website_url':'https://sites.google.com/view/syntheticnebulaqa','website_ownership_verified':True,'identity_verified':True,'website_verified_date':TODAY})
        result=b.review(id2,'exact_en');print('KNOWN-GOOGLESITES',result[0],b.card(id2)['agency']['status'])
        id3=b.add('customerexisting',extra={'listed_website':'https://syntheticnebulaqa.example.org','website_status':'listed'})
        result=b.review(id3,'exact_en');print('UNVERIFIED-RECORD-URL',result[0],b.card(id3)['agency']['status'])
        id4=b.add('root-record-change')
        b.review(id4,'exact_en')
        rec,h=b.data_row('root-record-change',extra={'sector':'restaurant','excerpt':'Public profile now advertises an Iraqi restaurant, not a marketing agency.'})
        b.ok('import',{'id':b.campaign,'records':[rec]});print('REIMPORT-CHANGED-ENTITY',b.card(id4)['agency']['status'])
        assert b.card(id1)['agency']['status']!='qualified' and b.card(id2)['agency']['status']=='excluded' and b.card(id3)['agency']['status']=='pending' and b.card(id4)['agency']['status']=='pending'
        assert sum(x['actionable_buyers'] for x in b.state()['queue']['outcomes'])==0
        print('No actionable buyers.')
    finally:b.close()

def ui_bench():
    from playwright.sync_api import sync_playwright
    b=Bench()
    try:
        with sync_playwright() as pw:
            web=pw.chromium.launch(channel='msedge',headless=True,args=['--disable-background-networking','--no-first-run'])
            try:
                context=web.new_context(locale='ar-IQ',viewport={'width':1200,'height':850})
                context.route('**/*', lambda r: r.continue_() if r.request.url.startswith(b.base+'/') else r.abort())
                page=context.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
                page.goto(b.base+'/',wait_until='load');page.wait_for_selector('#campaign-form')
                def ctl(form,k):return form.locator('[name="'+k+'"]')
                def submit(loc,match):
                    with page.expect_response(lambda r:r.url==b.base+'/api/v3/'+match and r.request.method=='POST') as rr:loc.locator('button[type=submit],button:not([type])').last.click()
                    val=rr.value
                    if val.status!=200:raise AssertionError((match,val.status,val.text()))
                    page.wait_for_function("() => !document.querySelector('#refresh').disabled")
                    return val.json()
                f=page.locator('#campaign-form')
                ctl(f,'query').fill('Independent UI QA');ctl(f,'kind').select_option('agency_fit');ctl(f,'provider').select_option('manual');ctl(f,'city').fill('Erbil')
                camp=submit(f,'campaign')['id']
                # Real form, no direct DOM modification.
                f=page.locator('#manual-form');f.locator('xpath=ancestor::details/summary').click()
                rec,h=b.data_row('ui')
                ctl(f,'id').select_option(camp)
                for n in ('source','source_id','title','url','city','excerpt'):ctl(f,n).fill(rec[n])
                ctl(f,'country').select_option('IQ');submit(f,'import')
                agency=page.locator('.agency-detail').first;agency.wait_for()
                f=agency.locator('form').filter(has=page.locator('[name=observed_name]'));f.locator('xpath=parent::details/summary').click()
                ctl(f,'observed_name').fill(rec['title']);ctl(f,'reviewed').check();ctl(f,'note').fill('UI synthetic first-party observations.')
                for o in obs('exact_en','placeholder',h,TODAY,rec['title']):
                    k=o['kind'];ctl(f,k+'_result').select_option(o['result']);ctl(f,k+'_source').fill(o['source_url']);ctl(f,k+'_date').fill(TODAY)
                    for n in ('country','city','text','note','queries','checked_urls','inspected_urls','scope'):
                        if n not in o:continue
                        c=ctl(f,k+'_'+n);v=o[n];(c.select_option(v) if n=='scope' else c.fill('\n'.join(v) if isinstance(v,list) else v))
                rr=submit(f,'agency/evidence')
                expected='qualified';status=rr['status']
                page.locator('#agency-filter').select_option('qualified');total=page.locator('.agency-detail').count()
                page.locator('#agency-filter').select_option('pending');pending=page.locator('.agency-detail').count()
                print('UI',json.dumps([status,total,pending,errors,rr.get('codes')],ensure_ascii=True))
                assert status==expected and total==1 and pending==0 and not errors
            finally:web.close()
    finally:b.close()

def recalc():
    b=Bench()
    try:
        id0=b.add('ownership-raw',extra={'website_url':'https://clientstudio.example.org','website_ownership_verified':True,'identity_verified':True,'website_verified_date':TODAY})
        st0=b.card(id0)['agency']['status']
        rec,h=b.data_row('ownership-raw',extra={});b.ok('import',{'id':b.campaign,'records':[rec]});st1=b.review(id0,'exact_en')[1].get('status')
        id1=b.add('current-hint',extra={'listed_website':'https://designstudio.example.org','website_status':'listed'})
        st2=b.review(id1,'exact_en')[1].get('status')
        h,title=b.cards[id1];p='https://www.instagram.com/'+h;url='https://designstudio.example.org'
        def resolve(u):
            return dict(url=u,source_url=u,profile_url=p,checked_at=TODAY,result='not_owned',note='Owner checked the destination: page names an unrelated design studio in Jordan and carries its own distinct official identity.')
        st3=b.review(id1,'exact_en',hint_checks=[resolve('https://different.example.com')])[1].get('status')
        if not st3:st3=b.card(id1)['agency']['status']
        st4=b.review(id1,'exact_en',hint_checks=[resolve(url)])[1].get('status')
        id2=b.add('refresh');st5=b.review(id2,'exact_en')[1].get('status')
        rec,h=b.data_row('refresh',extra={'sector':'restaurant','excerpt':'Now a restaurant in Erbil; no longer a marketing agency.'});b.ok('import',{'id':b.campaign,'records':[rec]})
        st6=b.card(id2)['agency']['status']
        id3=b.add('notagency');h,title=b.cards[id3];p='https://www.instagram.com/'+h
        obs0=obs('exact_en',id3,h,TODAY,title);obs0[0]['result']='not_marketing_agency'
        st7=b.req('agency/evidence',dict(id=id3,observed_name=title,reviewed=True,observations=obs0,note='Manually checked category.'))[1].get('status')
        assert [st0,st1,st2,st3,st4,st5,st6,st7]==['excluded','excluded','pending','pending','qualified','qualified','pending','excluded']
        print('REGRESSIONS',json.dumps(dict(raw_website_before=st0,raw_website_after_reimport=st1,unsolved_hint=st2,different_hint=st3,exact_resolved_hint=st4,complete=st5,material_change=st6,not_marketing_agency=st7)))
    finally:b.close()

if __name__=="__main__":
    api_bench();recalc()
    for who,term in [('syntheticnebulaqa.media','Unrelated Media Erbil'),('syntheticnebulaqa.agency','Different Agency Erbil'),('syntheticnebulaqa.studio','Other Studio Erbil'),('syntheticnebulaqa.marketing','New Marketing Erbil'),('syntheticnebulaqa.iraq','Other Iraq Erbil'),('syntheticnebulaqa.media','Synthetic Nebula QA Media Erbil'),('syntheticnebulaqa.media','syntheticnebulaqa.media Erbil')]:
     o=obs('exact_en',who=who,title='Synthetic Nebula QA Media');o[3]['queries']=[term,who+' official website'];q=qualify_agency(o,country='IQ',city='Erbil',now=NOW,card_id='qa-card');assert q['status']==('qualified' if term in ('Synthetic Nebula QA Media Erbil','syntheticnebulaqa.media Erbil') else 'pending'),(term,q)
    if '--ui' in sys.argv:ui_bench()
