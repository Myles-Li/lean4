"""Build matching Linux binaries from official release libraries and upstream C++.
The optional 'report' control reads the local copy of the issue's diff, kept outside this package.
"""
from pathlib import Path
import os, subprocess as sp, sys, hashlib, difflib, shutil
here = Path(__file__).resolve().parent
pins = {
    'stable': ('6be762c4573d467cf3159beda61a8e74cc269a36', 'dfbd9c2e6ba49a1471191b9ec752931e97e303588968931bb48a1d787fc071f1'),
    'night': ('06736177e9d43ae9f1e5669e3cafe737ab182569', '4d4a3e7113e00defd0aaabd4e56b31c2103e94a62bec69bc884e39d39b33e427')
}
def digest(p):
    h = hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda: f.read(1<<20), b''):
            h.update(b)
    return h.hexdigest()
def once(s, old, new):
    assert s.count(old)==1, old
    return s.replace(old,new)
def trace(cpp,lib):
    start = 'namespace lean {'
    cpp = once(cpp,start, '#include <cstdio>\n#include "runtime/alloc.h"\n'+start+'\n'+(here/'trace.inc').read_text())
    intro = 'bool type_checker::lazy_delta_proj_reduction(expr & t_n, expr & s_n, name const & sname, nat const & idx) {'
    cpp = once(cpp, intro, intro + '\n    bool first = probe.active && ++probe.projs == 1;')
    start = cpp.index(intro)
    end = cpp.index('\n}',start)
    chunk = cpp[start:end].replace('switch (lazy_delta_reduction_step(t_n, s_n)) {', '''
        if (first) probe.zone = 1;
        auto status = lazy_delta_reduction_step(t_n, s_n);
        if (first) probe.zone = 0;
        switch (status) {''').replace('return is_def_eq_core(*t, *s);','if (first) probe.path = 1;\n                    return is_def_eq_core(*t, *s);').replace(
        'return is_def_eq_core(t_n, s_n);','''if (!first) return is_def_eq_core(t_n, s_n);
            probe.path = 2;
            probe.zone = 2;
            auto h = get_num_heartbeats();
            bool result = is_def_eq_core(t_n, s_n);
            probe.whole = get_num_heartbeats() - h;
            probe.zone = 0;
            return result;''').replace('case reduction_status::DefEqual:   return true;', 'case reduction_status::DefEqual: if (first) probe.path = 3; return true;')
    cpp = cpp[:start]+chunk+cpp[end:]
    for label,n in [('is_def_eq_args(expr t, expr s)',0),('is_def_eq_app(expr const & t, expr const & s)',1)]:
        intro='bool type_checker::'+label+' {'
        cpp=once(cpp,intro,intro+'\n    measure block('+str(n)+');')
    # Bracket only the public isolated comparisons. Declarations are never counted as isolated calls.
    cut=lib.index('lean_kernel_is_def_eq(')
    lib=lib[:cut]+once(lib[cut:lib.index('lean_kernel_whnf(',cut)], '    elab_environment env(obj_env);',
        '''    extern void p_begin();
    extern void p_end();
    struct Guard { Guard() { p_begin(); } ~Guard() { p_end(); } } guard;
    elab_environment env(obj_env);''')+lib[lib.index('lean_kernel_whnf(',cut):]
    return cpp,lib

def change(s,v):
    if v=='base': return s
    head = 'bool type_checker::lazy_delta_proj_reduction(expr & t_n, expr & s_n, name const & sname, nat const & idx) {'
    tail = '            return is_def_eq_core(t_n, s_n);'
    if v=='report':
        # Use the nine inserted lines only, transcribed from the reporter's experiment.
        diff=Path(os.environ['REPORT_DIFF'])
        assert digest(diff)=='bc2a02c104d29af6831cec3bff94f85e37291c4c4777ae788782b057d9ddd881'
        lines=diff.read_text().splitlines()
        add=[l[1:] for l in lines if l.startswith('+') and not l.startswith('+++')]
        assert len(add)==9 and 'name("Prod")' in add[0]
        return once(s,tail,'\n'.join(add)+'\n'+tail)
    if v=='asym':
        # Isolate the asymmetric part of joshlf's unmerged #16974.
        a=s.index('                if (auto t = reduce_proj_core',s.index(head))
        b=s.index('            }\n'+tail,a)
        return s[:a]+'''                auto a = reduce_proj_core(t_n, sname, i);
                auto b = reduce_proj_core(s_n, sname, i);
                if (a && b) return is_def_eq_core(*a, *b);
                if (a || b) return false;
'''+s[b:]
    if v=='eager':
        return once(s,head,head+'''
    t_n = whnf(t_n);
    s_n = whnf(s_n);''')
    if v=='early':
        return once(s,head,head+'''
    t_n = whnf_core(t_n, false, true);
    s_n = whnf_core(s_n, false, true);
    if (quick_is_def_eq(t_n, s_n) == l_true) return true;''')
    if v=='focus':
        target=head+'\n    while (true) {\n'
        return once(change(s,'retry'),target,target+(here/'focus.inc').read_text())
    if v=='retry':
        return once(s,tail,(here/'retry.inc').read_text()+tail)
    if v=='select':
        return once(s,head,head+'\n'+(here/'select.inc').read_text())
    raise ValueError(v)

