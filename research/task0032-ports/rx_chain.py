"""Finite 250 kbaud RX chains across Timer1 capacity retries and E polls.

Use only with the normal, healthy ownership and CTC premises in intervals.
All competing vectors are charged, even when already in flight. At a
foreground return require an admission opportunity within GAP clocks.
A chain ends at an RX RETI strictly before the next possible completion.
No general foreground, event-count, SRAM ring or print-speed guarantee.
"""
from functools import cache
import json

ENTRY, GAP, BYTE, READ = 10, 6, 640, 33
LIMIT = 7


def pwm_prices(tools, original, q, board, target, output, groups, windows):
    """Reuse the pinned PWM event paths. Only the single image changed."""
    path = tools / "task0032-wait-events.py"
    source = path.read_text()
    pin = "'RF2000-X44': 1125"
    assert source.count(pin) == 1
    env = dict(__file__=str(path), __name__="rx_events")
    exec(compile(source.replace(pin, "'RF2000-X44': 1104"), str(path), "exec"), env)

    def visit(z, prefix, graph, root, ins, labels, cost, dest):
        result = original(z, prefix, graph, root, ins, labels, cost, dest)
        assert dest is target and len(graph) == q["states"]
        assert json.loads(json.dumps(result)) == q["eventCostDiagnostic"]
        import adc_phase

        tables = adc_phase.prices(env["costs"], z, board, graph, root, ins, cost, target, q, windows)
        # One initial TOV3 and one new wrap. No counter recency credit.
        assert not output
        output.update(tables[2])
        groups.extend(tables[:3])
        return result

    return visit


def xef_paths(graph, root, ins, blocked, arm, src, paths, direction, rise):
    """Require the actual X STEP and the two direction decisions from edge_floor."""
    from foreground_open_budget import complete_path_subgraph

    fixed = graph.copy()
    fixed.remove_edges_from((u, v) for u, v in graph.edges
                            if u[0] in direction and v[0] != direction[u[0]])
    # An excluded branch must not turn a non-RETI into a terminal.
    dead = {u for u in fixed if not fixed.out_degree(u) and graph.out_degree(u)}
    restricted = complete_path_subgraph(fixed, root, dead)
    assert all(ins[u[0]][1] == "reti" for u in restricted if not restricted.out_degree(u))
    xef, _ = paths(restricted, root, ins, blocked, {rise}, arm, src["cost"])
    return xef


def price(first, following, continuation, clean):
    """Timer1 and foreground charge with at most k non-Timer1 services.

    The pending chain can only pass an open instruction after a nested
    return. Count one such instruction per service in that invocation.
    A foreground service can instead buy another GAP in foreground.
    """
    @cache
    def after(k, first_clean):
        # The cut may be in foreground. Each extra complete fresh Timer1
        # consumes at least two services, so recursion always terminates.
        best = GAP * (k + 1)
        for outside in range(int(first_clean), k + 1):
            # With no intervening service there is no time for a new
            # compare. A sticky flag implies a positive CMP remainder.
            # Only the initial flag test may be assumed clean.
            left = k - outside
            entry = GAP * (outside + 1) + ENTRY
            for _, prefix, _, full in (following if outside else [continuation]):
                best = max(best, entry + prefix[left])
                for used in range(left + 1):
                    if full[used] is not None:
                        assert used >= 2
                        best = max(best, entry + full[used] + after(left - used, False))
        return best

    fragment, prefix, suffix, full = first
    values = []
    for k in range(LIMIT + 1):
        # Arrival during entry, or inside a body (possibly its child).
        # The latter can have one initial in-flight or resumed opcode.
        # Either charge it at GAP or spend an extra open instruction.
        def cut(body, start, j):
            entry = 0 if start[j] is None else ENTRY + start[j]
            return max(entry, min(GAP + body[j], body[j + 1]))

        best = cut(fragment, prefix, k)
        for used in range(k + 1):
            best = max(best, cut(suffix, full, used) + after(k - used, clean))
        values.append(best)
    return values


def chain(curve, count, cycles, rx, occupied=False):
    """Upper read and return for every consecutive pending byte.

    In the occupied case start at the second completion inside a nested
    competitor. Charge its residual cycles separately. Its resumed
    instruction is already the initial opcode of the first fragment.
    """
    assert 0 <= count <= LIMIT and cycles >= 0 and rx >= READ
    return consecutive((body + cycles for body in curve[count:]), rx, occupied=occupied)


def consecutive(work, rx, *, occupied=False):
    """Timing per prefix excluding RX itself. Keep ties at RETI in the chain."""
    assert rx >= READ
    result = []
    for i, body in enumerate(work):
        before = body + i * rx
        read, finish = before + READ, before + rx
        next_byte = (i + 1 - int(occupied)) * BYTE
        if read >= next_byte + BYTE:
            return None
        result.append((read, finish))
        if finish < next_byte:
            return result
    return None


def threshold(curve, count, rx, occupied=False):
    """Largest nonnegative price passing the sufficient test, including ties."""
    def ok(n):
        return chain(curve, count, n, rx, occupied) is not None

    lo, hi = 0, 2 * BYTE
    assert ok(lo) and not ok(hi)
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if ok(mid):
            lo = mid
        else:
            hi = mid
    assert ok(lo) and not ok(lo + 1)
    return lo


