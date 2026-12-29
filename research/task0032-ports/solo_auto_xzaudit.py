"""Re-use a checked X44 inventory only for exactly the same ordered batch."""
from hashlib import file_digest,sha256
from pathlib import Path
import platform

import networkx
import solo_auto_cache as cache

HERE = Path(__file__).resolve().parent
TARGETS = 'b52beeab9e4cc0e66d4d4679e2f346e68828ebcdd436108692edfc2a13eb77f7'


def digest(path):
    with path.open('rb') as stream:
        return file_digest(stream,'sha256').hexdigest()


def binding(paths,root=HERE):
    # Include older helpers used by the initial 2,256 assignments too.
    scripts = {p.name:digest(p) for p in root.glob('*.py') if not p.name.endswith('_test.py')}
    return dict(schema=1,python=platform.python_version(),implementation=platform.python_implementation(),
                networkx=networkx.__version__,inputs=list(map(digest,paths)),
                scripts=sha256(cache.encode(scripts)).hexdigest())


def check(lines,n):
    if n not in (2,4) or lines!=[
            f'X44_XZ_TARGETS 1641 {TARGETS}',
            'X44_PENDING []',
            f'X44_E_WAIT {n} (((0, 36, 40), 2470), 11) releaseProof=False',
            f'X44_XZ_MATCH {n} controlsPerImage 334 remaining (0, 0) releaseProof=False']:
        raise ValueError('unexpected X44 inventory result')


def run(paths,directory,execute,*,refresh=False,root=HERE):
    """Caller checks archive allowlists. Fresh and reused runs return identical evidence."""
    if not __debug__:
        raise RuntimeError('enabled assertions required')
    inputs = binding(paths,root)
    key = sha256(cache.encode(inputs)).hexdigest()
    path = directory/(key+'.xz.json')
    hit = path.exists() and not refresh
    if hit:
        import json
        if path.stat().st_size>4096:
            raise ValueError('oversized X44 inventory record')
        raw = path.read_bytes()
        lines = json.loads(raw)['result']
    else:
        raw = execute(root/'solo_auto_inventory.py','--pending',*paths)
        lines = raw.decode().splitlines()[-4:]
    check(lines,len(paths))
    record = cache.encode(dict(inputs=inputs,result=lines))
    if inputs!=binding(paths,root):
        raise ValueError('inventory inputs changed during verification')
    if hit:
        if record!=raw:
            raise ValueError('mismatched X44 inventory record')
    else:
        cache.atomic(path,record)
    return lines,key,hit
