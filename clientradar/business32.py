"""Anonymous Overture Places: fixed reviewed release, small city-centre boxes, review only."""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
from functools import lru_cache
from io import BytesIO
import re
from threading import Lock
from urllib.error import HTTPError
from urllib.request import build_opener, HTTPRedirectHandler, Request

from .discovery import CITIES, CITY_COUNTRY, SECTOR_WORDS, terms
from .poi import PLACE_TYPES, _city_key, _key, _website
from .providers3 import _out, _row

RELEASE = '2026-12-16.0'  # pinned and auditable; update only after license/schema review
INDEX = f'https://stac.overturemaps.org/{RELEASE}/collections.parquet'
GUIDE = 'https://docs.overturemaps.org/guides/places/'
ATTR = 'https://docs.overturemaps.org/attribution/'
RIGHTS = {'CDLA-Permissive-2.0':'https://cdla.dev/permissive-2-0/',
          'CC0-1.0':'https://creativecommons.org/publicdomain/zero/1.0/'}
# Static, deliberately small windows, NOT municipal boundaries or whole-country coverage.
CENTRES = {'erbil':(44.009,36.191),'baghdad':(44.409,33.325),'basra':(47.833,30.508),
           'sulaymaniyah':(45.443,35.558),'mosul':(43.130,36.341),'duhok':(42.994,36.863),
           'najaf':(44.315,32.000),'kirkuk':(44.391,35.469),'riyadh':(46.675,24.714),
           'dubai':(55.303,25.235),'doha':(51.531,25.287),'muscat':(58.405,23.587),
           'manama':(50.578,26.228),'kuwait city':(47.973,29.376)}
# Recognizable commercial establishment categories only. Not every mapped place is a business.
SECTORS = {'restaurant':('restaurant','cafe','coffee_shop','bakery','pizzeria','fast_food','food_court'),
           'retail':('retail','shop','shopping','store','supermarket','mall','boutique','market'),
           'healthcare':('clinic','hospital','pharmacy','medical_center','dental_clinic'),
           'jewelry':('jewel','jeweller','goldsmith'),'beauty':('cosmetic','salon','spa','barber'),
           'hotel':('hotel','motel','resort','lodging'),'construction':('construction','contractor','builder'),
           'marketing':('marketing','advertising','design_agency','design_studio','production_studio'),
           'education':('training_center','language_school','driving_school','tutoring_center'),
           'real estate':('real_estate','property_management'),'industry':('manufacturer','factory'),
           'technology':('software_company','it_service','web_design')}
ALIASES = {'restaurants':'restaurant','jewellery':'jewelry','hotels':'hotel','clinic':'healthcare',
           'cosmetics':'beauty','agency':'marketing','cafes':'restaurant'}
PAGE, MAX_RESULTS, MAX_GROUPS, MAX_FILES = 25, 100, 6, 3
MAX_BYTES, MAX_INDEX = 24*1024*1024, 2*1024*1024
COLUMNS = ('id','bbox.xmin','bbox.xmax','bbox.ymin','bbox.ymax','names.primary',
           'addresses.list.element.country','addresses.list.element.locality',
           'taxonomy.primary','basic_category','websites.list.element',
           'sources.list.element.dataset','sources.list.element.license','operating_status')
_LOCK = Lock()

class Budget(Exception):
    pass

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None

def _bbox(city):
    x,y=CENTRES[city]
    return (x-.010,y-.010,x+.010,y+.010)

def _within(b, bounds):
    try:
        a,c,d,e=bounds
        return a<=b['xmin']<=b['xmax']<=d and c<=b['ymin']<=b['ymax']<=e
    except (KeyError,TypeError):
        return False

@lru_cache(maxsize=1)
def _index():
    import pyarrow.parquet as pq
    req=Request(INDEX,headers={'User-Agent':'ClientRadar/3.2 (bounded public Places discovery)'})
    with build_opener(NoRedirect()).open(req,timeout=10) as res:
        data=res.read(MAX_INDEX+1)
    if len(data)>MAX_INDEX: raise Budget('Release file index exceeds the metadata cap.')
    return pq.read_table(BytesIO(data),columns=['collection','type','bbox','assets'])

def _asset_paths(bounds):
    import pyarrow.compute as pc
    a,b,c,d=bounds
    t=_index().filter((pc.field('collection')=='place') & (pc.field('type')=='Feature') &
                      (pc.field('bbox','xmin')<=c) & (pc.field('bbox','xmax')>=a) &
                      (pc.field('bbox','ymin')<=d) & (pc.field('bbox','ymax')>=b))
    if len(t)>MAX_FILES: raise Budget('Region intersects too many files; no broad fallback.')
    paths=[]
    prefix=f's3://overturemaps-us-west-2/release/{RELEASE}/theme=places/type=place/'
    for asset in t['assets'].to_pylist():
        href=asset['aws']['alternate']['s3']['href']
        if not href.startswith(prefix) or not re.fullmatch(r'part-[a-zA-Z0-9_-]+(?:\.zstd)?\.parquet',href[len(prefix):]):
            raise ValueError('Unapproved release asset')
        paths.append(href[5:])
    return sorted(set(paths))

