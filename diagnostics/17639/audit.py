"""Offline audit for the recorded experiments. Python 3.10+, no Lean required."""
from pathlib import Path
from collections import defaultdict
from hashlib import sha256
from statistics import median
from itertools import permutations
import json, sys, re, argparse, subprocess, tempfile

home=Path(__file__).resolve().parent
pins={'stable':'6be762c4573d467cf3159beda61a8e74cc269a36','night':'06736177e9d43ae9f1e5669e3cafe737ab182569'}
main='lean base report retry select focus'.split()
multi='base retry focus'.split()
cases='plain emptyMetadata direct localVal innerLet beta betaVia betaUsingLemma betaReverse'.split()
timeouts={'emptyMetadata','localVal','innerLet','beta','betaReverse'}
shape={'Routes':119,'stock/Fields':90,'stock/FirstDifference':72}
def digest(b): return sha256(b).hexdigest()
def key(r): return r['test'],tuple(sorted(r['env'].items())),r['json'],r['iteration']
def outcome(r): return r['exit'],r['stdout'],r['stderr']
def verify_streams(r):
    assert r['outHash']==digest(r['stdout'].encode()) and r['errHash']==digest(r['stderr'].encode())
    assert r['ns']>0 and r['rssKiB']>0
def src_digest(n,tree):
    if n=='reporter': return '785789d1441718128c7d30768e3fc8eff670dbfd231b414ee0aa3f834a32bf18'
    if n.startswith(('Init/','elab/')):
        if not tree: return None
        f=('src/Init/Data/'+n[5:] if n.startswith('Init/') else 'tests/'+n)+'.lean'
        return digest((tree/f).read_bytes())
    if n=='Batch':
        a=(home/'Smoke.lean').read_bytes().split(b'theorem direct')[0]
        for i in range(96):
            a+=('theorem eq%d : (emit %d).code = ((fun x : Ticket => x) (emit %d)).code := rfl\n'%(i,i+34,i+33)).encode()
        return digest(a+b'#print axioms eq95\n')
    return digest((home/(n+'.lean')).read_bytes())
def load(tag,tree):
    raw='\n'.join(p.read_text() for p in (home/'logs').glob('build-'+tag+'*.log'))
    hashes=dict(re.findall(r'^([a-z.\-]+) ([a-f0-9]{64})$',raw,re.M))
    assert 'source '+pins[tag]+' '+hashes['base.cpp'] in raw
    if tree:
        original=(tree/'src/kernel/type_checker.cpp').read_bytes()
        assert digest(original)==hashes['base.cpp']
        for v in ('retry','select','focus'):
            with tempfile.TemporaryDirectory() as d:
                f=Path(d)/'src/kernel/type_checker.cpp'
                f.parent.mkdir(parents=True)
                f.write_bytes(original)
                subprocess.run(['git','-c','core.autocrlf=false','-c','core.eol=lf','apply',
                                str(home/'patches'/tag/(v+'.patch'))],cwd=d,check=True)
                assert digest(f.read_bytes())==hashes[v+'.cpp']
    data=defaultdict(lambda:defaultdict(dict))
    sources={}
    runs=0
    for file in sorted((home/'logs').glob('*-'+tag+'*.jsonl')):
        rows=[json.loads(s) for s in file.read_text().splitlines()]
        last=rows.pop()
        mode=last['finished']
        assert mode==file.name.split('-')[0]
        vs=last['variants']
        for v in vs:
            h=rows.pop(0)
            assert h['mode']==mode and h['variant']==v and h['cpu']==6
            assert h['args']==['-j1','-DElab.async=false','--stdin'] and pins[tag] in h['version']
            assert hashes.setdefault(v,h['sha'])==h['sha']
        assert set(r['variant'] for r in rows)==set(vs)
        if mode=='bench':
            assert vs==multi
            for name in {r['test'] for r in rows}:
                block=[r for r in rows if r['test']==name]
                assert [r['iteration'] for r in block]==[i for i in range(-1,6) for _ in vs]
                orders=[tuple(r['variant'] for r in block[j:j+3]) for j in range(3,21,3)]
                assert set(orders)==set(permutations(vs))
        for r in rows:
            v=r['variant']
            runs+=1
            n=r['test']
            if n not in sources: sources[n]=src_digest(n,tree) or r['input']
            assert r['input']==sources[n],(file,n,v)
            verify_streams(r)
            k=key(r)
            g=data[mode][v]
            if k in g:
                assert tag=='stable' and mode=='controls' and outcome(g[k])==outcome(r)
            g[k]=r
    assert set(data)=={'probe','budget','controls','bench','count','extra'}
    for mode in ('budget','controls','extra'): assert set(data[mode])==set(main)
    assert set(data['count'])=={'count-'+v for v in multi}
    assert all(len(g)==5 for g in data['count'].values())
    return data,runs

