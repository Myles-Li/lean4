"""Recheck the unmodified ByteArray module and several one-line edits."""
# SPDX-License-Identifier: MIT
import json,hashlib,os,subprocess,sys
from pathlib import Path
base=Path(sys.argv[1]).resolve()
stage=base/'main/build/release/stage1'
imports=stage/'lib/lean'
setup=stage/'lib/temp/Init/Data/ByteArray/Basic.setup.json'
source=(base/'source/src/Init/Data/ByteArray/Basic.lean').read_text()
digest=lambda val:hashlib.sha256(val).hexdigest()
assert digest(source.encode())=='7c8048465b3dd312245f03c8b021b7fd57df419fe9a477d7e5dd9ba5820dd139'
assert json.loads(setup.read_text())['name']=='Init.Data.ByteArray.Basic'
env=dict(os.environ,LEAN_PATH=str(imports),LEAN_NUM_THREADS='1')
env.pop('LEAN_SYSROOT',None)
env.pop('LEAN_WORKER_PATH',None)
exe=base/'latest/bin/lean'
data=dict(compiler=subprocess.check_output([exe,'--githash'],text=True).strip(),
          array=digest((imports/'Init/Data/Array/Lemmas.olean').read_bytes()),rows={})
for name,extra in [('original',''),('noDrop','- Array.toList_drop_eq_drop'),
                   ('noTake','- Array.toList_take_extract'),
                   ('noTrim','- Array.take_size_sub_drop_toList'),
                   ('onlyTake','- Array.toList_drop_eq_drop, - Array.take_size_sub_drop_toList'),
                   ('onlyTrim','- Array.toList_drop_eq_drop, - Array.toList_take_extract'),
                   ('onlyDrop','- Array.toList_take_extract, - Array.take_size_sub_drop_toList'),
                   ('allOff','- Array.toList_drop_eq_drop, - Array.toList_take_extract, - Array.take_size_sub_drop_toList'),
                   ('dropBound','List.drop_eq_nil_of_le')]:
    content=source.replace('- Array.append_assoc]', '- Array.append_assoc, '+extra+']') if extra else source
    assert content.count('- Array.append_assoc')==1
    p=subprocess.run([exe,'-j1','-Dinterpreter.prefer_native=false','-Dpp.rawOnError=true',
                      '--setup',setup,'--stdin'],env=env,input=content,text=True,
                      cwd=base/'main/src',capture_output=True,timeout=120)
    assert p.returncode in [0,1] and not p.stderr,p.stderr
    data['rows'][name]=dict(input=digest(content.encode()),exit=p.returncode,log=p.stdout)
print(json.dumps(data,ensure_ascii=False,indent=1))
