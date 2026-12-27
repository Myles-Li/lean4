#!/usr/bin/env python3
"""Recount the recorded comparisons without installing Lean or using the network."""
# SPDX-License-Identifier: MIT
import csv,hashlib,json,re,subprocess,sys
from pathlib import Path
from xml.etree.ElementTree import parse

ROOT=Path(__file__).resolve().parent
E=ROOT/'evidence'
M=E/'main'
def insist(test,detail):
    if not test:
        raise ValueError(detail)
def read(path):
    return path.read_text(encoding='utf-8')
def j(path):
    return json.loads(read(path))
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def offline(folder,*cmd):
    subprocess.run([sys.executable,'-B',*cmd],cwd=E/folder,check=True)
def build_checks():
    targets={}
    public=set()
    for variant,src,lines in [
        ('stock','5daa6e5f7f48d7e9a37428b846419406ff0fa1dd4eeb8d30251f2974689fa297',([9,13],[9,12,13,14,15,16,19])),
        ('suffix','f6cca70a5a82fb0cd7fadd66b8d7483188fc6944e09f092e2798233356e2bdaf',([],[12,13,14,15,16])),
        ('narrow','c4a0e80c9ac7e8cb91e33a740a1441e22fbd09d09a6c3d1b22d307a8db9fa75d',([16],[]))]:
        d=M/variant
        records=read(d/'version.txt')
        insist(src+'  ../../../src/Init/Data/Array/Lemmas.lean' in records,variant+' source')
        obj=re.search(r'^([0-9a-f]{64})  lib/lean/Init/Data/Array/Lemmas.olean$',records,re.M)[1]
        public.add(obj)
        tests=parse(d/'results.xml').getroot()
        targets[variant]={t.get('name') for t in tests.iter('testcase') if t.get('status')=='run'}
        insist(tests.get('tests')=='52' and tests.get('failures')=='0' and len(targets[variant])==52 and
               read(d/'exit.txt').strip()=='0',variant+' CTest')
        log=read(d/('narrow-rebuild.log' if variant=='narrow' else variant+'.log'))
        insist('Build completed successfully' in log and 'Built target stage1' in log and
               ('Built Init.Data.ByteArray.Basic ' if variant=='narrow' else 'Built Init.Data.Array.Lemmas ') in log,variant)
        proof=read(E/'proof'/(variant+'.txt'))
        insist(obj in proof and "'Slice12299.accepted' depends on axioms: [propext]" in proof and
               "'Slice12299.fused' depends on axioms: [propext]" in proof and
               proof.count('$ leanchecker --silent --from-export')==2 and
               proof.rstrip().endswith('PASS'),variant+' proof')
        models=read(E/'proof'/(variant+'-models.txt'))
        insist(obj in models and '$ leanchecker --silent --from-export models.ndjson' in models and
               models.rstrip().endswith('PASS'),variant+' models')
        for name in ['SliceProof','SliceFusion']:
            insist(sha(E/'proof'/(name+'.lean')) in proof,name)
        checks=j(M/(variant+'-forms')/'new-tests.json')
        for (key,patch),expected in zip([('suffix',ROOT/'compat/suffix.patch'),('narrow',E/'fix/array-slices.patch')],lines):
            row=checks[key]
            insist(sha(patch)==row['patch'] and row['exit']==int(bool(row['failed'])),key)
            insist(expected is None or row['failed']==expected,(variant,key,row['failed']))
            insist(row['failed']==list(map(int,re.findall(r'^<stdin>:(\d+):\d+: error:',row['log'],re.M))),key)
        print(variant,'stage1, proof and 52 existing tests OK. New-test errors by line:',
              checks['suffix']['failed'],checks['narrow']['failed'])
    insist(len(public)==3 and targets['stock']==targets['suffix']==targets['narrow'],'different test sets or same module')
    x=M/'narrow-unadapted'
    data=j(x/'edits.json')
    insist('Built Init.Data.Array.Lemmas ' in read(x/'narrow.log') and 'error: Init/Data/ByteArray/Basic.lean:187:76:' in read(x/'narrow.log'),'missing initial failure')
    insist(len(data['rows'])==9 and data['array']==obj,'ablation')
    for name,r in data['rows'].items():
        ok=name in ['onlyTake','allOff','dropBound']
        insist(r['exit']==int(not ok) and (r['log']=='' if ok else
               'List.drop (a.data.size + b.data.size) a.data.toList = []' in r['log']),name)
    insist(data['rows']['dropBound']['input'] in read(M/'narrow/narrow-recover.log'),'migration')
    print('ByteArray original failed, all eight rule subsets checked, local repair succeeded.')

