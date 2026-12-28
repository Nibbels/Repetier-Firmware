"""Recompute #2995 Timer1 pair sets before applying them to unchanged images.

Run with checkout 1b16d032, observer 0e71ea8a, #2995 ZIP, and a new local
JSON path. No trace input, and no dependency on a previously cached table.
"""
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch

import solo_tx_return_window as window

rearm = window.joint.previous.rearm


def collect(source,observer,archive,out):
    old_verify,old_corridor = window.verify,rearm.corridor
    pairs,distances = {},[]

    def corridor(*args):
        sites,offsets = old_corridor(*args)
        distances.append(sorted(offsets.items()))
        return sites,offsets

    def verify(*args):
        tx,initial = args[2:4]
        assert tx not in pairs and len(initial) == {84:511,74:460}[tx]
        before = window.chain.check
        early = {}
        def observe(*params,**kwargs):
            result = before(*params,**kwargs)
            assert result.keys().isdisjoint(early)
            early.update(result)
            return result
        with patch.object(window.chain,'check',observe):
            old_verify(*args)
        assert len(early) == 30 and early.keys() <= initial.keys()
        pairs[tx] = dict(initial=sorted(initial),early=sorted(early))

    with patch.object(window,'verify',verify),patch.object(rearm,'corridor',corridor):
        window.run(source,observer,archive)
    assert distances and all(values == distances[0] for values in distances)
    assert len(distances[0]) == 19 and pairs.keys() == {74,84}
    data = dict(offsets=distances[0],pairs=pairs,limits=window.TICKS)
    payload = (json.dumps(data,sort_keys=True,separators=(',',':'))+'\n').encode()
    with out.open('xb') as f:
        f.write(payload)
    print('ORIGIN_SETS',sha256(payload).hexdigest(),'releaseProof=False')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 5:
        raise SystemExit(__doc__)
    collect(*(Path(x).resolve() for x in sys.argv[1:]))
