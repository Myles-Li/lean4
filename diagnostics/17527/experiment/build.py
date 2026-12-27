"""Build two small drivers from the same Linux Lean distribution. No installation."""
import argparse
import difflib
import hashlib
import os
from pathlib import Path
import shutil
import subprocess

here = Path(__file__).resolve().parent
module = Path('Lean/Elab/SyntheticMVars.lean')
source = Path('src/lean') / module

def patched(src):
    inserts = (here/'Recovery.lean').read_text().split('-- BEGIN PATCH\n')[1].split('-- END PATCH')[0]
    inserts = inserts.replace('\ndef ', '\nprivate def ')
    assert src.count('\nmutual\n') == 1 and src.count("getMVars (mkMVar mvarId')") == 1
    return src.replace('\nmutual\n', '\n'+inserts+'\nmutual\n').replace(
        "getMVars (mkMVar mvarId')", "getRecoveryMVars mvarId'")

def build(root, work, emit):
    if work.exists() and any(work.iterdir()):
        raise ValueError("pick a fresh build directory for this sysroot")
    env = dict(os.environ, LEAN_NUM_THREADS='1', LEAN_PATH='', TMPDIR=str(work))
    env['PATH'] = str(root/'bin') + os.pathsep + env['PATH']
    def cmd(*args, cwd=work):
        print('+', *args, flush=True)
        subprocess.run(args, cwd=cwd, env=env, check=True)
    work.mkdir(exist_ok=True, parents=True)
    cmd('lean', '--version')
    src = (root/source).read_text()
    changed = patched(src)
    target = 'src/'+module.as_posix()
    diff = ''.join(difflib.unified_diff(src.splitlines(True), changed.splitlines(True),
                                        'a/'+target, 'b/'+target))
    if emit:
        (here/'recovery.patch').write_text(diff)
    else:
        assert diff == (here/'recovery.patch').read_text(), 'unexpected upstream source or patch'
    shutil.copyfile(here/'Frontend.lean',work/'Frontend.lean')
    cmd('lean','-j1','-c','Frontend.c','Frontend.lean')
    cmd('leanc','-O3','-c','Frontend.c','-o','Frontend.o')
    for variant, contents in [('stock',src), ('fast',changed)]:
        folder = work/variant
        (folder/module.parent).mkdir(exist_ok=True,parents=True)
        (folder/module).write_text(contents)
        cmd('lean','-j1','-c','handler.c','-o',module.with_suffix('.olean'),module,cwd=folder)
        cmd('leanc','-O3','-DLEAN_EXPORTING','-c','handler.c','-o','handler.o',cwd=folder)
        cmd('leanc','-rdynamic','-Wl,--threads=1','../Frontend.o','handler.o','-o','driver',cwd=folder)
        # Lean resolves a top-level package in a single path entry. Use this
        # variant's matching module data and point to all unchanged siblings.
        for sub in (Path('.'),Path('Lean'),Path('Lean/Elab')):
            for f in (root/'lib/lean'/sub).iterdir():
                p = folder/sub/f.name
                if not p.exists() and not f.name.startswith('SyntheticMVars.'):
                    p.symlink_to(f)
        for f in (module, 'handler.o','driver'):
            with (folder/f).open('rb') as stream:
                h = hashlib.sha256()
                for block in iter(lambda: stream.read(1024*1024), b''):
                    h.update(block)
                print(variant, f, h.hexdigest())

if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('sysroot',type=Path)
    p.add_argument('work',type=Path)
    p.add_argument('--emit',action='store_true',help='regenerate the local review diff')
    args = p.parse_args()
    build(args.sysroot.resolve(),args.work.resolve(),args.emit)
