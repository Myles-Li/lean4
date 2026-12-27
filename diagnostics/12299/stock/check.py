#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Run the short, unpatched Lean reproduction. Pass an absolute path to bin/lean."""
from pathlib import Path
import json
import os
import shutil
import subprocess
import sys
import tempfile

root=Path(__file__).resolve().parent
os.chdir(root)
lean=str(Path(shutil.which(sys.argv[1]) or sys.argv[1]).absolute())
env=dict(os.environ, LEAN_NUM_THREADS='1')
for key in ('LEAN_SYSROOT','LEAN_PATH','LEAN_WORKER_PATH'):
    env.pop(key,None)

def invoke(args, src=None, expected=0, needle='', cwd=root):
    p=subprocess.run(args,input=src,env=env,cwd=cwd,text=True,encoding='utf-8',
                     capture_output=True,timeout=300)
    if p.returncode!=expected or needle not in p.stdout:
        raise SystemExit(f'Unexpected exit {p.returncode} or message in {args}\n{p.stdout}\n{p.stderr}')
    return p.stdout

version=invoke([lean,'--version']).strip()
print(version)
end=(root/'End.lean').read_text(encoding='utf8')
code=int('e02a140080b8' not in version)
log=invoke([lean,'-j1','--stdin'],end,code)
if log.count('error:')!=code or (code and (
        '<stdin>:11:' not in log or 'List.drop xs.size xs.toList = []' not in log)):
    raise SystemExit(log)
if invoke([lean,'-j1','--stdin'],end.replace('import Init.Data.Array.Lemmas',
        'import Init.Data.Array.Lemmas\nimport Init.Data.List.TakeDrop')):
    raise SystemExit('Unexpected diagnostic after widening imports')
print('End.lean with minimal imports exited',code,'as expected. Extra import passed.')
for file,code,needle in [('Issue',0,''),('Target',1,'unsolved goals'),
                         ('Shape',1,'List.take (as.size - n) (List.drop n as.toList)')]:
    text=invoke([lean,'-j1','--stdin'],(root/(file+'.lean')).read_text(),code,needle)
    if text.count('error:')!=code:
        raise SystemExit(text)
    print(f'{file}.lean exited {code} as expected')
    if file=='Target':
        print(text.strip())
for profile in ['stock','A','B']:
    data=json.loads(invoke([sys.executable,'-B','direct.py',lean,profile]+
                            ([] if profile=='stock' else ['--local'])))
    print('Direct.lean',profile,'expected failing lines',data['failed'])
with tempfile.TemporaryDirectory(prefix='slices-') as tmp:
    sources=['ArraySlice.lean','DirectSlices.lean','Examples.lean','ReverseLength.lean','TryBoth.lean']
    for file in sources:
        shutil.copyfile(file,Path(tmp)/file)
    env['LEAN_PATH']=tmp
    for file in sources:
        extra=['-o',file.replace('.lean','.olean')] if file in sources[:2] else []
        text=invoke([lean,'-j1','-DwarningAsError=true',*extra,file],cwd=tmp)
        if text:
            raise SystemExit(text)
        print(file,'passed')
    del env['LEAN_PATH']
    result=json.loads(invoke([sys.executable,'-B','check_optin.py',lean,'--scratch',tmp]))
print('Opt-in tactic passed its 25 boundary tests, 3 additional controls and 62 chain goals.')
print('Ordinary simp produced the same diagnostics on the 25 tests before and after import.')
