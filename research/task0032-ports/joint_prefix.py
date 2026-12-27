"""One continuous RX backlog on the Solo three-opening image.

No older byte, nonterminal foreground, normal ownership as in intervals.
Start at the first byte completion. Charge at most one each of COMPB,
overflow and COMPA (the latter only after RX1 selection in the hot case).
One fresh T1 of intergate's active X/E or idle class, or none. It cannot
return before the last used gate. No other competitors, including TX.
A gap in RX backlog starts another window and needs fresh premises.
"""
from itertools import permutations

from rx_chain import BYTE, GAP, READ, consecutive


def envelope(g, gate, prices, *, late):
    """Spend each return once, either in the foreground or in T1."""
    assert len(g) == len(gate) == 7
    assert all(list(v) == sorted(v) for v in (g, gate))
    work = []
    for i in range(4):
        # Even if the service mix maximizing a later prefix changes,
        # charge all competitors permitted so far at that ordinal.
        a = int(i >= late)
        k = i + 2 + a
        cpu = max([g[k]] + [g[j] + gate[k-j] for j in range(k + 1)])
        work.append(cpu + prices["O"] + prices["B"] + a * prices["A"])
    return consecutive(work, prices["R"])


def independent(g, gates, prices, *, late):
    """Explicitly interleave four services and all optional interferers.

    A service absent from the continuous window can be placed after the
    fourth RX. Enumerate the T1 entry separately, including no entry.
    Stop as soon as the preceding RX has returned before the next byte.
    """
    maxima = [0] * 4
    for order in sorted(set(permutations("BOARRRR"))):
        if late and order.index("A") < order.index("R"):
            continue
        for split in range(len(order)+1):
            for gate in gates:
                used = count = 0
                for pos, event in enumerate(order):
                    if event == "R":
                        body = g[pos] if pos < split else g[split] + gate[pos-split]
                        read = used + body + READ
                        if read >= (count + 2) * BYTE:
                            return None
                        maxima[count] = max(maxima[count], read)
                        count += 1
                        if used + body + prices["R"] < count * BYTE:
                            break
                    used += prices[event]
                else:
                    # No cut before the end of the available prefixes.
                    return None
    return [t for t in maxima if t]


def foreground(ins, cost, target, profiles):
    """Start at the end of the positive grant CLI, or in a short_one region."""
    # The heater mask already includes the RJMP after SREG restore.
    # After an early selection the RJMP may itself be the first return
    # instruction. Either way, <=2 additional clocks per further return.
    grant = profiles["heater"]
    pc = int(grant["restore"], 16)
    assert ins[pc][1] == "out" and ins[pc+2][1] == "rjmp"
    epilogue = target(ins[pc+2][2])
    assert cost("pop") == cost("rjmp") == 2
    assert all(ins[epilogue+2*i][1] == "pop" for i in range(6))
    # short_one excludes every STOP and SHORT transaction in mask_windows.
    # Allow one initial in-flight instruction and one open per return.
    return {"grant": [grant["any"] + 2*i for i in range(7)],
            "short": profiles["short_one"][1:8]}


