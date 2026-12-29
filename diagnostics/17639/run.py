"""One process per file and per declaration/budget. Linux, Python 3.10+."""
from pathlib import Path
import sys, os, time, tempfile, subprocess, json, hashlib, platform, re
from build import pins, digest
here = Path(__file__).resolve().parent
common = ['-j1','-DElab.async=false','--stdin']
def sha(data): return hashlib.sha256(data).hexdigest()
def loadcpu():
    return {p[0]: list(map(int,p[1:9])) for l in Path('/proc/stat').read_text().splitlines()
        if (p:=l.split()) and p[0].startswith('cpu')}
def utilization(a,b,cpu):
    p=[y-x for x,y in zip(a[cpu],b[cpu])]
    return round(100*(sum(p)-p[3]-p[4])/max(sum(p),1),2)
def row(**args):
    print(json.dumps(args,ensure_ascii=False,separators=(',',':')),flush=True)
def invoke(v,name,source=None,opt=None,fmt=False,iteration=None):
    f = source if isinstance(source,bytes) else (here/(source or name+'.lean')).read_bytes()
    cmd=[str(bins/v),*common]+(['--json'] if fmt else [])
    env=dict(os.environ,LEAN_PATH='',LEAN_NUM_THREADS='1')
    for k in ['LEAN_SYSROOT','LEAN_NAT_MAX_SIZE','TEST_BUDGET','TEST_METADATA','TEST_PROOF','FIELD_CASE']:
        env.pop(k,None)
    if opt: env.update(opt)
    with tempfile.TemporaryFile() as inp, tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        inp.write(f)
        inp.seek(0)
        a=loadcpu()
        t=time.perf_counter_ns()
        proc=subprocess.Popen(cmd,cwd=here,env=env,stdin=inp,stdout=out,stderr=err)
        try:
            while True:
                pid,st,ru=os.wait4(proc.pid,os.WNOHANG)
                if pid: break
                if time.perf_counter_ns()-t>90000000000:
                    proc.kill()
                    proc.wait()
                    raise TimeoutError(name)
                time.sleep(.001)
        finally:
            if 'st' in locals() and pid: proc.returncode=os.waitstatus_to_exitcode(st)
        ns=time.perf_counter_ns()-t
        b=loadcpu()
        out.seek(0);err.seek(0)
        x,y=out.read(),err.read()
    row(test=name,variant=v,iteration=iteration,env=opt or {},json=fmt,input=sha(f),
        exit=proc.returncode,stdout=x.decode(),stderr=y.decode(),outHash=sha(x),errHash=sha(y),
        ns=ns,user=ru.ru_utime,system=ru.ru_stime,rssKiB=ru.ru_maxrss,systemBusy=utilization(a,b,'cpu'),
        cpuBusy=utilization(a,b,'cpu'+str(cpu)),involuntary=ru.ru_nivcsw,majorFaults=ru.ru_majflt)
    return proc.returncode,x,y

def probe(v):
    for t in ['Routes','stock/Fields','stock/FirstDifference']:
        rc,x,y=invoke(v,t)
        assert rc==0 and (v.startswith('trace-') or not y), (v,t,rc,x[-500:],y[-200:])
        if v.startswith('trace-'):
            assert len(y.splitlines())==len(x.splitlines())-(t!='Routes')
    if not v.startswith('trace-') and (p:=os.getenv('REPORT_LEAN')):
        rc,x,y=invoke(v,'reporter',Path(p).read_bytes())
        assert rc==0 and not y and len(x.splitlines())==10

def budget(v):
    for case in ['plain','emptyMetadata','direct','localVal','innerLet','beta','betaVia','betaUsingLemma','betaReverse']:
        meta = case in ['plain','emptyMetadata']
        for lim in ['20000','2000000']:
            rc,x,y=invoke(v,'stock/'+('Metadata' if meta else 'Proofs'),opt={
                ('TEST_METADATA' if meta else 'TEST_PROOF'):case,'TEST_BUDGET':lim})
            assert rc==0 and not y and (case+' '+lim+': ').encode() in x,(v,case,lim,x,y)
            if lim=='2000000': assert x.endswith(b': accepted\n')

