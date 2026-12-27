#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Ablate local simp arguments on the stock library."""
import argparse
import hashlib
from itertools import permutations
import json
from pathlib import Path
import re
import subprocess

from phase import CASES
from four import FOUR, TEN
from run import require

HEADER = 'variable {α : Type} (xs : Array α) (i j k : Nat) (f : List α → Nat) (v : Vector α i) (ys : List α)\n'
GOALS={k:CASES[k] for k in ['D_under_f','D_under_f_old','DD','DT','TD','TT','DDD','TTD','T_oversize','D_round','T_round','EX_D','D_EX','array_size','list_old']}
GOALS.update({
'dt_mix':'(((xs.take i).drop j).take k).toList = ((xs.toList.take i).drop j).take k',
'dt_full':'(((xs.drop i).extract j k).drop i).toList = ((xs.toList.drop i).extract j k).drop i',
'len_d':'((xs.drop i).toList).length = xs.size - i',
'len_t':'((xs.take i).toList).length = min i xs.size',
'over_nested':'((xs.drop i).take ((xs.drop i).size + 1)).toList = xs.toList.drop i',
'over_drop':'((xs.take (xs.size + i)).drop j).toList = xs.toList.drop j',
'vector':'(v.toArray.drop j).toList = v.toList.drop j',
'vector2':'((v.toArray.drop j).take k).toList = (v.toList.drop j).take k',
})

SHORT = ['D_under_f', 'DD', 'DT', 'TD', 'TTD', 'D_EX', 'EX_D', 'dt_full']


def probes(full):
    yield 'ten', TEN, GOALS
    yield 'eleven', full, GOALS
    for omit in range(len(full)):
        yield 'remove-' + str(omit + 1), full[:omit] + full[omit+1:], GOALS
    for count in range(5):
        for seq in permutations(range(4), count):
            name = ''.join(str(i+1) for i in seq) or 'empty'
            yield name, [FOUR[i] for i in seq], GOALS if count == 4 else SHORT


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('lean')
    parser.add_argument('module', type=Path)
    args = parser.parse_args()
    source = args.module.read_bytes()
    require(hashlib.sha256(source).hexdigest() ==
            '777794e11ae3041bfdad0f74a9a26249f6be25bab5759655aac5a672d52fb836', 'wrong module')
    full = [s.strip() for s in re.search(r'\| simp only \[(.*?)\] <;>', source.decode(), re.S)[1].split(',')]
    require(len(full) == 11, 'unexpected rules')
    print("id\tclosed\ttotal\tfailures")
    results = {}
    # In this mechanistic screen only, each declaration tests the same list of
    # arguments even if some are redundant. four.py records unused-argument warnings.
    tasks = list(probes(full))
    for start in range(0, len(tasks), 3):
        lines = [HEADER.strip(), 'set_option linter.unusedSimpArgs false']
        by_line = {}
        part = tasks[start:start+3]
        for name, rules, group in part:
            results[name] = set()
            for key in group:
                lines.append("example : " + GOALS[key] + " := by simp only [" +
                             ", ".join(rules) + "] <;> simp")
                by_line[len(lines)] = (name, key)
        lines.append('#check Nat.succ')
        p = subprocess.run([args.lean, '-j1', '--stdin', '--json'], text=True,
                           input='\n'.join(lines) + '\n', capture_output=True, timeout=180)
        require(p.returncode in (0, 1) and not p.stderr, p.stderr)
        done = False
        for msg in map(json.loads, p.stdout.splitlines()):
            if msg['severity'] == 'information' and msg['data'].startswith('Nat.succ '):
                require(msg['pos']['line'] == len(lines), msg)
                done = True
                continue
            require(msg['severity'] == 'error' and
                    (msg['data'].startswith('unsolved goals') or 'made no progress' in msg['data']), msg)
            name, key = by_line[msg['pos']['line']]
            require(key not in results[name], msg)
            results[name].add(key)
        require(done and bool(p.returncode) == any(results[n] for n, _, _ in part), 'bad exit')
        for name, _, group in part:
            print(name, len(group)-len(results[name]), len(group),
                  ','.join(sorted(results[name])) or '-', sep='\t')


if __name__ == "__main__":
    main()
