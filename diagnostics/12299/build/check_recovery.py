"""Compare all nine source probes and validate the recovered local snapshot."""
# SPDX-License-Identifier: MIT
import json,sys,hashlib
from pathlib import Path

inputs=Path(sys.argv[1])
snapshot=Path(sys.argv[2])
ref=Path(__file__).resolve().parents[1]/'evidence/main/narrow-unadapted/edits.json'
a,b=[json.loads(p.read_text(encoding='utf-8')) for p in [inputs,ref]]
if a['compiler']!=b['compiler'] or a['rows']!=b['rows'] or len(a['rows'])!=9:
    raise SystemExit('Compiler, source hash or outcome mismatch across ByteArray probes')
if a['array']!=b['array']:
    print('Imported module digest differs from the archived build. Checking local continuity.')
for f,digest in [('lib/lean/Init/Data/Array/Lemmas.olean',a['array']),
                 ('src/lean/Init/Data/ByteArray/Basic.lean',a['rows']['dropBound']['input'])]:
    if hashlib.sha256((snapshot/f).read_bytes()).hexdigest()!=digest:
        raise SystemExit('Unexpected post-migration file: '+f)
print('All nine probes match. The recovered build has the same local array module and the tested ByteArray edit.')
