"""Build three native frontends without modifying the Lean distribution."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess as sp
import sys

HERE = Path(__file__).resolve().parent
MODULE = Path('Lean/Meta/Tactic/FunInd.lean')
STOCK_SHA = 'bf4a855955766b2aadf2708344f079cab94a822e64b6cc014198bfdbdaa08370'
CHANGED = {
    'minimal': 'a93a4878226b5d4a194758ec72cbb300d0c06cdf8e6df59624027b2d08c07711',
    'extended': 'a4c02b1ee2d11114edb25382c7bff8634eec52236256a5bc8d28c1a221369058',
}
VARIANTS = ('stock', 'minimal', 'extended')


def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def environment(root, work):
    return dict(os.environ, LEAN_NUM_THREADS='1', LEAN_PATH='', TMPDIR=str(work),
                PATH=str(root / 'bin') + os.pathsep + os.environ['PATH'])


def build(root, work):
    work.mkdir(parents=True)
    env = environment(root, work)

    def run(*args, cwd=work):
        print('+', *args, flush=True)
        sp.run(args, cwd=cwd, env=env, check=True)

    run('lean', '--version')
    src = root / 'src/lean' / MODULE
    if sha(src) != STOCK_SHA:
        raise ValueError("Use a pinned toolchain with the matching FunInd.lean")
    shutil.copyfile(HERE / 'Frontend.lean', work / 'Frontend.lean')
    run('lean', '-j1', '-c', 'Frontend.c', 'Frontend.lean')
    run('leanc', '-O2', '-c', 'Frontend.c', '-o', 'Frontend.o')

    for name in VARIANTS:
        folder = work / name
        (folder / 'src' / MODULE.parent).mkdir(parents=True)
        shutil.copyfile(src, folder / 'src' / MODULE)
        if name != 'stock':
            run('git', 'apply', '--whitespace=error', HERE / (name + '.patch'), cwd=folder)
        if sha(folder / 'src' / MODULE) != CHANGED.get(name, STOCK_SHA):
            raise ValueError(f'{name}: unexpected source after patching')
        base = folder / 'src'
        run('lean', '-j1', '-c', '../FunInd.c', '-o', MODULE.with_suffix('.olean'), MODULE, cwd=base)
        run('leanc', '-O2', '-DLEAN_EXPORTING', '-c', 'FunInd.c', '-o', 'FunInd.o', cwd=folder)
        run('leanc', '-rdynamic', '-Wl,--threads=1', '../Frontend.o', 'FunInd.o',
            '-o', 'driver', cwd=folder)
        # Lean picks the first directory containing the package. Supply every
        # unchanged sibling there, keeping only our own FunInd module data.
        for sub in MODULE.parents:
            for sibling in (root / 'lib/lean' / sub).iterdir():
                dest = base / sub / sibling.name
                if not dest.exists() and not sibling.name.startswith('FunInd.'):
                    dest.symlink_to(sibling)
        for f in (Path('src') / MODULE, Path('FunInd.o'), Path('driver')):
            print(name, f, sha(folder / f), flush=True)


if __name__ == '__main__':
    build(*(Path(p).resolve() for p in sys.argv[1:]))
