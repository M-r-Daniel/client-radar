"""Replace only the expected, earlier ClientRadar code marker. Never opens customer data."""
from pathlib import Path
import importlib.util
def stage(root):
    root=Path(root).resolve()
    spec=importlib.util.spec_from_file_location('_clientradar_installed_launcher',root/'launcher.py')
    ctrl=importlib.util.module_from_spec(spec);spec.loader.exec_module(ctrl)
    with ctrl.offline_lock(root,ctrl.QUEUE_LOCK):
        meta=ctrl.state(root);active=meta['active'];pending=ctrl.read_pending(root)
        ctrl.version(root,'3.2.0')
        if active=='3.2.0':
            if pending and pending.get('target')!='3.2.0':raise ValueError('different update pending; no change made')
            return {'active':active,'pending':pending}
        if active not in ('3.0.0','3.1.0'):raise ValueError('unreviewed upgrade path')
        ctrl.version(root,active);expected={'from_version':active,'target':'3.2.0'}
        if pending==expected:return {'active':active,'pending':pending}
        if pending is not None:
            if pending!={'from_version':'3.0.0','target':'3.1.0'} or active!='3.0.0':raise ValueError('different pending patch; no change made')
            ctrl.version(root,'3.1.0')
        # Only these two direct migrations (fresh v3.0 and v3.1) are verified.
        ctrl._write_json(root,ctrl.PENDING,expected)
        return {'active':active,'pending':expected}
if __name__=='__main__':
    import json
    print(json.dumps(stage(Path(__file__).resolve().parents[2])))
