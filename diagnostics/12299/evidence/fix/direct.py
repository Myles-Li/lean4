"""Exercise the stock DirectSlices macro and two placements of length and pop rewrites."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

here = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('lean')
parser.add_argument('--scratch')
parser.add_argument('--direct',type=Path,default=here.parent.parent/'compat'/'DirectSlices.lean')
args = parser.parse_args()
lean = str(Path(shutil.which(args.lean) or args.lean).absolute())
def digest(b):
    return hashlib.sha256(b).hexdigest()

def read(p):
    return p.read_text(encoding='utf-8')
original = read(args.direct)
if digest(original.encode()) != '777794e11ae3041bfdad0f74a9a26249f6be25bab5759655aac5a672d52fb836':
    raise ValueError('Use the pinned DirectSlices.lean control (777794e1) with --direct')
staged = read(here/'staged'/'ArraySlice.lean')
if digest(staged.encode()) != 'fc86fd89cc3a049720a39765e4bd01ea24e9a0abec2d3bff85f92b6c75e5c1d4':
    raise ValueError('Expected the pinned fc86fd89 staged module')
boundaries = dict(line.split('\t') for line in read(here/'boundaries.tsv').splitlines())
assert len(boundaries) == 25
controls = {
    'append-take': '((xs ++ ys).take i).toList = (xs.toList ++ ys.toList).take i',
    'pop-drop': '((xs.take (xs.size - 1)).drop i).toList = xs.pop.toList.drop i',
    'past-drop': '((xs.take (xs.size + 1)).drop i).toList = xs.toList.drop i',
}
pressure = {
    'last-prefix': '(xs.take (xs.size - 1)).toList = xs.toList.take (xs.size - 1)',
    'last-prefix-drop': '((xs.take (xs.size - 1)).drop i).toList = (xs.toList.take (xs.size - 1)).drop i',
    'take-drop': '((xs.take i).drop j).toList = (xs.toList.take i).drop j',
    'last-prefix-drop-take': '(((xs.take (xs.size - 1)).drop i).take j).toList = (xs.pop.toList.drop i).take j',
    'pop-pop-drop': '((xs.pop.take (xs.pop.size - 1)).drop i).toList = xs.pop.pop.toList.drop i',
    'suffix-extract': '(xs.extract i xs.size).toList = xs.toList.drop i',
}
direct_window = '(xs.toList.drop i).take i = ((xs.drop i).take i).toList'
length_window = '((xs.drop i).take i).toList.length = min i (xs.size - i)'
window_proof = '''
theorem window {xs : Array α} {i : Nat} :
    (xs.toList.drop i).take i = ((xs.drop i).take i).toList := by
  have h : (xs.drop i).toList = xs.toList.drop i := by
    rw [Array.drop_eq_extract, Array.toList_extract]
    exact List.drop_eq_extract.symm
  rw [Array.take_eq_extract, Array.toList_extract, h]
  simp
attribute [local simp] window
'''

def consumer(module,tactic):
    src = ['module',f'import {module}',f'open scoped {module}',
           'variable {α : Type u} (xs ys : Array α) (l : List α) (x : α) (f : α → α)',
           'variable (i j : Nat)']
    index = {}
    def suites(group, cases):
        for label,stmt in cases.items():
            src.append(f'example : {stmt} := by {tactic}')
            index[len(src)] = (group,label)
    suites('boundary',boundaries)
    suites('control',controls)
    suites('stress',pressure)
    src.extend([
        'example (P : List α → Prop) (h : ∀ l, P l) : P (xs.drop i).toList := by',
        f'  fail_if_success {tactic}',
        '  guard_target =ₛ P (xs.drop i).toList',
        '  exact h _',
    ])
    suites('inverse',{'plain-length':length_window})
    src.extend(window_proof.splitlines())
    suites('inverse',{'local':direct_window,'local-length':length_window})
    return ('\n'.join(src)+'\n').encode(),index

def run(mod, tactic, text):
    with tempfile.TemporaryDirectory(dir=args.scratch,prefix='direct-') as wd:
        path=Path(wd).resolve()
        env=os.environ.copy()
        env['LEAN_PATH']=str(path)
        env['LEAN_NUM_THREADS']='1'
        (path/(mod+'.lean')).write_text(text)
        build=subprocess.run([lean,'-j1','-DwarningAsError=true','-o',mod+'.olean',mod+'.lean'],
                             env=env,cwd=path,capture_output=True,timeout=120)
        if build.returncode or build.stdout or build.stderr:
            raise RuntimeError(build)
        src,index=consumer(mod,tactic)
        def check(data):
            p=subprocess.run([lean,'-j1','-DwarningAsError=true','--stdin'],env=env,cwd=path,
                             input=data,timeout=120,capture_output=True)
            return dict(source_sha256=digest(data), exit_code=p.returncode,
                        diagnostics=(p.stdout+p.stderr).decode())
        result=check(src)
        log=result['diagnostics']
        errors=re.findall(r'^<stdin>:(\d+):\d+: error: unsolved goals$',log,re.M)
        if result['exit_code']!=int(bool(errors)) or len(errors)!=log.count('error'):
            raise RuntimeError(log)
        failed=[index[int(line)] for line in errors]
        if len(set(failed))!=len(errors):
            raise RuntimeError(log)
        positive=b''.join(s for n,s in enumerate(src.splitlines(True),1) if index.get(n) not in failed)
        confirm=check(positive)
        if confirm['exit_code'] or confirm['diagnostics']:
            raise RuntimeError(confirm)
        families={}
        for group,name in index.values():
            row=families.setdefault(group,dict(passed=[],failed=[]))
            row['failed' if (group,name) in failed else 'passed'].append(name)
        result.update(module_sha256=digest(text.encode()),positive_replay=confirm,
                      families=families,failure_restores_goal=True)
        return result

early=original.replace('Nat.le_add_right]', 'Nat.le_add_right, ↓ Array.extract_eq_pop, List.length_take]')
late=original.replace('<;> simp\n', '<;> simp [↓ List.length_take, List.dropLast_eq_take]\n')
first=original.replace('Nat.le_add_right]', 'Nat.le_add_right, ↓ List.length_take, List.dropLast_eq_take]')
assert len({original,early,first,late})==4
runs={'staged':run('ArraySlice','simp_array_slices',staged)}
for label,variant in [('direct',original),('early',early),('early-list',first),('late',late)]:
    runs[label]=run('DirectSlices','simp_via_list',variant)
print(json.dumps(dict(lean=subprocess.check_output([lean,'--version'],text=True).strip(),
                      runs=runs),ensure_ascii=False,indent=2))