def controls(data,tag):
    ctrl=data['controls']
    assert set(ctrl)==set(main)
    ref=ctrl['lean']
    assert len(ref)==(22 if tag=='stable' else 27),list(ref)
    for (n,e,j,i),r in ref.items():
        assert i is None and not r['stderr']
        status=n in ['stock/Plain','stock/Separate','Reject'] or dict(e).get('FIELD_CASE','ok')!='ok'
        assert r['exit']==int(status)
        if n=='stock/Separate':
            assert 'kernel accepted the existing proof at depth 512' in r['stdout']
            assert 'begin Meta.isDefEq at depth 512' in r['stdout'] and 'maximum recursion depth' in r['stdout']
        if n=='NegativeKernel' and status: assert 'declaration type mismatch' in r['stdout']
        if n in ['Reject','Smoke']:
            assert '⊢' in r['stdout'] and 'does not depend on any axioms' in r['stdout']
            if j: assert all(isinstance(json.loads(s),dict) for s in r['stdout'].splitlines())
    for v in main:
        assert {k:outcome(r) for k,r in ctrl[v].items()}=={k:outcome(r) for k,r in ref.items()}
        g=data['budget'][v]
        assert len(g)==18
        for case in cases:
            for lim in ('20000','2000000'):
                meta=case in ('plain','emptyMetadata')
                env=(('TEST_BUDGET',lim),('TEST_METADATA' if meta else 'TEST_PROOF',case))
                k=('stock/Metadata' if meta else 'stock/Proofs',env,False,None)
                r=g[k]
                expected='deterministic timeout' if v in main[:3] and case in timeouts and lim=='20000' else 'accepted'
                assert r['exit']==0 and not r['stderr'] and r['stdout'].endswith(f'{case} {lim}: {expected}\n')
                if lim=='2000000': assert outcome(r)==outcome(data['budget']['lean'][k])
        g=data['extra'][v]
        assert len(g)==4
        for r in g.values():
            fail=r['test']=='kernelProjectionRetry' and v in main[:3]
            assert r['exit']==int(fail) and not r['stderr']
            if fail: assert 'expensive projected comparisons: 6/8' in r['stdout']
            if r['test']=='Matrix':
                assert r['stdout'].splitlines()==['checked 2560 equal and 2560 unequal']+[
                    f'carrier {a} {b} {str(a==b).lower()}' for a in range(2) for b in range(2)]
    return len(ref)

