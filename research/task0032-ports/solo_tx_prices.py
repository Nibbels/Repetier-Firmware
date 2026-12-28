"""X44 #2995, one A at most at the 56 nested TX sites reaching foreground.

Use after solo_tx_spacing with its three arguments and the pending-compare
conditions. I=36. No foreground rearm. Keep the RX read deadline strict.
"""
from functools import cache
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch
from zipfile import ZipFile

import solo_tx_spacing as spacing

grid, phase = spacing.fresh.grid, spacing.fresh.phase
FULL = phase.FULL


def linked(archive):
    # solo_tx_phase reruns m.linked (UART), lease_bound and solo_pair.linked.
    # After the fault path is eliminated for pulses, the prior longest A
    # costs 236. The branch for an interval >=255 is impossible at I=36.
    with ZipFile(archive) as z:
        elf = z.read(grid.m.BOARD + "/build/Repetier.ino.elf")
        assert sha256(elf).hexdigest() == grid.m.ELF
        code = elf[148:]
        uart = json.loads(z.read("task0032/linked-transport.json"))["boards"][grid.m.BOARD]
        assert (uart["rx_max_cycles"], uart["udre_max_cycles"]) == (82, 84)
        assert all(r["first_read"] == r["last_read"] == [33] for r in uart["rx"])
        assert [(r["cycles"], r["first_write"]) for r in uart["udre"]] == [
            ([61], []), ([74, 78, 84], [42])]
        assert "00800629 00000001 B UsbSerial::lossFlags_" in z.read(
            grid.m.BOARD + "/symbols.txt").decode()
        # Linked nonempty TX at completed UDR write +42. SUBI, ANDI, STS,
        # LDS lossFlags_, SBRS r25,7, RJMP to the common epilogue for bit 7=0.
        assert code[0x29f40:0x29f50].hex() == "8f5f8f7380936b069091290697ffe6cf"
        assert code[0x29f1c:0x29f32].hex() == "ff91ef919f918f910f900bbe0f900fbe0f901f901895"
        assert 0x29f50 + 2*(0xfe6-0x1000) == 0x29f1c
        assert 42 + (1+1+2+2+1+2) + (8*2+2+5) == 74
        q = json.loads(z.read("task0032/irq-cpu.json"))["boards"][grid.m.BOARD]
        assert q["25"]["interruptOpenSites"] == 0
    assert phase.LATCHED == (236, 84, 2531) and 61 + 2470 == 2531
    assert 4*640 == 2560 and 2559-82 < 2531


@cache
def allowed(times, b, *, rx=82, a=233, tx=84, end=2560, earliest=1):
    """As in solo_tx_grid, including its independent permutation check.

    The latest *selection* of RX is <= end-1-rx. No second autonomous A
    can win before that selection. A subsequent flag cannot interrupt RX.
    """
    assert end in (2531, 2560) and rx in (82, 86) and end-1-rx < 2531
    assert 0 < earliest <= 2531 and a in (147, 158, 161, 164, 188, 202, 233, 236) and tx in (74, 84)
    waiting = [FULL] + [0]*7
    bad = 0
    for n in range(4):
        later = [0]*8
        for used in range(8):
            bits = waiting[used]
            if not bits:
                continue
            t = tx + times[used.bit_count()+n] + rx*n
            t += a*bool(used&1) + b*bool(used&2) + 87*bool(used&4)
            if t+33 >= (n+2)*640 or t+rx >= end:
                bad |= bits
                continue
            if t+rx >= (n+1)*640:
                later[used] = bits
            if not used & 1 and t >= earliest:
                waiting[used|1] |= bits
            for event in (2, 4):
                if not used & event:
                    waiting[used|event] |= bits & phase.visible(event, t)
        waiting = later
    assert not any(waiting)

    other = 0
    charge = dict(A=a, B=b, O=87, R=rx)
    for order in grid.ORDERS:
        limit_b = limit_o = phase.PERIOD
        paid, reads = tx, 0
        for event, slot in zip(order, times, strict=True):
            tick = paid+slot
            if event == "R":
                reads += 1
                if tick+33 >= (reads+1)*640 or tick+rx >= end:
                    other |= phase.mask(limit_b, limit_o)
                    break
                if tick+rx < reads*640:
                    break
            elif event == "A":
                if tick < earliest:
                    break
            elif event == "B":
                limit_b = tick
            else:
                limit_o = tick
            paid += charge[event]
        else:
            raise AssertionError(order)
    assert bad == other
    return FULL ^ bad


def check(archive, rows, prices, lower, curves, possible, active, returns, endings, gap, pending):
    linked(archive)
    limits = (12, 73, 185, 186, 870, 872, 874)
    selected = {p: spacing.profile(r, active, returns, gap, pending) for p, r in curves.items()
                if any(a > b for a, b in zip(r, limits, strict=True))}
    assert len(selected) == 319 and len(lower) == 56 and gap == 13
    parts = grid.geometry()
    guards = [FULL ^ (phase.visible(2, n-1) | phase.visible(4, n-1)) for n in (1532, 2531)]

    # Revisit only pairs open under the earlier calculation. Shorter prices,
    # later release and a later end limit can only remove old failing orders.
    cases = []
    before = [0]*4
    for pc in lower:
        for p, row in selected.items():
            seq = tuple(max([x] + [t+row[i-j] for j,t in endings[pc].items() if j <= i])
                        for i,x in enumerate(rows[pc]))
            prev = sum(part & grid.allowed(seq, b) for part,b in zip(parts, prices, strict=True))
            if prev & guards[0] != guards[0]:
                dms = int(0x9034 <= p < 0x9034+0xdbe)
                cases.append((seq, dms, prev))
                for i, mask in enumerate(guards):
                    if prev & mask != mask:
                        before[2*i] += 1
                        before[2*i+1] += dms
    assert before == [1626, 197, 830, 98]
    print("TX_PRICES", "old", *before, flush=True)
    for name, config, expect in (
            ("end", dict(rx=86, a=236), [1626, 197, 746, 94]),
            ("uart", dict(a=236), [1578, 194, 716, 94]),
            ("i36", {}, [1566, 191, 707, 93]),
            ("no_marker", dict(tx=74), [1425, 177, 668, 92]),
            ("no_A", dict(earliest=2531), [121, 9, 71, 6])):
        counts = [0]*4
        for seq, dms, prev in cases:
            bits = sum(part & allowed(seq, b, **config) for part,b in zip(parts, prices, strict=True))
            assert prev & bits == prev
            for i, mask in enumerate(guards):
                if bits & mask != mask:
                    counts[2*i] += 1
                    counts[2*i+1] += dms
        assert counts == expect
        print("TX_PRICES", name, *counts, "releaseProof=False", flush=True)
        allowed.cache_clear()


def run(root, observer, archive):
    original = spacing.combine
    def collect(*args):
        original(*args)
        check(archive, *args)
    with patch.object(spacing, "combine", collect):
        spacing.run(root, observer, archive)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
