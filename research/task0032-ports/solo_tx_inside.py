"""X44 #2995, first RX chain wholly inside the interrupted Timer1.

Use after solo_tx_axes and solo_tx_prices. Same three arguments.
Keep the axis choices, I=36 and the autonomous A spacing hypotheses.
"""
from collections import defaultdict
from functools import cache, partial
from pathlib import Path
import sys

import networkx as nx

import solo_tx_foreground as fg
import solo_tx_prices as prices_check

axes = fg.axes
phase, FULL = axes.phase, axes.FULL
PARTS = axes.grid.geometry()
LIMIT = 0x2d328
FIRST = 170


def first_service(g, start, ins, irq):
    """COMPA must clear OCIE0A before Timer1 can set it again.
    The original guard and latch proofs cover its test and fault paths.
    """
    from pwm_sample_state import edge_cycles, SKIP
    from rx_chain import ENTRY

    axes.slots.z.phase.arms(g, ins, irq, ())
    choices = axes.adc.MOVING
    view = nx.subgraph_view(g, filter_edge=lambda u,v: choices.get(u[0],v[0]) == v[0])
    h = nx.DiGraph(view.subgraph(nx.descendants(view,start) | {start}))
    writes = {p for p,(_,op,_) in ins.items() if op == "sts" and
              axes.op(ins,p)[1].startswith("0x006e,")}
    assert writes == {0x359e0,0x36e82,0x35aa8,0x1ec6e,0x3614e,0x3613c,0x2ee72,0xdaf8,0xd9de}
    assert {u[0] for u in h} & writes == {0x1ec6e,0x2ee72}
    arm = {u for u in h if u[0] == 0x2ee72}
    stop = {u for u in h if u[0] == 0x1ec6e}
    assert len(arm) == 13 and len(stop) == 16
    assert not any(nx.descendants(h,u) & arm for u in stop)
    # Even including nominal Z, each enable has the same masked prefix
    # ending at the OCIE0A test checked in arms().
    guards = {0x2d454,0x2d4f4,0x2eea4}
    stack, seen = list(arm),set()
    while stack:
        u = stack.pop()
        if u not in seen:
            assert not u[-1] and h.in_degree(u)
            seen.add(u)
            if u[0] not in guards:
                stack.extend(h.pred[u])
    assert len(seen) == 1040
    assert axes.op(ins,0xd8fe) == ("ldi","r24, 0x01")
    assert axes.op(ins,0xda44) == ("sbi","0x02, 4")
    for pc, reg in ((0xd9de,18),(0xdaf8,24)):
        assert axes.op(ins,pc-2) == ("andi",f"r{reg}, 0xfd")
        assert axes.op(ins,pc) == ("sts",f"0x006e, r{reg}")

    @cache
    def paths(pc):
        # The pulse path cannot clear OCIE0A. The fault latch prevents
        # any subsequent arm. Both have already been checked in axes.
        if pc in (0xda44,0xd8fe):
            return {}
        width, op, args = ins[pc]
        follow = pc+width
        if op == "reti":
            return {None: irq["cost"](op)}
        if op == "rjmp":
            children = (irq["target"](args),)
        elif op.startswith("br"):
            children = (follow,irq["target"](args))
        elif op in SKIP:
            children = (follow,follow+ins[follow][0])
        else:
            assert op not in ("jmp","ret","call","icall","rcall","ijmp","eijmp")
            children = (follow,)
        result = {}
        for v in children:
            ticks = edge_cycles(ins,irq["cost"],irq["target"],(pc,),(v,))
            for mark,t in paths(v).items():
                key = pc if pc in writes else mark
                result[key] = max(result.get(key,0), ticks+t)
        return result

    table = {p:t+ENTRY for p,t in paths(0xd8cc).items()}
    assert table == {None:188,0xd9de:154,0xdaf8:FIRST}
    print("TX_INSIDE_CLEAR", table, flush=True)


