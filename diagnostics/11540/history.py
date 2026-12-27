"""Replay the same definition on old toolchains, before the tactic existed."""
import sys
from pathlib import Path
import subprocess as sp
import os
import hashlib

root = Path(sys.argv[1]).resolve()
here = Path(__file__).resolve().parent
env = dict(os.environ, LEAN_PATH='', LEAN_NUM_THREADS='1')
tool = str(root / 'bin/lean')
version = sp.check_output([tool, '--version'], env=env, text=True)
print(version, end='')
issue = (here / 'Original.lean').read_text()
definitions = issue.split('private theorem')[0]
for option in ('', 'termination_by structural n', 'termination_by structural xs => xs'):
    source = definitions + option + '\nset_option pp.fieldNotation false\n#print ConArgs.toList\n#check ConArgs.toList.induct\n'
    print('---', option or 'automatic', hashlib.sha256(source.encode()).hexdigest())
    p = sp.run([tool, '-j1', '--stdin'], input=source, capture_output=True, env=env, text=True)
    print(p.stdout + p.stderr, end='')
    print('exit', p.returncode)
    if p.returncode not in (0, 1) or ('error:' in p.stdout) != bool(p.returncode):
        raise RuntimeError('unexpected status')
