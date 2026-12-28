"""X44 #2995: variable grouping and the last open instructions of each X.

python3 -B solo_cadence_tail.py CHECKER 2995.zip [1a/wet.json]
Run with assertions enabled. No firmware, hardware or release approval.
"""
from bisect import bisect_left
from collections import Counter
import json
from pathlib import Path
import sys
from unittest.mock import patch

import solo_steady_timer0 as st

PERIOD = 1072
PWM = 4096
BATCH = 32
N = 10190


def tails(g, ins, blocked, sites):
    """Cover both X writers, every context and every two-step prefix."""
    writers = [u for u in g if u[0] in sites]
    assert writers and set(sites) == {0x28f2c, 0x2d65e}
    costs = []
    for r in writers:
        assert st.op(ins, r[0]) == ('sbi', '0x11, 0') and g.in_degree(r)
        for q in g.predecessors(r):
            assert g.in_degree(q)
            for p in g.predecessors(q):
                assert all(u[-1] and u not in blocked for u in (p, q, r))
                assert all(ins[u[0]][1] in ('sbic', 'sbis', 'sbrs', 'cpi', 'cpc',
                                             'breq', 'brne', 'brlt', 'rjmp') for u in (p, q))
                costs.append(st.clocks(ins, p[0], q[0]) + st.clocks(ins, q[0], r[0]) + 2)
    assert Counter(costs) == {4: 1, 5: 8}
    return max(costs)


def linked(checker, archive):
    # Reuse the hash pins, structural graph, Timer0 writes, pulse/detach
    # paths, all 144 PWM minima, ADC timing and Timer1 self exclusion.
    gate = st.xgate
    pwm = st.pwm
    observed = {}

    def inspect_x(g, root, ins, marker, blocked):
        sites = gate(g, root, ins, marker, blocked)
        observed['tail'] = tails(g, ins, blocked, sites)
        # One missing admission must invalidate the certificate.
        r = next(u for u in g if u[0] in sites)
        try:
            tails(g, ins, blocked | {r}, sites)
        except AssertionError:
            pass
        else:
            raise AssertionError('accepted blocked STEP')
        return sites

    def inspect_b(g, root, ins):
        result = pwm(g, root, ins)
        # In addition to the per-mask timing formula, check every return
        # path through a full batch contains the successful ADC read.
        import networkx as nx
        off = root[0] - 0xde92
        skipped = g.subgraph(u for u in g if u[0] != off + 0xe022)
        assert not any(u[0] == off + 0xe042 for u in nx.descendants(skipped, root))
        observed['publish'] = 235 - 3 + 29 + 170
        return result

    # Check the dispatch durations also for lower-priority vectors, even
    # charging the heater guard although it is absent from the healthy run.
    sys.path[:0] = [str(checker / 'tools' / tool) for tool in ('task0034', 'task0032')]
    import advance_service
    admit = advance_service.pending_admission_upper

    def check_admission(report, fg):
        times = {int(v): item['ownCpuBodyCycles'] + 10 for v, item in report.items() if v != '17'}
        assert times == {21: 262, 22: 1567, 23: 87, 25: 86, 26: 90, 32: 111}
        observed['lower'] = max(t for v, t in times.items() if v > 22)
        return admit(report, fg)

    image = st.Image(archive)
    assert image.name == '2995' and image.z is not None
    with image.z, patch.object(st, 'xgate', inspect_x), \
            patch.object(st, 'pwm', inspect_b), \
            patch.object(advance_service, 'pending_admission_upper', check_admission):
        cert = st.linked(checker, image)
    assert observed == dict(tail=5, publish=431, lower=111)
    return cert, observed


