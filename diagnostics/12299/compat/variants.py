#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Local comparisons, separate from tests of a rebuilt library."""
import json, sys
from pathlib import Path
import legacy

base=Path(sys.argv[2])
words=json.loads((base/'forms.json').read_text())
rules = (Path(__file__).parent.parent/'evidence/review/Legacy.lean').read_text()
rules = 'namespace SliceProbe\n'+rules.split('namespace Review12299\n')[1].split('theorem b :')[0].replace('theorem a :', 'theorem trim :')
rules += """
theorem nested {j k : Nat} :
    ((xs.extract i j).take k).toList = (xs.extract i j).toList.take k :=
  Array.toList_extract
theorem bound {n : Nat} (h : xs.size ≤ n) :
    xs.toList.take n = xs.toList := List.take_of_length_le h
theorem popEq :
    xs.toList.take (xs.size - 1) = xs.toList.dropLast := List.dropLast_eq_take.symm
end SliceProbe
"""
for name,attrs in [
    ('trim-post','a'),('trim-pre','↓ a'),
    ('drop-trim','↓ d a'),('narrow','↓ d nested a'),
    ('pair-trim','↓ d t a'),('bound-pop','↓ d t a bound popEq')]:
    pre='↓ ' if attrs.startswith('↓') else ''
    names=' '.join('SliceProbe.'+('trim' if n=='a' else n) for n in attrs.split() if n!='↓')
    legacy.check(sys.argv[1],base,words,rules+f'attribute [local simp {pre}] {names}\n',key=name)