def cases():
    sys.path.insert(0,str(E/'generator'))
    from cases import manifest,named
    G=E/'generator'
    insist(manifest()==j(G/'freeze.json'),'generator changed')
    for split,total in [('dev',72),('held',80),('extra',36)]:
        if split=='extra':
            from extra.family import build
            claims={n:c.group for n,(c,_) in build().items()}
        else:
            claims={n:c.group for n,c in named(split).items()}
        true={n for n,g in claims.items() if not g.startswith('shape') and g!='negative'}
        false={n for n,g in claims.items() if g=='negative'}
        insist((len(true),len(false))==(total,4),split)
        print(split,'correct equations, gains, losses, false equations rejected, short and old shape where applicable')
        for v in ['stock','suffix','narrow','staged','direct']:
            path=G/('extra/'+v+'.json' if split=='extra' else split+'-'+v+'.json')
            d=j(path)
            r=d.get('tactic',d)
            if 'module_sha256' in d:
                mod=ROOT/'compat/DirectSlices.lean' if v=='direct' else E/'fix/staged/ArraySlice.lean'
                insist(d['module_sha256']==sha(mod),path)
            if 'ordinary' in d:
                o=d['ordinary']
                insist(o['identical_statuses'] and o['identical_diagnostics'] and o['statuses']==stock_rows,path)
            states=r['statuses']
            expected=set(claims) if v in ('stock','suffix','narrow') else true|false
            insist(r['replay']['exit']==0 and r['attempts']['exit']==1 and expected==set(states),path)
            insist(set(r['replay']['axioms'])<={'propext','Quot.sound','Classical.choice'},path)
            passed={n for n,s in states.items() if s=='closed'}
            insist(not (passed & false),path)
            now=passed & true
            counts={'dev':[26,27,45,54,72], 'held':[31,31,45,57,80],'extra':[4,10,32,34,36]}
            idx=['stock','suffix','narrow','staged','direct'].index(v)
            insist(counts[split][idx]==len(now),(path,len(now)))
            if v=='stock':
                stock=now
                stock_rows=states
                source=r['attempts']['input_sha256']
            if v in ('stock','suffix','narrow'):
                insist(source==r['attempts']['input_sha256'],path)
            if 'lost' in r:
                insist(sorted(stock-now)==r['lost'] and sorted(now-stock)==r['gained'],path)
            if split=='held' and v=='narrow':
                insist(len(now-stock)==22 and len(stock-now)==8,'held gains and regressions')
            shape=[sum(n in passed for n,g in claims.items() if g==group) for group in ['shape_drop','shape_old']]
            if split!='extra' and idx<3:
                insist(shape==([0,8] if v=='stock' else [8,0]),path)
            print(v, f'{len(now)}/{total}',len(now-stock),len(stock-now),'4/4',shape if len(states)>total+4 else '')

