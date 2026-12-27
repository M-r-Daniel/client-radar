import importlib.util,json,subprocess,sys,tempfile,unittest,shutil
from pathlib import Path
from stage_update import stage
HERE=Path(__file__).resolve().parents[1];HOME=HERE.parent.parent
class Upgrade32(unittest.TestCase):
    @unittest.skipUnless((HOME/'launcher.py').is_file() and (HOME/'releases'/'3.0.0'/'clientradar').is_dir(),'canonical older release and launcher needed for upgrade acceptance')
    def test_pending_chain_preserves_v30_and_v31_data_and_backup(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);shutil.copy2(HOME/'launcher.py',root/'launcher.py')
            for v in ('3.0.0','3.1.0','3.2.0'):
                orig=HOME/'releases'/v;dst=root/'releases'/v;dst.mkdir(parents=True)
                shutil.copy2(orig/'release.json',dst/'release.json')
                shutil.copytree(orig/'clientradar',dst/'clientradar',ignore=shutil.ignore_patterns('__pycache__'))
                shutil.copy2(orig/'sources.py',dst/'sources.py')
            tmpdb=root/'data'/'clientradar3.sqlite3'
            def run(v,code):
                subprocess.run([sys.executable,'-B','-c',"from pathlib import Path;from clientradar.campaigns3 import Campaigns;s=Campaigns(Path("+repr(str(tmpdb))+"));"+code],cwd=root/'releases'/v,check=True,capture_output=True)
            run('3.0.0',"cid=s.create({'query':'synthetic old card','provider':'manual'})['id'];s.import_records({'id':cid,'records':[{'source':'manual','source_id':'a1','title':'Fictional old card','url':'https://example.org/shop','contact_permission':'blocked'}]})")
            (root/'active.json').write_text('{"active":"3.0.0","previous":null}');(root/'pending-patch.json').write_text('{"from_version":"3.0.0","target":"3.1.0"}')
            orig=tmpdb.read_bytes();a=stage(root);self.assertEqual(a['pending']['target'],'3.2.0');self.assertEqual(tmpdb.read_bytes(),orig)
            # This is the exact code path a normal, next desktop start executes while holding app lock.
            spec=importlib.util.spec_from_file_location('clientradar_test_launcher',root/'launcher.py');ctl=importlib.util.module_from_spec(spec);spec.loader.exec_module(ctl)
            with ctl.offline_lock(root):ctl.apply_pending_with_app_lock(root)
            self.assertEqual(ctl.state(root)['active'],'3.2.0')
            self.assertTrue(list((root/'backups').glob('*.sqlite3')))
            run('3.2.0',"st=s.state();assert st['version']=='3.2' and len(st['cards'])==1 and st['cards'][0]['contact_permission']=='blocked' and st['queue']['jobs']==[] and 'social' in st['cards'][0] and st['cards'][0]['history']['status']=='unknown'")
            ctl.switch(root,None,True);self.assertEqual(ctl.state(root)['active'],'3.0.0')
            ctl.switch(root,'3.1.0');run('3.1.0',"c=s.state()['cards'][0];s.features.record_history({'id':c['id'],'event_type':'do_not_contact','occurred_at':'2026-12-01','source':'synthetic','evidence':'test fixture'})")
            stage(root)
            with ctl.offline_lock(root):ctl.apply_pending_with_app_lock(root)
            run('3.2.0',"c=s.state()['cards'][0];assert c['history']['blocked'] and not c['draft'] and c['contact_permission']=='blocked' and s.state()['queue']['worker_active']==False")
