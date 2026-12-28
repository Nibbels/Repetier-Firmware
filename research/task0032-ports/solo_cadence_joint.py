"""X44 #2995, 80 mm F5880 with E. Conditional grouping limits, no firmware.

python3 -B solo_cadence_joint.py CHECKER ARDUINO2995.zip
Run alongside edge_floor.py and solo_steady_timer0.py.
"""
from functools import lru_cache
from hashlib import sha256
from itertools import product
from pathlib import Path
import runpy
import sys
from unittest.mock import patch

import edge_floor as edge
from solo_steady_timer0 import BOARD, Image, N, TARGET, pwm, masks, xgate

P, RASTER = 1072, 4096
Q, L, X = 0x313ca, 0x2d212, 0x2d660
RATE, ADD, BACK, TOP = 0x2d9c0, 0x2dc54, 0xe8d0, 0xe916


def linked(checker, archive):
    z = Image(archive)
    assert z.name == '2995' and z.z
    sys.path[:0] = [str(checker/'tools'/d) for d in ('task0034', 'task0032')]
    script = checker/'tools/task0034/irq-mask-cfg.py'
    assert sha256(script.read_bytes()).hexdigest() == 'dfa3482acfc1f0b71446a759515f7cddaf0795065699e7f69aa8967aa0c49f56'
    irq = runpy.run_path(str(script))
    costs = {}

    def inspect(g, ins):
        root, = (u for u in g if not g.in_degree(u))
        v, = (i for i in irq['VECTORS'] if irq['target'](ins[4*i][2]) == root[0])
        assert ins[4*v][1] == 'jmp'
        blocked = irq['admission_blocked_states'](g, ins)
        if v == 22:
            assert pwm(g, root, ins) == (153, 72)
            costs['B'] = 8 + min(t+5 for u,t in edge.distances(g, ins, [root], {}).items()
                                 if ins[u[0]][1] == 'reti')
        if v != 17 or 'front' in costs:
            return blocked
        masks(ins)
        with patch.dict(irq['inventory'].__globals__,
                        admission_blocked_states=irq['admission_blocked_states']):
            gate = irq['pending_advance_gate'](z, BOARD+'/', g, root, ins)
        assert X-2 in xgate(g, root, ins, gate, blocked)

        @lru_cache(None)
        def piece(a, b):
            d = edge.distances(g, ins, [u for u in g if u[0] == a], {})
            if b is None:
                return min(t+5 for u,t in d.items() if ins[u[0]][1] == 'reti')
            return min(t for u,t in d.items() if u[0] == b)

        def via(*pcs):
            # Independently minimized contexts can only reduce the sum.
            return sum(piece(a,b) for a,b in zip(pcs, pcs[1:]))

        # Active, positive E, unblocked. Negative E error is allowed.
        # Passing the shared E-error store need not include a booking.
        costs['front'] = via(L, 0x2dc92, 0x2d2c4, 0x2d2cc, 0x2d31c, 0x31546,
                             0x2d34e, 0x2d5c2, 0x2d700, X)
        costs['after'] = via(X, 0x2d694, 0x310c8, 0x2d9a6)
        # Entire CALL, nonintegral lead calculation, ordinary queued reuse.
        costs['profile'] = via(0x2d9a6, 0x312a8, 0x312e2, 0x312f2, 0x31314,
                               0x2d9aa, 0x2dcde, 0x2dd54, 0x30e6e, 0x2dd74,
                               0x2dd98, RATE, ADD)
        costs['exit'] = via(ADD, BACK, TOP, None)
        costs['enter'] = 8 + via(root[0], Q, L)
        return blocked

    with z.z, patch.dict(irq['inventory'].__globals__, admission_blocked_states=inspect):
        report = irq['inventory'](z, BOARD, constant_pwm=True)
    assert [report[v]['states'] for v in (17,22)] == [38254,17013]
    assert report[17]['selfMask']['statePairs'] >= report[17]['states']
    assert not report[22]['interruptOpenSites']
    assert report[22]['ownCpuBodyCycles']+10 == 1567
    assert costs == dict(front=252,after=212,profile=284,exit=140,enter=267,B=232), costs
    return costs