def forms():
    for version,expect in [('march-orig',113),('march-pr',15),('stock-forms',113),('suffix-forms',113),('narrow-forms',34)]:
        folder=M/version
        baseline=M/('march-orig' if version.startswith('march') else 'stock-forms')
        data=j(folder/'legacy.json')
        rows=data['rows']
        insist(data['input_sha256']==sha(folder/'legacy.lean')==sha(baseline/'legacy.lean'),version)
        lines=read(folder/'legacy.lean').splitlines()
        failed=[json.loads(l)['pos']['line'] for l in read(folder/'legacy.jsonl').splitlines()]
        insist(len(failed)==len(set(failed)),version)
        insist(len(rows)==113 and len(lines)==117 and data['exit']==int(bool(failed)),version)
        for i,(row,case) in enumerate(zip(rows,j(baseline/'forms.json'),strict=True),5):
            family,name,expr,_,rhs=case
            insist(lines[i-1]==f'example : {expr} = ({rhs}) := by simp',version)
            insist(row==dict(name=name,family=family,passed=i not in failed),row)
        insist(113-len(failed)==expect and f'checked {expect} positive claims' in read(folder/'check.log'),version)
        print(version,expect,'of 113 existing right sides')
    for label in ('both','both-batteries'):
        d=j(M/'stock-forms'/(label+'.json'))
        insist(d['batteries']==(label=='both-batteries') and len(d['runs'])==10,label)
        imports='import Batteries\n' if d['batteries'] else 'import Init\n'
        src=imports+read(ROOT/'compat/SliceClient.lean')
        legacy=read(M/'stock-forms/legacy.lean').removeprefix('import Init\n')
        joined=src+'\n'+legacy.replace('by simp\n','by close_slice\n')
        for k,val in [('choice',src),('choice_old',joined)]:
            insist(hashlib.sha256(val.encode()).hexdigest()==d['runs'][k]['input'],k)
        for k,row in d['runs'].items():
            if k=='combined' and d['batteries']:
                insist(row['exit']==1 and row['unreachable_fallback']==row['log'].count('this tactic is never executed')==113,label)
            else:
                insist(row['exit']==0 and not row['log'],(label,k))
    from itertools import product
    chains={''.join(word) for n in range(2,6) for word in product('DT',repeat=n)}
    for v,n in zip(['nightly-report','prbase','pr12703','stock','suffix','narrow'],[1,1,62,1,2,62],strict=True):
        trial=j(E/'baseline'/(v+'.json'))['runs']['default']
        insist(trial['success_only']['exit']==0 and trial['passed']['chains']==n,v)
        if v in ('stock','suffix','narrow'):
            old=j(E/'baseline'/(v+'-legacy.json'))['runs']['default']
            insist(old['success_only']['exit']==0 and
                   (set(trial['failures']) & chains)==(set() if v=='narrow' else chains) and
                   set(old['failures'])==(chains if v=='narrow' else set()),v+' paired chains')
        print(v,'development probes',trial['passed'])
    for label,totals in [('suffix',(18,2,1)),('narrow',(13,10,4))]:
        probes=j(E/'fix'/(label+'-10a199ed.json'))['installed']
        insist(tuple(len(probes[k]) for k in ['passed','lost','gained'])==totals and
               len(set(probes['passed'])|set(probes['failed']))==25 and
               probes['positive_replay']['exit_code']==0,label+' adversarial probes')

def downstream():
    versions=('stock','suffix','narrow')
    original=None
    for v in versions:
        base=E/'downstream'
        rows=j(base/(v+'.json'))['files']
        inputs=[(r['file'],r['sha256']) for r in rows if r['role'] in ('holdout','control','holdout_dep','development','original')]
        if original is None:
            original=inputs
        insist(inputs==original and len(inputs)==11,v+' differing downstream inputs')
        strict=j(base/(v+'-vive-strict.json'))['files']
        passed=[r for r in rows if r['role']=='holdout' and not r['exit']]
        extra=j(base/(v+'-vive-warning.json'))['files']
        check=[r for r in extra if r['role']=='holdout_strict' and r['file'].endswith('/Cursor.lean')]
        insist(sum(r['role']=='holdout' for r in rows)==4 and len(passed)==len(check)==1,v)
        insist(passed[0]['file']==check[0]['file'] and passed[0]['sha256']==check[0]['sha256'] and
               passed[0]['warnings']==check[0]['errors']==(3 if v=='narrow' else 0) and
               check[0]['exit']==int(v=='narrow'),v+' Cursor diagnostics')
        explicit=[r for r in extra if r['role']=='strict' and r['file'].endswith('Explicit.lean')]
        insist(len(explicit)==3 and all(r['exit']==0 for r in explicit),v+' explicit migrations')
        print(v,'Vive original target',passed[0]['file'],'strict errors',check[0]['errors'])
        counts={'stock':[4,4,0,4,4],'suffix':[4,4,4,4,4],'narrow':[1,1,4,1,2]}
        for mode,expected in zip(['Old','Compact','Short','Import','Use'],counts[v],strict=True):
            group=[r for r in strict if r['role']=='strict' and r['file'].endswith(mode+'.lean')]
            insist(len(group)==4 and sum(r['exit']==0 for r in group)==expected,(v,mode))
            print(mode,sum(r['exit']==0 for r in group),'/4',end='  ')
        print()

