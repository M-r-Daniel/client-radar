"""Suggest duplicate objects and cross-source links. Never merge or certify identity."""
from __future__ import annotations
import argparse, collections, difflib, json, re, unicodedata
from urllib.parse import urlsplit,parse_qs
from pathlib import Path

MULTI={'facebook.com','instagram.com','linkedin.com','t.me','telegram.me','linktr.ee','lnk.bio','solo.to','beacons.ai','youtube.com','tiktok.com','maps.google.com','google.com','goo.gl','mapcarta.com','openstreetmap.org','whohandlesit.com','findglocal.com','bizlaza.com','medioq.com','jobs.nabu-analytics.com','tawtheef.makersiq.org','wordpress.com','wixsite.com','square.site','carrd.co','myshopify.com','netlify.app','vercel.app','sites.google.com'}
SOCIAL={'facebook.com','instagram.com','linkedin.com','t.me','telegram.me','youtube.com','tiktok.com'}
HUB={'linktr.ee','lnk.bio','solo.to','beacons.ai'}
CITIES={
 'erbil':('erbil','irbil','اربيل','هەولێر','ھەولێر','hawler'),
 'duhok':('duhok','dohuk','دهوك','دهۆک','دهوک'),
 'sulaymaniyah':('sulaymaniyah','sulaimani','السليمانية','سلێمانی','slemani'),
 'baghdad':('baghdad','بغداد'),
 'kirkuk':('kirkuk','كركوك','کرکوک'),
 'ramadi':('ramadi','الرمادي'),
 'najaf':('najaf','النجف'),
 'kalar':('kalar','کەلار','كلار','kelar'),
 'basra':('basra','البصرة'),
 'karbala':('karbala','كربلاء'),
 'mosul':('mosul','الموصل')
}
GENERIC={'agency','company','group','llc','advertising','marketing','ads','iq','reklam','reklame','شركة','وكالة','مجموعة','للدعاية','والاعلان','للاعلان','اعلانات','للتسويق','تسويق','للطباعة','printing','house','studio','الاعلان','دعاية'}

def norm(s):
    s=unicodedata.normalize('NFKC',str(s)).casefold().translate(str.maketrans('أإآىیكھ','اااييکه'))
    return ' '.join(re.findall(r'[^\W_]+',''.join(c for c in s if not unicodedata.combining(c)),re.UNICODE))
def namekey(s): return norm(s)
def brand(s): return ' '.join(t for t in norm(s).split() if t not in GENERIC)
def city(s):
    n=norm(s)
    found={k for k,vs in CITIES.items() if any(re.search(r'(?<!\w)'+re.escape(norm(v))+r'(?!\w)',n) for v in vs)}
    return next(iter(found)) if len(found)==1 else ''
def classify_url(v):
    try:
        u=urlsplit(v.strip());h=(u.hostname or '').casefold().removeprefix('www.');p=u.path.casefold().strip('/')
        if u.scheme not in ('http','https') or not h or u.username or u.password:return None
        if h in ('m.facebook.com','web.facebook.com'):h='facebook.com'
        if h.endswith('.linkedin.com'):h='linkedin.com'
        if h=='facebook.com' and p=='profile.php':
            i=parse_qs(u.query).get('id',[''])[0]
            return ('social',h+'/profile.php?id='+i) if i.isdecimal() else None
        if h in SOCIAL|HUB:
            if not p:return None
            if h=='linkedin.com' and not p.startswith('company/'):return None
            if h in ('t.me','telegram.me') and ('/' in p or u.query):return None
            if h=='facebook.com' and (p.split('/')[0] in ('share','groups','reel','posts','login','tr') or '/' in p):return None
            if h=='instagram.com' and ('/' in p or p in ('p','reel','stories','accounts')):return None
            if h=='youtube.com' and not (p.startswith('channel/') or p.startswith('@')):return None
            return ('social' if h in SOCIAL else 'hub',h+'/'+p)
        # Hosted site subdomains are entity pointers at exact hostname, shared root/path platforms aren't.
        if h in MULTI or any(h.endswith('.'+x) for x in ('google.com','googleusercontent.com','yandex.com')):return None
        if '.' not in h:return None
        return ('domain',h)
    except (ValueError,AttributeError):return None

