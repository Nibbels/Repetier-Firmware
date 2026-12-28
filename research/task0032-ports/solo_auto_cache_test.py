"""Exercise the actual pinned checkpoint. Use the same four inputs as the driver."""
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch
import zlib

import solo_auto_cache as cache


def reject(path, data):
    cache.atomic(path, data)
    try:
        cache.load(path)
    except (ValueError, zlib.error):
        return
    raise AssertionError('accepted changed checkpoint')


def run(root, observer, archive, directory):
    args = root, observer, archive, directory
    cases, split, info, _ = cache.prepare(*args)
    assert len(split) == 87
    assert len(cases['broad',84,1][3]) == 380
    key = cache.builds.fingerprint(info)
    checkpoint = directory / (key + '.rx')
    with patch.object(cache.paths, 'run', side_effect=AssertionError('unexpected recomputation')):
        assert cache.prepare(*args) == (cases, split, info, True)
    def serialize():
        return cache.serialize({k:cache.pack(v) for k,v in cases.items()}, split)
    raw = serialize()
    assert zlib.decompress(checkpoint.read_bytes()) == raw
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / (key + '.rx')
        body = checkpoint.read_bytes()
        for bad in [b'', body[:-1], body+b'_', body+body, zlib.compress(raw+b' '),
                    zlib.compress(b'0'*(cache.LIMIT+1)), bytes(cache.LIMIT+1)]:
            reject(path,bad)
        pairs = cases['broad',84,1][3]
        k = max(pairs,key=lambda k:pairs[k].bit_count())
        pairs[k] &= pairs[k]-1
        reject(path,zlib.compress(serialize()))
        with patch.object(cache.paths, 'run', side_effect=AssertionError('silent cache rebuild')):
            try:
                cache.prepare(root, observer, archive, Path(tmp))
            except ValueError as exc:
                assert 'unreviewed' in str(exc)
            else:
                raise AssertionError('accepted corrupt phase mask')
    for key in info:
        assert cache.builds.fingerprint(info | {key:None}) != cache.builds.fingerprint(info)
    try:
        cache.inputs(observer,root,archive)
    except ValueError as exc:
        assert 'wrong checkout' in str(exc)
    else:
        raise AssertionError('accepted swapped checkouts')
    print('RX_CACHE_OK', len(cases), len(split), len(raw), len(body), 'releaseProof=False')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)!=5:
        raise SystemExit(__doc__)
    run(*(Path(s).resolve() for s in sys.argv[1:]))
