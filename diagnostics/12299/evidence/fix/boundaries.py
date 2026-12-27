"""Compare unmodified Lean with several local simp rule sets on old proofs."""
from pathlib import Path
import argparse
import hashlib
import json
import re
import subprocess

here = Path(__file__).resolve().parent
args = argparse.ArgumentParser(description=__doc__)
args.add_argument('lean', help='Path to a Lean binary')
args.add_argument('--installed', action='store_true', help='Use patched Lean without injecting declarations')
config = args.parse_args()
patch = (here / 'array-slices.patch').read_text(encoding='utf-8')
changes = patch.split('diff --git a/tests/elab/')[0].splitlines()
decls = '\n'.join(s[1:] for s in changes if s.startswith('+') and not s.startswith('+++'))
names = ['toList_take_extract', 'toList_drop_eq_drop', 'take_size_sub_drop_toList']
assert all(decls.count('theorem '+name+' ') == 1 for name in names)
core = 'namespace Array\n' + decls + '\nend Array\n'
off = ', '.join('-Array.' + n for n in names)
targets = dict(line.split('\t') for line in (here/'boundaries.tsv').read_text(encoding='utf-8').splitlines())
assert len(targets) == 25
broad = '''
@[simp] theorem take_sub_drop_of_length_le {l : List α} {i j : Nat} (h : l.length ≤ j) :
    (l.drop i).take (j - i) = l.drop i :=
  List.take_of_length_le (by rw [List.length_drop]; exact Nat.sub_le_sub_right h i)
'''
extra = '''namespace Array
@[simp ↓] theorem toList_take_eq_take {xs : Array α} {i : Nat} :
    (xs.take i).toList = xs.toList.take i :=
  toList_extract

@[simp ↓] theorem take_size_sub_one_toList {xs : Array α} :
    xs.toList.take (xs.size - 1) = xs.pop.toList :=
  List.dropLast_eq_take.symm

@[simp ↓] theorem take_toList_of_size_le {xs : Array α} {i : Nat} (h : xs.size ≤ i) :
    xs.toList.take i = xs.toList :=
  List.take_of_length_le h
end Array'''

def run(prefix, tactic='simp'):
    data = ['module', *prefix.splitlines(),
            'variable {α : Type u} (xs : Array α) (l : List α) (i j : Nat) (x : α) (f : α → α)']
    line_map = {}
    for label, lhs in targets.items():
        data.append(f'example : {lhs} := by {tactic}')
        line_map[len(data)] = label
    src = '\n'.join(data) + '\n'
    p = subprocess.run([config.lean,'-j1','--stdin'],input=src.encode(),capture_output=True,timeout=90)
    log = (p.stdout + p.stderr).decode('utf-8')
    errors = re.findall(r'^<stdin>:(\d+):\d+: error: unsolved goals$', log, re.M)
    if p.returncode != int(bool(errors)) or log.count('error') != len(errors) or 'warning' in log:
        raise RuntimeError(log)
    failed = [line_map[int(n)] for n in errors]
    if len(set(failed)) != len(errors):
        raise RuntimeError(log)
    return dict(source_sha256=hashlib.sha256(src.encode()).hexdigest(), exit_code=p.returncode,
                passed=[x for x in targets if x not in failed], failed=failed, diagnostics=log)

disable = f'simp [{off}]'
fallback = f'solve | simp | {disable}'
migration = fallback + ' | simp only [Array.toArray_toList]'

if config.installed:
    variants = {'installed': run(''), 'disabled': run('', disable),
                'fallback': run('', fallback), 'migration': run('', migration)}
else:
    no_trim = core.split('-- Match the full suffix')[0] + 'end Array\n'
    tail = core.split('@[simp ↓] theorem toList_drop_eq_drop')[1]
    no_take = 'namespace Array\n@[simp ↓] theorem toList_drop_eq_drop' + tail
    general = extra.split('@[simp ↓] theorem take_size_sub_one_toList')[0] + 'end Array\n'
    variants = {
        'stock': run(''),
        'fallback': run(core, fallback),
        'migration': run(core, migration),
        'narrow': run(core),
        'disabled': run(core, disable),
        'broad-list': run(no_trim + broad),
        'general-take': run(no_take + general),
        'general-with-guards': run(no_take + extra),
        'pre-roundtrip': run(core + 'attribute [local simp ↓] Array.toArray_toList\n')
    }
if variants['fallback']['failed'] != ['roundtrip-drop','roundtrip-take']:
    raise RuntimeError(variants['fallback']['diagnostics'])
if variants['migration']['failed']:
    raise RuntimeError(variants['migration']['diagnostics'])
if not config.installed and variants['stock']['failed'] != variants['disabled']['failed']:
    raise RuntimeError('The local opt-out changed some baseline outcomes')
print(json.dumps({
    'lean':subprocess.check_output([config.lean,'--version'], text=True).strip(),
    'patch_sha256':hashlib.sha256(patch.encode()).hexdigest(),
    'runs':variants,
}, ensure_ascii=False,indent=2))