def inputs(z, board, q, own):
    wire = json.loads(z.read("task0032/linked-transport.json"))
    tail = json.loads(z.read("task0032/compare-tail.json"))
    assert wire["candidate_sha"] == tail["candidate_sha"] == json.loads(z.read("summary.json"))["sha"]
    assert (wire["character_cycles"], wire["uart_baud"]) == (BYTE, 250000)
    transport = wire["boards"][board]
    assert transport["elf_sha256"] == q["17"]["conditionalOwnCpuBudget"]["elfSha256"]
    assert transport["rx"] and all(r["reads"] == 1 and r["first_read"] == [READ] for r in transport["rx"])
    assert own[25] == 86
    timer = tail["boards"][board]
    assert len(timer["paths"]) == 2
    assert max(r["cycles"] for r in timer["paths"]) == timer["max_cycles"] == 115
    assert 128 - timer["max_cycles"] > GAP
    sketch = board + "/build/sketch/"
    hal = z.read(sketch + "HAL.cpp").decode()
    for marker in ("const uint16_t earliest = TCNT1 + 128U + serviceTicks;",
                   "if (top < earliest) top = earliest;", "stepperWait = delay + 1U;",
                   "stepperWait = CompareDeadline::remaining(delay, actual, TIFR1 & _BV(OCF1A));",
                   "setMotionTimer(delay, remaining != 0);"):
        assert marker in hal
    assert "return nominalTop + 1UL;" in z.read(sketch + "CompareDeadline.h").decode()
    assert "if (pendingNominalExtrusion()) return 1280;" in z.read(sketch + "StepExecutor.cpp").decode()


def check(z, board, q, own, curves, expanded, parts, xef, pwm, *, triple=False):
    inputs(z, board, q, own)
    retry, poll, cmp = (parts[name] for name in ("fast_retry", "etail", "continuation"))
    a, ovf, rx, tx = (own[v] for v in (21, 23, 25, 26))

    def intersect(left, right):
        return [[min(x, y) if None not in (x, y) else None for x, y in zip(l, r, strict=True)]
                for l, r in zip(left, right, strict=True)]

    moving = intersect(curves[0], expanded[0])
    x_step = intersect(moving, xef)
    import z_retry

    z_retry.rx(board, pwm, parts["admission_retry"], cmp, moving, own)
    assert all(row[3][:LIMIT + 1] == [None] * (LIMIT + 1) for row in (moving, x_step, cmp, poll))
    need = 4 if triple else 2
    assert retry[3][:need] == [None] * need and retry[3][need] is not None
    ordinary = [moving, retry]
    stalled = price(retry, ordinary, cmp, False)
    fresh = price(retry, ordinary, cmp, True)
    deposit = price(retry, [x_step, retry, cmp], cmp, True)
    tail = price(poll, ordinary, cmp, False)
    held = price(poll, [poll, cmp], cmp, False)
    assert all(i <= j <= k for i, j, k in zip(deposit, fresh, stalled, strict=True))
    assert all(i <= j for i, j in zip(held, tail, strict=True))
    # heater=1, compensation=2, ADC=4, keys=8. Charge the largest allowed
    # class, not a combination of disjoint event maxima.
    simple = max(pwm[i] for i in (0, 1, 2, 8))
    no_adc = max(v for mask, v in pwm.items() if not mask & 4)
    limits = [threshold(stalled, 1, rx), threshold(deposit, 2, rx),
              threshold(held, 2, rx), threshold(held, 3, rx)]
    checks = {
        "retry_pwm": (stalled, 1, simple),
        "retry_a": (stalled, 1, a),
        "clean_pwm": (fresh, 1, no_adc),
        "clean_xef_ao": (deposit, 2, a + ovf),
        "clean_xef_bo": (deposit, 2, pwm[0] + ovf),
        "poll_pwm": (tail, 1, no_adc),
        "held_bo": (held, 2, no_adc + ovf),
        "held_bot": (held, 3, simple + ovf + tx),
    }
    for key, (work, n, cost) in checks.items():
        result = chain(work, n, cost, rx)
        print("RX_CHAIN", board, key, cost, result, flush=True)
        assert result is not None
        if key == "held_bot":
            assert chain(work, n, max(pwm.values()) + ovf + tx, rx) is None
    # This failure is a limitation of the estimate, not a timed overrun.
    assert chain(stalled, 1, no_adc, rx) is None
    # On a fresh retry with COMPA and overflow the earlier entry
    # now resolves both RX selections within their own deadlines.
    pair = chain(fresh, 2, a + ovf, rx)
    if triple:
        assert pair == [(1097, 1150), (1189, 1242)]
        print("FRESH_A_OVF", board, pair, flush=True)
    else:
        assert pair is None
    residual = [threshold(work, 0, rx, True) for work in (stalled, fresh, tail)]
    print("RX_LIMIT", board, limits, "residual", residual, "XEF", x_step[1][:5],
          "releaseProof=False", flush=True)
