"""Prepare the reporter input locally. No GitHub credentials are needed."""
from pathlib import Path
import sys
import json
import hashlib
import urllib.request

from cases import HERE, data
from replay import both


def put(name, source):
    p = HERE / name
    if p.exists() and p.read_text() != source:
        raise ValueError(f'{p} already exists with different content')
    if not p.exists():
        p.write_bytes(source.encode())


def prepare():
    path = HERE / 'Original.lean'
    if not path.is_file():
        if len(sys.argv) == 2:
            source = Path(sys.argv[1]).read_text()
        else:
            url = 'https://api.github.com/repos/leanprover/lean4/issues/11540'
            with urllib.request.urlopen(url, timeout=30) as stream:
                body = json.load(stream)['body'].replace('\r\n', '\n')
            source = body.split('```lean\n', 1)[1].split('```', 1)[0]
        if hashlib.sha256(source.encode()).hexdigest() != '579fe43fa3895180d6a68e46f19bdd4cba4dde7d35fd522e470c6ffb167d3463':
            raise ValueError('Issue input does not match the recorded digest')
        put(path.name, source)
    put('Full.lean', data()[2])
    put('Both.lean', both())
    put('Workaround.lean', both().replace('set_option autoImplicit',
        'termination_by structural n\n\nset_option autoImplicit'))
    put('Direct.lean', data()[3])


if __name__ == '__main__':
    prepare()