def boundary_count(n, g, start, period=P, raster=RASTER, service=232):
    # The next cut must be <= g positions away. Taking the latest legal
    # cut dominates any earlier cut, since shorter groups are allowed.
    i, count = -1, 0
    while i+g < n:
        j = i+g
        while j > i and 0 < (start+j*period) % raster < service:
            j -= 1
        if j == i:
            return None
        i = j
        count += 1
    return count


def controls():
    # Exhaustive short-window DP with free initial/final group phase.
    for n,g,phase in product(range(1,19), range(1,6), range(13)):
        dp = [0]
        for j in range(n):
            dp.append(1+min(dp[-g:]) if (phase+5*j)%13 not in range(1,5) else n+1)
        best = min(dp[-g:])
        assert boundary_count(n,g,phase,5,13,5) == (best if best <= n else None)
    for residue in range(16):
        # On the 16-clock grid, round phase up. Every position forbidden
        # after rounding was already forbidden before rounding.
        rounded = 16 if residue else 0
        assert all(not 0 < (t+rounded)%RASTER < 232 or 0 < (t+residue)%RASTER < 232
                   for t in range(0,RASTER,16))
    assert boundary_count(N,1,0) is None
    assert boundary_count(N,2,0,service=1) == N//2
    # A wider, phase-locked pattern can miss every forbidden position.
    assert boundary_count(N,16,48) == N//16


def block(g, loss):
    # Cover all initial phases even after 0..loss-1 extra clocks have
    # accumulated in this block of regularly spaced boundaries.
    covered = set()
    for i in range(256):
        covered.update((delta-i*g*P) % RASTER for delta in range(1,233-loss))
        if len(covered) == RASTER:
            return i+1
    return None


def audit(c):
    assert TARGET == N*P
    b = TARGET//RASTER-1
    assert b == 2665 and 4032+1567+14*128 < 2*RASTER
    # First of two successive key scans in the phase i == 2 (mod 4).
    k = min(sum((phase+j)%4 == 2 for j in range(b-1)) for phase in range(4))
    a = (b//2)//32
    assert (k,a) == (666,41)
    w, d, p = c['front']+c['after'], c['exit']+c['enter'], c['profile']
    loss = w+d+c['B']-P
    assert (loss,w+p+d-P,w+p+330-P,w+660-P) == (31,83,6,52)
    # Local prices of a boundary, a B with successful key sample, and
    # publication. A B satisfying both conditions can pay both prices.
    for o in (0,1):
        for key,pub in product((0,1), repeat=2):
            assert max(0,w+p+o*d+c['B']+29+key*69+pub*170-P) >= 83*o+6*key+107*pub
    # Between a pair of boundary gaps (both omitted) put exactly one
    # further omission for a key service. Examine maximal adjacent runs.
    for cadence,expected in [(2,4),(3,3),(4,2)]:
        def possible(length):
            for i in range(1,length):
                skip = [int(j in (0,i,length)) for j in range(length+1)]
                if '1'*cadence not in ''.join(map(str,skip)):
                    return True
            return False
        assert min(g for g in range(1,5) if possible(g)) == expected
    print('pieces', c, 'B', b, 'heavy', k, 'publications', a)
    print('g  fixedBlock  fixedDelay  adaptiveCuts  omitted  fullProfileDelay')
    for g in range(2,9):
        m = block(g, loss)
        # Rounding initial phase upward to the 16-clock grid is safe.
        cuts = min(boundary_count(N,g,phase) for phase in range(0,RASTER,16))
        print(g, m, N//g//m*loss, cuts, cuts+k, 83*(N//g)+6*k+107*a)
        assert (m,cuts) == [(23,5333),(65,3423),(22,2666),(55,2069),
                           (93,1711),(101,1459),(32,1293)][g-2]
    assert all(block(g,loss) is not None for g in range(1,16))
    assert block(16,loss) is None
    print('releaseProof=False')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    controls()
    audit(linked(*(Path(x).resolve() for x in sys.argv[1:])))