def check(g, profiles, events, own, pre, quiet, tail):
    """Use adc_phase.keys with the full idle Z path and fresh active X/E."""
    active, idle = pre, quiet[2][0]
    gate = [max(x, y) for x, y in zip(active, idle, strict=True)]
    assert gate == [172, 173, 174, 349, 432, 859, 861]
    prices = dict(A=own[21], O=own[23], R=own[25], B=max(profiles["keys"].values()))
    assert prices == dict(A=262, O=87, R=86, B=588)
    assert prices["B"] < events[0][12] and prices["B"] > events[0][4]
    returns = []
    for name, curve in g.items():
        def price(b, late=1):
            return envelope(curve, gate, dict(prices, B=b), late=late)

        def audit(b, late=1):
            return independent(curve, (active, idle), dict(prices, B=b), late=late)

        cap = 2*BYTE - 1 - READ - max(curve[j] + gate[2-j] for j in range(3)) - prices["O"]
        assert price(cap) and price(cap+1) is None and audit(cap+1) is None
        assert cap == {"grant": 590, "short": 588}[name]
        assert price(events[0][12]) is None and price(prices["B"], 0) is None
        bounds = price(prices["B"])
        reads = audit(prices["B"])
        assert [x for x, _ in bounds] == reads
        assert bounds[-1][1] < len(bounds)*BYTE
        returns.append(bounds[-1][1])
        print("SOLO_ADC_Z", name, "limit", cap, "chain", bounds, "releaseProof=False")
    # Generic admission envelope with <= GAP extra foreground clocks
    # per further selection. The initial foreground cut and B are
    # additive. Before the cut there may be an old T1 suffix if every
    # clock of it is also charged here and no other work is omitted.
    assert GAP == 6 and tail[1:] == (215, 501)
    for gates, name, caps in ((active, "active", (548, 975)), (idle, "idle", (660, 975))):
        for late, cap in enumerate(caps):
            base = [GAP*i for i in range(7)]
            limit = dict(prices, B=cap)
            result = envelope(base, gates, limit, late=late)
            assert result[0][0] == 2*BYTE - 1
            # A different split can maximize each prefix. Some splits
            # have already drained by RX4, so the common-split oracle
            # may be strictly tighter for the fourth bound.
            actual = independent(base, (gates,), limit, late=late)
            expected = {
                ("active", 0): [1279, 1448, 1540],
                ("active", 1): [1279, 1875, 1967, 2059],
                ("idle", 0): [1279, 1371, 2073, 2161],
                ("idle", 1): [1279, 1686, 2388, 2476],
            }
            assert actual == expected[name, late]
            assert all(x <= y for x, (y, _) in zip(actual, result, strict=True))
            assert envelope(base, gates, dict(limit, B=cap+1), late=late) is None
            assert independent(base, (gates,), dict(limit, B=cap+1), late=late) is None
            example = (tail[2] + GAP + events[0][0] if late else
                       tail[1] + GAP + events[0][0] if name == "active" else GAP + prices["B"])
            row = envelope(base, gates, dict(limit, B=example), late=late)
            assert row and example <= cap
            print("SOLO_PREFIX", name, "late", late, "limit", cap, "example", example, row,
                  "releaseProof=False")
    assert len(returns) == 2
    return max(returns)


def arrivals(end, latency, grid, wrap, advance):
    """Sufficient age cuts for the two hot rows, not a global invariant.

    Use a running timer with correctly rearmed B, no active ISR at
    the cut, no older coalescence, no new A activation or E restart.
    Under the late-A premise either RX1 ends the window or its return
    is at least one byte time from the cut. A cannot nest in RX.
    Until a first excess event, the smaller workload bounds apply.
    """
    assert end == 2535 < 4*BYTE
    assert (grid, wrap) == (4096, 16384)
    age = []
    for period in (grid, wrap):
        oldest = period - end - 1
        assert oldest >= 0 and period - oldest > end
        assert period - (oldest + 1) == end
        age.append(oldest)
    assert age == [1560, 13848]

    # Sole autonomous chunk for I=28..254, or a full direction delay.
    # Do not use for a short leftover from a previous long interval.
    assert (advance.DIRECTION_DELAY, advance.PRESCALE, advance.CHUNK) == (40, 64, 254)
    assert latency == 101

    def earliest(interval):
        return BYTE + latency + (min(interval, advance.DIRECTION_DELAY) + 1)*advance.PRESCALE + 1

    assert earliest(27) == 2534 <= end
    assert all(earliest(i) > end for i in range(28, advance.CHUNK+1))
    assert earliest(36) == 3110
    print("SOLO_ARRIVALS", "age BO", age, "next A at I=36", earliest(36),
          "end", end, "releaseProof=False")
