#!/usr/bin/env python3
"""Check the frozen RF1000 stall prefix and a freshly bound paired stall.

Supply the joint meter, 2901 joint/stall-RF1000-150.z and one or more
paired stall files. The two open starts below were observed independently
by g1_rx_stall_prefix.py, before the 2901 trial raised Cut (no RETI).
"""
from hashlib import sha256
import json
from pathlib import Path
import sys
import zlib


def controls(stall, doc):
    p = doc['cut']
    def check():
        return stall.check(p, doc['stall'])
    result = check()
    spans = p['irqSpans']
    live = [s for s in spans if s.get('partial')]
    n = stall.reject(check, p, 'irqSpans', spans[:-len(live)])
    n += stall.reject(check, live[0], 'start', live[0]['start'] - 1)
    n += stall.reject(check, live[-1], 'end', live[-1]['end'] + 1)
    n += stall.reject(check, live[-1], 'nested', not live[-1]['nested'])
    n += stall.reject(check, p, 'irqSpans', spans + [live[-1]])
    assert n == 5 and check() == result
    return result


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    meter, legacy, *fresh = map(Path, sys.argv[1:])
    assert fresh
    sys.path.insert(0, str((meter/'tools/task0032').resolve()))
    import g1_progress_stall as stall
    data = legacy.read_bytes()
    assert sha256(data).hexdigest() == 'c5d14f5f842c95089b6567502d9ae82b2e33c5d9d6c1f3a09f00e677386d17cb'
    old = json.loads(zlib.decompress(data))
    assert old['sha'] == '2a9faa7748b776846e344bdc8363e7fd20c6e409'
    p = old['cut']
    assert p['clock'] == 4829405 and p['foreground'][-1][-1] == 4827593
    p['irqSpans'].extend([
        dict(vector=17, start=4827593, end=p['clock'], nested=False, partial=True),
        dict(vector=22, start=4829252, end=p['clock'], nested=True, partial=True)])
    assert controls(stall, old)['deadline'] == 4828672
    from zipfile import ZipFile
    with ZipFile(meter.parent/'build-paired.zip') as archive:
        meta = json.loads(archive.read('summary.json'))
        assert meta['sha'] == stall.SHA and not meta['failures']
    for path in fresh:
        doc = json.loads(zlib.decompress(path.read_bytes()))
        board, feed = doc['board'], doc['feed']
        result = stall.verify(path, board, feed, meta['targets'][board]['elf_sha256'])
        assert result['cut'] == controls(stall, doc)
        print(board, feed, result['cut']['pinLow'] - result['cut']['deadline'],
              'cycles past deadline, rejected 7+5')
