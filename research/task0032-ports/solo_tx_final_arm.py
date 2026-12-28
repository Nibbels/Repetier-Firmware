"""X44 #2995, from the last nominal E booking to nested TX at retirement.
After solo_tx_drain, same firmware checkout and Arduino archive as solo_tx_last.
"""
from pathlib import Path
import sys

import networkx as nx

import solo_tx_last as last
import solo_adc_idle as idle
import solo_tx_axes as axes


def clocks(ins, irq):
    """Time left after sampling Timer0 in COMPA, including RETI."""
    op = lambda pc: idle.operation(ins, pc)
    cost, target = irq["cost"], irq["target"]
    # Entry to startTimer from either nominal E addition. With zero
    # cooldown it preserves OCR at d <= 1, otherwise writes TCNT0+2.
    for p in (0x2d454, 0x2d4f4):
        assert op(p) == ("lds", "r22, 0x006e") and op(p+4) == ("sbrs", "r22, 1")
        assert ins[p+6][1] == "call" and target(ins[p+6][2]) == 0x2edac
        assert op(p-4) == ("sts", "0x0a35, r24") and op(p-8) == ("sts", "0x0a36, r25")
    assert [op(p) for p in range(0x2ee0e, 0x2ee1a, 2)] == [
        ("ldi", "r24, 0x02"), ("out", "0x15, r24"), ("in", "r18, 0x26"),
        ("in", "r24, 0x27"), ("sub", "r24, r18"), ("cpi", "r24, 0x02")]
    assert ins[0x2ee1a][1] == "brcs" and target(ins[0x2ee1a][2]) == 0x2ee70
    assert [op(0x2ee1c+4*i) for i in range(4)] == [
        ("lds", f"r{20+i}, 0x{0xa3e+i:04x}") for i in range(4)]
    assert [op(0x2ee2e+2*i) for i in range(4)] == [
        ("cpc" if i else "cp", f"r{20+i}, r1") for i in range(4)]
    assert op(0x2ee2c) == ("ldi", "r24, 0x02")
    assert ins[0x2ee36][1] == "breq" and target(ins[0x2ee36][2]) == 0x2ee68
    assert [op(p) for p in range(0x2ee68, 0x2ee74, 2)] == [
        ("add", "r24, r18"), ("out", "0x27, r24"), ("ldi", "r24, 0x02"),
        ("out", "0x15, r24"), ("ori", "r19, 0x02"), ("sts", "0x006e, r19")]
    assert [op(p) for p in (0x2eea4, 0x2eea8, 0x2eeae)] == [
        ("lds", "r22, 0x006e"), ("sbrs", "r22, 1"), ("ret", "")]
    # Pulse at I=36. The 32-bit interval is copied before subtracting
    # the scheduled part from the software cooldown.
    assert [op(0xda54+4*i) for i in range(4)] == [
        ("lds", f"r{20+i}, 0x{0xa3a+i:04x}") for i in range(4)]
    assert [op(p) for p in (0xda86, 0xda88, 0xda8a, 0xdab4)] == [
        ("movw", "r26, r22"), ("movw", "r24, r20"), ("cpi", "r20, 0xff"), ("subi", "r24, 0xff")]
    assert ins[0xda6c][1] == "brne" and target(ins[0xda6c][2]) == 0xda86
    assert ins[0xda92][1] == "brcs" and target(ins[0xda92][2]) == 0xda9c
    assert [op(0xda9c+2*i) for i in range(4)] == [
        ("sbc" if i else "sub", f"r{20+i}, r{24+i}") for i in range(4)]
    assert [op(0xdaa4+4*i) for i in range(4)] == [
        ("sts", f"0x{0xa3e+i:04x}, r{20+i}") for i in range(4)]
    assert target(ins[0xdab6][2]) == 0xda80
    assert [op(p) for p in (0xda80, 0xda82, 0xdae8, 0xdaea)] == [
        ("in", "r25, 0x26"), ("add", "r24, r25"), ("in", "r24, 0x26"), ("subi", "r24, 0xd7")]
    for p, q in ((0xda84, 0xd996), (0xdaec, 0xd996), (0xd99c, 0xd9f2)):
        assert ins[p][1] == "rjmp" and target(ins[p][2]) == q
    assert [op(p) for p in (0xd996, 0xd998, 0xd99a)] == [
        ("out", "0x27, r24"), ("ldi", "r24, 0x02"), ("out", "0x15, r24")]
    suffix = [*range(0xd996, 0xd99e, 2), *range(0xd9f2, 0xda18, 2)]
    assert {ins[p][1] for p in suffix[4:-1]} == {"pop", "out"} and ins[suffix[-1]][1] == "reti"
    for read in (0xda80, 0xdae8):
        assert sum(cost(ins[p][1]) for p in [read, read+2, read+4, *suffix]) == 48
    result = tuple(min(offset*64+edge-48 for edge in range(1, 65)) for offset in (36+1, 256-0xd7))
    assert result == (2321, 2577)
    return result


