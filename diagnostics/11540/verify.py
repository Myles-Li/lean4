"""Run or audit pinned comparisons. Every source gets a separate process."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import shutil
import subprocess as sp
import tempfile

from build import VARIANTS, MODULE, environment, sha
from cases import cases

PINNED = ('16508196e0dfa0702868333eecf6f6dc8b58d632',
          '7ce91483473c10498e939add51e96b26f0008bbb',
          '10a199ed5bdc1a997d2c8f9775cda8db49d1159e')
DIAGS = {
    'short': 'does not have 2 parameters',
    'long': 'too few parameters, expected at least 4',
    'long2': 'too few parameters, expected at least 2',
    'third': 'does not have 3 parameters',
    'insufficient': 'insufficient arguments to .brecOn',
    'extras': 'extra arguments to the brecOn application are not variables',
    'mutual-tactic': 'mutually recursive',
    'weak': '@zeroOnly',
    'error': 'rfl',
    'wrong': 'mismatch',
    'unfinished': 'unsolved goals',
    'false': 'rfl',
}


def expected(kind, variant):
    if variant in ('stock', 'official'):
        return {'unfinished': 'short', 'false': 'short', 'wrong': 'third'}.get(kind, kind)
    if kind in ('short', 'long', 'long2', 'third'):
        return 'ok'
    if kind in ('insufficient', 'extras') and variant == 'extended':
        return 'ok'
    return kind


def digest(b):
    return hashlib.sha256(b).hexdigest()


def execute(root, out, inputs, build, cache):
    out.mkdir(parents=True)
    env = environment(root, out)
    ver = sp.check_output(['lean', '--version'], text=True, env=env).strip()
    if not any(rev in ver for rev in PINNED):
        raise ValueError(ver)
    with (out / 'results.jsonl').open('w', encoding='utf8') as log:
        for variant in (('official', *VARIANTS) if build else ('official',)):
            with tempfile.TemporaryDirectory(dir=cache or out) as tmp:
                args = ['lean', '-j1', '--stdin', '--json']
                overlay = ''
                binary = root / 'bin/lean'
                if variant != 'official':
                    binary = build / variant / 'driver'
                    if cache:
                        binary = Path(shutil.copy2(binary, Path(tmp) / 'driver'))
                    args = [str(binary), str(root)]
                    base = build / variant / 'src'
                    if cache:
                        # Keep repeated metadata lookups local to the runtime cache.
                        overlay_dir = Path(tmp) / 'src'
                        (overlay_dir / MODULE.parent).mkdir(parents=True)
                        for f in (base / MODULE.parent).glob('FunInd.*'):
                            shutil.copyfile(f, overlay_dir / MODULE.parent / f.name)
                        for sub in MODULE.parents:
                            for f in (root / 'lib/lean' / sub).iterdir():
                                dest = overlay_dir / sub / f.name
                                if not dest.exists() and not f.name.startswith('FunInd.'):
                                    dest.symlink_to(f)
                        base = overlay_dir
                    overlay = str(base)
                binary_hash = sha(binary)
                print(variant, ver, flush=True)
                for name, source, kind in inputs:
                    # Only tests importing Lean need the overlay. Ordinary proofs
                    # import Init and run the natively linked generator.
                    path = overlay if 'import Lean' in source else ''
                    p = sp.run(args, cwd=out, input=source.encode(), capture_output=True,
                               timeout=120, env=dict(env, LEAN_PATH=path))
                    d = dict(version=ver, variant=variant, name=name, kind=kind,
                             binary=binary_hash, input=digest(source.encode()), exit=p.returncode,
                             stdout=p.stdout.decode(), stderr=p.stderr.decode())
                    print(json.dumps(d, ensure_ascii=False), file=log, flush=True)


def inspect(row):
    name, variant = row['name'], row['variant']
    want = expected(row['kind'], variant)
    messages = [json.loads(s) for s in row['stdout'].splitlines()]
    errors = [m['data'] for m in messages if m['severity'] == 'error']
    txt = '\n'.join(m['data'] for m in messages)
    assert not row['stderr'] and row['exit'] in (0, 1)
    assert bool(errors) == bool(row['exit']) == (want in DIAGS)
    if want == 'upstream':
        return
    if not errors:
        assert 'sorryAx' not in txt and all(m['severity'] == 'information' for m in messages)
        if name.startswith(('Term-', 'ConArgs-', 'equal-count-', 'workaround-', 'forced-')) or name == 'direct':
            assert "'accepted' does not depend on any axioms" in txt
        if name in ('induct', 'induct_unfolding'):
            assert 'does not depend on any axioms' in txt and 'motive' in txt
        if name == 'issue11540':
            assert not txt
        if name == 'nested-extra':
            assert 'brecOn_2' in txt and txt.count('does not depend on any axioms') == 2
        return
    err = '\n'.join(errors)
    assert DIAGS[want].lower() in err.lower()
    generated = 'Cannot derive functional induction principle' in err
    assert generated == (want in ('short', 'long', 'long2', 'third', 'insufficient', 'extras'))
    if want == 'unfinished':
        assert len(errors) == 1 and 'case case1' in err and 'case case2' in err and 'ih1' in err
    if want == 'weak':
        assert len(errors) == 1 and 'Claim' in err and 'n = 0' in err
    if want == 'false':
        assert len(errors) == 1 and 'case case2' in err and '.length = 0' in err
    if want == 'error':
        assert len(errors) == 1 and "'afterError' does not depend on any axioms" in txt
    if want == 'wrong':
        assert len(errors) == 2 and 'ih₂' in err


def audit(log, inputs, variants):
    gold = {(v, n): (k, digest(s.encode())) for v in variants for n, s, k in inputs}
    rows = [json.loads(s) for s in log.read_text(encoding='utf8').splitlines()]
    found = {(r['variant'], r['name']): r for r in rows}
    assert len(found) == len(rows) == len(gold) and found.keys() == gold.keys()
    assert len({r['version'] for r in rows}) == 1
    failed = []
    for key, row in found.items():
        try:
            assert (row['kind'], row['input']) == gold[key]
            inspect(row)
            official = found['official', key[1]]
            if key[0] == 'stock' or expected(row['kind'], key[0]) == expected(row['kind'], 'official'):
                assert (row['exit'], row['stdout'], row['stderr']) == (
                    official['exit'], official['stdout'], official['stderr'])
            if key[0] == 'extended' and row['kind'] not in ('extras', 'insufficient'):
                assert row['stdout'] == found['minimal', key[1]]['stdout']
        except AssertionError:
            failed.append(key)
            print('FAIL', key, row['exit'], row['stderr'][:160], row['stdout'][:250])
    print(dict(Counter((r['variant'], r['exit']) for r in rows)))
    if failed:
        raise SystemExit(f'Unexpected outcomes: {failed}')
    print('PASS', len(rows), 'process records')


def main():
    if not __debug__:
        raise SystemExit('Do not disable assertions')
    parser = argparse.ArgumentParser()
    parser.add_argument('root', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--build', type=Path)
    parser.add_argument('--cache', type=Path)
    parser.add_argument('--upstream', type=Path)
    parser.add_argument('--audit', action='store_true')
    args = parser.parse_args()
    inputs = list(cases(args.upstream, report_only=not args.build))
    variants = ('official', *VARIANTS) if args.build else ('official',)
    if not args.audit:
        execute(args.root.resolve(), args.output.resolve(), inputs,
                args.build and args.build.resolve(), args.cache)
    audit(args.output / 'results.jsonl', inputs, variants)


if __name__ == '__main__':
    main()
