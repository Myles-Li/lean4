"""Re-elaborate source, export selected theorem closures and check each export."""
import argparse
import json
from pathlib import Path
import subprocess as sp
from build import environment, sha
from cases import data, read, plain


def both():
    full = data()[2]
    before, after = full.split('private theorem')
    proof = 'private theorem' + after.split('theorem accepted')[0]
    return (before + proof + plain(proof).replace('length_toList_eq', 'length_toList_plain') +
            """theorem accepted : Claim := @ConArgs.length_toList_eq
theorem acceptedPlain : Claim := @ConArgs.length_toList_plain

#print axioms accepted
#print axioms acceptedPlain
#print axioms ConArgs.toList.induct
#print axioms ConArgs.toList.induct_unfolding
#print ConArgs.length_toList_eq
#print ConArgs.length_toList_plain
""")


def inspect_export(path, wanted, ax):
    names = {0: ''}
    decls, axioms = set(), set()
    with path.open() as f:
        for line in f:
            rec = json.loads(line)
            if 'in' in rec:
                piece = rec.get('str') or rec.get('num')
                last = piece.get('str', piece.get('i'))
                names[rec['in']] = (names[piece['pre']] + '.' + str(last)).lstrip('.')
            for key, dest in [('thm', decls), ('axiom', axioms)]:
                if key in rec:
                    dest.add(names[rec[key]['name']])
    assert set(wanted) <= decls, set(wanted) - decls
    assert axioms == set(ax), axioms
    print('required theorems', sorted(wanted), 'axioms', sorted(axioms), flush=True)


def replay(root, build, out, external):
    if not __debug__:
        raise SystemExit('Do not disable assertions')
    out.mkdir(parents=True)
    env = environment(root, out)
    print(sp.check_output(['lean', '--version'], env=env, text=True).strip(), flush=True)
    checks = [('Both', both(), ['accepted', 'acceptedPlain'], [],
               ['ConArgs.toList.induct', 'ConArgs.toList.induct_unfolding']),
              ('Pair', read('MutualIH'), ['MutualIH.' + n for n in
               ('copy_id', 'copy_id_unfolding', 'count_fill', 'count_fill_unfolding')], ['propext'], []),
              ('Forks', read('Third'), ['Third.length_toList', 'Third.length_toList_plain'], ['propext'], []),
              ('Nested', read('NestedExtraIH'), ['NestedExtra.copy_id', 'NestedExtra.copy_id_unfolding'], [], [])]

    def run(cmd, cwd, env=env, stdout=None):
        print('+', *cmd, flush=True)
        proc = sp.run(cmd, cwd=cwd, env=env, stdout=stdout, timeout=120)
        print('exit', proc.returncode, flush=True)
        proc.check_returncode()

    for variant in ('minimal', 'extended'):
        directory = out / variant
        directory.mkdir()
        exe = build / variant / 'driver'
        print(variant, sha(exe), flush=True)
        for mod, source, names, axioms, deps in checks:
            if mod == 'Nested' and variant == 'minimal':
                continue
            path = directory / (mod + '.lean')
            path.write_text(source)
            print(mod, sha(path), flush=True)
            run([exe, root, mod + '.lean', mod + '.olean'], directory)
            exported = directory / (mod + '.ndjson')
            with exported.open('wb') as stream:
                run(['leanexport', mod, '--', *names], directory, dict(env, LEAN_PATH='.'), stream)
            print(exported.name, sha(exported), flush=True)
            inspect_export(exported, names + deps, axioms)
            run(['leanchecker', '--from-export', exported.name], directory)
            for checker in ('con-leche', 'con-ron'):
                program = (external or root) / 'bin' / checker
                if program.is_file():
                    print(checker, sha(program), flush=True)
                    run([program, '--jobs=1', exported.name], directory)
                else:
                    print('unavailable', checker, flush=True)
    for mod, *_ in checks[:-1]:
        f = mod + '.ndjson'
        assert (out / 'minimal' / f).read_bytes() == (out / 'extended' / f).read_bytes()
    print('PASS replay')


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    for key in ('root', 'build', 'output'):
        p.add_argument(key, type=Path)
    p.add_argument('--external', type=Path, help='sysroot supplying con-leche and con-ron')
    a = p.parse_args()
    replay(a.root.resolve(), a.build.resolve(), a.output.resolve(), a.external and a.external.resolve())
