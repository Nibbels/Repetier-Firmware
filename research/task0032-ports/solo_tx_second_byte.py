"""One delayed byte after nested TX, X44 #2995.
Use the same inputs as solo_tx_timer_state, after solo_tx_rearm.
"""
from functools import cache, partial
from pathlib import Path
import sys

import solo_tx_timer_state as state

chain, dms = state.chain, state.dms
phase = chain.phase
END = 4096
SECOND_A = 61 + 2470


def orders(times, b, tx, delay, *, tail=0):
    """Independently enumerate allowed event prefixes with flag intervals."""
    hidden = 0

    def walk(k, paid, reads, available_a, limit_b, limit_o):
        nonlocal hidden
        if k == len(times):
            hidden |= phase.mask(limit_b, limit_o)
            return
        tick = paid + times[k]
        if tick + 33 >= (reads+2)*640 + delay or tick + 82 >= END:
            hidden |= phase.mask(limit_b, limit_o)
            return
        if tick + 82 >= (reads+1)*640 + delay:
            walk(k+1,paid+82,reads+1,available_a,limit_b,limit_o)
        if available_a == 2 or (available_a == 1 and tick >= SECOND_A+tail):
            walk(k+1,paid+233,reads,available_a-1,limit_b,limit_o)
        if limit_b == phase.PERIOD and tick >= 1532:
            walk(k+1,paid+b,reads,available_a,tick,limit_o)
        if limit_o == phase.PERIOD and tick >= 1532:
            walk(k+1,paid+87,reads,available_a,limit_b,tick)
    walk(0,tx,0,2,phase.PERIOD,phase.PERIOD)
    return hidden & chain.COMMON


@cache
def allowed(times, b, *, tx, delay, tail=0):
    # A nonzero tail is ONLY valid for profiles with no admissible A
    # in the charged prefix and this same cost in every time slot.
    # In that case bound elapsed time from its end by subtracting the
    # common prefix, irrespective of how much of it was actually used.
    assert 0 <= tail <= min(times)
    assert tx in (74,84) and delay >= 0 and len(times) == 7
    assert SECOND_A == 2531 and END < min(SECOND_A + 2470, 1532 + 4096)
    # While an RX is waiting, allow one B, one overflow, and either A.
    # A state still waiting after seven selections is never a success.
    active = {(0,0,0):chain.COMMON}
    bad = 0
    for pos,x in enumerate(times):
        out = {}
        def add(key,p):
            if p:
                out[key] = out.get(key,0) | p
        for (na,used,n),bits in active.items():
            assert na + used.bit_count() + n == pos
            t = tx + x + 82*n + 233*na + b*bool(used&2) + 87*bool(used&4)
            if t+33 >= (n+2)*640 + delay or t+82 >= END:
                bad |= bits
                continue
            if t+82 >= (n+1)*640 + delay:
                add((na,used,n+1),bits)
            if na < 2 and (na == 0 or t >= SECOND_A+tail):
                add((na+1,used,n),bits)
            for event in (2,4):
                if not used & event:
                    add((na,used|event,n),bits & phase.visible(event,t))
        active = out
    for bits in active.values():
        bad |= bits
    assert bad == orders(times,b,tx,delay,tail=tail)
    return chain.COMMON ^ bad


def qualify(name,tx,first,remaining,table,adjusted,short,fresh,rows,prices,
            costs,inside,gap,pending):
    if first != 1:
        return
    # All 19 old origins permitting rearm in seven slots are in
    # these two ranges (solo_tx_rearm.corridor). Exclude both ranges.
    assert all(not (0x2d30e <= pc <= 0x2d32c or 0x312b6 <= pc <= 0x312c8)
               for pc,p in remaining)
    assert 64*4096 + END + 874 < 65536*256
    assert phase.PERIOD == 16384
    assert prices == (739,850,808,808) and chain.COMMON.bit_count() == 10196
    def left(pairs,delay):
        out = {}
        for flag,entry in ((False,fresh),(True,(short,{}))):
            group = {k:b for k,b in pairs.items() if (k[0] in dms.NULL) == flag}
            result = chain.check(group,rows,prices,table | adjusted if flag else table,
                *entry,costs,gap,pending,allowed=partial(allowed,tx=tx,delay=delay),prefixes=inside)
            out.update({k:v & group[k] for k,v in result.items() if v & group[k]})
        return out
    assert left(remaining,0) == remaining
    lo,hi = 0,3456
    current = remaining
    for delay in (64,160,320,640,1280,1920,2560,3200,3456):
        result = left(current,delay)
        print('SECOND_BYTE',name,tx,delay,chain.counts(result),
              sum(b.bit_count() for b in result.values()),flush=True)
        if not result:
            hi = delay
            break
        lo,current = delay,result
    assert lo < hi
    while lo+1 < hi:
        mid = (lo+hi)//2
        result = left(current,mid)
        if result:
            lo,current = mid,result
        else:
            hi = mid
    assert not left(remaining,hi) and current == left(remaining,hi-1)
    print('SECOND_LIMIT',name,tx,hi,[(hex(p),hex(q),b.bit_count()) for (p,q),b in current.items()],
          'releaseProof=False',flush=True)
    allowed.cache_clear()
    return hi


def run(root,observer,archive):
    cases = {}
    def check(*args):
        bound = qualify(*args)
        if bound is not None:
            cases[args[:2]] = bound
    state.run(root,observer,archive,follow=check)
    assert cases == {('broad',84):2777,('broad',74):2767,('recent',84):1841,('recent',74):1831}


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
