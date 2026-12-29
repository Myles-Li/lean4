# Copyright (c) 2026 Contributors to When a field comparison visits an unrelated list
# SPDX-License-Identifier: MIT
"""Check the distributed evidence without invoking Lean or any network service."""
from pathlib import Path
from hashlib import sha256
import json, re, subprocess, sys

if not __debug__: sys.exit("Run without -O")
root=Path(__file__).resolve().parent
def digest(p): return sha256(p.read_bytes()).hexdigest()
def lean_text(p): return p.read_text(encoding='utf8')
def require_match():
    pairs=[line.split('  ',1) for line in lean_text(root/'SHA256SUMS').splitlines()]
    assert len({s for _,s in pairs})==len(pairs)
    for h,s in pairs:
        p=root/s
        assert p.resolve().is_relative_to(root) and p.is_file() and digest(p)==h,s
    print(len(pairs),'listed files match SHA256SUMS')
def check(tag):
    fresh=root/'logs'/('fresh-'+tag+'.txt')
    rows=[json.loads(line) for line in lean_text(fresh).splitlines()]
    d={(r['binary'],r['file']): r for r in rows}
    assert len(d)==len(rows)==11
    for r in rows:
        assert r['tag']==tag and not r['stderr'] and r['exit']==int(r['file']=='Reject.lean')
        assert r['sha256']==digest(root/r['file'])
    for file in ['Smoke.lean','Reject.lean']:
        answers={d[v,file]['stdout'] for v in ['lean','base','retry','focus']}
        assert len(answers)==1
        if file=='Reject.lean':
            msg=answers.pop()
            assert msg.count('error:')==9 and '⊢ n = 8' in msg and 'continues' in msg
            ctrl=root/'logs'/('controls-'+tag+'.jsonl')
            stdin=next(r for r in map(json.loads,lean_text(ctrl).splitlines())
                if r.get('test')=='Reject' and r['variant']=='lean' and not r['json'])['stdout']
            # Compare the two *official* command modes separately from the byte equality above.
            def blocks(s):
                return sorted(re.split(r"(?=^Reject.lean:|^'continues'|^n : Nat)",s,flags=re.M))
            assert blocks(re.sub(r'lean:([789]):0:',r'lean:\1:8:',msg))==blocks(stdin.replace('<stdin>',file))
    mini=d['lean','Mini.lean']['stdout']
    values=[int(l.split(': ')[1]) for l in mini.splitlines()]
    assert values==([40,136759,47832] if tag=='stable' else [32,123397,41922])
    assert d['lean','formal/Selection.lean']['stdout'].count('does not depend on any axioms')==8
    model=d['lean','formal/FieldSubst.lean']['stdout']
    if tag=='stable': assert model.count('[propext, Classical.choice]')==4
    else: assert model.count('[propext]')==2 and model.count('does not depend on any axioms')==2
    formal=lean_text(root/'formal'/(tag+'.log'))
    assert digest(root/'formal/Selection.lean') in formal
    assert re.findall(r'^exit (\d+)$',formal,re.M)==['0','1','1','1','0'] and formal.rstrip().endswith('PASS')
    print(tag,'default-mode evidence and formal controls checked')

require_match()
for tag in ('stable','night'): check(tag)
table=lean_text(root/'README.md')
for label in ('oneTag','arg','discardTag'):
    counts={}
    for p in (root/'logs').glob('probe-night*.jsonl'):
        for x in map(json.loads,lean_text(p).splitlines()):
            if x.get('test')!='Routes': continue
            line=next(s for s in x['stdout'].splitlines() if s.startswith('128,'+label+',true,'))
            counts[x['variant']]=int(line.split(',')[-1])
    assert counts['lean']==counts['base']
    row='| '+chr(96)+label+chr(96)+' | '+' | '.join(f'{counts[k]:,}' for k in ('lean','retry','focus','early'))+' |'
    assert row in table,row
data=subprocess.check_output([sys.executable,'-B','-X','utf8','audit.py'],cwd=root,text=True,encoding='utf8')
assert data==lean_text(root/'Measurements.md')
print('README comparison and recomputed tables match. PASS')
