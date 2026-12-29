"""Optional. Prepare the two reporter controls locally, without redistributing them."""
from pathlib import Path
import json, hashlib, urllib.request, sys
dst=Path(sys.argv[1])
dst.mkdir(exist_ok=True,parents=True)
url='https://api.github.com/repos/leanprover/lean4/issues/17639'
issue=json.load(urllib.request.urlopen(url))
assert issue['user']['login']=='tamuratak'
body=issue['body'].replace('\r\n','\n')
pins={'Report.lean':'785789d1441718128c7d30768e3fc8eff670dbfd231b414ee0aa3f834a32bf18',
      'report.diff':'bc2a02c104d29af6831cec3bff94f85e37291c4c4777ae788782b057d9ddd881'}
for label,marker,index in [('Report.lean','lean',2),('report.diff','diff',1)]:
    data=body.split(chr(96)*3+marker+'\n')[index].split('\n'+chr(96)*3)[0]
    f=dst/label
    payload=(data+'\n').encode()
    if hashlib.sha256(payload).hexdigest()!=pins[label]:
        raise SystemExit('Issue body changed. Inspect the diff manually before continuing.')
    f.write_bytes(payload)
    print(label,hashlib.sha256(f.read_bytes()).hexdigest())
