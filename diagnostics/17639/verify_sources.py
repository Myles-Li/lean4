"""Optional source-level cross-check. No compiling or modifying an upstream checkout."""
from pathlib import Path
from hashlib import sha256
import tempfile, subprocess, re, os, sys
import build
here=Path(__file__).resolve().parent
if not __debug__ or len(sys.argv)!=5:
    sys.exit('usage: python3 -B verify_sources.py STABLE_TREE NIGHT_TREE MASTER_TYPE_CHECKER_CPP REPORT_DIFF')
def hashText(s): return sha256(s.encode()).hexdigest()
def method(t,n):
    a=t.index('type_checker::'+n+'(')
    a=t.rindex('\n',0,a)+1
    return t[a:t.index('\n}',a)+2]
os.environ['REPORT_DIFF']=str(Path(sys.argv[4]).resolve())
versions={}
for tag,arg in zip(('stable','night'),sys.argv[1:3]):
    src=Path(arg)/'src'
    tc=src/'kernel/type_checker.cpp'
    s=tc.read_text()
    versions[tag]=s
    assert hashText(s)==build.pins[tag][1]
    raw='\n'.join(p.read_text() for p in (here/'logs').glob('build-'+tag+'*.log'))
    expected=dict(re.findall(r'^([\w-]+)\.cpp ([0-9a-f]{64})$',raw,re.M))
    assert len(expected)==14
    for name,sha in sorted(expected.items()):
        t=build.change(s,name.split('-')[-1])
        if name.startswith('trace-'): t,_=build.trace(t,(src/'library/elab_environment.cpp').read_text())
        if name.startswith('count-'): t,_=build.tally(t,(src/'kernel/environment.cpp').read_text())
        assert hashText(t)==sha,(tag,name)
    print(tag,build.pins[tag][0],len(expected),'generated checker units match the recorded SHA256 values')
master=Path(sys.argv[3]).read_text()
assert hashText(master)=='de617f7c5442b8e462066c0ebeff6fb48a2c993d19a4af8c7aebc15614d58e06'
print('master 59ff962f3afae4d1db1993e2fab02d43a2f5c349 source only')
for name in ('lazy_delta_proj_reduction','lazy_delta_reduction_step','reduce_proj_core','is_def_eq_args','is_def_eq_app'):
    versions['master']=master
    hs=[hashText(method(s,name)) for s in versions.values()]
    print(name,'stable == night',hs[0]==hs[1],'night == master',hs[1]==hs[2],hs[-1])
    if name.startswith('lazy_delta'): assert hs[1]==hs[2]
with tempfile.TemporaryDirectory() as d:
    f=Path(d)/'src/kernel/type_checker.cpp'
    f.parent.mkdir(parents=True)
    for v in ('retry','focus','select'):
        f.write_bytes(master.encode())
        subprocess.run(['git','-c','core.autocrlf=false','-c','core.eol=lf','apply',
                        str(here/'patches/night'/(v+'.patch'))],cwd=d,check=True)
        assert f.read_text()==build.change(master,v)
        print('applies to master source',v)
print('PASS')
