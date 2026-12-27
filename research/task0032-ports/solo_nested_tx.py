"""Price the first six interrupt opportunities at two actual nested TX returns.

RX is newly pending DURING a TX nested in T1, no older byte, no other TX
while RX remains continuously pending. The restored T1 executes one whole
instruction before another selection. Check that every possible instruction
here keeps I set and neither returns from the ISR nor changes the stack
pointer explicitly. No assumption about later code or the incoming flags.
"""
from rx_chain import BYTE, READ, consecutive
from solo_early import ORDERS

POINTS = (0x31f0e, 0x31cd8)


def paths(ins, cost, target, pc, n=6):
    from pwm_sample_state import edge_cycles
    if not n:
        yield ()
        return
    size, op, args = ins[pc]
    following = pc + size
    if op in ('brcc', 'breq'):
        choices = (following, target(args))
    elif op in ('rjmp', 'jmp', 'call'):
        choices = (target(args),)
    else:
        assert op in ('lds', 'ldd', 'cpi', 'cpc', 'cp', 'ldi', 'movw', 'sts',
                      'asr', 'ror', 'subi', 'sbci'), (hex(pc), op, args)
        if op == 'sts':
            assert args.split(',')[0].strip().lower() in ('0x0790', '0x0791')
        choices = (following,)
    for child in choices:
        clocks = edge_cycles(ins, cost, target, (pc,), (child,))
        assert clocks == (2 if op == 'rjmp' else 3 if op == 'jmp' else 5 if op == 'call'
                          else 2 if op in ('lds','ldd','sts') or child != following else 1)
        for rest in paths(ins, cost, target, child, n-1):
            yield (clocks, *rest)


def explicit(rows, prices):
    maximum = [0]*3
    for order in ORDERS:
        for clocks in rows:
            t, n = 90, 0
            for v, c in zip(order, clocks):
                t += c
                if v == 'R':
                    if t+READ >= (n+2)*BYTE:
                        return None
                    maximum[n] = max(maximum[n], t+READ)
                    n += 1
                    if t+prices[v] < n*BYTE:
                        break
                t += prices[v]
            else:
                return None
    return [t for t in maximum if t]


def linked(ins, cost, target, b):
    assert b == 793  # one sync, released keys plus compensation, X24 off
    assert ins[POINTS[0]][1] == 'breq' and ins[POINTS[1]][1] == 'ldi'
    for pc in POINTS:
        rows = list(paths(ins, cost, target, pc))
        slots = [max(sum(p[:k]) for p in rows) for k in range(1,7)]
        assert len(rows) >= 2 and slots == sorted(slots)
        cap = 2*BYTE-1-READ-90-262-87-slots[3]
        assert cap >= b
        for price in (cap+1, cap, b):
            bounds = consecutive([90+262+price+87+x for x in slots[3:]], 86)
            reads = explicit(rows, dict(A=262, B=price, O=87, R=86))
            if price > cap:
                assert bounds is reads is None
                continue
            assert reads == [r for r, _ in bounds]
            assert reads[0] == 1279-cap+price and bounds[-1][1] < 3*BYTE
        print("NESTED_TX", hex(pc), len(rows), slots, 'cap', cap,
              'B', b, bounds, 'releaseProof=False')
