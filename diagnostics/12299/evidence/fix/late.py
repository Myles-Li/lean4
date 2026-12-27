"""Recheck the second-pass rewrite tradeoff on stock Lean."""
# SPDX-License-Identifier: MIT
from pathlib import Path
import hashlib, json, os, re, subprocess, sys, tempfile

here = Path(__file__).resolve().parent
lean = Path(sys.argv[1]).resolve(strict=True)
env = dict(os.environ, LEAN_NUM_THREADS='1')
for key in ('LEAN_SYSROOT','LEAN_WORKER_PATH','LEAN_PATH'):
    env.pop(key,None)
def sha(data):
    return hashlib.sha256(data).hexdigest()

source = (here/'Late.lean').read_bytes()
base = (here.parents[1]/'compat/DirectSlices.lean').read_bytes()
arg = b'<;> simp\n'
assert base.count(arg)==1
assert sha(base)=='777794e11ae3041bfdad0f74a9a26249f6be25bab5759655aac5a672d52fb836'
data = dict(lean=subprocess.check_output([lean,'--version'],env=env,text=True).strip(),
            source_sha256=sha(source),runs={})
for label, rules in [('direct',''),('length','↓ List.length_take'),
                     ('last','List.dropLast_eq_take'),('late','↓ List.length_take, List.dropLast_eq_take')]:
    mod = base.replace(arg, f'<;> simp [{rules}]\n'.encode()) if rules else base
    if label=='late':
        assert sha(mod)=='b8b48ee6b64c7d99ca0dbe9b425be19a1555cfd9d65029f4a4ee3b913ff71aec'
    with tempfile.TemporaryDirectory(prefix='late-') as tmp:
        env['LEAN_PATH']=tmp
        (Path(tmp)/'DirectSlices.lean').write_bytes(mod)
        def run(*args,src=b''):
            p=subprocess.run([lean,'-j1',*args],cwd=tmp,env=env,input=src,capture_output=True,timeout=90)
            return p.returncode,(p.stdout+p.stderr).decode()
        assert run('-DwarningAsError=true','-o','DirectSlices.olean','DirectSlices.lean')==(0,'')
        code,log=run('--stdin',src=source)
        errors=[int(x) for x in re.findall(r'^<stdin>:(\d+):\d+: error:',log,re.M)]
        plain=[int(x) for x in re.findall(r'^<stdin>:(\d+):\d+: error: unsolved goals$',log,re.M)]
        loops=[int(x) for x in re.findall(r'^<stdin>:(\d+):\d+: warning: Possibly looping simp theorem:',log,re.M)]
        expanded='List.dropLast_eq_take' in rules
        assert code==1 and plain==([9,13] if expanded else [8,13]),log
        assert loops==([21,23] if expanded else [23]),log
        assert errors==plain+loops and log.count('error: Tactic')==len(loops),log
        assert log.count('maximum recursion depth has been reached')==len(loops),log
        assert 'List.take (l.length - 1) l.reverse = l.tail.reverse' in log
        clean=b''.join(s for n,s in enumerate(source.splitlines(True),1) if n not in errors)
        assert run('-DwarningAsError=true','--stdin',src=clean)==(0,'')
        data['runs'][label]=dict(module_sha256=sha(mod),open_goals=plain,recursion=loops,
                                exit=code,log=log,strict_replay_sha256=sha(clean))
print(json.dumps(data,indent=2,ensure_ascii=False))
