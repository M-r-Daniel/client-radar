"""Compare-and-swap a tested ClientRadar code update; never reads the user's data."""
from pathlib import Path
import importlib.util
TARGET='3.3.1'
SUPPORTED=('3.0.0','3.1.0','3.2.0','3.3.0')
def stage(root):
    root=Path(root).resolve()
    spec=importlib.util.spec_from_file_location('_clientradar_patch33_control',root/'launcher.py')
    ctrl=importlib.util.module_from_spec(spec);spec.loader.exec_module(ctrl)
    with ctrl.offline_lock(root,ctrl.QUEUE_LOCK):
        active=ctrl.state(root)['active'];pending=ctrl.read_pending(root);ctrl.version(root,TARGET)
        if active==TARGET:
            if pending and pending!={'from_version':TARGET,'target':TARGET}:raise ValueError('different patch pending')
            return {'active':active,'pending':pending}
        if active not in SUPPORTED:raise ValueError('unverified source release')
        ctrl.version(root,active);expected={'from_version':active,'target':TARGET}
        if pending==expected:return {'active':active,'pending':pending}
        if pending is not None:
            to=pending.get('target')
            if pending.get('from_version')!=active or to not in SUPPORTED or SUPPORTED.index(to)<=SUPPORTED.index(active):raise ValueError('different pending patch; no change')
            ctrl.version(root,to)
        ctrl._write_json(root,ctrl.PENDING,expected)
        return {'active':active,'pending':expected}
if __name__=='__main__':
    import json
    print(json.dumps(stage(Path(__file__).resolve().parents[2])))
