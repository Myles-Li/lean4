#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Recount the legacy run and recompile every positive claim from scratch."""
from pathlib import Path
from hashlib import sha256
import json
import os
import sys
import subprocess
import tempfile
import legacy

def confirm(ok, clue):
    if not ok:
        raise ValueError(clue)

def check(lean, folder, source, optin=False):
    report = json.loads((folder/'legacy.json').read_text())
    version = subprocess.check_output([lean,'--version'],text=True).strip()
    confirm(report['lean']==version,'wrong version')
    src=(folder/'legacy.lean').read_text()
    confirm(report['input_sha256']==sha256(src.encode()).hexdigest(),'input mismatch')
    cases=json.loads(source.read_text())
    confirm([tuple(c[:4]) for c in cases]==list(legacy.inputs()),'capture mismatch')
    confirm(src == legacy.HEADER+''.join(f'example : {e} = ({r}) := by simp\n' for _,_,e,_,r in cases),
            'goal changed')
    lines=src.splitlines(True)
    n=len(legacy.HEADER.splitlines())
    messages=(folder/'legacy.jsonl').read_text().splitlines()
    bad={json.loads(m)['pos']['line'] for m in messages}
    confirm(len(bad)==len(messages) and all(n<i<=len(lines) for i in bad),'bad diagnostic positions')
    confirm(report['exit']==int(bool(bad)), 'exit')
    rows=[{'family':fam,'name':label,'passed':idx not in bad}
          for idx,(fam,label,_,_,_) in enumerate(cases,n+1)]
    confirm(rows==report['rows'],'row mismatch')
    totals={f:[sum(r['passed'] for r in rows if r['family']==f),sum(r['family']==f for r in rows)]
            for f in {r['family'] for r in rows}}
    confirm(totals==report['counts'],'totals mismatch')
    env=os.environ.copy()
    env.pop('LEAN_PATH',None)
    def run(*args, text='', cwd=None):
        p=subprocess.run([lean,'-j1','-DwarningAsError=true',*args],text=True,
                         input=text,cwd=cwd,env=env,capture_output=True,timeout=240)
        confirm(p.returncode==0 and not p.stderr and not p.stdout,p.stdout+p.stderr)
    positives=''.join(line for i,line in enumerate(lines,1) if i not in bad)
    run('--stdin',text=positives)
    print(version)
    print('checked',len(cases)-len(bad),'positive claims of',len(cases),sorted(totals.items()))
    if optin:
        with tempfile.TemporaryDirectory(prefix='optin-') as tmp:
            module=Path(__file__).resolve().parents[1]/'evidence/fix/staged/ArraySlice.lean'
            (Path(tmp)/'ArraySlice.lean').write_bytes(module.read_bytes())
            env['LEAN_PATH']=tmp
            run('-o','ArraySlice.olean','ArraySlice.lean',cwd=tmp)
            opened=src.replace('import Init\n','import ArraySlice\nopen scoped ArraySlice\n')
            if not bad:
                run('--stdin',text=opened,cwd=tmp)
            run('--stdin',text=opened.replace('by simp\n','by simp_array_slices\n'),cwd=tmp)
            print('staged tactic',len(cases),'of',len(cases),'module',sha256(module.read_bytes()).hexdigest())
if __name__=='__main__':
    if len(sys.argv) not in [4,5]:
        raise SystemExit('Usage: verify.py LEAN FOLDER FORMS [--optin]')
    check(sys.argv[1],Path(sys.argv[2]),Path(sys.argv[3]),sys.argv[4:]==['--optin'])