def phase_floor(count, low, high, cap):
    """Minimum necessary excess for every possible first publication phase.

    Cross-check the forward lower bound by bit-set reachability of all
    excesses below cap. Ignore grouping, profile, other costs and all
    other B duties. Candidate X positions from different events are disjoint.
    """
    assert cap + high - low < PERIOD < PWM * BATCH
    allowed = (1 << cap) - 1
    best = [cap] * count
    for phase in range(PERIOD):
        debt = 0
        reach = allowed
        last = -1
        for k in range(count):
            due = phase + k * PWM * BATCH
            # First shifted nominal edge at or after this flag.
            j = (due - debt + PERIOD - 1) // PERIOD
            assert j > last
            last = j
            lead = j * PERIOD + debt - due
            if low <= lead <= high:
                debt += high + 1 - lead
            # Independent integer DP. Intersect the forbidden interval
            # with all possible positions of each nearby nominal edge.
            # An arbitrary further delay is allowed before each event.
            for x in range(due // PERIOD * PERIOD, due + high + 1, PERIOD):
                a, b = max(0, due + low - x), min(cap, due + high - x + 1)
                if a < b:
                    reach &= ~((1 << b) - (1 << a))
            smallest = (reach & -reach).bit_length() - 1 if reach else cap
            assert smallest == min(debt, cap)
            best[k] = min(best[k], smallest)
            reach = allowed & ~((1 << smallest) - 1)
    return best


def minimum_slots(publications):
    # First flag in [0,4095]. Skip it. At latest index 32 is a full
    # batch, then one every 32 services. Leave two full nominal X gaps.
    last = PWM - 1 + publications * BATCH * PWM
    return (last + PERIOD - 1) // PERIOD + 2


def prove(cert, numbers):
    assert (st.N, st.TARGET) == (N, N * PERIOD)
    # Once B is visible, the only higher-priority winner in a live
    # Timer1 tail is one aligned A, either a pulse or a detach.
    a = max(231, 145)
    pending = numbers['tail'] + numbers['lower'] + a
    assert pending == 347 and pending + 2 < 36 * 64
    low, high = pending + 3, numbers['publish'] - 1
    assert (low, high) == (350, 430)
    poll, restart_tail = cert['adc']
    # At most one X before B returns. A missing next sample would need
    # at least this much excess in the block, including equality.
    cap = PWM + poll + restart_tail - 14 * 128 - 2 * PERIOD
    assert cap == 385 and 2 * PERIOD + cap < PWM
    m = max(i for i in range(1, N) if minimum_slots(i) <= N)
    assert m == 83
    scores = phase_floor(m, low, high, cap)
    assert scores[:14] == [0] * 14 and scores[14] == 34
    assert scores[18] == 114 and scores[30] == 354 and scores[34] == cap
    # Maximize the proved sum over disjoint blocks. The two blocks
    # sharing an endpoint never share a gap or an ADC witness interval.
    blocks = [(minimum_slots(k), cost) for k, cost in enumerate(scores, 1) if cost]
    dp = [0]
    for i in range(1, N + 1):
        dp.append(max([dp[-1]] + [dp[i-n] + price for n, price in blocks if n <= i]))
    parts = [(minimum_slots(k), k, scores[k-1]) for k in (31, 31, 19)]
    assert sum(n for n, k, price in parts) <= N
    assert sum(price for n, k, price in parts) == dp[N] == 822
    print('forbidden lead', (low, high), 'phases', PERIOD, 'events', m,
          'blocks (X gaps, publications, excess)', parts,
          'min cycles', N * PERIOD + dp[N], 'releaseProof=False')


def audit(path, cert):
    d = json.loads(path.read_text())
    checked = st.audit(d, cert)
    x = [t for t, axis, sign, rise, pc, n in d['pulses']
         if t > d['commands'][7] and axis == 0 and rise]
    a, b = x[1000], x[-1001]
    duties = [(i, f, s, e) for i, (f, s, store, e) in enumerate(d['rows']['22'])
              if a <= f and e <= b]
    assert len(duties) == 4468 and b - a == 18303268
    assert all(v[1] - u[1] == PWM for u, v in zip(duties, duties[1:]))
    assert checked['observedMaxB'] == 880
    # A check of measured durations. No measured phase is assumed above.
    long = [(i, x[bisect_left(x, f)] - f, e - s)
            for i, f, s, e in duties if e - s >= 431]
    assert [i for i, lead, t in long] == [i for i, f, s, e in duties if i % BATCH == 31]
    assert (len(long), min(t for i, lead, t in long), min(r for i, r, t in long)) == (140, 485, 563)
    print('1a', b-a, 'full B', len(duties), 'B >=431', len(long),
          'shortest long B', min(t for i, r, t in long), 'min lead', min(r for i, r, t in long))


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) not in (3, 4):
        raise SystemExit(__doc__)
    checkout, zipfile, *trace = (Path(arg).resolve() for arg in sys.argv[1:])
    cert, numbers = linked(checkout, zipfile)
    print('linked', numbers)
    prove(cert, numbers)
    if trace:
        audit(trace[0], cert)