def compare(data,tag,old):
    p=data['probe']
    assert set(p)==set(main+['asym','early','eager','trace-base','trace-select','trace-retry'])
    values=defaultdict(dict)
    traces={}
    for v,g in p.items():
        traced=v.startswith('trace-')
        assert len(g)==(3 if traced else 4)
        for k,r in g.items():
            assert r['exit']==0
            n=k[0]
            if n=='reporter':
                assert not traced
                x=r['stdout'].splitlines()
                assert len(x)==10
                for z in x:
                    i,f,b=z.split()
                    values[v][int(i),f,'reporter']=int(b)
                continue
            lines=[l.split(',') for l in r['stdout'].splitlines() if l[0].isdigit()]
            assert len(lines)==shape[n]
            assert [l.rsplit(',',1)[0] for l in r['stdout'].splitlines()]==[
                l.rsplit(',',1)[0] for l in p['lean'][k]['stdout'].splitlines()]
            keys=[]
            for pos,*params,h in lines:
                q=(int(pos),*params)
                keys.append(q)
                assert q not in values[v]
                values[v][q]=int(h)
            if traced:
                assert r['stdout']==p[v[6:]][k]['stdout']
                counters=r['stderr'].splitlines()
                assert len(counters)==len(keys)
                for q,c in zip(keys,counters):
                    typ,*nums=c.split(',')
                    assert typ=='route' and len(nums)==15
                    traces[v,q]=list(map(int,nums))
            else: assert not r['stderr']
    assert values['base']==values['lean']
    original=values['lean']
    if old:
        prior=(old/('stable.txt' if tag=='stable' else 'nightly.txt')).read_text()
        saved=[l.split(',') for l in prior.splitlines() if re.match(r'^\d+,[a-zA-Z]+,.*(?:proj|accessor),\d+$',l)]
        assert len(saved)==162 and all(original[(int(i),*key)]==int(n) for i,*key,n in saved)
    for v in main:
        for r in data['extra'][v].values():
            n=r['test']
            if n in ['Body','Pattern']:
                for line in r['stdout'].splitlines():
                    if line[0].isdigit():
                        i,f,h=line.split(',')
                        values[v][int(i),f,n]=int(h)
    for mode in ['proj','accessor']:
        for name in ['inside','outside','literal']:
            series=[original[i,name,'mdata',mode] for i in [0,1,8,32,64,128]]
            assert all(a<b for a,b in zip(series,series[1:]))
        assert original[128,'mdata',mode]>1000*original[128,'direct',mode]
        assert values['retry'][128,'mdata',mode]<200
    assert original[1024,'local','reporter']>900000
    for v in ['report','retry']: assert values[v][1024,'local','reporter']<100
    def route(v,name): return values[v][128,name,'true']
    def trace(n): return traces['trace-base',(128,n,'true')]
    assert trace('oneTag')[1]==2 and trace('oneTag')[2]>.99*route('base','oneTag')
    assert trace('oneTag')[14]>.95*trace('oneTag')[2]
    assert trace('direct')[1]==1 and trace('arg')[1]==1 and trace('arg')[8]>.99*route('base','arg')
    assert trace('argBoth')[1]==2 and min(trace('argBoth')[12],trace('argBoth')[14])>30000
    assert trace('applied')[0]==0
    assert route('retry','arg')==route('base','arg') and route('focus','arg')<50
    assert route('retry','oneTag')<50 and route('report','oneTag')>100000
    assert route('asym','oneLet')<100 and route('asym','twoLet')>100000
    assert route('early','discardTag')>100*route('base','discardTag')
    assert route('eager','spin')>50*route('base','spin')
    assert values['select'][96,'bare','Body']>10*values['base'][96,'bare','Body']
    return values,traces

def table(cols,rows):
    print('| '+' | '.join(cols)+' |')
    print('|'+'---|'*len(cols))
    for row in rows:
        assert len(row)==len(cols)
        print('| '+' | '.join(map(str,row))+' |')
    print()
def interval(a,prec=2):
    return f'{median(a):.{prec}f} [{min(a):.{prec}f}, {max(a):.{prec}f}]'
