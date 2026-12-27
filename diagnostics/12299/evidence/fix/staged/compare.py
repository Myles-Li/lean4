"""Compare the two opt-in modules in fresh, separate directories."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

here = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('lean', help='Path to stock lean')
parser.add_argument('--scratch')
opts = parser.parse_args()
lean = str(Path(shutil.which(opts.lean) or opts.lean).absolute())
env = os.environ.copy()
env['LEAN_NUM_THREADS'] = '1'
report = {}
combined = (here.parent/'ArraySlice.lean').read_bytes()
staged = (here/'ArraySlice.lean').read_bytes()
key = b'List.drop_drop]'
expanded = b'List.drop_drop, List.length_take, List.length_drop, Array.length_toList]'
assert combined.count(key) == staged.count(expanded) == 1
inputs = {
    'combined': combined,
    'combined_plus_lengths': combined.replace(key, expanded),
    'staged_without_lengths': staged.replace(expanded, key),
    'staged': staged,
}
for tag, module in inputs.items():
    with tempfile.TemporaryDirectory(dir=opts.scratch,prefix='slice-') as temp:
        wd = Path(temp).resolve()
        env['LEAN_PATH'] = str(wd) + (os.pathsep + os.environ['LEAN_PATH'] if os.getenv('LEAN_PATH') else '')
        (wd/'ArraySlice.lean').write_bytes(module)
        shutil.copyfile(here/'ReverseLength.lean',wd/'ReverseLength.lean')
        subprocess.run([lean,'-j1','-o','ArraySlice.olean','ArraySlice.lean'],
                       cwd=wd,env=env,timeout=120,check=True)
        p = subprocess.run([lean,'-j1','ReverseLength.lean'],cwd=wd,env=env,capture_output=True,timeout=60)
        log = (p.stdout+p.stderr).decode()
        if tag == 'combined':
            if p.returncode != 1 or 'maximum recursion depth' not in log or log.count('error:') > 2:
                raise RuntimeError(log)
            if 'ReverseLength.lean:19:' not in log:
                raise RuntimeError(log)
        elif tag == 'staged_without_lengths':
            if p.returncode != 1 or 'ReverseLength.lean:19:' not in log:
                raise RuntimeError(log)
            if log.count('error:') != 1 or 'unsolved goals' not in log:
                raise RuntimeError(log)
        elif p.returncode or log:
            raise RuntimeError(log)
        report[tag] = dict(module_sha256=hashlib.sha256(module).hexdigest(),
                           exit_code=p.returncode,diagnostics=log)
        if tag == 'staged':
            for name in ['check_optin.py','boundaries.tsv']:
                shutil.copyfile(here.parent/name,wd/name)
            data = subprocess.check_output(
                [sys.executable,'-B','check_optin.py',lean,'--scratch','.'],
                cwd=wd,env=env,timeout=300)
            report['staged_tests'] = json.loads(data)
print(json.dumps(report,indent=2,ensure_ascii=False))
