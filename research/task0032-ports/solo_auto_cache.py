"""Small immutable RX checkpoint after all 12 old checks finish successfully.

No executable serialization. Bind exact masks and all remaining timing inputs
to a reviewed digest. Downstream experiments cannot update the checkpoint.
"""
from hashlib import sha256
import json
from pathlib import Path
import platform
import subprocess
import tempfile
import zlib

import networkx
import solo_auto_build as builds
import solo_auto_paths as paths

SOURCE = '1b16d0320fe91624862b47eaf07987b5c74c0f00'
OBSERVER = '0e71ea8a15103c89ce9c47b9260db9541e0947a2'
ARCHIVE = 'c439f282cf8f7e8fe5c877e8691affd7e42268896bce2f65d9e1f152efee4b61'
CASES = {(n,t,f) for n in ('broad','recent') for t in (74,84) for f in (1,1450,2531)}
EXPECTED = '3d1f0507c3aadaca6e7280d0d6b61e92e28348f55d2e678eca5a3a069a013693'
LIMIT = 16 << 20


def encode(value):
    return json.dumps(value, separators=(',',':'), sort_keys=True, allow_nan=False).encode()


def pack(case):
    name,tx,first,pairs,table,adjusted,short,fresh,rows,prices,costs,inside,gap,pending = case
    pcs = {pc for pc,p in pairs}
    foreground = {p for pc,p in pairs}
    def subset(mapping, keys):
        return {k:v for k,v in mapping.items() if k in keys}
    assert all(v and not v & ~paths.chain.COMMON for v in pairs.values())
    masks = [(pc,p,hex(bits)) for (pc,p),bits in sorted(pairs.items())]
    return (name,tx,first,masks,subset(table,foreground),subset(adjusted,foreground),
            short,fresh,subset(rows,pcs),prices,subset(costs,pcs),subset(inside,pcs),gap,pending)


def serialize(cases, split):
    assert set(cases) == CASES
    return encode(([cases[k] for k in sorted(cases)],{k:sorted(v) for k,v in split.items()}))


def restore(raw):
    if sha256(raw).hexdigest() != EXPECTED:
        raise ValueError('unreviewed TX checkpoint')
    def thaw(x):
        if isinstance(x,list):
            return tuple(map(thaw,x))
        if isinstance(x,dict):
            return {int(k):thaw(v) for k,v in x.items()}
        return x
    values, split = thaw(json.loads(raw))
    result = {}
    for case in values:
        key = case[:3]
        pairs = {(pc,p):int(bits,16) for pc,p,bits in case[3]}
        result[key] = (*key,pairs,*case[4:])
    assert set(result) == CASES
    return result,split


def inputs(root,observer,archive):
    def checkout(folder,expected):
        def git(*args):
            return subprocess.check_output(['git',*args],cwd=folder,text=True).strip()
        builds.require(git('rev-parse','HEAD') == expected, 'wrong checkout')
        builds.require(not git('status','--porcelain','--untracked-files=all','--','tools','Repetier'),
                       'modified source or observer')
        return expected
    info = builds.inspect(archive).info
    builds.require(info['archiveSha256'] == ARCHIVE and info['sha'] == SOURCE, 'expected Arduino #2995')
    directory = Path(__file__).resolve().parent
    dependencies = {}
    for p in directory.glob('*.py'):
        if not p.name.startswith('solo_auto_') or p.name in ('solo_auto_build.py','solo_auto_paths.py',
                                                            'solo_auto_cache.py'):
            dependencies[p.name] = sha256(p.read_bytes()).hexdigest()
    return dict(schema=1, python=platform.python_version(), networkx=networkx.__version__,
                source=checkout(root,SOURCE), observer=checkout(observer,OBSERVER),
                inputs=info, scripts=builds.fingerprint(dependencies), checkpoint=EXPECTED)


def atomic(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as out:
        out.write(data)
    Path(out.name).replace(path)


def load(path):
    if path.stat().st_size > LIMIT:
        raise ValueError('oversized checkpoint')
    stream = zlib.decompressobj()
    raw = stream.decompress(path.read_bytes(), LIMIT)
    if not stream.eof or stream.unused_data or stream.unconsumed_tail:
        raise ValueError('invalid checkpoint')
    return restore(raw)


def prepare(root, observer, archive, directory, *, refresh=False):
    if not __debug__:
        raise RuntimeError('enabled assertions required')
    binding = inputs(root,observer,archive)
    key = builds.fingerprint(binding)
    path = directory / (key + '.rx')
    if not refresh and path.exists():
        cases, split = load(path)
        return cases, split, binding, True
    cases, profiles = {}, []
    def save(*case):
        assert case[:3] not in cases
        cases[case[:3]] = pack(case)
    with builds.track_reads(archive) as reads:
        paths.run(root,observer,archive,observe=profiles.append,follow=save)
    split, = profiles
    assert len(reads) == 210 and binding == inputs(root,observer,archive)
    raw = serialize(cases,split)
    print('RX_CHECKPOINT', len(raw),sha256(raw).hexdigest(),flush=True)
    result = restore(raw)
    atomic(path,zlib.compress(raw))
    return *result,binding,False