@cache
def allowed(times, price, gap, *, tx=84, earliest=1):
    """Cover single A by the linked price proof. Then add the possible
    second A across an OCIE0A write, keeping both independent checks.
    """
    base = prices_check.allowed(times, price, tx=tx, earliest=earliest)
    if not gap:
        return base
    assert 1 <= gap <= len(times) == 7
    # In a two-A order, only the first service has the 170 bound.
    # A pulse or heater fault in that service precludes the rearm.
    states = {(0, 0, 0, 0): FULL}
    bad = 0
    for i, own in enumerate(times, 1):
        after = defaultdict(int)
        for (a, b, o, r), bits in states.items():
            t = tx + own + (0, FIRST, FIRST+233)[a] + b*price + o*87 + r*82
            if t+33 >= (r+2)*640 or t+82 >= 2560:
                bad |= bits
                continue
            if t+82 >= (r+1)*640:
                after[a, b, o, r+1] |= bits
            if not b:
                after[a, 1, o, r] |= bits & phase.visible(2, t)
            if not o:
                after[a, b, 1, r] |= bits & phase.visible(4, t)
            if (not a and i <= gap and t >= earliest) or (a == 1 and i > gap):
                after[a+1, b, o, r] |= bits
        states = after
    # Do not extend any order to an eighth selection.
    for bits in states.values():
        bad |= bits

    check = FULL ^ base
    cost = dict(A=233, B=price, O=87, R=82)
    for order in axes.rearm.ORDERS:
        if order[:gap].count("A") != 1:
            continue
        paid, reads = tx, 0
        limits = dict(B=phase.PERIOD, O=phase.PERIOD)
        for i, (event, slot) in enumerate(zip(order, times), 1):
            t = paid+slot
            if event == "R":
                reads += 1
                if t+33 >= (reads+1)*640 or t+82 >= 2560:
                    check |= phase.mask(limits["B"], limits["O"])
                    break
                if t+82 < reads*640:
                    break
            elif event != "A":
                limits[event] = t
            elif i <= gap and t < earliest:
                break
            paid += FIRST if event == "A" and i <= gap else cost[event]
        else:
            check |= phase.mask(limits["B"], limits["O"])
    assert check == (bad | (FULL ^ base))
    return base & ~bad


def cover(times, offset, prices, *, tx=84, earliest=1):
    return sum(part & allowed(times, b, offset, tx=tx, earliest=earliest)
               for part, b in zip(PARTS, prices, strict=True))


def region(b, o):
    return FULL ^ (phase.visible(2, b-1) | phase.visible(4, o-1))


def qualify(rows, offsets, prices, lower, x):
    inside = rows.keys()-lower.keys()
    assert len(inside) == 2605 and offsets.keys() <= inside
    assert offsets[LIMIT] == 1 and rows[LIMIT] == (2, 726, 737, 738, 740, 742, 743)
    assert x == (2, 422, 423, 425, 427, 429, 431)
    for tx, full, total in ((84, 2533, 42556784), (74, 2538, 42560793)):
        shift = 84-tx
        def test(first, b, o):
            bits = {p: cover(rows[p], offsets.get(p,0), prices, tx=tx, earliest=first)
                    for p in inside}
            common = FULL
            for value in bits.values():
                common &= value
            assert common == region(b-shift,o-shift)
            assert region(1532,1532) & ~common == 0
            print("TX_INSIDE", tx, first, common.bit_count(), "releaseProof=False", flush=True)
            return bits, common

        bits, common = test(1,1308,1392)
        assert sum(v == FULL for v in bits.values()) == full
        assert sum(v.bit_count() for v in bits.values()) == total
        assert common == bits[LIMIT]
        rest = FULL
        for p, mask in bits.items():
            if p != LIMIT:
                rest &= mask
        assert rest == region(1152-shift,1152-shift)
        assert rest & ~cover(x,offsets[LIMIT],prices,tx=tx) == 0
        assert rest & ~cover(rows[LIMIT],offsets[LIMIT],prices,tx=tx,earliest=tx+3) == 0
        assert cover(rows[LIMIT],offsets[LIMIT],prices,tx=tx,earliest=tx+2) == common
        print("TX_INSIDE_X", tx, full, total, rest.bit_count(), "releaseProof=False", flush=True)
        for first, k in ((tx+3,1151), (2531,824)):
            later, improved = test(first,k,k)
            assert all(value & ~later[p] == 0 for p,value in bits.items())
            assert improved == later[0x2d688]
        allowed.cache_clear()
        prices_check.allowed.cache_clear()


def run(root, observer, archive):
    prices_check.linked(archive)
    results = []
    def inspect(g, start, ins, irq, rows, offsets, prior, gate):
        first_service(g, start, ins, irq)
        lower = fg.distance(g,start,ins,irq,rows,offsets)
        sites = {u for u in g if u[-1] and u[0] == LIMIT}
        choices = axes.adc.MOVING | axes.slots.X
        xs = axes.queue.edges.prefixes(g, ins, irq, prior, gate, origins=sites,
                                       refine=partial(axes.queue.extend,choices))
        results.append((lower,xs[LIMIT]))
    rows, offsets, prices = axes.run(root,observer,archive,inspect=inspect)
    (lower,x), = results
    qualify(rows,offsets,prices,lower,x)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