def upstream():
    for name in ['kernel1','kernel2','etaStructIssue','etaStructProofIrrelIssue','etaStructMajor',
                 'isDefEqProjIssue','isDefEqProjInstWithMVar','cbv_dep_proj','cbv_stacked_proj',
                 'kernelCheapBeta','kernelDefEqCache','kernelBinderSharing','kernelAppSpine','kernelHeartbeatsPerDecl']:
        f=src/'tests/elab'/(name+'.lean')
        if f.is_file(): yield 'elab/'+name,f.read_bytes(),{},False
    for name in ['Prod','List/Zip']:
        yield 'Init/'+name,(src/'src/Init/Data'/(name+'.lean')).read_bytes(),{},False

def controls(vs,with_upstream):
    tests=[(n,None,{},False) for n in ['Smoke','Reject','stock/Basics','stock/Plain','stock/Separate','formal/Selection']]
    tests.extend([('NegativeKernel',None,{'FIELD_CASE':k},False) for k in ['ok','index','value']])
    tests.extend([(n,None,{},True) for n in ['Smoke','Reject']])
    if with_upstream: tests.extend(upstream())
    for n,f,o,j in tests:
        ref=None
        for v in vs:
            res=invoke(v,n,f,o,j)
            if ref is None: ref=res
            assert res==ref,(v,n,o,j,res[0],res[1][-500:])
        expected=1 if n in ['Reject','stock/Plain','stock/Separate'] or o.get('FIELD_CASE','ok')!='ok' else 0
        assert ref[0]==expected,(n,o,ref[0],ref[1][-500:])
def bench(vs,rounds):
    tests=[('KernelTime',None),('Smoke',None),('Batch',batch())]
    tests.extend((n,f) for n,f,_,_ in upstream() if n.startswith('Init/'))
    for n,f in tests:
        ref=None
        for i in range(-1,rounds):
            order=vs if i<0 else vs[i%len(vs):]+vs[:i%len(vs)]
            if i>=0 and (i//len(vs))%2: order=order[::-1]
            for v in order:
                res=invoke(v,n,f,iteration=i)
                assert res[0]==0 and not res[2],(n,res)
                if n!='KernelTime':
                    if ref is None: ref=res
                    assert res==ref
def extra(v):
    for t in ['Body','Matrix','Pattern','kernelProjectionRetry']:
        rc,x,y=invoke(v,t)
        assert not y
        if t=='kernelProjectionRetry' and v in ['lean','base','report']:
            assert rc==1 and b'expensive projected comparisons: 6/8' in x
        else:
            assert rc==0,(v,t,x[-500:])
        if t=='Matrix':
            assert x.splitlines()==[b'checked 2560 equal and 2560 unequal',b'carrier 0 0 true',
                b'carrier 0 1 false',b'carrier 1 0 false',b'carrier 1 1 true']
def count(v):
    tests=[('Smoke',None),('Batch',batch()),('Pattern',None)]
    tests.extend((n,f) for n,f,_,_ in upstream() if n.startswith('Init/'))
    for n,f in tests:
        rc,x,y=invoke(v,n,f)
        assert rc==0 and y and all(l.startswith(b'add,') for l in y.splitlines()), (v,n,x[:200],y[:200])
def batch():
    s=(here/'Smoke.lean').read_text().split('theorem direct')[0]
    for i in range(96):
        n=33+i
        s+=f'theorem eq{i} : (emit {n+1}).code = ((fun x : Ticket => x) (emit {n})).code := rfl\n'
    return (s+'#print axioms eq95\n').encode()
if __name__=='__main__':
    mode,tag,folder,tree,cp,*vs=sys.argv[1:]
    bins=Path(folder).resolve()
    src=Path(tree).resolve()
    cpu=int(cp)
    os.sched_setaffinity(0,{cpu})
    assert vs and __debug__
    for v in vs:
        ver=subprocess.check_output([bins/v,'--version'],text=True).strip()
        assert pins[tag][0] in ver
        row(variant=v,sha=digest(bins/v),version=ver,cpu=cpu,args=common,mode=mode,platform=platform.platform(),
            py=platform.python_version(),load=os.getloadavg())
    if mode=='controls': controls(vs,True)
    elif mode=='local': controls(vs,False)
    elif mode=='bench': bench(vs,6)
    else:
        for v in vs: {'probe':probe,'budget':budget,'extra':extra,'count':count}[mode](v)
    row(finished=mode,variants=vs)