def tally(cpp, env):
    # No output or atomics in the comparison itself. Count only checked
    # environment::add calls, not arbitrary Kernel.isDefEq probes.
    cpp=once(cpp,'namespace lean {','''namespace lean {
thread_local unsigned observed[5];''')
    env=once(env,'namespace lean {','''#include <cstdio>
#include "runtime/alloc.h"
namespace lean {
extern thread_local unsigned observed[5];
struct observe_add {
    bool on;
    uint64_t h;
    explicit observe_add(bool check) : on(check), h(get_num_heartbeats()) {
        if (on) for (auto & n : observed) n = 0;
    }
    ~observe_add() {
        if (on) std::fprintf(stderr, "add,%llu,%u,%u,%u,%u,%u\\n",
          (unsigned long long)(get_num_heartbeats() - h),
          observed[0], observed[1], observed[2], observed[3], observed[4]);
    }
};''')
    h='environment environment::add(declaration const & d, bool check) const {'
    env=once(env,h,h+'\n    observe_add record(check);')
    h='bool type_checker::lazy_delta_proj_reduction(expr & t_n, expr & s_n, name const & sname, nat const & idx) {'
    cpp=once(cpp,h,h+'\n    ++observed[0];')
    a,b=cpp.index(h),cpp.index('\n}',cpp.index(h))
    chunk=cpp[a:b].replace('return is_def_eq_core(t_n, s_n);','++observed[1]; return is_def_eq_core(t_n, s_n);').replace(
        'return is_def_eq_core(*t, *s);','++observed[2]; return is_def_eq_core(*t, *s);').replace(
        't_n = a;', '++observed[3]; t_n = a;').replace(
        'if (same_field()) return true;', 'if (same_field()) { ++observed[4]; return true; }')
    return cpp[:a]+chunk+cpp[b:],env

def build(tag,root,src,headers,out,variants):
    commit,sha=pins[tag]
    out.mkdir(parents=True,exist_ok=True)
    tc=src/'kernel/type_checker.cpp'
    assert digest(tc)==sha and commit in sp.check_output([root/'bin/lean','--version'],text=True)
    print('source',commit,sha,flush=True)
    os.chdir(out)
    os.environ.update(TMPDIR=str(out),LEAN_PATH='',LEAN_NUM_THREADS='1')
    def run(*av):
        print('+', *av,flush=True)
        sp.run(av,check=True)
    def cc(c,o):
        run(root/'bin/clang','-std=c++20','-nostdinc++','-isystem',headers,'-isystem',root/'include/clang',
            '-I'+str(root/'include'),'-I'+str(src),'-I.','-O3','-DNDEBUG','-DLEAN_USE_GMP','-DLEAN_EXPORTING',
            '-DLEAN_MULTI_THREAD','-DLEAN_BUILD_TYPE="Release"','-fPIC','-ffunction-sections','-fdata-sections','-c',c,'-o',o)
    (out/'githash.h').write_text((src/'githash.h.in').read_text().replace('@GIT_SHA1@',commit))
    run(root/'bin/clang','--version')
    for c in ('shell/lean','util/shell'):
        cc(src/(c+'.cpp'),Path(c).name+'.o')
    s=tc.read_text()
    for v in variants:
        inst = v.startswith('trace-')
        counted = v.startswith('count-')
        key = v[6:] if inst or counted else v
        cpp = change(s,key)
        objs = ['lean.o','shell.o']
        if inst:
            cpp,lib=trace(cpp,(src/'library/elab_environment.cpp').read_text())
            Path('entry.cpp').write_text(lib)
            cc('entry.cpp','entry.o')
            objs+=['entry.o']
        if counted:
            cpp,env=tally(cpp,(src/'kernel/environment.cpp').read_text())
            Path('counts.cpp').write_text(env)
            cc('counts.cpp','counts.o')
            objs+=['counts.o']
        if not inst and not counted and key in ('select','retry','focus'):
            name='src/kernel/type_checker.cpp'
            diff=''.join(difflib.unified_diff(s.splitlines(True),cpp.splitlines(True),'a/'+name,'b/'+name))
            Path(v+'.patch').write_text(diff)
            patch=here/'patches'/tag/(v+'.patch')
            if patch.exists(): assert diff==patch.read_text()
        Path(v+'.cpp').write_text(cpp)
        cc(v+'.cpp',v+'.o')
        run(root/'bin/leanc','-rdynamic','-Wl,--threads=1',*objs,v+'.o','-o',v)
        run(out/v,'--version')
        for f in [v+'.cpp',v+'.o',v]:
            print(f,digest(out/f),flush=True)
if __name__=='__main__':
    tag,root,src,headers,out,*vs=sys.argv[1:]
    assert vs
    build(tag,*(Path(p).resolve() for p in [root,src,headers,out]),vs)
