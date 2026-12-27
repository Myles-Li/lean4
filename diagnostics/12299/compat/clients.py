"""Run both opt-in modules together in a fresh directory. Optionally import all of Batteries."""
# SPDX-License-Identifier: MIT
import argparse,hashlib,json,os,re,subprocess,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[1]
ap=argparse.ArgumentParser(description=__doc__)
ap.add_argument('lean',type=Path)
ap.add_argument('legacy',type=Path)
ap.add_argument('--batteries',type=Path,help='directory containing Batteries.olean')
a=ap.parse_args()
lean=a.lean.resolve(strict=True)
env=dict(os.environ,LEAN_NUM_THREADS='1')
for k in ('LEAN_SYSROOT','LEAN_PATH','LEAN_WORKER_PATH'):
    env.pop(k,None)
sha=lambda val:hashlib.sha256(val).hexdigest()
report=dict(lean=subprocess.check_output([lean,'--version'],text=True,env=env).strip(),
            batteries=bool(a.batteries),runs={})
old=a.legacy.read_text()
assert old.count(':= by simp\n')==113
imports=('import Batteries\n' if a.batteries else 'import Init\n')
with tempfile.TemporaryDirectory(prefix='both-') as tmp:
    env['LEAN_PATH']=tmp
    if a.batteries:
        b=a.batteries.resolve(strict=True)
        report['batteries_root']=sha((b/'Batteries.olean').read_bytes())
        env['LEAN_PATH']+=':'+str(b)
    def run(label,src,build=False):
        flags=['--stdin']
        if build:
            (Path(tmp)/(label+'.lean')).write_bytes(src)
            flags=['-o',label+'.olean',label+'.lean']
        p=subprocess.run([lean,'-j1','-DwarningAsError=true','-DmaxErrors=200',*flags],cwd=tmp,env=env,
                         input=b'' if build else src,capture_output=True,timeout=420)
        log=(p.stdout+p.stderr).decode().replace(tmp,'WORK')
        report['runs'][label]=dict(input=sha(src),exit=p.returncode,log=log)
        if label=='combined' and a.batteries:
            locations=re.findall(r'^<stdin>:(\d+):\d+: error: this tactic is never executed$',log,re.M)
            assert p.returncode==1 and log.count('error:')==len(locations)==113 and len(set(locations))==113,(len(locations),log[-950:])
            report['runs'][label]['unreachable_fallback']=len(locations)
        elif p.returncode!=0 or log:raise ValueError((label,log[:1200]))
    for mod,src in [('ArraySlice',root/'evidence/fix/staged/ArraySlice.lean'),
                    ('DirectSlices',root/'compat/DirectSlices.lean')]:
        run(mod,src.read_bytes(),True)
    run('examples',imports.encode()+(root/'compat/TryBoth.lean').read_bytes())
    baseline=old.replace('import Init\n',imports)
    run('old',baseline.encode())
    opened=old.replace('import Init\n',imports+'import ArraySlice\nimport DirectSlices\nopen scoped ArraySlice DirectSlices\n')
    run('after',opened.encode())
    run('project',opened.replace('by simp\n','by simp_via_list\n').encode())
    run('staged',opened.replace('by simp\n','by simp_array_slices\n').encode())
    run('combined',opened.replace('by simp\n','by first | simp_array_slices | simp_via_list\n').encode())
    choice=(root/'compat/SliceClient.lean').read_text(encoding='utf-8')
    run('choice',(imports+choice).encode())
    run('choice_old',(imports+choice+'\n'+old.removeprefix('import Init\n').replace('by simp\n','by close_slice\n')).encode())
print(json.dumps(report,ensure_ascii=False,indent=1))
