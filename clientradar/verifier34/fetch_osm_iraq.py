"""Fetch official Geofabrik Iraq extract and emit only advertising-agency map indicators.

Requires installed GDAL >=3.7 with OSM driver. No API key, AI, paid provider, or
social-site access. Public ODbL data; object tags are not verification.
Designed for occasional source-release updates, not repeated polling.
"""
from __future__ import annotations
import argparse,ctypes as C,ctypes.util,json,re,time,urllib.request
from pathlib import Path
from datetime import datetime,timezone

URL='https://download.geofabrik.de/asia/iraq-latest.osm.pbf'
MAX_BYTES=100_000_000
ATTRIBUTION='© OpenStreetMap contributors; ODbL 1.0; https://www.openstreetmap.org/copyright'

def fetch():
    start=time.monotonic();buf=bytearray()
    req=urllib.request.Request(URL,headers={'User-Agent':'ClientRadarOpenData/0.3 (occasional country snapshot)'})
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            return None
    opener=urllib.request.build_opener(NoRedirect())
    with opener.open(req,timeout=15) as f:
        if f.status!=200 or f.geturl()!=URL:raise RuntimeError('Unexpected source response')
        size=int(f.headers.get('Content-Length','0'))
        if not 0<size<=MAX_BYTES:raise RuntimeError('Unbounded extract size')
        modified=f.headers.get('Last-Modified','')
        while len(buf)<size:
            if time.monotonic()-start>60:raise TimeoutError('Source download deadline')
            part=f.read(min(1024*1024,size-len(buf)))
            if not part:raise RuntimeError('Incomplete extract')
            buf.extend(part)
        if f.read(1):raise RuntimeError('Unexpected extra bytes')
    if len(buf)!=size or time.monotonic()-start>60:raise RuntimeError('Source deadline or size mismatch')
    return buf,{'bytes':len(buf),'download_seconds':round(time.monotonic()-start,3),'last_modified':modified,'url':URL}

def extract(buf, suffix='pbf'):
    lib=ctypes.util.find_library('gdal')
    if not lib:raise RuntimeError('GDAL with OSM driver required')
    G=C.CDLL(lib); P=C.c_void_p; S=C.c_char_p; I=C.c_int; U=C.c_uint; D=C.c_double
    def fn(n,r,*a):
        f=getattr(G,n);f.restype=r;f.argtypes=a;return f
    fn('GDALAllRegister',None)()
    ver=fn('GDALVersionInfo',S,S)(b'VERSION_NUM')
    if not ver or int(ver)<3070000:raise RuntimeError('GDAL 3.7+ required')
    setcfg=fn('CPLSetConfigOption',None,S,S)
    setcfg(b'CPL_TMPDIR',b'/vsimem');setcfg(b'OSM_MAX_TMPFILE_SIZE',b'512')
    name=('/vsimem/radar-iraq.osm.'+suffix).encode(); backing=(C.c_ubyte*len(buf)).from_buffer(buf)
    fo=fn('VSIFileFromMemBuffer',P,S,P,C.c_uint64,I)(name,C.cast(backing,P),len(buf),0)
    if not fo:raise RuntimeError('GDAL virtual file failed')
    fn('VSIFCloseL',I,P)(fo)
    unlink=fn('VSIUnlink',I,S); close=fn('GDALClose',None,P)
    opts=(S*6)(b'USE_CUSTOM_INDEXING=YES',b'COMPRESS_NODES=YES',b'MAX_TMPFILE_SIZE=512',b'INTERLEAVED_READING=YES',b'TAGS_FORMAT=JSON',None)
    drivers=(S*2)(b'OSM',None)
    ds=fn('GDALOpenEx',P,S,U,P,P,P)(name,4,C.cast(drivers,P),C.cast(opts,P),None)
    if not ds:unlink(name);raise RuntimeError('OSM open failed')
    getlayer=fn('GDALDatasetGetLayerByName',P,P,S);setfilter=fn('OGR_L_SetAttributeFilter',I,P,S);lname=fn('OGR_L_GetName',S,P)
    idx=fn('OGR_F_GetFieldIndex',I,P,S);val=fn('OGR_F_GetFieldAsString',S,P,I);is_set=fn('OGR_F_IsFieldSetAndNotNull',I,P,I);destroy=fn('OGR_F_Destroy',None,P)
    nextf=fn('GDALDatasetGetNextFeature',P,P,C.POINTER(P),C.POINTER(D),P,P)
    def field(f,key):
        i=idx(f,key.encode());return val(f,i).decode('utf-8','replace') if i>=0 and is_set(f,i) and val(f,i) else ''
    def website(v):
        if not isinstance(v,str) or len(v)>400 or '@' in v:return ''
        if re.fullmatch(r'www\.[^\s<>]+',v,re.I):v='https://'+v
        from .import_osm_agencies import public_url
        return public_url(v) or ''
    rows={};named=0;omitted=0
    try:
        for layer in (b'points',b'lines',b'multipolygons',b'multilinestrings',b'other_relations'):
            l=getlayer(ds,layer)
            expr=b"office = 'advertising_agency'" if layer==b'multipolygons' else b"other_tags LIKE '%advertising_agency%'"
            if l and setfilter(l,expr)!=0:raise RuntimeError('OSM filter failed')
        while True:
            layer=P();progress=D();f=nextf(ds,C.byref(layer),C.byref(progress),None,None)
            if not f:break
            try:
                ly=lname(layer).decode() if layer else ''
                try:tags=json.loads(field(f,'other_tags') or '{}')
                except (ValueError,TypeError):tags={}
                if not isinstance(tags,dict):continue
                office=field(f,'office') or tags.get('office',''); title=field(f,'name') or tags.get('name','')
                if office!='advertising_agency' or not isinstance(title,str) or not title.strip():continue
                ident=field(f,'osm_way_id') or field(f,'osm_id')
                typ='node' if ly=='points' else ('way' if field(f,'osm_way_id') or ly=='lines' else 'relation')
                if not ident.isdecimal() or int(ident)<1:continue
                named+=1
                # Exclude account-handle-shaped names (uncertain personal identities) and inactive tags.
                if '@' in title or re.fullmatch(r'[A-Za-z0-9_]+[._]\d+',title) or tags.get('disused')=='yes' or tags.get('abandoned')=='yes':
                    omitted+=1;continue
                c=tags.get('addr:city','')
                rows[(typ,ident)]={'type':'Feature','properties':{'osm_type':typ,'osm_id':ident,'office':office,'country':'IQ','name':title[:200],'city':c[:120] if isinstance(c,str) else '',
                     'website':website(tags.get('website','') or tags.get('contact:website',''))}}
            finally:destroy(f)
    finally:close(ds);unlink(name)
    return {'type':'FeatureCollection','features':list(rows.values())},{'named_objects':named,'handle_or_inactive_omitted':omitted,'emitted_objects':len(rows),'gdal_version':ver.decode(),'attribution':ATTRIBUTION}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',required=True);p.add_argument('--confirm-source-permitted',action='store_true',required=True);a=p.parse_args();dest=Path(a.output)
    if dest.exists():raise FileExistsError(dest)
    buf,meta=fetch();start=time.monotonic();data,stats=extract(buf);del buf
    stats.update(meta,parse_seconds=round(time.monotonic()-start,3),checked_at=datetime.now(timezone.utc).isoformat(),qualified=0,ai_calls=0,paid_api_calls=0)
    data['metadata']=stats
    with dest.open('x',encoding='utf-8') as f:json.dump(data,f,ensure_ascii=False,indent=2)
    print(json.dumps(stats,ensure_ascii=False))
if __name__=='__main__':main()