def links(r, fields):
    out=set()
    for key in fields:
        for v in re.split(r'\s*;\s*',str(r.get(key,''))):
            x=classify_url(v)
            if x:out.add(x)
    return out

# Known listing and intermediary hosts are not owner-domain evidence for
# the new, intentionally narrow fuzzy/branch fallback.
_FALLBACK_INTERMEDIARIES={'iraqimarketing.ai','dexxoo.com','findglocal.com','whohandlesit.com',
                         'firmcred.com','bizinfo.global','outerview.world','mapcarta.com'}

def _standalone_pointer(pointer):
    if not pointer or pointer[0]!='domain':return False
    host=pointer[1]
    return bool(re.fullmatch(r'[a-z0-9][a-z0-9.-]*\.[a-z]{2,63}',host)
                and not any(host==d or host.endswith('.'+d)
                            for d in MULTI|_FALLBACK_INTERMEDIARIES))

def _declared_owner_domain(row):
    # Only the structured website review field, never arbitrary evidence or
    # observation text. Both owner profile and directory must be named.
    text=str(row.get('website',''))
    found=re.match(r'^((?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,62})\.)+[A-Za-z]{2,63})\s+declared by both company profile and directory\b',text,re.I)
    if not found or re.search(r'wrong owner|unrelated|namesake|different company|not the same|not owned|ownership uncertain',text,re.I):
        return None
    if row.get('access') not in ('opened','website'):return None
    profile=classify_url(row.get('profile',''))
    if not profile or profile[0] not in ('social','domain'):return None
    pointer=classify_url('https://'+found.group(1))
    return pointer if _standalone_pointer(pointer) else None

def _one_edit(a,b):
    """Exactly one insert, delete, or substituted Unicode character."""
    if a==b or abs(len(a)-len(b))>1:return False
    if len(a)==len(b):return sum(x!=y for x,y in zip(a,b))==1
    short,long=sorted((a,b),key=len)
    pos=next((i for i,(x,y) in enumerate(zip(short,long)) if x!=y),len(short))
    return long[:pos]+long[pos+1:]==short

def _explicit_branch(row, branch_city):
    # A location conflict must not be collapsed to a single business address.
    text=' '+norm(row.get('observation',''))+' '
    if re.search(r'\b(?:not a branch|no branch|unrelated|different company|wrong owner)\b',text):return False
    return any(' '+norm(alias)+' branch ' in text or
               ' '+norm(alias)+' directory branch ' in text
               for alias in CITIES[branch_city])

def _review_fallback(m,audit,bylink,declared):
    c=city(m['city']);b=brand(m['name'])
    if not c or not b:return None
    proposals={}
    for pointer in links(m,('alternate','profile')):
        if not _standalone_pointer(pointer):continue
        owners=bylink.get(pointer,set())|declared.get(pointer,set())
        if len(owners)!=1:continue  # claimed by multiple archive IDs: abstain
        i=next(iter(owners));r=audit[i];rc=city(r['city']);rb=brand(r['name'])
        if c==rc:
            # A single typo is tolerable only when the direct owner profile
            # shares this unique standalone domain, not when a directory does.
            if (pointer in links(r,('profile',)) and min(len(b),len(rb))>=12
                and b.split()[0]==rb.split()[0] and len(b.split())==len(rb.split())
                and _one_edit(b,rb)
                and difflib.SequenceMatcher(None,b,rb,autojunk=False).ratio()>=0.95):
                proposals[i]={'id':i,'score':7,'shared':[':'.join(pointer)],
                              'match_kind':'domain_typo_review','audit_city':r['city'],
                              'location_conflict':False}
        elif rc and pointer==_declared_owner_domain(r):
            # Only a trailing map-city suffix, same remaining brand, and an
            # explicit branch mention in reviewed text justify this suggestion.
            # Branch ownership/address stays unverified; no merge is possible.
            pieces=b.rsplit(' ',1)
            if (len(pieces)==2 and city(pieces[1])==c
                and pieces[0]==rb and len(rb)>=4 and _explicit_branch(r,c)):
                proposals[i]={'id':i,'score':5,'shared':[':'.join(pointer)],
                              'match_kind':'branch_review','audit_city':r['city'],
                              'location_conflict':True}
    return next(iter(proposals.values())) if len(proposals)==1 else None

