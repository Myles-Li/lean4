#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Freeze pre-change outputs, then re-elaborate the same goals on both sides."""
import argparse, json, re, subprocess
from hashlib import sha256
from itertools import product
from pathlib import Path

HEADER = """import Init
set_option linter.unusedVariables false
variable {α : Type u} (a b : Array α) (x : α) (l : List α) (f : α → α)
variable (i j k m n : Nat)
"""

def inputs():
    for d in range(1, 6):
        for w in product('DT', repeat=d):
            expr = 'a'
            for c, index in zip(w, 'ijkmn'):
                expr = f"({expr}.{'drop' if c == 'D' else 'take'} {index})"
            yield 'word', ''.join(w), expr+'.toList', 'List α'
    bases = dict(push='(a.push x)', mapped='(a.map f)', rev='a.reverse', append='(a ++ b)',
                 converted='l.toArray', popped='a.pop', extracted='(a.extract j k)')
    for name, xs in bases.items():
        for step in ('drop i','take i','extract i j'):
            yield 'base', name+'-'+step.split()[0], f'({xs}.{step}).toList', 'List α'
    for name, expr in dict(DD='((a.drop i).drop j)',DT='((a.drop i).take j)',
                           TD='((a.take i).drop j)',TT='((a.take i).take j)').items():
        for op, ty in [('size','Nat'), ('back?','Option α'), ('toList.length','Nat'),
                       ('toList.toArray','Array α'), ('toList.reverse','List α')]:
            yield 'context', name+'-'+op, expr+'.'+op, ty
    for step in ('drop', 'take'):
        for bound, amt in [('zero','0'), ('size','a.size'), ('over','(a.size + 1)'),
                           ('pred','(a.size - 1)'), ('min','(min a.size i)')]:
            yield 'bound',step+'-'+bound,f'(a.{step} {amt}).toList','List α'

def invoke(lean, src, out, key):
    p = subprocess.run([lean,'-j1','--json','--stdin'], text=True, input=src,
                       capture_output=True, encoding='utf-8', timeout=360)
    (out/(key+'.lean')).write_text(src)
    (out/(key+'.jsonl')).write_text(p.stdout)
    if p.returncode not in (0,1) or p.stderr:
        raise ValueError((p.returncode,p.stderr))
    msgs = [json.loads(m) for m in p.stdout.splitlines()]
    if bool(p.returncode) != any(m['severity']=='error' for m in msgs):
        raise ValueError('diagnostics disagree with exit status')
    return msgs

def capture(lean,out):
    lines = HEADER.splitlines()
    mapping = {}
    for fam,name,expr,ty in inputs():
        lines.append(f'example (P : {ty} → Prop) (h : P ({expr})) : True := by (try simp at h); trace_state; trivial')
        mapping[len(lines)] = fam,name,expr,ty
    got = {}
    for msg in invoke(lean,'\n'.join(lines)+'\n',out,'capture'):
        if msg['severity']!='information' or msg.get('kind')!='trace':
            raise ValueError(msg)
        m = re.search(r'\nh :\s+P\s+(.+)\n⊢ True$',msg['data'],re.S)
        lineno = msg['pos']['line']
        if not m or lineno in got:
            raise ValueError(msg)
        got[lineno] = ' '.join(m.group(1).split())
    if got.keys()!=mapping.keys():
        raise ValueError('missing captured forms')
    cases = [(*row,got[i]) for i,row in mapping.items()]
    (out/'forms.json').write_text(json.dumps(cases,ensure_ascii=False,indent=1)+'\n')
    return cases

def check(lean, out, cases, attrs='', tactic='simp', key='legacy'):
    if [tuple(c[:4]) for c in cases]!=list(inputs()):
        raise ValueError('case identity mismatch')
    lines = (HEADER+attrs).splitlines()
    mapping = {}
    for family,name,expr,ty,rhs in cases:
        lines.append(f'example : {expr} = ({rhs}) := by {tactic}')
        mapping[len(lines)] = (family,name)
    src = '\n'.join(lines)+'\n'
    errors = {}
    for msg in invoke(lean,src,out,key):
        i = msg['pos']['line']
        if (msg['severity']!='error' or i not in mapping or i in errors or
                not msg['data'].startswith(('unsolved goals', '\x60simp\x60 made no progress'))):
            raise ValueError(msg)
        errors[i]=msg['data']
    rows = [dict(family=f,name=n,passed=i not in errors) for i,(f,n) in mapping.items()]
    counts = {f:[sum(r['passed'] for r in rows if r['family']==f),
                 sum(r['family']==f for r in rows)] for f in sorted({r['family'] for r in rows})}
    log = {'input_sha256':sha256(src.encode()).hexdigest(),'exit':int(bool(errors)),
           'counts':counts,'lean':subprocess.check_output([lean,'--version'],text=True).strip(),'rows':rows}
    (out/(key+'.json')).write_text(json.dumps(log,indent=1)+'\n')
    print(key,counts)
    return errors

if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('lean')
    p.add_argument('out',type=Path)
    p.add_argument('--forms',type=Path,help='frozen forms from a previous capture')
    p.add_argument('--disable-candidate',action='store_true')
    args=p.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    cases=json.loads(args.forms.read_text()) if args.forms else capture(args.lean,args.out)
    if check(args.lean,args.out,cases) and not args.forms:
        raise SystemExit('stock must reprove its own normal forms')
    if args.disable_candidate:
        tactic='simp [-Array.toList_take_extract, -Array.toList_drop_eq_drop, -Array.take_size_sub_drop_toList]'
        if check(args.lean,args.out,cases,tactic=tactic,key='pinned'):
            raise SystemExit('failed to recover stock goals')
