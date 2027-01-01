"""X44 #3001/#1437. Admission-clipped work per active E slot and debt bounds."""
from hashlib import sha256
from math import isqrt
from pathlib import Path
import runpy
import sys
from unittest.mock import patch
from zipfile import ZipFile

import networkx as nx

from . import revised
from .density import UNIT, AUTO, FIRST, MIXED, Booking, ceil, bounds
from .revised_mix import windows, FIRST_WORK

# Conditions must hold throughout the entire proof window.
# An E line is moving. Both ends of the E transaction are uninhibited.
# No machine fault, lease loss, skipped travel or queue braking. Advance on.
CHECKS = (
    (0x2dc28, 0x2dc2c), (0x2dc30, 0x2dc34), (0x2dc38, 0x2dc3a),
    (0x2d332, 0x2d336), (0x2d33a, 0x2d33e), (0x2d342, 0x2d346), (0x2d34a, 0x2d34e),
    (0x314b8, 0x314ba), (0x314c4, 0x314c6), (0x314de, 0x314e0),
    (0x2dbaa, 0x2dbae), (0x2d950, 0x2d954), (0x2d924, 0x2d928),
    (0x31252, 0x31254), (0x31258, 0x3125c), (0x31268, 0x3126c),
    (0x31270, 0x31274), (0x31278, 0x3127c),
)
DECREMENT = 0x2d8e4
OPEN = 0xe7a4


def slot_work(g, start, ins, irq):
    """Shortest path through the slot decrement with each closed stretch capped."""
    def ticks(u, v, _=None):
        width, op, args = ins[u[0]]
        follow = u[0]+width
        if op.startswith('br'):
            assert v[0] in (follow, irq['target'](args))
            return 1 if v[0] == follow else 2
        if op in irq['SKIP']:
            assert v[0] in (follow, follow+ins[follow][0])
            return 1+(v[0]-follow)//2
        return irq['cost'](op)

    checks = dict(CHECKS)
    assert len(checks) == len(CHECKS)
    assert checks.items() <= {(u[0], v[0]) for u, v in g.edges}
    masked = irq['admission_blocked_states'](g, ins)
    end, = (u for u in g if not g[u])
    first, = (u for u in g if u[0] == OPEN)
    assert ins[end[0]][1] == 'reti' and ins[OPEN][1] == 'nop' and first not in masked
    cut = {u for u in g if u[0] == DECREMENT}
    assert cut and not cut & nx.descendants(nx.restricted_view(g, [first], []), start)
    assert ins[DECREMENT][1] == 'ldd'
    # Prove at most one productive slot, even without the checks.
    seen, todo = set(), [v for u in cut for v in g[u]]
    while todo:
        u = todo.pop()
        if u not in seen:
            seen.add(u)
            todo.extend(g[u])
    assert not cut & seen
    prefix = nx.shortest_path_length(g, start, first, weight=ticks)
    assert prefix == 118
    # Charge either the entire span or 216. Reserve 118 on every return.
    h = nx.DiGraph()
    for u, v in g.edges:
        if checks.get(u[0], v[0]) == v[0]:
            h.add_edge((u, False), (v, False), cost=ticks(u, v))
            if u in masked or v in masked:
                h.add_edge((u, u in masked), (v, v in masked), cost=0 if v in masked else 216)
    h.add_edge((end, False), 'done', cost=5)
    h.add_edge((end, True), 'done', cost=216-prefix)
    left = nx.single_source_dijkstra_path_length(h, (first, False), weight='cost')
    right = nx.single_source_dijkstra_path_length(h.reverse(copy=False), 'done', weight='cost')
    return prefix + min(left[u]+right[u] for u in left.keys() & right.keys()
                        if u != 'done' and u[0] in cut)


def measure(root, archive):
    tools = root / 'tools/task0034'
    names = ('irq-mask-cfg', 'timer1_exclusion', 'avr_constant', 'system_register_sites',
             'pwm_event_cost')
    stamp = b''.join(sha256((tools / (s+'.py')).read_bytes()).digest() for s in names)
    assert sha256(stamp).hexdigest() == '6b1bc44db2a325c285866c459998265fb72236a9e162e0af550b9cea68b08add'
    sys.path.insert(0, str(tools))
    irq = runpy.run_path(str(tools/'irq-mask-cfg.py'))
    results = []

    def observe(g, start, ins):
        result = irq['timer1_exclusion'](g, start, ins)
        results.append(slot_work(g, start, ins, irq))
        return result

    with ZipFile(archive) as z, patch.dict(irq['inventory'].__globals__, timer1_exclusion=observe):
        vectors = irq['inventory'](z, 'RF2000-X44')
    clipped, = results
    own = vectors[21]['ownCpuBodyCycles'] + 10
    masked = vectors[17]['acyclicAdmissionMaskedBodyCycles']
    print('slot, COMPA, masked', clipped, own, masked)
    assert (clipped, own, masked) == (801, 262, 1378)
    return clipped