def followups():
    base=E/'downstream'
    for tag,n,changed in [('vive',7,0),('vive-port',7,0),('vive-strict',25,6)]:
        a,b=[j(base/(v+'-'+tag+'.json'))['files'] for v in ('prbase','pr')]
        assert len(a)==len(b)==n
        for x,y in zip(a,b,strict=True):
            insist(all(x[k]==y[k] for k in ('file','role','sha256','args')),tag+' unequal clients')
        insist(sum(x!=y for x,y in zip(a,b,strict=True))==changed,tag+' differences')
        if tag=='vive':
            good=[x for x in a if x['role']=='holdout' and not x['exit']]
            insist(len(good)==1 and good[0]['file'].endswith('/Cursor.lean') and
                   not good[0]['warnings'],'original March targets')
        if tag=='vive-port':
            insist(all(not x['exit'] for x in a),'ported March targets')
        print('March',tag,changed,'changed records of',n)
    report=j(E/'generator/late/report.json')
    variants=j(E/'fix/late-10a199ed.json')
    insist(variants['source_sha256']==sha(E/'fix/Late.lean') and
           report['compile']['exit']==0 and
           report['module_sha256']==variants['runs']['late']['module_sha256'],'late variant')
    for k,test in variants['runs'].items():
        extra=k in ('late','last')
        insist(test['open_goals']==([9,13] if extra else [8,13]) and
               test['recursion']==([21,23] if extra else [23]),k+' stress checks')
    for split,n in [('dev',72),('held',80),('extra',36)]:
        row=report[split]
        original=j(E/'generator'/('extra/direct.json' if split=='extra' else split+'-direct.json'))['tactic']
        for key,rc in [('attempts',1),('replay',0)]:
            insist(row[key]['exit']==rc and row[key]['input_sha256']==original[key]['input_sha256'],split)
        insist(row['closed']==row['true']==n and row['controls']==4 and not row['false_closed']
               and not row['lost'] and not row['gained'],split+' post hoc results')
    print('Post hoc comparison checked with three batches and four rule variants.')

def costs():
    C=E/'cost'
    sys.path.insert(0,str(C))
    import measure
    meta=j(C/'probe.json')
    digests=meta['array_lemmas_olean_sha256']
    insist(meta['inputs_sha256']['probe']==measure.sha(measure.probe_source(measure.DEPTHS)),'changed probe source')
    rows=list(csv.DictReader(read(C/'probe.csv').splitlines()))
    pairs={(r['variant'],r['case']):r for r in rows}
    insist(len(rows)==len(pairs)==153,'missing probe')
    for v,label,nodes,distinct,hb in [('stock','stock',2490329,161,2690712),
            ('post','suffix',2490329,161,2691586),('patched','narrow',251,64,48132)]:
        insist(digests[v]+'  lib/lean/Init/Data/Array/Lemmas.olean' in read(M/label/'version.txt'),v)
        for name,_ in measure.cases(measure.DEPTHS):
            row=pairs[v,name]
            insist(row['stable']=='true' and int(row['heartbeats_raw'])>0,(name,v))
            if name.startswith('drop_'):
                d=int(name.split('_')[1])
                short=v=='patched' or (v=='post' and d==1)
                insist(int(row['output_tree'])==(16*d-5 if short else 38*2**d-39),(name,v))
        row=pairs[v,'drop_16']
        insist((int(row['output_tree']),int(row['output_dag']),int(row['heartbeats_raw']))==
               (nodes,distinct,hb),v+' depth 16')
    print('153 single-call observations checked.')
    wall=j(C/'wall.json')
    opts=j(C/'optin.json')
    insist(wall['array_lemmas_olean_sha256']==digests and
           opts['array_lemmas_olean_sha256']==digests['stock'],'timed libraries')
    insist((wall['count'],opts['count'],wall['rounds'],opts['rounds'])==(80,48,6,6),'timing batches')
    insist(len(opts['runs'])==77 and len(opts['import_runs'])==20,'opt-in processes')
    insist(opts['module_sha256']==sha(E/'fix/staged/ArraySlice.lean') and
           opts['direct_sha256']==sha(ROOT/'compat/DirectSlices.lean'),'timed tactic source')
    offline('cost','summarize.py','wall.csv','--sensitivity')
    offline('cost','optin.py','summary','--json','optin.json')

def main():
    if not __debug__:raise SystemExit('Run without optimization')
    build_checks()
    cases()
    forms()
    downstream()
    followups()
    offline('generator','audit_cases.py')
    offline('generator/late','check.py')
    offline('history','audit_migration.py')
    offline('history','audit_batteries.py')
    offline('review','pr_summary.py')
    costs()
    print('Recorded comparisons checked. Recompile to verify behavior.')
if __name__=='__main__':
    main()
