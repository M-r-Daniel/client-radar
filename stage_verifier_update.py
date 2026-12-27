"""Stage already installed 3.4.0 from 3.3.1; never changes active until next launch."""
from pathlib import Path
import importlib.util
def stage(root):
    root=Path(root).resolve()
    spec=importlib.util.spec_from_file_location('_clientradar_34_control',root/'launcher.py')
    ctrl=importlib.util.module_from_spec(spec);spec.loader.exec_module(ctrl)
    # Use existing atomic launcher queue implementation; verify only reviewed source.
    return ctrl.queue(root,'3.3.1','3.4.0')
if __name__=='__main__':
    import json
    print(json.dumps(stage(Path(__file__).resolve().parents[2])))
