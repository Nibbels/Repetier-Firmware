"""RF2000-X44. Called by solo_pair.summary after pricing the actual ISRs.

One continuous RX backlog, no older byte and at most one A, B and O,
including work in progress. A and B have their solo_pair conditions.
T1 either fresh (possibly absent), already on its way to the first
opening, or serving A/B/O at that opening. No extra T1. Keep all seven
opportunities on the selected path. See joint_timer and intergate.
"""
from rx_chain import BYTE, GAP, READ, consecutive
from solo_early import ACTIVE, FAST, IDLE, ORDERS, envelope

# The suffixes were priced independently at the unique first context
# by intergate, NOT by subtracting unrelated maxima at different PCs.
RESUME = {
    ACTIVE: (0, 1, 2, 177, 260, 262, 264),
    IDLE: (0, 1, 2, 65, 67, 687, 689),
}


def curve(mode, gate, tx, elapsed):
    """Own time to selection k, including any previous TX but no A/B/O/R."""
    if mode == 'top':
        # The first choice is among A, B, O and RX. Even if that choice
        # is RX, subsequent prefixes permit T1 at ANY later position.
        return [tx + max([FAST[k]] + [FAST[j]+gate[k-j] for j in range(1, k+1)])
                for k in range(7)]
    assert not tx
    if mode == 'serving':
        # First of A/B/O is in flight on the main stack, fully charged.
        # It needs no initial foreground time and is counted in k.
        return [0] + [max([FAST[k-1]] + [FAST[j-1]+gate[k-j] for j in range(1, k+1)])
                      for k in range(1, 7)]
    if mode == 'nested':
        # The first slot was taken by an A/B/O which is still running.
        # Charge that entire service. Slot 1 is the NEXT opportunity.
        return RESUME[gate]
    assert mode == 'entry' and 0 <= elapsed <= gate[0]
    return [t-elapsed for t in gate]


def oracle(mode, gate, prices, tx, elapsed):
    """Independently walk every service order and admissible T1 boundary.

    Place absent events beyond the fourth RX. Enumerate the service in
    flight as the first event in serving/nested, at its full cost.
    """
    maximum = [0]*4
    for order in ORDERS:
        if mode in ('serving', 'nested') and order[0] == 'R':
            continue
        for split in (range(1, 8) if mode in ('top', 'serving') else (0,)):
            own = tx if split else (-elapsed if mode == 'entry' else -gate[0])
            n = 0
            for i, v in enumerate(order):
                if i < split and (i or mode == 'top'):
                    own += GAP
                if i == split:
                    own += gate[0] + (GAP if split else 0)
                if i > split:
                    own += gate[i-split]-gate[i-split-1]
                if v == 'R':
                    if own+READ >= (n+2)*BYTE:
                        return None
                    maximum[n] = max(maximum[n], own+READ)
                    n += 1
                    if own+prices['R'] < n*BYTE:
                        break
                own += prices[v]
            else:
                return None
    return [r for r in maximum if r]


def check(mode, gate, b, tx=0, elapsed=0):
    assert tx in (0, 90) and (mode == 'entry' or not elapsed)
    delay = curve(mode, gate, tx, elapsed)
    assert list(delay) == sorted(delay)
    # Padding to three competitors can only increase the ordinal and work.
    a, o, rx = 233, 87, 86
    cap = 2*BYTE-1-READ-delay[3]-a-o
    assert b <= cap
    for price in (cap+1, cap, b):
        bounds = consecutive([d+a+o+price for d in delay[3:]], rx)
        exact = oracle(mode, gate, dict(A=a, B=price, O=o, R=rx), tx, elapsed)
        if price > cap:
            assert bounds is exact is None
            continue
        assert bounds and exact and len(exact) <= len(bounds)
        assert all(t <= r for t, (r, _) in zip(exact, bounds))
        assert exact[0] == bounds[0][0] == 1279-cap+price
        assert bounds[-1][1] < min(2470, len(bounds)*BYTE)
    print("ADMISSION", mode, "active" if gate == ACTIVE else "idle",
          "B", b, "TX", tx, "elapsed", elapsed, "cap", cap, bounds,
          "releaseProof=False")
    return cap


def run(sync, sync_comp, sync_keys, sync_live, no_sync):
    assert (sync, sync_comp, sync_keys, sync_live, no_sync) == (656, 724, 725, 614, 653)
    assert (GAP, BYTE, READ) == (6, 640, 33) and len(ORDERS) == 210
    for gate, rest in RESUME.items():
        assert tuple(gate[0]+t for t in rest) == gate
        assert check('top', gate, sync_comp) == 730
        assert check('top', gate, sync_keys) == 730
        assert check('top', gate, sync_live, tx=90) == 640
        assert check('serving', gate, sync_comp) == 736
        assert check('nested', gate, sync_comp) == (749 if gate == ACTIVE else 861)
        # Reinstating split zero discards the guarantee in these classes.
        rates = dict(A=233, B=sync_comp, O=87, R=86)
        assert envelope(FAST, gate, rates, 0, False) is None
    for gate, price, elapsed in ((ACTIVE, sync, 79), (ACTIVE, sync_comp, 147),
                                 (ACTIVE, no_sync, 76), (IDLE, sync_comp, 35)):
        assert check('entry', gate, price, elapsed=elapsed) == price
        rates = dict(A=233, B=price, O=87, R=86)
        assert oracle('entry', gate, rates, 0, elapsed-1) is None


def bridge(nonpublishing):
    """RX arrives inside the final masked T1 suffix priced by intergate.

    At most one new active or idle T1. No TX in progress. No early COMPA.
    RX1 either drains the chain or the first COMPA can start no earlier
    than cycle 640. Keep the full I=36 autonomous and grid premises.
    """
    import joint_prefix

    assert nonpublishing == 461
    # Charge the old T1 even before an admission immediately at RETI.
    g = [501+t for t in FAST]
    for gate in (ACTIVE, IDLE):
        for b in (469,468,nonpublishing):
            rates = dict(A=262,B=b,O=87,R=86)
            bounds = joint_prefix.envelope(g,gate,rates,late=1)
            oracle = joint_prefix.independent(g,(gate,),rates,late=1)
            if b == 469:
                assert bounds is oracle is None
                continue
            assert all(t <= r for t,(r,_) in zip(oracle,bounds,strict=True))
            assert oracle[0] == bounds[0][0] == 811+b
            last = bounds[-1][1]
            assert last < min(4096-1560,16384-13848,640+2470,len(bounds)*640)
        print("BRIDGE_BOUND", "active" if gate == ACTIVE else "idle",
              "B", nonpublishing, "cap", 468, bounds, "releaseProof=False")
