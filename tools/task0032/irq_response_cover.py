"""Shared finite response cover for a continuously pending enabled AVR IRQ.

This composes two exact-image path budgets; it does not prove any arrival
envelope. All invocations include carry-in. The only nesting owner is
Timer1, self-masked whenever open. Other handlers are nonnesting.
"""
from functools import lru_cache


@lru_cache(maxsize=256)
def repeated_path_budget(values, count, limit):
    """Max-plus convolution of count independent partial-vector paths."""
    result = [0] * (limit + 1)
    for _ in range(count):
        result = [max(result[k-j] + values[j] for j in range(k+1))
                  for k in range(limit+1)]
    return tuple(result)


def joint_open_charge(foreground, timer1, timer1_count, other_count,
                      motion_blocked, motion_own, entry=10):
    """Upper bound on foreground plus T1 own clocks before target selection.

    At visibility allow the in-flight instruction and one lower/equal
    nonnesting carry. At each subsequent interrupt-admissible boundary
    the target must win unless a higher vector (or earlier tagged RX byte)
    wins. The mandatory post-RETI instruction spends one of the shared
    open-instruction credits. T1 cannot resume after another T1 RETI.
    Thus all foreground/T1 paths together spend at most N1+Nother+2,
    and the T1 parts at most Nother+2. Blocked successors of SEI/SREG
    restore are already included in the conservative exact-image graphs.
    Independent full-own and blocked-work sums can further cap T1.
    """
    assert all(type(v) is int and v >= 0 for v in
               (timer1_count, other_count, motion_blocked, motion_own, entry))
    assert foreground and timer1
    assert all(a <= b for a,b in zip(foreground,foreground[1:]))
    assert all(a <= b for a,b in zip(timer1,timer1[1:]))
    k = timer1_count + other_count + 2
    k1 = other_count + 2 if timer1_count else 0
    if k >= len(foreground) or k1 >= len(timer1):
        return dict(available=False, openInstructionsUpper=k,
                    timer1OpenInstructionsUpper=k1,
                    reason="outside computed instruction-count domain", releaseProof=False)
    sums = repeated_path_budget(tuple(timer1), timer1_count, k1)
    rows = []
    for used in range(k1+1):
        # The independent blocked upper includes entry; each executed
        # open instruction costs at most five clocks on this AVR model.
        t1 = min(sums[used]+timer1_count*entry, motion_blocked+5*used, motion_own)
        fg = foreground[k-used]
        rows.append((t1+fg, used, t1, fg))
    upper, used, t1, fg = max(rows)
    return dict(available=True, openInstructionsUpper=k,
                timer1OpenInstructionsUpper=k1, worstTimer1OpenAllocation=used,
                worstForegroundOpenAllocation=k-used, timer1OwnChargeCycles=t1,
                foregroundOwnChargeCycles=fg, combinedOwnUpperCycles=upper,
                releaseProof=False)


def self_test():
    from itertools import product
    import random
    rng = random.Random(321430)
    for _ in range(500):
        n1, other = rng.randrange(4), rng.randrange(5)
        k = n1+other+2
        fg = sorted(rng.randrange(100) for _ in range(k+1))
        t1 = sorted(rng.randrange(200) for _ in range(k+1))
        blocked, own = rng.randrange(300), rng.randrange(500)
        rows = []
        # Independent exhaustive enumeration: allocate credits to each
        # actual vector path, then give the remainder to foreground.
        for counts in product(range(k+1), repeat=n1):
            used = sum(counts)
            if used > other+2:
                continue
            t = min(sum(t1[i]+10 for i in counts), blocked+5*used, own)
            rows.append(t+fg[k-used])
        r = joint_open_charge(fg,t1,n1,other,blocked,own)
        assert r["available"] and r["combinedOwnUpperCycles"] == max(rows)
    assert not joint_open_charge([1],[2],1,1,100,100)["available"]
    return 500