def match(map_rows,audit_rows):
    bylink=collections.defaultdict(set);byname=collections.defaultdict(set);bybrand=collections.defaultdict(set)
    declared=collections.defaultdict(set)
    audit={r['id']:r for r in audit_rows if r.get('group')=='agency'}
    for i,r in audit.items():
        # Evidence and alternate can contain unrelated references; require name/city corroboration later.
        for key in links(r,('profile','alternate','evidence')):bylink[key].add(i)
        explicit=_declared_owner_domain(r)
        if explicit:declared[explicit].add(i)
        c=city(r['city'])
        if c:
            byname[(namekey(r['name']),c)].add(i)
            b=brand(r['name'])
            if len(b)>=4:bybrand[(b,c)].add(i)
    output=[]
    for m in map_rows:
        c=city(m['city']);n=namekey(m['name']);b=brand(m['name']);ln=links(m,('alternate','profile'))
        exact_name=byname.get((n,c),set()) if c else set()
        exact_brand=bybrand.get((b,c),set()) if c and len(b)>=4 else set()
        scored={}
        for i in exact_name|exact_brand|set().union(*(bylink[x] for x in ln)):
            r=audit[i];rc=city(r['city']);shared=ln&links(r,('profile','alternate','evidence'))
            if c and rc and c!=rc:continue
            rn=namekey(r['name']);rb=brand(r['name'])
            loose=bool(b and rb and (b==rb or (len(b)>=5 and (b in rb or rb in b))))
            # Domain/social alone is never a confirmed identity. Require same city plus brand/name
            # or a unique link + strongly agreeing name when city unverified.
            points=(5 if shared else 0)+(4 if i in exact_name else 0)+(2 if i in exact_brand else 0)+(2 if loose else 0)+(1 if c and rc==c else 0)
            if i in exact_name or i in exact_brand or (shared and loose):scored[i]=(points,sorted(':'.join(x) for x in shared))
        ranked=sorted(scored,key=lambda k:(-scored[k][0],k))
        best=ranked[0] if ranked and (len(ranked)==1 or scored[ranked[0]][0]>scored[ranked[1]][0]) else None
        suggestions=[{'id':i,'score':scored[i][0],'shared':scored[i][1]} for i in ranked[:5]]
        # Never override tied or conflicting existing candidates.
        fallback=_review_fallback(m,audit,bylink,declared) if not ranked else None
        if fallback:
            best=fallback['id'];suggestions=[fallback]
        result={'map_id':m['id'],'name':m['name'],'map_city':m['city'],'pointers':sorted(':'.join(x) for x in ln),
                'suggested_audit_id':best,'suggestions':suggestions,'auto_merge':False,'qualified':False}
        if fallback:
            result.update(match_kind=fallback['match_kind'],
                          audit_city=fallback['audit_city'],
                          location_conflict=fallback['location_conflict'])
        output.append(result)
    return output

def duplicate_groups(rows):
    # Union only exact link+city (with same brand) OR exact name+known city; still review-only.
    parent={r['id']:r['id'] for r in rows}
    def root(x):
        while parent[x]!=x:x=parent[x]
        return x
    def join(a,b):parent[root(a)]=root(b)
    for i,a in enumerate(rows):
        for b in rows[i+1:]:
            ca=city(a['city']);cb=city(b['city'])
            if not ca or ca!=cb:continue
            same=namekey(a['name'])==namekey(b['name'])
            sb=brand(a['name']) and brand(a['name'])==brand(b['name'])
            shared=links(a,('alternate',))&links(b,('alternate',))
            if same or (sb and shared):join(a['id'],b['id'])
    d=collections.defaultdict(list)
    for r in rows:d[root(r['id'])].append(r['id'])
    return [v for v in d.values() if len(v)>1]

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--osm',required=True);p.add_argument('--archive',required=True);p.add_argument('--output',required=True)
    a=p.parse_args();osm=json.loads(Path(a.osm).read_text())['rows'];audit=json.loads(Path(a.archive).read_text())['rows']
    result={'duplicate_groups':duplicate_groups(osm),'suggestions':match(osm,audit),'auto_merges':0,'qualified':0}
    with Path(a.output).open('x',encoding='utf-8') as f:json.dump(result,f,ensure_ascii=False,indent=2)
    print('review-only duplicate groups',len(result['duplicate_groups']))
if __name__=='__main__':main()