def envelope(rows, series):
    low = min(min(a, -r.high) for (a, _), r in zip(series, rows, strict=True))
    high = max(q for _, q in series)
    budget = sum(r.gap for r in rows)*UNIT//sum(
        r.step*UNIT + (r.rho if r.step > 0 else 0) for r in rows)
    return low, high, budget


def service(slot):
    count, _, vmax, _ = MIXED[3]
    speed = [min(vmax, isqrt(2*228570*min(j, count-j))) for j in range(count+1)]
    travel = sum(ceil(32000000, a+b) for a,b in zip(speed, speed[1:]))
    first = ceil(32000000, isqrt(2*1680000))
    assert travel + first == 430162
    # How late could vector 21 be selected before this proof loses its margin?
    # Worst case I=40. Include a final empty COMPA following the last pulse.
    rows, ends, _ = windows()
    for selection in (4230, 4231):
        fixed = selection + 262 + 9
        b = 42*64 + fixed
        f = 1378 + 128 + fixed + 2*b + 1
        candidate = bounds(rows, f+7726, b, repeat=True)
        before, after = max(0, candidate[ends[1]][1]), -candidate[ends[2]][0]
        assert before <= 4 and after == 58 and 70-before-after >= 8
        off = f + (after-1)*b
        assert (off < travel+first) == (selection == 4230)
        print('selection, first, period, empty', selection, f, b, off)
    for ticks in range(36, 41):
        wall, work = (ticks+2)*64+4234, (ticks+2)*64+220
        uniform = Booking(1, 4*slot, 0, 0, AUTO)
        assert work*(UNIT+AUTO) <= 4*slot*UNIT
        assert bounds([uniform], FIRST_WORK+slot, work, repeat=True)[0][1] <= 6
        for anchor in (False, True):
            rows, ends, series = windows(anchor, ticks, slot)
            low, high, budget = envelope(rows, series)
            drain = 18530 + (max(map(abs, series[-1]))-1)*wall
            assert -32765 <= low <= high <= 16382
            if anchor:
                assert low >= -57 and high <= 53 and budget == 22247
                assert series[-1][0] >= -38 and series[-1][1] <= 43 and drain <= 309254
                before, after = max(0, series[ends[1]][1]), -series[ends[2]][0]
                assert before <= 4 and after <= 57 and 70-before-after >= 9
                assert 12663 + after*wall <= 407217 < travel+first
                assert series[ends[3]][1] <= 52
                assert FIRST+4*wall < ceil(32000000, isqrt(2*228570))
            else:
                # If fewer than k negative pulses occur, p <= -2 after the
                # (before+k+1)-th negative booking and until the last one.
                before = max(0, series[ends[1]][1])
                pulses = max(k for k in range(1,70) if
                             (70-before-k-2)*slot > FIRST_WORK + (k-1)*work)
                print('guaranteed reverse pulses through work alone', pulses)
                assert low >= -73 and high <= 57 and pulses >= 2
                assert series[-1][0] >= -38 and series[-1][1] <= 50 and drain <= 357708
            print(ticks, 'time' if anchor else 'work', low, high, budget, drain,
                  [series[k] for k in ends], series[-1])

            # Only the last two lines change. A finite dense burst need not
            # carry its own cost if bounded at every partial sum.
            rows, ends, series = windows(anchor, ticks, slot, dense=True)
            low, high, budget = envelope(rows, series)
            upper = 152 if anchor else 161
            assert low >= -140 and high <= upper
            assert series[-1][0] >= -140 and series[-1][1] <= upper
            if anchor:
                assert budget == 8939 and budget >= wall
                assert series[ends[1]][1] <= 4 and series[ends[2]][0] >= -57
                repeated = bounds(rows, FIRST+7726, wall, repeat=True)
                assert all(a >= -140 and b <= 153 for a,b in repeated)
                assert repeated[ends[1]][1] <= 60
            else:
                assert budget == 1935 and budget < work
            print(ticks, 'dense time' if anchor else 'dense work',
                  low, high, budget, [series[k] for k in ends], series[-1])


if __name__ == '__main__':
    if len(sys.argv) != 4 or not __debug__:
        raise SystemExit('Use -m parallel.b.revised_credit SOURCE 3001.zip 1437.zip with assertions')
    values = []
    for n, path in zip((3001,1437), sys.argv[2:], strict=True):
        revised.load(path, n)
        values.append(measure(Path(sys.argv[1]).resolve(), path))
    assert values[0] == values[1]
    service(min(values))
