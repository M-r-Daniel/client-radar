"""Explicit offline owner-only intake import/export. No remote file paths."""
import json
from pathlib import Path
from .cloud_queue import clean, safe_url, digest, norm, QueueError
import secrets

ARCHIVE_STATUSES={'excluded','hold','pending','discovery','strong'}

def import_intake(queue,path):
    path=Path(path)
    if not path.is_file() or path.stat().st_size>8*1024*1024:raise ValueError('Expected bounded local intake JSON')
    doc=json.loads(path.read_text(encoding='utf-8-sig'))
    rows=doc.get('records') if isinstance(doc,dict) else None
    if rows is None and isinstance(doc,dict) and isinstance(doc.get('summary'),dict):
        summary=doc['summary']
        raw=doc.get('rows')
        if isinstance(summary.get('purpose'),str) and summary['purpose'].startswith('Raw business collection') and isinstance(raw,list) and summary.get('count')==len(raw):
            rows=[{'intake_tier':'broad_named','record_id':r.get('id'),'name':r.get('name'),'city':r.get('city'),
                   'research_status':r.get('status'),'business_source':r.get('evidence'),
                   'additional_business_sources':[r.get('profile'),*str(r.get('alternate','')).split('; ')]}
                   for r in raw if isinstance(r,dict) and r.get('group')=='agency']
    if not isinstance(rows,list) or len(rows)>10000:raise ValueError('Expected up to 10,000 intake records')
    allowed=[]; skipped=0; skipped_ids=[]
    for row in rows:
        if not isinstance(row,dict) or row.get('intake_tier')!='broad_named':continue
        try:
            name=clean(row.get('name'),160)
            city=clean(row.get('city'),80)
            rid=clean(row.get('record_id'),80)
            if not rid.startswith('CR-'):raise QueueError(400,'Invalid record id')
            prior=row.get('research_status','pending')
            if prior not in ARCHIVE_STATUSES:raise QueueError(400,'Invalid archived label')
            primary=row.get('business_source')
            others=row.get('additional_business_sources',[])
            if not isinstance(others,list):others=[]
            sources=[]
            for candidate in [primary,*others[:8]]:
                try:
                    source=safe_url(candidate)
                    if source not in sources:sources.append(source)
                except QueueError:pass
            if not sources:raise QueueError(400,'No supported public reference')
            record={'name':name,'city':city,'observation':f'Historical raw named intake reference {rid}; prior label {prior}; identity and qualification not verified.',
                    'status':'pending' if prior=='strong' else prior}
            allowed.append((rid,prior,record,sources))
        except QueueError:
            skipped+=1
            if isinstance(row.get('record_id'),str) and len(row['record_id'])<=80:skipped_ids.append(row['record_id'])
    inserted=0; task_count=0; references=0
    with queue.connect(True) as db:
        for rid,prior,record,sources in allowed:
            for source in sources:
                _,new=queue.append_evidence(db,{**record,'source_url':source})
                inserted+=new; references+=1
            if prior!='excluded':
                payload={'campaign':'archive-intake','kind':'agency_verify','country':'IQ','city':record['city'],
                         'query':record['name'],'archive_id':rid,'source_urls':sources,'prior_label':prior}
                identity=digest(['archive-intake','agency_verify',rid])
                cur=db.execute("INSERT OR IGNORE INTO tasks(id,identity,payload,status,created) VALUES(?,?,?,'queued',?)",
                               (secrets.token_hex(16),identity,json.dumps(payload,ensure_ascii=False),int(queue.clock())))
                task_count+=cur.rowcount
    return {'rows_in_file':len(rows),'eligible_rows':len(allowed),'skipped_invalid':skipped,'skipped_record_ids':skipped_ids,
            'inserted':inserted,'existing':references-inserted,'verify_jobs_created':task_count,'not_verified':True}

def export_archive(queue):
    """Grouped exact normalized name+city projection, no automatic promotion or claim of exact identity."""
    rows=[]
    with queue.connect() as db:
        for entity in db.execute('SELECT * FROM entities ORDER BY entity_key').fetchall():
            evidence=[json.loads(r['payload']) for r in db.execute(
                'SELECT e.payload FROM evidence e JOIN evidence_entity g ON g.evidence_id=e.id WHERE g.entity_key=? ORDER BY e.id',(entity['entity_key'],))]
            urls=list(dict.fromkeys(r['source_url'] for r in evidence))
            # Historical exclusions remain a conservative hold/excluded label; no proof flags imported.
            status='excluded' if any(r['status']=='excluded' for r in evidence) else 'hold' if any(r['status']=='hold' for r in evidence) else 'pending'
            rows.append({'id':'CLOUD-'+entity['entity_key'],'group':'agency','name':entity['name'],'city':entity['city'],'status':status,
                         'profile':'','evidence':urls[0] if urls else '','alternate':urls[1:],
                         'observation':'Shared public evidence; exact normalized name+city grouping provisional; no fresh qualification.',
                         'website':'','services':'','access':'index'})
    return {'summary':{'purpose':'Shared queue grouped archive projection, not verified unique businesses','count':len(rows)},'rows':rows}
