"""Import a local, authorized OSM advertising-agency export, never infer website absence.

Expected GeoJSON FeatureCollection filtered to Iraq and office=advertising_agency
(e.g. a Geofabrik country extract from a trusted GDAL/osmium pipeline).
A source point is a discovery clue rather than verified identity or service evidence.
"""
from __future__ import annotations
import argparse, hashlib, ipaddress, json, re
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit
from .reconcile import classify_url

SOURCE = 'https://download.geofabrik.de/asia/iraq.html'
ATTRIBUTION = '© OpenStreetMap contributors, https://www.openstreetmap.org/copyright'
OFFICES = {'advertising_agency','marketing'}

def public_url(s):
    if not isinstance(s,str) or len(s)>499 or not s.strip(): return None
    try:
        p=urlsplit(s.strip())
        if p.scheme.lower() not in ('http','https') or not p.hostname or p.username or p.password: return None
        h=p.hostname.casefold()
        if '.' not in h or h.endswith(('.local','.internal','.localhost')): return None
        try: ipaddress.ip_address(h); return None
        except ValueError: pass
        return s.strip()
    except ValueError: return None

def convert(data, release):
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}',release): raise ValueError('date must be YYYY-MM-DD')
    date.fromisoformat(release)
    if not isinstance(data,dict) or data.get('type')!='FeatureCollection' or not isinstance(data.get('features'),list):
        raise ValueError('GeoJSON FeatureCollection required')
    result={}
    for f in data['features']:
        if not isinstance(f,dict): continue
        p=f.get('properties')
        if not isinstance(p,dict):continue
        typ=p.get('osm_type')
        ident=str(p.get('osm_id',''))
        if typ not in ('node','way','relation') or not re.fullmatch(r'[1-9]\d{0,19}',ident):continue
        office=p.get('office')
        name=p.get('name')
        if office not in OFFICES or not isinstance(name,str) or not name.strip() or len(name)>200:continue
        if p.get('country') not in ('IQ','iq'):continue
        if p.get('disused') in ('yes',True) or p.get('abandoned') in ('yes',True):continue
        raw_city=p.get('city')
        city=raw_city.strip()[:120] if isinstance(raw_city,str) and raw_city.strip() else 'Iraq (city unverified)'
        sites=list(dict.fromkeys(v for k in ('website','contact:website') if (v:=public_url(p.get(k)))))
        osm_ref=f'{typ}/{ident}'
        key='OSM-'+hashlib.sha256(osm_ref.encode()).hexdigest()[:24]
        pointer_types=[classify_url(v) for v in sites]
        external=[v for v,t in zip(sites,pointer_types) if t and t[0]=='domain']
        social=[v for v,t in zip(sites,pointer_types) if t and t[0] in ('social','hub')]
        result[key]={'group':'agency','id':key,'name':name.strip(),'city':city,'profile':'',
            'evidence':'https://www.openstreetmap.org/'+osm_ref,'alternate':'; '.join(sites),
            'status':'hold' if sites else 'discovery','access':'index',
            'website':'External site pointer requires ownership and live check' if external else ('Social/hub pointer only; no standalone website confirmed' if social else ('Unclassified pointer; no absence claim' if sites else 'Open map has no site pointer; no absence claim')),
            'site_pointer_count':len(external),'social_pointer_count':len(social),
            'services':'Unknown; OSM office tag cannot establish service scope',
            'observation':f'Public OSM office={office}; Iraqi extract {release}.',
            'checked_at':date.today().isoformat(),'radar_status':'pending','radar_observations':[],
            'source_data':{'provider':'OpenStreetMap via Geofabrik','source':SOURCE,'osm_type':typ,'osm_id':ident,'release':release,
                           'license':'ODbL 1.0','attribution':ATTRIBUTION,'category':office}}
    return {'summary':{'mode':'open_data_discovery_only','source':'OpenStreetMap','release':release,'records':len(result),'qualified':0},'rows':list(result.values())}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--geojson',required=True);p.add_argument('--release',required=True);p.add_argument('--output',required=True)
    a=p.parse_args();d=convert(json.loads(Path(a.geojson).read_text(encoding='utf-8')),a.release)
    with Path(a.output).open('x',encoding='utf-8') as f:json.dump(d,f,ensure_ascii=False,indent=2)
    print(json.dumps(d['summary'],ensure_ascii=False))
if __name__=='__main__':main()
