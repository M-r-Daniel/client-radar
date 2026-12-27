"""Local ClientRadar history + profile observations. These never network or send."""
from datetime import datetime,timezone
import hashlib,json,sqlite3
from .history31 import History31
from .social31 import assess_social,normalize_profile
from .identity3 import owner_alias
from .campaigns3 import aliases,checked_url,dump,txt,key,utcnow
class Extensions31:
    def __init__(self,engine):self.engine=engine
    def start(self,db):
        History31(db,self.engine.imports)
        db.execute("""CREATE TABLE IF NOT EXISTS crm31_social(
            id TEXT PRIMARY KEY, card_id TEXT NOT NULL, subject TEXT NOT NULL,
            profile TEXT NOT NULL, platform TEXT NOT NULL, observed_at TEXT NOT NULL,
            proof TEXT NOT NULL, payload TEXT NOT NULL, created TEXT NOT NULL)""")
        db.execute('CREATE INDEX IF NOT EXISTS crm31_social_subject ON crm31_social(subject,profile,observed_at)')
        db.execute('CREATE TABLE IF NOT EXISTS crm31_compat(alias TEXT PRIMARY KEY)')
    def history(self,db):return History31(db,self.engine.imports)
    def summary(self,db,r):
        h=self.history(db).summary(r)
        if not h['hold_draft'] and any(db.execute('SELECT 1 FROM crm31_compat WHERE alias=?',(a,)).fetchone() for a in aliases(r)):
            h.update(hold_draft=True,compatibility_hold=True)
        return h
    def subjects(self,r):
        return set(aliases(r)) if r.get('identity_verified') is True else set()
    def sync(self,db):
        # Immutable history is authoritative. 3.0 understands only do-not-draft aliases.
        # Compatibility holds are local duplicate prevention, not an assertion of opt-out.
        h=self.history(db);old={x[0] for x in db.execute('SELECT alias FROM suppression')}
        optouts=set(h.legacy_holds(only_optouts=True));hold=set(h.legacy_holds())
        for c in db.execute('SELECT * FROM cards').fetchall():
            r=json.loads(c['record']);summary=h.summary(r)
            if not summary['hold_draft']:continue
            strong=summary['status'] in ('contacted','replied','declined','do_not_contact')
            if strong:
                hold.update(aliases(r))
                if summary['blocked']:optouts.update(aliases(r))
            # Weak candidates remain "possible", never import their history onto this entity.
            stage=c['stage'] if c['stage'] in ('rejected','blocked') else 'review'
            perm='blocked' if c['permission']=='blocked' or summary['blocked'] else 'unknown'
            if c['draft'] or stage!=c['stage'] or perm!=c['permission']:
                db.execute("UPDATE cards SET stage=?,permission=?,draft='',updated=? WHERE id=?",(stage,perm,utcnow(),c['id']))
        db.executemany('INSERT OR IGNORE INTO suppression VALUES(?)',[(k,) for k in hold])
        db.executemany('INSERT OR IGNORE INTO crm31_compat VALUES(?)',[(k,) for k in hold-optouts-old])
        db.executemany('DELETE FROM crm31_compat WHERE alias=?',[(k,) for k in optouts])
        self.engine._propagate_holds(db)
    def track(self,db,r,event,note):
        if not r.get('identity_verified') or not r.get('source') or not r.get('source_id'):return
        self.history(db).record(r,event,datetime.now(timezone.utc).date().isoformat(),note,'ClientRadar: local operator action')
    def record_history(self,data):
        with self.engine.lock,self.engine.db() as db:
            c=self.engine._one(db,data.get('id'));r=json.loads(c['record'])
            event=data.get('event_type')
            self.history(db).record(r,event,data.get('occurred_at'),data.get('evidence'),data.get('source'))
            self.sync(db)
            return {'history':self.summary(db,r)}
    def preview_history(self,data):
        if set(data)!={'filename'}:raise ValueError('preview expects a filename in the local imports folder')
        with self.engine.lock,self.engine.db() as db:return self.history(db).preview(data['filename'])
    def commit_history(self,data):
        if set(data)!={'filename','preview_id','confirm'} or data.get('confirm') is not True:raise ValueError('explicit preview confirmation required')
        with self.engine.lock,self.engine.db() as db:
            res=self.history(db).commit(data['filename'],data['preview_id']);self.sync(db);return res
    def profiles(self,r):
        out={}
        if r.get('identity_verified') is not True:return out
        raw=[r.get('profile_url')] if r.get('profile_owner_verified') is True else []
        if r.get('original_verified') is True:raw.append(r.get('url'))
        for u in raw:
            if not u:continue
            try:p,v=normalize_profile(u);out.setdefault(p,set()).add(v)
            except ValueError:pass
        return out
    def social(self,data):
        raw=data.get('observation')
        if not isinstance(raw,dict):raise ValueError('profile observation object required')
        fields=set('profile_url platform observed_at source evidence access count_basis post_count last_post_at avatar profile_owner_verified owner_source_url'.split())
        if set(raw)-fields:raise ValueError('unknown observation field')
        if not txt(raw.get('evidence'),1500) or not raw.get('observed_at'):raise ValueError('date and specific witness note required')
        if raw.get('profile_owner_verified') is not True:raise ValueError('confirmed profile owner required')
        observed=assess_social(raw)
        p,u=normalize_profile(raw.get('profile_url'),raw.get('platform'))
        normalized=dict(raw,platform=p,profile_url=u)
        with self.engine.lock,self.engine.db() as db:
            c=self.engine._one(db,data.get('id'));r=json.loads(c['record'])
            subjects=self.subjects(r)
            if not subjects:raise ValueError('verify the business identity on its card first')
            links=self.profiles(r)
            for x in self._social_rows(db,c['id'],r):links.setdefault(x['platform'],set()).add(x['profile'])
            if links.get(p) and u not in links[p]:raise ValueError('profile differs from verified account for this business')
            known=u in links.get(p,set())
            proof=checked_url(raw.get('owner_source_url'))
            owned={checked_url(r.get('url'))} if r.get('original_verified') is True and not r.get('provenance') else set()
            if r.get('website_ownership_verified') is True:owned.add(checked_url(r.get('website_url')))
            owned.discard('')
            if not known and (not proof or proof not in owned):raise ValueError('cite the verified original/owned URL used to link this account to this business')
            subject=owner_alias(r) or next((a for a in sorted(subjects) if a.startswith('id:')),None)
            when=observed.get('observed_at')
            if not subject or not when:raise ValueError('missing stable identity or observation date')
            if datetime.fromisoformat(when.replace('Z','+00:00'))>datetime.now(timezone.utc):raise ValueError('observation cannot be in the future')
            # Only bounded structured observation is stored, never screenshots, sessions, or page HTML.
            ident=key(subject+'|'+dump(normalized));before=db.total_changes
            db.execute('INSERT OR IGNORE INTO crm31_social VALUES(?,?,?,?,?,?,?,?,?)',(ident,c['id'],subject,u,p,when,proof or u,dump(normalized),utcnow()))
            if db.total_changes!=before:
                # Old drafts stay invalid even after switching back to the previous code.
                for prior in db.execute('SELECT * FROM cards').fetchall():
                    if prior['id']!=c['id'] and not (self.subjects(json.loads(prior['record'])) & subjects):continue
                    if prior['draft'] or prior['stage']=='approved':
                        db.execute("UPDATE cards SET stage='review',permission=CASE WHEN permission='blocked' THEN 'blocked' ELSE 'unknown' END,draft='',updated=? WHERE id=?",(utcnow(),prior['id']))
            return {'observation':dict(observed,id=ident,owner_source_url=proof or u),'sent':False}
    def _social_rows(self,db,cid,r):
        subs=sorted(self.subjects(r))
        if not subs:return []
        q=','.join('?' for _ in subs)
        return db.execute('SELECT * FROM crm31_social WHERE (subject IN ('+q+')) ORDER BY observed_at DESC,created DESC',subs).fetchall()
    def social_view(self,db,cid,r):
        grouped={}
        for row in self._social_rows(db,cid,r):grouped.setdefault(row['profile'],[]).append(row)
        results=[]
        for group in grouped.values():
            row=group[0];current=assess_social(json.loads(row['payload']))
            same=[assess_social(json.loads(other['payload'])) for other in group[1:] if other['observed_at']==row['observed_at']]
            claims=lambda x:(x['posts_state'],x['logo_state'],x['activity_state'],x.get('post_count_observed'),x.get('last_post_observed_at'),x.get('avatar_observed'))
            if any(claims(x)!=claims(current) for x in same):
                current.update(posts_state='unknown',logo_state='unknown',activity_state='unknown',confidence='unknown',post_count_observed=None,last_post_observed_at=None,avatar_observed='unknown',reasons_ar=['الملاحظات بنفس التاريخ متعارضة؛ النتيجة غير مؤكدة.'],followup_ar=['راجع الحساب يدوياً وسجّل ملاحظة أحدث مؤرخة.'])
            results.append(dict(current,id=row['id'],owner_source_url=row['proof'],observation_count=len(group)))
        return results
