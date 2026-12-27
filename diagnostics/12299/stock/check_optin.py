"""Compile ArraySlice as a fresh module and test it from a second file."""
from pathlib import Path
import argparse
import hashlib
import itertools
import json
import os
import re
import shutil
import subprocess
import tempfile

here = Path(__file__).resolve().parent
args = argparse.ArgumentParser(description=__doc__)
args.add_argument('lean', help='Path to the stock lean executable')
args.add_argument('--scratch', help='Parent of the short-lived build directory')
config = args.parse_args()
lean = str(Path(shutil.which(config.lean) or config.lean).absolute())
labels = (here / 'boundaries.tsv').read_text(encoding='utf-8').splitlines()
statements = dict(line.split('\t') for line in labels)
assert len(statements) == 25
names = ['toList_take_extract','toList_take_eq_take','toList_drop_eq_drop','take_size_sub_drop_toList']
binders = ('variable {α : Type u} (xs ys : Array α) (l : List α) '
           '(i j n₁ n₂ n₃ n₄ n₅ : Nat) (x : α) (f : α → α)')
opened = ['module', 'import ArraySlice', 'open scoped ArraySlice', binders]
controls = [
    '((xs ++ ys).take i).toList = (xs.toList ++ ys.toList).take i',
    '((xs.take (xs.size - 1)).drop i).toList = xs.pop.toList.drop i',
    '((xs.take (xs.size + 1)).drop i).toList = xs.toList.drop i',
]

def sha(data):
    return hashlib.sha256(data).hexdigest()

def call(params, src=None):
    data = None if src is None else ('\n'.join(src) + '\n').encode()
    p = subprocess.run([lean, '-j1', *params], capture_output=True, cwd=work,
                       input=data, env=env, timeout=180)
    return dict(exit_code=p.returncode, sha256=sha(data or module.read_bytes()),
                output=(p.stdout + p.stderr).decode('utf-8'))

def ordinary(header):
    data = list(header)
    lookup = {}
    for name, stmt in statements.items():
        data.append(f'example : {stmt} := by simp')
        lookup[len(data)] = name
    result = call(['--stdin'], data)
    log = result['output']
    failed = re.findall(r'^<stdin>:(\d+):\d+: error: unsolved goals$', log, re.M)
    if result['exit_code'] != int(bool(failed)) or log.count('error') != len(failed) or 'warning' in log:
        raise RuntimeError(log)
    result['failed'] = [lookup[int(n)] for n in failed]
    return result

def probe():
    data = opened[1:]  # Older Lean versions reject #print axioms in a module.
    data.extend(f'#print axioms ArraySlice.{n}' for n in names)
    data.extend(f'example : {s} := by simp_array_slices' for s in statements.values())
    data.extend(f'example : {s} := by simp_array_slices' for s in controls)
    size = len(data)
    for depth in range(1,6):
        for word in itertools.product(('drop', 'take'), repeat=depth):
            a, b = 'xs', 'xs.toList'
            for op, i in zip(word, '₁₂₃₄₅'):
                a, b = f'({a}.{op} n{i})', f'({b}.{op} n{i})'
            data.append(f'example : {a}.toList = {b} := by simp_array_slices')
    assert len(data) - size == 62
    data.extend([
        'example (P : List α → Prop) (h : ∀ l, P l) : P (xs.drop i).toList := by',
        '  fail_if_success simp_array_slices',
        '  guard_target =ₛ P (xs.drop i).toList',
        '  exact h _',
        'theorem window {xs : Array α} {i : Nat} :',
        '    (xs.toList.drop i).take i = ((xs.drop i).take i).toList := by',
        '  rw [ArraySlice.toList_take_eq_take, ArraySlice.toList_drop_eq_drop]',
        'attribute [local simp] window',
        'example : (xs.toList.drop i).take i = ((xs.drop i).take i).toList := by',
        '  simp_array_slices'
    ])
    result = call(['--stdin'],data)
    log = result['output']
    if result['exit_code'] or 'warning' in log or 'error' in log:
        raise RuntimeError(log)
    for n in names:
        if f"'ArraySlice.{n}'" not in log:
            raise RuntimeError(log)
    for group in re.findall(r'depends on axioms: \[(.*?)\]', log):
        if not set(group.split(', ')) <= {'propext','Classical.choice','Quot.sound'}:
            raise RuntimeError(log)
    result.update(boundaries=len(statements), extra_controls=len(controls),
                  chain_checks=62, failure_restores_goal=True, local_reverse_rule=True)
    return result

with tempfile.TemporaryDirectory(dir=config.scratch, prefix='slice-') as tmp:
    work = Path(tmp).resolve()
    module = work/'ArraySlice.lean'
    shutil.copyfile(here/'ArraySlice.lean',module)
    env = os.environ.copy()
    env['LEAN_PATH'] = str(work) + (os.pathsep + env['LEAN_PATH'] if env.get('LEAN_PATH') else '')
    env['LEAN_NUM_THREADS'] = '1'
    version = subprocess.check_output([lean,'--version'],cwd=work,env=env,text=True).strip()
    build = call(['-o','ArraySlice.olean','ArraySlice.lean'])
    if build['exit_code'] or build['output']:
        raise RuntimeError(build)
    before = ordinary(['module','','',binders])
    after = ordinary(opened)
    if before['output'] != after['output'] or before['failed'] != after['failed']:
        raise RuntimeError('Opening the tactic changed ordinary simp diagnostics')
    picked = probe()
    print(json.dumps(dict(lean=version, module=build, ordinary=before, opened=after,
                          opt_in=picked), ensure_ascii=False, indent=2))
