"""Timer0 windows with a physical Z retry on an already active slot."""


def pwm_costs(table, unrestricted):
    """Cost up to five consecutive B invocations, including a possible carry.

    Retain both wrap handlings per invocation as in RX_CHAIN. Heater frame,
    compensation and publication can each occur once in this span. Allow
    even incompatible phases of these three with each other. Key work can
    occur up to twice in a row. Do not mix individual event surcharges with
    a maximum path that already contains the same event.
    """
    assert set(table) == {m for m in range(16) if m & 9 != 9}
    costs = [0]
    state = {(0, 0): 0}
    for size in range(1, 6):
        result = {}
        # Carry every predecessor, even if it exceeds the key limit at
        # a shorter length. Apply the key limit only to the whole window.
        for (used, keys), value in state.items():
            for mask, clocks in table.items():
                once = mask & 7
                if used & once:
                    continue
                key = used | once, keys + int(bool(mask & 8))
                result[key] = max(result.get(key, 0), value + clocks)
        state = result
        limit = max(sum(bool((start + 2 * i) & 4) for i in range(size)) for start in range(256))
        upper = max(t for (_, keys), t in state.items() if keys <= limit)
        costs.append(min(upper, unrestricted(size)))
    # Independent exhaustive enumeration. Each of the three rare events
    # either has one position or is absent. Enumerate the key positions
    # directly, with no reuse of the DP recurrence.
    from itertools import combinations, product

    for n, bound in enumerate(costs[1:], 1):
        peak = 0
        for places in product(range(n + 1), repeat=3):
            sequence = [0] * (n + 1)
            for bit, where in enumerate(places):
                sequence[where] |= 1 << bit
            for count in range((0, 1, 2, 2, 2, 3)[n] + 1):
                for keys in combinations(range(n), count):
                    if places[0] in keys:
                        continue
                    peak = max(peak, sum(table[sequence[j] + 8 * (j in keys)] for j in range(n)))
        assert bound == min(peak, unrestricted(n))
    assert all(a < b for a, b in zip(costs, costs[1:]))
    return costs


def check(z, board, cover, curves, expanded, ordered, parts, args, table, *, triple=False):
    """Use timer-waits' checked Z-bit exclusion, not the fast E path."""
    prefix = board + "/build/sketch/"
    code = z.read(prefix + "StepExecutor.cpp").decode()
    before = code.split("if (move->isZMove() && errors.value[Z_AXIS] < move->delta[Z_AXIS])", 1)[1]
    admit = before.split("// Do not partially execute", 1)[0]
    assert "ZMotion::physicalRetryAt(minimumStepIntervalTicks)" in admit
    assert "if (retry)" in admit and "return retry;" in admit
    assert (
        "physicalClock_.retryAt(pending ? uint16_t(TCNT1) : phase, pending, minimumTicks)"
        in z.read(prefix + "ZMotion.h").decode()
    )
    # Both capacity rejection and Z rejection retain the same active
    # slot. A long Z return cannot take the between-slot correction.
    retry = parts["admission_retry"]
    need, first, peak = (4, 874, 915) if triple else (2, 872, 913)
    assert retry[3][:need+1] == [None] * need + [first]
    assert max(n for n in retry[3] if n is not None) == peak
    assert parts["retry"][3][need] > peak
    assert all(
        a <= b
        for e, r in zip(parts["fast_retry"], retry, strict=True)
        for a, b in zip(e, r, strict=True)
        if a is not None
    )
    other, empty, front = ordered
    retained = [max(u, v) for u, v in zip(other, retry[2], strict=True)]
    fg, pwm, cpu, write, latency = args
    costs = pwm_costs(table, pwm)
    for long in (False, True):
        answer = cover(
            curves,
            expanded,
            fg,
            costs.__getitem__,
            cpu,
            write,
            latency,
            long=long,
            ordered=(retained, empty, front),
            retry=retry,
        )
        print(
            "Z_RETRY",
            board,
            "long" if long else "short",
            costs,
            answer,
            "releaseProof=False",
            flush=True,
        )


def rx(board, prices, retry, continuation, ordinary, own):
    """Local UDR completion chains on a physically rejected active slot."""
    from rx_chain import chain, price, threshold

    a, ovf, rx, tx = (own[v] for v in (21, 23, 25, 26))
    mixed = price(retry, [ordinary, retry], continuation, False)
    fresh = price(retry, [ordinary, retry], continuation, True)
    held = price(retry, [retry, continuation], continuation, True)
    assert all(x <= y <= z for x, y, z in zip(held, fresh, mixed, strict=True))
    limits = [
        threshold(mixed, 1, rx),
        threshold(held, 1, rx),
        threshold(held, 2, rx),
        threshold(fresh, 0, rx, True),
    ]
    assert chain(mixed, 0, 0, rx, True) is None
    tests = {
        "a": chain(mixed, 1, a, rx),
        "held_pwm": chain(held, 1, prices[0], rx),
        "held_ot": chain(held, 2, ovf + tx, rx),
    }
    assert all(tests.values()) and chain(held, 1, prices[4], rx) is None
    print("Z_UART", board, limits, tests, "releaseProof=False", flush=True)
