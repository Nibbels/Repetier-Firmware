"""X44 #3001/#1437. Admission-clipped work on nominal X, with or without E."""
from heapq import heappop, heappush
from itertools import count
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx

from . import revised_credit as rc, revised

RISE, STORE, REMAIN = 0x2d5f8, 0x2d450, 0x2d938
PRIMARY = {
    0x2d248: 0x2d24a,  # no nominal Z
    0x2d354: 0x2d356,  # X axis active
    0x2d62a: 0x2d62e,  # X primary
    0x2d35e: 0x2d360,  # no Y
    0x2d79c: 0x2d79e,  # no Z
    0x2db94: 0x2db98,  # XY enters slowed Z compensation
}
POSITIVE = {0x2d436: 0x2d43a, 0x2d460: 0x2d464, 0x2d482: 0x2d486}


def floors(g, start, ins, irq, masked, positive):
    """Minimum for each E class and entry into the interior or end branch."""
    gates = dict(rc.CHECKS) | PRIMARY
    del gates[0x2dc28]  # Split the E-axis flag instead of forcing it on.
    if positive:
        gates.update(POSITIVE)
    assert gates.items() <= {(u[0],v[0]) for u,v in g.edges}
    assert [ins[x][1] for x in (RISE, STORE, REMAIN)] == ['sbi','sts','brlt']
    first, = (u for u in g if u[0] == rc.OPEN)
    end, = (u for u in g if not g[u])
    assert end in masked and first not in masked and ins[end[0]][1] == 'reti'
    assert all(u[0] != RISE for u in nx.descendants(nx.restricted_view(g, [first], []), start))

    def cost(u, v, _=None):
        w, op, args = ins[u[0]]
        after = u[0]+w
        if op.startswith('br'):
            assert v[0] in (after, irq['target'](args))
            return 1 if v[0] == after else 2
        if op in irq['SKIP']:
            assert v[0] in (after, after+ins[after][0])
            return 1+(v[0]-after)//2
        return irq['cost'](op)

    prefix = nx.shortest_path_length(g,start,first,weight=cost)
    assert prefix == 118
    # Mode -1 before E test, then 0 inactive, 1 active, 2 booked.
    # Stage 0 before X, 1 after X, 2 after decrement, 3 last, 4 interior.
    heap, done, result = [], set(), {}
    unique = count()
    heappush(heap,(prefix,next(unique),first,False,-1,0))
    while heap:
        value, _, u, clipped, mode, stage = heappop(heap)
        state = (u,clipped,mode,stage)
        if state in done:
            continue
        done.add(state)
        pc = u[0]
        if u == end:
            if stage:
                assert stage in (3,4) and mode >= 0
                total = value + (216-prefix if clipped else 5)
                key = mode,stage-3
                result[key] = min(result.get(key, total), total)
            continue
        if pc == STORE:
            assert mode == 1 and stage == 0
            mode = 2
        if pc == RISE:
            assert stage == 0 and mode >= 0
            stage = 1
        if pc == rc.DECREMENT:
            if stage != 1:
                assert stage == 0
                continue
            stage = 2
        for v in g[u]:
            target = v[0]
            if gates.get(pc,target) != target:
                continue
            m, s = mode, stage
            if pc == 0x2dc28:
                assert mode == -1 and target in (0x2dc2a, 0x2dc2c)
                m = int(target == 0x2dc2c)
            if pc == REMAIN:
                assert stage == 2 and target in (0x2d93a,0x2d93c)
                s = 3 + int(target == 0x2d93c)
            if not clipped:
                heappush(heap,(value+cost(u,v),next(unique),v,False,m,s))
            if (u in masked) == clipped and (clipped or v in masked):
                heappush(heap,(value+(0 if v in masked else 216),next(unique),v,v in masked,m,s))
    return result


def check(source, path, number, loader=revised.load):
    loader(path, number)
    original = rc.slot_work

    def observe(g, start, ins, irq):
        masked = irq['admission_blocked_states'](g,ins)
        expected = {(0,0):866, (0,1):920, (1,0):994, (1,1):1048,
                    (2,0):1025, (2,1):1079}
        for positive in (False,True):
            if positive:
                expected.update({(2,0):1049, (2,1):1103})
            values = floors(g, start, ins, irq, masked, positive)
            print(number, 'positive' if positive else 'either', sorted(values.items()), flush=True)
            assert values == expected
        return original(g, start, ins, irq)

    with patch.object(rc, 'slot_work', observe):
        assert rc.measure(Path(source).resolve(), path) == 801


if __name__ == '__main__':
    if len(sys.argv) != 4 or not __debug__:
        raise SystemExit('Use -m parallel.b.x_credit SOURCE 3001.zip 1437.zip with assertions')
    for n, archive in zip((3001,1437), sys.argv[2:], strict=True):
        check(sys.argv[1], archive, n)
