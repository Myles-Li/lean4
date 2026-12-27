"""Inspect unmodified by-simp proofs under an installed library and a local opt-out."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import re
import subprocess

here = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('mode', choices=['suffix','narrow'])
parser.add_argument('lean')
args = parser.parse_args()
env = os.environ.copy()
env.pop('LEAN_PATH',None)
env['LEAN_NUM_THREADS']='1'
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def call(text):
    p=subprocess.run([args.lean,'-j1','-DwarningAsError=true','--stdin'],
                     input=text.encode(),capture_output=True,env=env,timeout=120)
    return dict(source_sha256=hashlib.sha256(text.encode()).hexdigest(),
                exit_code=p.returncode,diagnostics=(p.stdout+p.stderr).decode())
def query(option):
    return subprocess.check_output([args.lean,option],env=env,text=True).strip()

stock=json.loads((here/'local-10a199ed.json').read_text())['runs']['stock']
targets=dict(line.split('\t') for line in (here/'boundaries.tsv').read_text().splitlines())
assert len(targets)==25
is_a=args.mode=='suffix'
rules=['Array.take_size_sub_drop_toList']
if not is_a:
    rules+=['Array.toList_drop_eq_drop','Array.toList_take_extract']
patch=(here.parent.parent/'compat'/'suffix.patch') if is_a else (here/'array-slices.patch')
lib=Path(query('--print-prefix'))/'lib/lean/Init/Data/Array/Lemmas.olean'
summary=dict(lean=query('--version'), mode=args.mode, patch_sha256=sha(patch),
             library_sha256=sha(lib),rules=rules)
if not is_a:
    summary.update(migration_sha256=sha(here.parent.parent/'compat'/'bytearray.patch'),
                   bytearray_private_sha256=sha(lib.parent.parent/'ByteArray/Basic.olean.private'))
axiom_src='\n'.join('#print axioms '+r for r in rules)+'\n'
trace_src = (axiom_src+'variable {α : Type u} (xs : Array α) (i j : Nat)\n'
    +'set_option trace.Meta.Tactic.simp.rewrite true\n'
    +'example : (xs.drop i).toList = xs.toList.drop i := by simp\n') if is_a else (here/'Phases.lean').read_text()
trace=call(trace_src)
if trace['exit_code'] or not all(r+':1000:' in trace['diagnostics'] for r in rules):
    raise RuntimeError(trace)
summary['trace']=trace
def run(tac):
    src = ['module','variable {α : Type u} (xs : Array α) (l : List α) (i j : Nat) (x : α) (f : α → α)']
    idx={}
    for label,stmt in targets.items():
        src.append(f'example : {stmt} := by {tac}')
        idx[len(src)] = label
    record=call('\n'.join(src)+'\n')
    out=record['diagnostics']
    errors=re.findall(r'^<stdin>:(\d+):\d+: error: unsolved goals$',out,re.M)
    if out.count('error') != len(errors) or record['exit_code'] != int(bool(errors)):
        raise RuntimeError(out)
    failed=[idx[int(n)] for n in errors]
    if len(set(failed)) != len(errors):
        raise RuntimeError(out)
    passed=[name for name in targets if name not in failed]
    confirm=call('\n'.join(s for n,s in enumerate(src,1) if idx.get(n) not in failed)+'\n')
    if confirm['exit_code'] or confirm['diagnostics']:
        raise RuntimeError(confirm)
    record.update(passed=passed,failed=failed,positive_replay=confirm,
                  lost=sorted(set(stock['passed'])-set(passed)),
                  gained=sorted(set(passed)-set(stock['passed'])))
    return record

summary['installed']=run('simp')
summary['disabled']=run('simp ['+', '.join('-'+r for r in rules)+']')
if stock['failed'] != summary['disabled']['failed']:
    raise RuntimeError('Disabling the new rules did not reproduce the old outcomes')
print(json.dumps(summary,ensure_ascii=False,indent=2))
