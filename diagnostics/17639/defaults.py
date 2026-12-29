"""Run small files with normal Lean command-line defaults. No stock build needed."""
from pathlib import Path
from hashlib import sha256
import json, os, subprocess, sys
here=Path(__file__).resolve().parent
if not __debug__ or len(sys.argv)<2:
    sys.exit('usage: python3 -B defaults.py /absolute/path/to/lean [other-binary ...]')
env=dict(os.environ)
for key in ('LEAN_PATH','LEAN_NUM_THREADS','LEAN_SYSROOT','LEAN_NAT_MAX_SIZE'):
    env.pop(key,None)

for name in ('Mini','Smoke','Reject','formal/Selection','formal/FieldSubst'):
    ref=None
    file=name+'.lean'
    h=sha256((here/file).read_bytes()).hexdigest()
    for arg in sys.argv[1:]:
        exe=Path(arg).resolve()
        ver=subprocess.check_output([exe,'--version'],text=True,env=env).strip()
        p=subprocess.run([exe,file],env=env,cwd=here,capture_output=True,timeout=180)
        line=dict(version=ver,binary=exe.name,file=file,sha256=h,exit=p.returncode,
                  stdout=p.stdout.decode(),stderr=p.stderr.decode())
        print(json.dumps(line,ensure_ascii=False),flush=True)
        assert p.returncode==int(name=='Reject') and p.stderr==b''
        if name=='Mini':
            fields=dict(l.split(': ') for l in line['stdout'].splitlines())
            assert list(fields)==['bare','tag','args']
            if exe.name in ('lean','base'):
                assert int(fields['bare'])<100 and int(fields['tag'])>100000 and int(fields['args'])>30000
            continue
        if name=='formal/Selection': assert p.stdout.count(b'does not depend on any axioms')==8
        if name=='formal/FieldSubst':
            assert len(p.stdout.splitlines())==4 and all(s.endswith((
                b'[propext]',b'[propext, Classical.choice]',b'does not depend on any axioms'))
                for s in p.stdout.splitlines())
        if name=='Reject': assert '⊢ n = 8' in line['stdout'] and 'continues' in line['stdout']
        if ref is None: ref=(p.stdout,p.stderr,p.returncode)
        assert ref==(p.stdout,p.stderr,p.returncode)
print(json.dumps(dict(finished='defaults')))
