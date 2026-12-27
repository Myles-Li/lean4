"""Independent inputs for each Lean process."""
from pathlib import Path
import hashlib

HERE = Path(__file__).resolve().parent


def read(name):
    ext = '.inc' if name in ('Steps', 'Claim', 'DirectProof') else '.lean'
    return (HERE / (name + ext)).read_text(encoding='utf8')


def data():
    original = read('Original')
    if hashlib.sha256(original.encode()).hexdigest() != '579fe43fa3895180d6a68e46f19bdd4cba4dde7d35fd522e470c6ffb167d3463':
        raise ValueError("The issue example changed")
    defs, proof = original.split('private theorem')
    full = defs + read('Claim') + '\nprivate theorem' + proof + read('Steps')
    direct = defs + read('DirectProof')
    return original, defs, full, direct


def plain(source):
    return source.replace('private theorem', 'set_option tactic.fun_induction.unfolding false in\nprivate theorem')


def swap_types(s, a, b, last='end\n'):
    i = s.index(a)
    j = s.index(b, i)
    k = s.index(last, j)
    return s[:i] + s[j:k].rstrip() + '\n\n' + s[i:j].rstrip() + '\n' + s[k:]


def report_cases():
    original, defs, full, direct = data()
    yield 'original', original, 'unfinished'
    yield 'direct', direct, 'ok'
    yield 'weaker', direct.replace('Claim := @direct', 'Claim := @zeroOnly'), 'weak'
    for mode, convert in [('default', str), ('plain', plain)]:
        yield 'workaround-' + mode, convert(full.replace('set_option autoImplicit',
            'termination_by structural n\n\nset_option autoImplicit')), 'ok'
        yield 'forced-' + mode, convert(full.replace('set_option autoImplicit',
            'termination_by structural xs => xs\n\nset_option autoImplicit')), 'short'
        for count in (1, 2, 3):
            s = convert(full).replace('Term : Unit', 'Term : ' + 'Nat → ' * (count-1) + 'Unit')
            s = s.replace('Term s', 'Term ' + '0 ' * (count-1) + 's')
            for first in ('Term', 'ConArgs'):
                text = s if first == 'Term' else swap_types(s, 'inductive Term', 'inductive ConArgs')
                k = ('short', 'ok', 'long')[count-1] if first == 'Term' else 'ok'
                yield f'{first}-{count}-{mode}', text, k
        different = convert(full).replace('Term : Unit', 'Term : Bool → Unit').replace('Term s', 'Term false s')
        yield 'equal-count-bool-' + mode, different, 'ok'
    for suffix in ('induct', 'induct_unfolding'):
        n = 'ConArgs.toList.' + suffix
        yield suffix, defs + f'#check {n}\n#print axioms {n}\n', 'short'
    yield 'recursors', defs + 'set_option pp.fieldNotation false\n#print ConArgs.toList\n#check Term.brecOn\n#check ConArgs.brecOn\n', 'ok'
    yield 'false-length', defs + """example (args : ConArgs n s) : args.toList.length = 0 := by
  fun_induction ConArgs.toList
  · rfl
  · rfl
""", 'false'

def more_cases():
    yield 'minimal', read('Minimal'), 'short'
    yield 'reverse', read('Reverse'), 'long2'
    yield 'issue11540', read('issue11540'), 'short'
    yield 'second-slot', read('SecondSlot'), 'ok'
    third = read('Third') + '\n#print axioms Third.length_toList\n#print axioms Third.length_toList_plain\n'
    yield 'third', third, 'third'
    yield 'third-first', swap_types(third, '  inductive A', '  inductive C'), 'ok'
    yield 'wrong-IH', third.replace('Nat.add ih₁) ih₂', 'Nat.add ih₂) ih₁'), 'wrong'
    group = read('MutualIH')
    group += ''.join('\n#print axioms MutualIH.' + n for n in
                     ('copy_id', 'copy_id_unfolding', 'count_fill', 'count_fill_unfolding')) + '\n'
    yield 'mutual', group, 'short'
    ctrl = swap_types(group, '  inductive Tree', '  inductive Rows')
    yield 'mutual-control', ctrl, 'ok'
    yield 'tactic-rejected', ctrl + """
example (t : MutualIH.Tree) : t.copy = t := by
  fun_induction MutualIH.Tree.copy
""", 'mutual-tactic'
    for base, kind in [('IndexedNested', 'insufficient'), ('VectorNested', 'extras'), ('SameNested', 'ok')]:
        s = read(base)
        for first in ('sizes', 'sizeT'):
            t = s if first == 'sizes' else swap_types(s, 'def sizes', 'def sizeT')
            t += '\n#print ' + first + '\n'
            for suffix in ('mutual_induct', 'mutual_induct_unfolding'):
                t += f'#check {first}.{suffix}\n#print axioms {first}.{suffix}\n'
            yield f'{base}-{first}', t, kind if first == 'sizes' else 'ok'
    yield 'nested-regression', read('issue11540Nested'), 'insufficient'
    yield 'nested-extra', read('NestedExtraIH'), 'extras'
    yield 'ordinary', """def copy (xs : List Nat) : List Nat :=
  match xs with
  | [] => []
  | x :: xs => x :: copy xs
theorem copy_id (xs : List Nat) : copy xs = xs := by
  fun_induction copy
  · rfl
  · exact congrArg (List.cons _) (by assumption)
#print axioms copy_id
""", 'ok'
    yield 'real-error', """example : 0 = 1 := by rfl
theorem afterError : True := True.intro
#print axioms afterError
""", 'error'


def cases(upstream=None, report_only=False):
    yield from report_cases()
    if not report_only:
        yield from more_cases()
    if upstream:
        for name in (HERE / 'tests.txt').read_text().splitlines():
            p = upstream / 'tests/elab' / name
            yield 'upstream/' + name, p.read_text(), 'upstream'