def _licenses(sources):
    if not isinstance(sources,list) or not 1<=len(sources)<=40: return None
    links={}
    for src in sources:
        if not isinstance(src,dict): return None
        name=src.get('dataset'); lic=src.get('license')
        if not isinstance(name,str) or not isinstance(lic,str) or lic not in RIGHTS: return None
        key=_key(name)
        if key=='overture':
            if lic!='CDLA-Permissive-2.0': return None
            label='Overture Maps Foundation'
        else:
            item=PLACE_TYPES.get('opentravelalliance' if key=='opentravel' else key)
            if not item or lic!=item[0]: return None
            label=item[1]
        links[key]=(name,lic,label)
    if set(links)=={'overture'}: return None
    return [{'dataset':n,'license':l,'attribution':v,'attribution_url':ATTR,
             'license_url':RIGHTS[l]} for n,l,v in links.values()]

def _tidy(value,limit):
    if not isinstance(value,str): return ''
    value=' '.join(value.split())
    if not value or len(value)>limit or '@' in value or re.search(r'\d(?:[ +()\-]*\d){6}',value):
        return ''
    return value

def _sector_key(text):
    t=_key(text)
    for name, words in SECTOR_WORDS.items():
        if t in {_key(name),*(_key(w) for w in words)}: return name
    for name in SECTORS:
        if t==_key(name): return name
    return ALIASES.get(text.casefold(),'')

def _categories(raw):
    tax=raw.get('taxonomy') or {}
    return tuple(dict.fromkeys(x.casefold() for x in (tax.get('primary'),raw.get('basic_category'))
                              if isinstance(x,str) and re.fullmatch(r'[a-zA-Z0-9_-]{1,90}',x)))

@lru_cache(maxsize=4096)
def _matches(cat, term):
    # A 'workshop' isn't a shop; avoid interior substring matching.
    return (cat==term or (term=='jewel' and ('jewel' in cat)) or
            re.search(r'(?:^|_)'+re.escape(term)+r'(?:_|$)',cat) is not None)

@lru_cache(maxsize=512)
def _place_key(text):
    return _city_key(text)

def _record(raw,city,date):
    country=CITY_COUNTRY[city]
    if not _within(raw.get('bbox'),_bbox(city)): return None
    if raw.get('operating_status') not in (None,'','open'): return None
    rid=raw.get('id')
    if not isinstance(rid,str) or not re.fullmatch(r'[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}',rid): return None
    title=_tidy((raw.get('names') or {}).get('primary'),180)
    locs=[a for a in (raw.get('addresses') or []) if isinstance(a,dict) and a.get('country')==country
          and isinstance(a.get('locality'),str) and _place_key(a['locality'])==_place_key(city)]
    if not title or not locs: return None
    cats=_categories(raw)
    if not any(_matches(tag,term) for tag in cats for words in SECTORS.values() for term in words): return None
    licenses=_licenses(raw.get('sources'))
    if not licenses: return None
    site=next((w for value in (raw.get('websites') or []) if (w:=_website(value))),None)
    source={'provider':'overture','source_id':rid,'url':GUIDE,'release':RELEASE,
            'accessed_date':date,'licenses':licenses,'attribution_url':ATTR}
    row=_row('overture',rid,'business',title=title,url=GUIDE,country=country,city=locs[0]['locality'],
             sector=cats[0],excerpt='Mapped business category: '+', '.join(cats)+'. Directory record only.',
             provider='overture_live',evidence='licensed_place_record',provenance=source,
             website_status='listed_unverified' if site else 'unknown',listed_website=site)
    return cats,row

def _footer_guard(handle):
    size=handle.size()
    if size<12: raise Budget('Invalid geographic shard size.')
    tail=handle.read_at(8,size-8)
    if len(tail)!=8 or tail[4:]!=b'PAR1' or not 0<int.from_bytes(tail[:4],'little')<=min(size-12,8*1024*1024):
        raise Budget('Invalid or oversized geographic shard footer.')

