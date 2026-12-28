"""Linked #2995 COMPA, no pulse. Call cap(ins, tools) from solo_tx_phase."""


def cap(ins, tools):
    from pwm_sample_state import edge_cycles, SKIP
    from rx_chain import ENTRY

    cost, target = tools['cost'], tools['target']

    def op(p):
        _, name, arg = ins[p]
        return name, arg.split(';')[0].strip().lower()

    # With no nested interrupt, heater expiry sets the byte at 0x0809
    # before the test. Either the inhibit already exits, or CPSE cannot
    # skip the jump at 0xd936. r1 is zero throughout this prefix.
    assert [op(p) for p in range(0xd8cc, 0xd8d6, 2)] == [
        ('push', 'r1'), ('push', 'r0'), ('in', 'r0, 0x3f'), ('push', 'r0'), ('eor', 'r1, r1')]
    assert all(ins[p][1] in ('push', 'in', 'lds', 'and', 'andi') and
               not op(p)[1].startswith('r1,') for p in ins if 0xd8d6 <= p < 0xd8fc)
    assert op(0xd8fc)[0] == 'breq' and target(ins[0xd8fc][2]) == 0xd918
    assert [op(p) for p in sorted(ins) if 0xd8fe <= p <= 0xd934] == [
        ('ldi', 'r24, 0x01'), ('sts', '0x0809, r24'), ('sts', '0x04fe, r1'),
        ('cbi', '0x05, 4'), ('cbi', '0x0e, 2'), ('sts', '0x07ec, r1'),
        ('sts', '0x07ed, r1'), ('sts', '0x0071, r1'), ('lds', 'r18, 0x0a45'),
        ('lds', 'r24, 0x0a3a'), ('lds', 'r25, 0x0a3b'), ('lds', 'r26, 0x0a3c'),
        ('lds', 'r27, 0x0a3d'), ('cpse', 'r18, r1'), ('rjmp', '.+110'),
        ('lds', 'r18, 0x0809'), ('cpse', 'r18, r1')]
    assert all(op(p)[0] == 'rjmp' and target(ins[p][2]) == 0xd99e for p in (0xd92e, 0xd936))

    def paths(p, t, seen):
        if p == 0xda44:  # excluded only under the caller's no-pulse premise
            return
        assert p not in seen and 0xd8cc <= p <= 0xdafc
        w, name, args = ins[p]
        if name == 'reti':
            yield t+cost(name), seen
            return
        n = p+w
        if name == 'rjmp':
            children = (target(args),)
        elif name.startswith('br'):
            children = (n, target(args))
        elif name in SKIP:
            children = (n, n+ins[n][0])
        else:
            assert name not in ('sei', 'jmp', 'ret', 'call', 'icall', 'rcall', 'ijmp', 'eijmp')
            children = (n,)
        for q in children:
            dt = edge_cycles(ins, cost, target, (p,), (q,))
            yield from paths(q, t+dt, seen | {p})

    raw = list(paths(0xd8cc, ENTRY, set()))
    assert len(raw) == 72 and max(t for t, _ in raw) == 202
    rows = [(t, v) for t, v in raw if 0xd8fe not in v or 0xd92e in v or 0xd936 in v]
    assert len(rows) == 46
    assert all(0xd9de in v and 0xd948 not in v for _, v in rows if 0xd8fe in v)
    expired = tuple(max(t for t, v in rows if 0xd8fe in v and p in v) for p in (0xd92e, 0xd936))
    early = max(t for t, v in rows if 0xd8fe not in v and 0xd9de in v)
    total = max(t for t, _ in rows)
    # At 0xda26 the 32-bit wait must already be zero and the balance
    # nonzero. The caller verifies both tests. Excluding that entry leaves
    # the waiting path, the balanced return, and all early exits.
    assert all(0xd960 in v and 0xda22 in v for _, v in rows if 0xda26 in v)
    assert op(0xda24)[0] == 'rjmp' and target(ins[0xda24][2]) == 0xdaf2
    idle = max(t for t, v in rows if 0xda26 not in v)
    assert (expired, early, total, idle) == ((160, 164), 154, 188, 164)
    print('BALANCE_CUT', 'expired', expired, 'early', early, 'noPulse', total,
          'zeroOrWaiting', idle, flush=True)
    return total, idle
