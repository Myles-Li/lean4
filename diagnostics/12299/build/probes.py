"""Run the test file in each patch against an isolated Lean installation."""
from pathlib import Path
import hashlib, json, os, re, subprocess, sys

pkg = Path(__file__).resolve().parents[1]
lean = str(Path(sys.argv[1]).resolve(strict=True))
env = dict(os.environ, LEAN_NUM_THREADS='1')
for key in ('LEAN_PATH','LEAN_SYSROOT','LEAN_WORKER_PATH'):
    env.pop(key,None)
def sha(data): return hashlib.sha256(data).hexdigest()
def run(text):
    return subprocess.run([lean,'-j1','-DwarningAsError=true','--stdin'],
                          input=text,env=env,capture_output=True,timeout=120)
def check(path):
    data = path.read_bytes()
    files=data.decode().split('diff --git ')
    assert len(files)==3 and files[2].startswith('a/tests/elab/')
    marker = re.search(r'^@@ -0,0 \+1,(\d+) @@\n',files[2],re.M)
    lines = files[2][marker.end():].splitlines(True)
    assert len(lines)==int(marker[1]) and all(l.startswith('+') for l in lines)
    test=''.join(l[1:] for l in lines).encode()
    p=run(test)
    log=p.stdout.decode()
    errors=[int(line) for line in re.findall(r'^<stdin>:(\d+):\d+: error: ',log,re.M)]
    if (p.stderr or p.returncode != int(bool(errors)) or 'warning:' in log
            or any(word in log for word in ('timeout','maxRecDepth','unknown identifier','unknown constant'))):
        raise ValueError((log,p.stderr))
    return dict(patch=sha(data),test=sha(test),failed=errors,exit=p.returncode,log=log)

print(json.dumps(dict(lean=subprocess.check_output([lean,'--version'],env=env,text=True).strip(),
                      suffix=check(pkg/'compat/suffix.patch'),
                      narrow=check(pkg/'evidence/fix/array-slices.patch')),
                 ensure_ascii=False,indent=2))
