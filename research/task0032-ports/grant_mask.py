"""Linked positive heater grant. Keep the unfiltered mask proof separate."""

from functools import cache


def measure(ins, labels, contexts, cost, snapshot, target):
    """From the end of CLI through SREG restore and its successor.

    Channel zero. Interrupts enabled on entry, valid ABI, no lease fault,
    no TOV3 during the snapshot. Count both active and inactive renewals.
    Do not exclude a branch merely because the grant could be refused.
    """
    from pwm_sample_state import edge_cycles

    def unique(tag, enabled=False):
        (key,) = [k for k in contexts if k[1] == enabled and tag in labels.get(k[0], "")]
        return key

    duty = unique("HAL::setHeaterDuty(", True)
    leases = unique("::checkHeaterLeases(")
    live = unique("::leaseLive(")
    failure = unique("::failHeaterLease(")

    def operands(p):
        return ins[p][2].split(";")[0].strip()

    def sites(k, opcode, args):
        return sorted(
            {
                u[0][0]
                for u in contexts[k]["graph"]
                if ins[u[0][0]][1] == opcode and operands(u[0][0]) == args
            }
        )

    def eq(pc):
        assert ins[pc][1] == "breq"
        return target(ins[pc][2])

    (saved,) = sites(duty, "in", "r10, 0x3f")
    cli = saved + 2
    assert ins[cli][1] == "cli"
    (restore,) = sites(duty, "out", "0x3f, r10")
    assert ins[restore + 2][1] == "rjmp"
    (start,) = [s for s in contexts[duty]["graph"] if s[0][0] == cli]
    assert start[1] and not start[2]
    (after,) = contexts[duty]["graph"][start]
    assert not after[1]
    # AVR ABI preserves r17 across calls. It holds the channel and is
    # copied into r24 at each of the two leaseLive calls.
    (saved_channel,) = sites(duty, "mov", "r17, r24")
    assert saved_channel < cli
    (test,) = [p for p in sites(duty, "and", "r17, r17") if p > cli]
    calls = {u[0][0] for u, k in contexts[duty]["calls"].items() if k == live}
    assert len(calls) == 2 and ins[live[0]][1:] == ("and", "r24, r24")
    copies = sites(duty, "mov", "r24, r17")
    assert len(copies) == 2 and copies[0] < min(calls) and copies[1] == max(calls) - 2
    # Verify r24 remains the channel on the active path to the first
    # call. The other branch never calls leaseLive with this copy.
    first = copies[0]
    assert [ins[first + i][1] for i in (2, 4, 6, 8, 10, 12, 14, 18, 22, 24)] == [
        "ldi",
        "movw",
        "subi",
        "sbci",
        "movw",
        "ld",
        "lds",
        "lds",
        "cpse",
        "rjmp",
    ]
    assert all(not operands(first + i).startswith("r24,") for i in (2, 4, 6, 8, 10, 12, 14, 18))
    assert target(ins[first + 24][2]) == min(calls) - 2
    assert ins[min(calls) - 2][1:] == ("movw", "r22, r14")
    # A rejected age clears r13. On that path the sample state can
    # still be updated, but the following BREQ exits before renewal.
    (reject,) = sites(duty, "mov", "r13, r1")
    (decide,) = [p for p in sites(duty, "and", "r13, r13") if p > copies[0] - 6 and p < copies[0]]
    assert eq(decide + 2) == restore
    channel_zero = {test + 2: eq(test + 2), live[0] + 2: eq(live[0] + 2)}
    reads = sorted(
        {u[0][0] for u in contexts[leases]["graph"] if "requestedDuty" in ins[u[0][0]][2]}
    )
    assert len(reads) in (2, 3)
    only_zero = {}
    for i, p in enumerate(reads):
        assert ins[p][1] == "lds" and operands(p).startswith("r25, ")
        assert int(operands(p)[5:], 0) == int(operands(reads[0])[5:], 0) + i
        assert ins[p + 4][1:] == ("and", "r25, r25")
        if i:
            only_zero[p + 6] = eq(p + 6)

    def bound(choices):
        @cache
        def walk(k, u, rejected=False):
            pc = u[0][0]
            _, op, arg = ins[pc]
            if k == duty and pc == restore + 2:
                assert u[1] and u[2]
                return cost(op)
            assert not u[1]
            ctx = contexts[k]
            if not ctx["graph"][u]:
                assert k != duty and op == "ret"
                return cost(op)
            child = ctx["calls"].get(u)
            if child == failure:
                return None
            body = walk(child, contexts[child]["entry"]) if child else 0
            assert body is not None
            select = choices.get(pc)
            if k == duty and pc == reject:
                rejected = True
            if rejected:
                assert k == duty
                if pc == decide + 2:
                    select = restore
                    rejected = False
                elif pc != reject and pc != decide:
                    assert op in ("rjmp", "ld", "ldi", "sbrs", "andi", "st", "movw", "subi", "sbci")
                    assert not operands(pc).startswith(("r12,", "r13,"))
            if k == snapshot and op in ("sbic", "sbis"):
                assert operands(pc) == "0x18, 0"
                select = pc + 2 + (ins[pc + 2][0] if op == "sbic" else 0)
            successors = ctx["graph"][u]
            if select is not None:
                assert select in {v[0][0] for v in successors}
            paths = []
            for v in successors:
                if select is not None and v[0][0] != select:
                    continue
                rest = walk(k, v, rejected)
                if rest is not None:
                    paths.append(body + rest + edge_cycles(ins, cost, target, u[0], v[0]))
            return max(paths, default=None)

        return walk(duty, after)

    all_channels = bound({})
    zero = bound(channel_zero)
    alone = bound({**channel_zero, **only_zero})
    assert 0 < alone < zero < all_channels
    # Timer0 overflow has just one branch. If the fractional clock
    # before this service is below 122, +3 cannot carry past 124.
    from rx_chain import ENTRY

    (start_pc,) = [p for p, l in labels.items() if l == "__vector_23"]
    pc, clocks = start_pc, ENTRY
    while pc < start_pc + 128:
        n, op, arg = ins[pc]
        if op == "brcc":
            assert pc == start_pc + 48
            assert ins[pc - 10][1] == "lds" and operands(pc - 10).startswith("r19, ")
            assert operands(pc - 6) == "r18, 0x03" and ins[pc - 6][1] == "ldi"
            assert ins[pc - 4][1:] == ("add", "r18, r19")
            assert operands(pc - 2) == "r18, 0x7D" and ins[pc - 2][1] == "cpi"
            clocks += edge_cycles(ins, cost, target, (pc,), (pc + n,))
        else:
            assert op in "push pop in out eor lds ldi add cpi adiw adc sts reti".split()
            clocks += cost(op)
        if op == "reti":
            break
        pc += n
    assert op == "reti" and clocks == 82, clocks
    return dict(
        overflow=clocks,
        cli=hex(cli),
        restore=hex(restore),
        alone=alone,
        zero=zero,
        any=all_channels,
    )