@lru_cache(maxsize=4)
def _scan(city):
    import pyarrow.fs as fs
    import pyarrow.parquet as pq
    import pyarrow.compute as pc
    bounds=_bbox(city); paths=_asset_paths(bounds)
    system=fs.S3FileSystem(anonymous=True,region='us-west-2',connect_timeout=5,request_timeout=12,
                           retry_strategy=fs.AwsStandardS3RetryStrategy(max_attempts=1))
    stats=Counter(); result={}; date=datetime.now(timezone.utc).date().isoformat()
    a,b,c,d=bounds; expr=((pc.field('bbox','xmin')>=a)&(pc.field('bbox','xmax')<=c)&
                           (pc.field('bbox','ymin')>=b)&(pc.field('bbox','ymax')<=d))
    for path in paths:
        with system.open_input_file(path) as handle:
            _footer_guard(handle)
            q=pq.ParquetFile(handle,pre_buffer=False); m=q.metadata
            if not 0<m.num_row_groups<=4096: raise Budget('Unrecognized file partitioning.')
            first=m.row_group(0)
            idx={first.column(i).path_in_schema:i for i in range(m.num_columns)}
            selected=[idx[name] for name in COLUMNS] # fail closed on schema changes
            for n in range(m.num_row_groups):
                g=m.row_group(n)
                st=[g.column(idx['bbox.'+field]).statistics for field in ('xmin','ymin','xmax','ymax')]
                if any(v is None or not v.has_min_max for v in st): raise Budget('Missing geography index.')
                if st[0].min>c or st[1].min>d or st[2].max<a or st[3].max<b: continue
                size=sum(g.column(i).total_compressed_size for i in selected)
                if stats['row_groups']>=MAX_GROUPS or stats['compressed_column_bytes']+size>MAX_BYTES or g.num_rows>20000:
                    raise Budget('Query exceeds the small-area data budget; no full scan.')
                stats['row_groups']+=1; stats['compressed_column_bytes']+=size
                chunk=q.read_row_group(n,columns=list(COLUMNS),use_threads=False).filter(expr)
                for raw in chunk.to_pylist():
                    pair=_record(raw,city,date)
                    if pair: result.setdefault(pair[1]['source_id'],pair)
    stats['intersecting_files']=len(paths)
    return tuple(result[k] for k in sorted(result)),dict(stats)

def search_source(provider,spec,cursor=0):
    if provider!='overture_live': return _out(status='unsupported',note='Unknown source.')
    if not isinstance(spec,dict) or spec.get('kind')!='business': return _out(status='unsupported',note='Business searches only.')
    if type(cursor) is not int or cursor<0 or cursor>=MAX_RESULTS or cursor%PAGE:
        return _out(status='invalid',note='Invalid city result cursor.')
    try:
        country=spec.get('country'); requested=_city_key(terms(spec.get('city') or ''))
        city=next((k for k in CENTRES if _city_key(k)==requested),None)
        if not city or CITY_COUNTRY[city]!=country:
            return _out(status='needs_config',note='Select a supported city and matching Iraq/GCC country; no country-wide scan.')
        sector=terms(spec.get('sector') or ''); sk=_sector_key(sector) if sector else ''
        query=terms(spec.get('query') or '',bound=90).casefold()
        if sector and not sk:
            return _out(status='needs_config',note='Unsupported sector; use a supported sector or literal name/category in query.')
        with _LOCK: entries,stats=_scan(city)
        def fits(tags,row):
            if sk and not any(_matches(t,w) for t in tags for w in SECTORS[sk]): return False
            if not query: return True
            qk=_sector_key(query)
            if qk and any(_matches(t,w) for t in tags for w in SECTORS[qk]): return True
            return query in (row['title']+' '+' '.join(t.replace('_',' ') for t in tags)).casefold()
        hits=[row for tags,row in entries if fits(tags,row)]
        page=hits[cursor:min(cursor+PAGE,MAX_RESULTS)]
        nxt=cursor+PAGE if cursor+PAGE<min(len(hits),MAX_RESULTS) else None
        return _out(page,nxt,note='Small city-centre sample. Missing website is unknown. No permission or qualification.',
                    counts={**stats,'matches':len(hits),'cap':MAX_RESULTS,'truncated':len(hits)>MAX_RESULTS})
    except ImportError:
        return _out(status='needs_config',note='Optional dependency pyarrow (tested 24.0.0) is not installed.')
    except HTTPError as exc:
        if exc.code==429:
            from sources import _retry_after
            headers={str(k).lower():str(v) for k,v in (exc.headers.items() if exc.headers else [])}
            return _out(next_cursor=cursor,status='rate_limited',note='Official index is rate-limited.',retry_after=_retry_after(headers) if 'retry-after' in headers else 60)
        return _out(next_cursor=cursor,status='unavailable',note='Official release index is temporarily unavailable.')
    except Budget as exc:
        return _out(status='unavailable',note=str(exc))
    except (OSError,RuntimeError,KeyError,ValueError,TypeError,AttributeError):
        return _out(next_cursor=cursor,status='unavailable',note='Official release could not be read safely. No broad fallback.')