def bench(data):
    g=data['bench']
    assert set(g)==set(multi) and all(len(x)==35 for x in g.values())
    procs=[]
    loops=[]
    measured=[]
    for n in ('KernelTime','Smoke','Batch','Init/Prod','Init/List/Zip'):
        for v in multi:
            a=[]
            b=defaultdict(list)
            for i in range(-1,6):
                x=g[v][n,(),False,i]
                assert x['exit']==0 and not x['stderr']
                if n!='KernelTime':
                    assert outcome(x)==outcome(g['base'][n,(),False,0])
                else:
                    for line in x['stdout'].splitlines():
                        label,repeat,ns=line.split(',')
                        assert int(ns)>0 and int(repeat)=={'local':16,'mdata':16,'arg':32}.get(label,3000)
                        if i>=0: b[label].append(int(ns)/int(repeat)/1000)
                if i>=0:
                    a.append(x)
                    measured.append(x)
            procs.append([n,v,interval([r['ns']/1e6 for r in a]),interval([r['user']*1000 for r in a]),
                interval([r['system']*1000 for r in a]),interval([r['rssKiB']/1024 for r in a],1)])
            if n=='KernelTime':
                assert len(b)==6 and all(len(z)==6 for z in b.values())
                loops.append([v,*[interval(b[k],3) for k in ['same','direct','spin','local','mdata','arg']]])
    print('### End-to-end samples\n')
    table(['Input','Binary','Wall ms','User ms','System ms','Peak RSS MiB'],procs)
    print('Across the 90 measured processes, guest CPU utilization was',
        interval([r['systemBusy'] for r in measured],1),'percent. Major faults totaled',
        str(sum(r['majorFaults'] for r in measured))+'. Involuntary context switches per process were',
        interval([r['involuntary'] for r in measured],1)+'.\n')
    print('### Timed comparisons in microseconds per call, including the loop\n')
    table(['Binary','Same','Direct','Spin','Local','Metadata','Argument'],loops)
    print('### Separate counters around checked additions\n')
    out=[]
    for n in ['Smoke','Batch','Pattern','Init/Prod','Init/List/Zip']:
        for v in multi:
            r=data['count']['count-'+v][n,(),False,None]
            assert r['exit']==0
            obs=[]
            for line in r['stderr'].splitlines():
                label,*vals=line.split(',')
                assert label=='add' and len(vals)==6
                obs.append(list(map(int,vals)))
            assert obs
            sums=list(map(sum,zip(*obs)))
            if n=='Batch':
                assert sums[4]==(0 if v=='base' else 96)
                assert sums[2]==(96 if v=='base' else 0)
            out.append([n,v,len(obs),*sums])
    table(['Input','Binary','Adds','Raw HB','Entries','Whole','Projected','Retries','Focus'],out)

def report(tag,args):
    data,runs=load(tag,getattr(args,tag))
    nc=controls(data,tag)
    x,t=compare(data,tag,args.snapshot)
    print('## '+tag+'\n')
    print('Checked',runs,'process records including repeats,',nc,'distinct controls per main binary,',
          '18 budget runs per main binary and 281 comparisons per probe variant.\n')
    keys=[(1024,'local','reporter'),(128,'direct','accessor'),(128,'mdata','accessor'),
          (128,'mdata','proj'),(128,'beta','accessor'),(128,'two','accessor')]
    keys+=[(128,n,'true') for n in ('direct','oneLet','twoLet','oneTag','mixed','prodLet','arg',
          'argTag','argBoth','keyArg','abbrev','spin','discardTag','nested','applied','dependent')]
    keys+=[(128,n,'false') for n in ('wrong','dependentWrong','otherField')]
    keys+=[(128,c,f,'accessor') for c in ['inside','outside','literal'] for f in ['direct','mdata']]
    keys+=[(96,'bare','Body'),(128,'both','Pattern'),(128,'tag','Pattern')]
    vs='lean report asym early eager select retry focus'.split()
    table(['Case',*vs],[[' '.join(map(str,k)),*[x[v].get(k,'—') for v in vs]] for k in keys])
    for v in ['retry','focus']:
        dif=[x[v][k]-b for k,b in x['lean'].items() if k[-1] not in ('Body','Pattern','reporter')]
        assert len(dif)==281
        print(v+' reduced counts in',sum(e<0 for e in dif),'cases, tied in',dif.count(0),
              'and increased counts in',sum(e>0 for e in dif),'with a maximum increase of',str(max(dif))+'.\n')
    print('### First projection region at size 128 in Routes\n')
    trace=[]
    for n in ['direct','oneTag','twoLet','arg','argBoth','nested','applied']:
        k=(128,n,'true')
        z=t['trace-base',k]
        trace.append([n,x['base'][k],*z[:3],z[8],z[12],z[14]])
    table(['Case','Total HB','Entries','Path','Whole HB','Step args','Whole args','Whole app'],trace)
    bench(data)

if __name__=='__main__':
    if not __debug__: sys.exit('Run without -O')
    p=argparse.ArgumentParser()
    for arg in ('snapshot','stable','night'): p.add_argument('--'+arg,type=Path)
    p.add_argument('--only',choices=['stable','night'])
    args=p.parse_args()
    print('# Recomputed measurements\n')
    print('Raw allocation heartbeats unless labeled. A dash marks a case outside a run. The stock binary and the matched base agree on the probe outputs. The timing tables show the median [minimum, maximum] of six measured processes after one warmup for each input and binary. See [Interpretation](Results.md) for definitions and limits.\n')
    for tag in ([args.only] if args.only else pins): report(tag,args)
    print('All checks passed.')