def qualify(g, start, ins, irq):
    from pwm_sample_state import edge_cycles
    idle.last_slot(ins, irq["target"])
    pulse, direction = clocks(ins, irq)
    h = last.stationary(g, start, ins, irq)
    end = last.retire.node(h, 0x28454)
    assert idle.operation(ins, 0x2d354) == ("sbrc", "r24, 4")
    assert idle.operation(ins, 0x2d35e) == ("sbrs", "r24, 5")
    assert axes.ZERO == {0x310f0: 0x310f2, 0x31100: 0x31114}
    assert [irq["target"](ins[p][2]) for p in axes.ZERO] == [0x31128, 0x31114]
    # The last nominal write is followed by 2d454 or 2d4f4. Exclude a
    # later nominal write, not a second masked attempt or an old flag.
    starts = {last.retire.node(h, p) for p in (0x2d454, 0x2d4f4)}
    assert all(not u[-1] for u in starts)
    order = list(reversed(list(nx.topological_sort(h))))
    edges = {u: [(v, edge_cycles(ins, irq["cost"], irq["target"], u, v)) for v in h[u]] for u in h}

    def distances(extra):
        # A regular pulse or direction change leaves OCIE0A enabled.
        gates = {0x312f0: 0x31312, 0x2eea8: 0x2eeae} | extra
        lo, hi, active = {end: 0}, {end: 0}, {}
        for u in order:
            kids = [(v, t) for v, t in edges[u] if v in hi and v[0] != 0x2d4f0
                    and gates.get(u[0], v[0]) == v[0]]
            if kids:
                lo[u] = min(t+lo[v] for v, t in kids)
                hi[u] = max(t+hi[v] for v, t in kids)
                active[u] = [v for v, t in kids]
        # Include every I=1 node even immediately after SEI.
        seen, after = set(starts), set()
        for u in reversed(order):
            if u not in seen or u == end:
                continue
            seen.update(active[u])
            if u[-1] or u in after:
                after.update(active[u])
        assert end in seen and not any(u[0] == 0x2ee72 for u in after)
        writes = {u[0] for u in seen if ins[u[0]][1] == "sts" and
                  idle.operation(ins, u[0])[1].startswith("0x006e,")}
        assert writes == {0x2ee72}
        assert not {0x2d450, 0x2d4f0} & {u[0] for u in seen}
        assert all(not u[-1] for u in seen if u[0] == 0x2ee72)
        arms = {u for u in seen if u[0] == 0x2ee72}
        assert {u[1][-1]: lo[u] for u in arms} == {0x2d45e: 301, 0x2d4fe: 312}
        assert {u[0]: lo[u] for u in starts} == {0x2d454: 299, 0x2d4f4: 310}
        assert lo[last.retire.node(h, 0x2ca4e)] == 5
        choices = [hi[u] for u in seen if u[-1]]
        return len(choices), max(choices)

    assert 4*64 < 299-5 and 3*64 < 301-5
    totals = []
    for z in ({}, axes.ZERO):
        for motion in ({}, {0x2d35e: 0x2d360}, {0x2d354: 0x2d358}):
            n, elapsed = distances(z | motion)
            # Other IRQ clocks after this A and before TX. Negative
            # values mean the corresponding sufficient test does not fit.
            data = (n, elapsed, pulse-elapsed+5-90, pulse-elapsed-363,
                    pulse-elapsed-1125, direction-elapsed-1125)
            totals.append(data)
            print("TX_FINAL_ARM", data, "releaseProof=False", flush=True)
    assert totals == [
        (647, 1423, 813, 535, -227, 29), (391, 1219, 1017, 739, -23, 233),
        (476, 1210, 1026, 748, -14, 242), (647, 1132, 1104, 826, 64, 320),
        (391, 928, 1308, 1030, 268, 524), (476, 919, 1317, 1039, 277, 533)]
    return totals


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    def inspect(g, start, ins, irq, *args):
        qualify(g, start, ins, irq)
    last.retire.axes.phase.run(*(Path(s).resolve() for s in sys.argv[1:]), follow=inspect)
