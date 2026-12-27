import importlib.util,json,subprocess,sys,tempfile,unittest,shutil
from pathlib import Path
from stage_profile_update import stage
HERE=Path(__file__).resolve().parents[1];HOME=HERE.parents[1]
class Upgrade331(unittest.TestCase):
    @unittest.skipUnless((HOME/'launcher.py').is_file() and (HOME/'releases'/'3.0.0').is_dir(),'canonical previous releases needed')
    def test_upgrade_rollback_preserves_target_fit_isolation_and_state(self):
        for v in ('3.0.0','3.1.0','3.2.0','3.3.0'):
            with self.subTest(v=v),tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp);shutil.copy2(HOME/'launcher.py',root/'launcher.py')
                for version in set((v,'3.3.0','3.3.1')):
                    src=HOME/'releases'/version;dst=root/'releases'/version;dst.mkdir(parents=True)
                    for nm in ('release.json','sources.py'):shutil.copy2(src/nm,dst/nm)
                    shutil.copytree(src/'clientradar',dst/'clientradar',ignore=shutil.ignore_patterns('__pycache__'))
                db=root/'data'/'clientradar3.sqlite3'
                def run(version,code):
                    result=subprocess.run([sys.executable,'-B','-c',"from pathlib import Path;from clientradar.campaigns3 import Campaigns;s=Campaigns(Path("+repr(str(db))+"));"+code],cwd=root/'releases'/version,capture_output=True)
                    self.assertEqual(result.returncode,0,result.stderr)
                run(v,"cid=s.create({'query':'synthetic preservation','provider':'manual'})['id'];s.import_records({'id':cid,'records':[{'source':'manual','source_id':'orig','title':'Synthetic entry','url':'https://example.com/synthetic','contact_permission':'blocked'}]})")
                (root/'active.json').write_text(json.dumps({'active':v,'previous':None}))
                if v!='3.3.0':(root/'pending-patch.json').write_text(json.dumps({'from_version':v,'target':'3.3.0'}))
                old=db.read_bytes();self.assertEqual(stage(root)['pending']['target'],'3.3.1');self.assertEqual(stage(root)['pending']['target'],'3.3.1');self.assertEqual(db.read_bytes(),old)
                spec=importlib.util.spec_from_file_location('qa_launch33',root/'launcher.py');ctl=importlib.util.module_from_spec(spec);spec.loader.exec_module(ctl)
                with ctl.offline_lock(root):ctl.apply_pending_with_app_lock(root)
                self.assertTrue(list((root/'backups').glob('*.sqlite3')))
                run('3.3.1',"assert s.state()['cards'][0]['contact_permission']=='blocked';cid=s.create({'query':'agency','kind':'agency_fit','provider':'manual'})['id'];s.import_records({'id':cid,'records':[{'source':'manual','source_id':'fake','title':'Synthetic agency','url':'https://www.instagram.com/synthetic.test/'}]});card=[c for c in s.state()['cards'] if 'agency' in c][0];assert card['agency']['status']=='pending';s.agency.record({'id':card['id'],'reviewed':True,'observed_name':'Synthetic agency','note':'Only a public synthetic profile','observations':[{'kind':'profile','result':'official','source_url':card['record']['url'],'checked_at':'2026-12-22'}]})")
                ctl.switch(root,None,True);self.assertEqual(ctl.state(root)['active'],v)
                run(v,"st=s.state();assert len(st['cards'])==2;assert not any(c.get('draft') for c in st['cards']);assert all(c['assessment']['eligibility']!='eligible' for c in st['cards']);assert sum(c['contact_permission']=='blocked' for c in st['cards'])==1")
                stage(root)
                with ctl.offline_lock(root):ctl.apply_pending_with_app_lock(root)
                run('3.3.1',"a=[x['agency'] for x in s.state()['cards'] if 'agency' in x][0];assert len(a['observations'])==1 and a['status']=='pending';assert s.state()['release']=='3.3.1'")
