"""One continuous RX backlog, allowing early COMPA and a TX already in flight.

Use joint_timer.py and solo_short.py on the same board first. Conditions
of joint_prefix apply except where replaced below. No ongoing T1 or
other service at the initial cut except possibly top-level TX. No older
byte. Foreground may be interrupted before entering one fresh Timer1.
"""
from itertools import permutations
import json
from pathlib import Path
import sys
from zipfile import ZipFile

from joint_dated import ELF
from rx_chain import BYTE, ENTRY, GAP, READ, consecutive
from solo_compare import BOARD, CI_SHA, COMMIT, verify
from solo_short import REFINED

ACTIVE = (172, 173, 174, 349, 432, 434, 436)
IDLE = (172, 173, 174, 237, 239, 859, 861)
FAST = tuple((n+1)*GAP for n in range(7))
SHORT = tuple(REFINED[1:8])


def envelope(g, gate, prices, carry, defer):
    # Overflow may be delayed past the first RX selection. Always
    # include it at later selections, including a possible pending flag.
    work = []
    for i in range(4):
        overflow = int(i > 0 or not defer)
        used = i + 2 + overflow
        body = max([g[used]] + [g[j]+gate[used-j] for j in range(used+1)])
        work.append(carry + body + prices['A'] + prices['B'] + overflow*prices['O'])
    return consecutive(work, prices['R'])


ORDERS = sorted(set(permutations('ABORRRR')))


def audit(g, gate, prices, carry, defer):
    # Place unneeded services after the last RX. If we have already
    # returned before the next possible arrival the chain has ended.
    worst = [0]*4
    for order in ORDERS:
        if defer and order.index('O') < order.index('R'):
            continue
        for split in range(len(order)+1):
            t, n = carry, 0
            for i, v in enumerate(order):
                if v == 'R':
                    delay = g[i] if split > i else g[split]+gate[i-split]
                    read = t+delay+READ
                    if read >= (n+2)*BYTE:
                        return None
                    worst[n] = max(worst[n], read)
                    n += 1
                    if t+delay+prices['R'] < n*BYTE:
                        break
                t += prices[v]
            else:
                return None
    return [v for v in worst if v]


def one(g, gate, prices, carry, defer):
    def row(b):
        return envelope(g, gate, dict(prices, B=b), carry, defer)

    # Strict integer budget for B from RX1 with zero B charge and the
    # same opportunity count. Confirm all later deadlines independently.
    cap = BYTE*2-1-row(0)[0][0]
    assert row(cap) and row(cap)[0][0] == 1279 and row(cap+1) is None
    assert audit(g, gate, dict(prices, B=cap+1), carry, defer) is None
    check = audit(g, gate, dict(prices, B=cap), carry, defer)
    assert check and check[0] == 1279
    for b in (324, 435, 588):
        if b > cap:
            assert row(b) is None
            continue
        bounds = row(b)
        observed = audit(g, gate, dict(prices, B=b), carry, defer)
        assert observed and len(observed) <= len(bounds)
        assert all(x <= y[0] for x, y in zip(observed, bounds))
        last = bounds[-1][1]
        assert last < len(bounds)*BYTE
        # Until the first extra event, the smaller workload applies.
        # Start with a correctly rearmed B, a normal overflow grid, no
        # missed events and I=36, a full autonomous interval, no restarts.
        assert last < 101+37*64+1 == 2470
        assert last < 4096 < 16384
        if defer:
            # Sufficient condition: no pending O and next visibility
            # strictly later than this selection, not just its start time.
            cutoff = bounds[0][0]-READ
            assert cutoff < 1247
        else:
            cutoff = None
        print('EARLY', 'fast' if g == FAST else 'short', 'idle' if gate == IDLE else 'active',
              'TX', carry, 'nextOAfter', cutoff, 'B', b, 'cap', cap,
              'read', [x for x, _ in bounds], 'return', last,
              'maxAgeB', 4095-last, 'releaseProof=False')
    return cap


def run(archive):
    verify(archive, CI_SHA)
    with ZipFile(archive) as z:
        irq = json.loads(z.read('task0032/irq-cpu.json'))
        assert irq['testedMerge'] == COMMIT
        vectors = irq['boards'][BOARD]
        assert vectors['17']['conditionalOwnCpuBudget']['elfSha256'] == ELF
    rates = {}
    for key, v in zip('AORT', ('21','23','25','26'), strict=True):
        info = vectors[v]
        assert info['interruptOpenSites'] == info['unresolvedOwnCpuCycles'] == 0
        rates[key] = ENTRY+info['ownCpuBodyCycles']
    assert rates == dict(A=262, O=87, R=86, T=90)
    assert (BYTE, READ, GAP) == (640, 33, 6)
    caps = []
    for g in (FAST, SHORT):
        for carry in (0, rates['T']):
            for defer in (False, True):
                caps.append(tuple(one(g, gate, rates, carry, defer) for gate in (ACTIVE, IDLE)))
    assert caps == [(542,654),(794,794),(452,564),(704,704),
                    (221,333),(480,480),(131,243),(390,390)]
    print('EARLY_CAPS', caps, 'releaseProof=False')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit('Supply official Arduino #2994 ZIP with assertions enabled')
    run(Path(sys.argv[1]))
