"""Timer0 deadlines for queued motion and passive waits on the four qualified ELFs.

Intersect the normal paths of timer-waits with the positive motion landmarks
of arrival-cover. WAIT_BOUND also permits the active E poll and inactive
waits with no timer start or retained active slot. Classify every whole
invocation, including either boundary. RETRY_BOUND additionally permits
the fast 512-clock E capacity retry on an active slot.
Exclude Timer3 fault entry, cancellation, external restart, calibration changes, a stale residual and a previous deadline miss.
One fixed I >= 18. Z_RETRY adds the active physical Z rejection. The RX cases are local
checks, not a general E demand or UART deadline proof.
"""

import hashlib
import heapq
import json
import runpy
from unittest.mock import patch

GRID = 4096
DEADLINE = GRID - 64
WRAP = 16384
ENTRY = 10
IN_FLIGHT = 6
PROLOGUE = 24


def sample_lower(z, board, src, ins, root, advance, response):
    """Minimum body time before any autonomous TCNT0 sample. No entry credit."""
    row = json.loads(z.read("task0032/advance-service.json"))["boards"][board]
    assert row["elfSha256"] == hashlib.sha256(z.read(board + "/build/Repetier.ino.elf")).hexdigest()
    # ZIP member order can differ between CI's staging and final package.
    # Preserve multiplicities of all register writes, including three W1Cs.
    def normalized(review):
        writes = sorted(list(w) for w in review["directSourceAssignments"])
        return dict(review, directSourceAssignments=writes)

    reviewed = advance.review_elapsed_arrival_source(z, board + "/build/sketch/")
    assert normalized(row["elapsedArrivalSourceReview"]) == normalized(reviewed)
    assert row["elapsedArrivalSourceReview"]["reviewed"]
    paths = row["linkedComparePaths"]
    assert max(r["readThroughClearUpperCycles"] for r in paths) < 64
    kept, = (r["retainedTarget"] for r in paths if "retainedTarget" in r)
    assert kept["readThroughEnableUpperCycles"] + response < row["flagToNextUnchangedEqualityCycles"]
    samples = {int(r["counterRead"], 16) for r in paths if r["owner"] == "__vector_21"}
    assert len(samples) == 3
    vector, = (int(s.split()[0], 16) for s in z.read(board + "/symbols.txt").decode().splitlines()
               if s.endswith(" __vector_21"))
    queue = [(0, vector)]
    visited, found = set(), {}
    slow = set("push pop lds sts cbi sbi adiw sbiw ld st std".split())
    simple = set("add and andi cp cpc cpi dec eor in inc ldi movw nop out sbc sub subi or".split())
    while queue:
        elapsed, pc = heapq.heappop(queue)
        if pc in visited:
            continue
        visited.add(pc)
        width, op, arg = ins[pc]
        if pc in samples:
            assert op == "in" and arg.split(";")[0].strip().endswith(", 0x26")
            found[pc] = elapsed
            continue
        if op == "reti":
            continue
        nxt = pc + width
        if op.startswith("br") or op == "rjmp":
            heapq.heappush(queue, (elapsed + 2, src["target"](arg)))
            if op == "rjmp":
                continue
        elif op in ("sbrc", "sbrs", "cpse"):
            heapq.heappush(queue, (elapsed + 2, nxt + ins[nxt][0]))
        else:
            assert op in simple or op in slow, op
        heapq.heappush(queue, (elapsed + 1 + (op in slow), nxt))
    assert found.keys() == samples and min(found.values()) == 101

    # A nested selection cannot precede this straight masked T1 prologue.
    # Subtract only its verified minimum from a prefix spanning two selections.
    pc, clocks = root[0], 0
    while clocks < PROLOGUE:
        width, op, arg = ins[pc]
        assert op in ("push", "in", "eor")
        clocks += 1 + (op == "push")
        pc += width
    return min(found.values())


def idle_contract(z, board):
    """Source gates for the suffix-to-front condition on passive waits."""
    base = board + "/build/sketch/"
    code = z.read(base + "StepExecutor.cpp").decode()
    queue = z.read(base + "MoveQueue.h").decode()
    hal = z.read(base + "HAL.cpp").decode()
    output = z.read(base + "ExtrusionOutput.h").decode()
    assert "return queue.active() != nullptr;" in queue and queue.count("active_ = &") == 1
    assert "void releaseFront() { active_ = nullptr; }" in queue
    assert "active_ = nullptr;" in queue.split("void retireFront() {")[1].split("}")[0]
    assert code.count(".activateFront()") == 2
    assert "finishMove(move,true);\n            PrintLine::queue.activateFront();" in code
    assert "updateAdvanceSteps(move,0);\n    finishMove(move,true);" in code
    assert "if (move == nullptr)" in code and "move = queue.activateFront();" in code
    assert "if (!PrintLine::hasActiveQueuedMove())" in hal
    assert "Printer::extrusionOutput.onIdleTick();" in hal
    assert "else if (leadSteps_) {" in output and "if (difference) {" in output
    assert "if (uint16_t(q) && steps<leadSteps_ && pendingSteps_<=0) ++steps;" in output


def include_waits(parts, motion, idle):
    """Expand admission by whole invocations, including the boundary pair.

    The E-tail wait has no startTimer call (timer-waits checks every
    fragment). For idle, intersect its inactive class with the graph
    excluding startTimer. The latter exclusion is an explicit premise.
    Neither new class spends a restart. Keep the original bounds on
    possible restarts in a moving suffix and in a new prefix.
    """
    cycles, starts = motion
    quiet, no_arms = idle
    assert max(no_arms[0]) == 0
    assert parts["wait"][3] == [None] * 23
    assert parts["empty"][3][:8] == [None] * 8

    def choose(rows):
        moving, poll, inactive, off = rows
        eligible = (moving, poll, min(inactive, off) if None not in (inactive, off) else None)
        return max((n for n in eligible if n is not None), default=None)

    combined = [[choose(values) for values in zip(*family, strict=True)] for family in
                zip(cycles, parts["wait"], parts["empty"], quiet, strict=True)]
    assert combined[3][:8] == [None] * 8
    # An inactive return, by definition, retains no active slot. Only
    # Timer1 can activate it. The next invocation must cross the inactive
    # front gate or take a CMP continuation. A moving or E-tail return
    # may instead retain the slot, so keep its unrestricted next prefix.
    other = [max(a, b) for a, b in zip(cycles[2], parts["wait"][2], strict=True)]
    return (combined, starts), (other, parts["empty"][2], parts["front"][1])


def cover(curves, motion, fg, pwm, cpu, write, latency, *, long, ordered=None, retry=None, triple=False):
    # Every eligible path belongs to each graph. Use the tighter upper
    # value for each fragment without splicing their control flow.
    normal, arms = curves
    moving, starts = motion
    fragment, prefix, suffix, full = (
        [min(a, b) if None not in (a, b) else None for a, b in zip(x, y, strict=True)]
        for x, y in zip(normal, moving, strict=True)
    )
    assert full[:8] == [None] * 8 and arms[1][7] == 0
    a = cpu(21)
    low = max(cpu(v) for v in (23, 25, 26))
    carry = max(a, low)

    # Gap after an autonomous selection = body to sample + (chunk+1)
    # prescaled ticks + at least one cycle to the delayed compare flag.
    # I>=255: pair each short last chunk with the preceding 254.
    # At the left boundary one gap may have only a one-tick chunk.
    gap = latency + 64 * (1 + (40 if long else 18)) + 1
    shortfall = 39 * 64 if long else 0

    def span(gaps):
        return max(0, gaps * gap - shortfall)

    def fresh_limit(prior_b):
        # At uninterrupted visibility a new T1 buys every open instruction
        # with a nested return. Stop BEFORE the proposed final selection.
        # A first sticky B and its immediate successor cost no spacing.
        for n in range(1, 9):
            for b in range(min(n, prior_b) + 1):
                count = n - b
                elapsed = max(span(count - 1), (b - 2) * GRID)
                before = []
                if count:
                    before.append((count - 1) * a + pwm(b))
                if b:
                    before.append(count * a + pwm(b - 1))
                if elapsed <= prefix[n - 1] - PROLOGUE + max(before):
                    break
            else:
                return n - 1
        raise AssertionError("fresh Timer1 could finish")

    limits = {b: fresh_limit(b) for b in range(6)}

    # The ordinary/idle/poll full curves need at least eight opens.
    # A rejected E slot uses a 512-clock fast return before booking,
    # retaining the active slot. It has no timer start. Its boundary
    # pieces fit the existing curves, but a whole can finish earlier.
    if retry is not None:
        assert ordered is not None
        for actual, ceiling in zip(retry[:3], (fragment, prefix, suffix), strict=True):
            assert all(x <= y for x, y in zip(actual, ceiling, strict=True))
        assert all(x <= y for x, y in zip(retry[2], ordered[0], strict=True))
        need = 4 if triple else 2
        assert retry[3][:need] == [None] * need and retry[3][need]
        assert limits[0] == 1 + int(long) and max(limits.values()) < 8
        whole_cost = ENTRY + max(t for t in retry[3] if t is not None)
        assert whole_cost in ((746, 925) if triple else (744, 923))
        if triple:
            # Even a close COMPA pair cannot buy a complete retry.
            # Every fresh whole therefore spends at least one B return.
            assert limits[0] < need
            assert list(limits.values()) == sorted(limits.values())
        if long and not triple:
            # One closely spaced A pair may use a final short chunk.
            # No complete 254-tick predecessor fits inside a wrap.
            assert latency + 64 * 255 + 1 > WRAP
            assert prefix[1] + a < gap
            # At the first B deadline a B-free whole with two A must
            # contain the first pair (no room for its predecessor).
            # Before a third A: finish A and the retry, allow foreground
            # and the next prefix with no more nested returns. Even a
            # second whole is impossible before the third selection.
            # With only this A pair available to two nested returns,
            # charge exactly two opens for the whole, not its 22-open
            # price. All other windows keep the unrestricted whole cost.
            pair_cost = ENTRY + retry[3][2]
            assert pair_cost <= whole_cost
            assert a + pair_cost + fg[6] + prefix[0] + 2*ENTRY + IN_FLIGHT + low < gap

    def internal(count, b):
        # A single intersecting T1. Just before the first extra A, no
        # more than these opens and two startTimer calls are available.
        k = 1 + count + b
        assert arms[0][k] <= 2
        return fragment[k] + ENTRY + count * a

    def crossing(w, u):
        if ordered is None:
            return suffix[w] + prefix[u]
        other, empty, front = ordered
        retained = min(suffix[w], other[w]) + prefix[u]
        released = min(suffix[w], empty[w]) + min(prefix[u], front[u])
        return max(retained, released)

    def external(count, b):
        # Initial suffix, optional whole retries, and final prefix.
        # Spend each nested return once. Each returning T1 also buys
        # one foreground instruction. The curves price the opens.
        best = 0
        for i in range(count + 1):
            fresh = min(limits[b], i + b)
            if long and not triple and not b and i > 2:
                # Two nested A in this prefix require a short final gap.
                # Three A in the first window cannot contain its 254-tick
                # predecessor, even reaching back over a full A carry.
                assert limits[b] <= 2 and prefix[1] + a < gap
                assert DEADLINE + a < 254 * 64
                fresh = min(fresh, 1)
            pool = i + b + 1
            # Count only complete fresh retries while a lower-priority
            # flag is continuously pending. The initial suffix is extra.
            # On three-entry Solo each whole needs four returns, including
            # a B. Only the older two-return curve admits a close A pair
            # without a B. Do not spend that exception twice.
            returns = 4 if triple else 2
            whole_limit = min(b + int(long and not triple), (i + b)//returns) if retry is not None else 0
            if long and not triple and not b and i > 2:
                whole_limit = 0
            for whole in range(whole_limit + 1):
                # If a whole consumed the exceptional pair but used
                # no B, up to b-whole+1 B remain for the last prefix.
                # Charge the full fresh limit whenever any B remains.
                prefix_cap = 1 if whole > b else fresh
                if not long or triple:
                    prefix_cap = limits[b-whole]
                opens = min(fresh, prefix_cap, i + b - returns*whole)
                for u in range(opens + 1):
                    for w in range(pool + 1 - u - returns*whole):
                        body = crossing(w, u)
                        if whole:
                            # A passive suffix cannot put an already
                            # active retry in the immediately next T1.
                            body = min(suffix[w], ordered[0][w]) + prefix[u] + whole*whole_cost
                        body += fg[pool + 1 - u - w - (returns-1)*whole]
                        best = max(best, body + 2 * ENTRY + i * a)
        return best

    # Stop at the first gap in continuous B occupancy. A RETI before
    # the next B flag starts a new busy window at that flag. These
    # charges require no uncounted interrupt or external E restart.
    writes = []
    for j in range(3):
        length = DEADLINE - 1 + j * GRID
        free = 1 + (length + shortfall) // gap
        prior = pwm(j) + carry
        if j == 2:
            prior = max(prior, pwm(3))
        inside = internal(free + 2, j) + prior
        # A returning initial T1 cannot have restarted A within this
        # allowance. A fresh one cannot reach a restart or its RETI.
        assert starts[2][1 + free + 2 + j] == 0
        if j:
            outside = external(free, j) + prior
        else:
            # Include an A already running by measuring from its selection.
            # Charge a lower carry as well. Exclude the next selection
            # using work available up to, but excluding, its own body.
            for n in range(1, free + 2):
                outside = external(n, 0) + low
                if outside + IN_FLIGHT < span(n):
                    break
            else:
                raise AssertionError("A carry unresolved")
        upper = max(inside, outside) + IN_FLIGHT + write - j * GRID
        assert upper < DEADLINE, (j, upper)
        writes.append(max(0, upper))

    # From wrap, allow four new B flags plus a carry. Retain the two
    # restart allowances also for a returning initial invocation.
    cap = 1 + (WRAP - 1 + shortfall) // gap + 2
    assert starts[2][1 + cap + 5] <= 2
    work = max(internal(cap, 5), external(cap, 5))
    wrap = work + carry + 64 + ENTRY + pwm(5) + low + IN_FLIGHT
    assert wrap < WRAP
    return writes, wrap


def verify(z, tools, board, src, q, foreground, advance, response, windows, *, triple=False):
    """Reuse the pinned graphs, reprice the B event mix and the actual image."""
    assert foreground["maskedCalleesAllClosed"] and not foreground["unresolvedContexts"]
    assert not foreground["changedReturnIContexts"]
    assert foreground["maxInFlightInstructionCycles"] == IN_FLIGHT
    fg = foreground["cumulativeForeground"]["maxForegroundClocksByOpenInstructionCount"]
    assert len(fg) == 64
    own = {}
    for v in (21, 22, 23, 25, 26, 32):
        row = q[str(v)]
        assert not row["interruptOpenSites"] and not row["unresolvedOwnCpuCycles"]
        own[v] = ENTRY + row["ownCpuBodyCycles"]

    def load(name):
        path = tools / ("task0032-" + name + ".py")
        if triple and name in ("timer-waits", "wait-edges"):
            from joint_timer import observer
            return observer(path, name)
        return runpy.run_path(str(path))

    def timed(*args, **kwargs):
        return cover(*args, **kwargs, triple=triple)

    carry = load("timer-carry")
    runpy.run_path(str(carry["ANALYSIS"] / "slow-e-overflow.py"))["source_identity"](z, board)
    for seed, pair in ((64, (4032, 64)), (95, (2048, 2048))):
        before, after = carry["geometry"](seed)
        assert (before, after) == pair and max(own[v] for v in (23, 25, 26, 32)) < before
        assert carry["carry"](before, own[22]) == 1 and len(range(after, WRAP, GRID)) == 4
    event = q["22"]["eventCostDiagnostic"]
    phase = event["phaseAndRearmDiagnostic"]
    assert phase["compareSpacingCycles"] == GRID and phase["compareFlagDelayCycles"] == 64
    assert phase["visibleFlagToNextEqualityCycles"] == DEADLINE
    write = ENTRY + phase["bodyThroughOcr0bWriteUpperCycles"]
    assert event["candidateMinAverageSpacingInvocations"] == dict(
        heaterFrame=128, compensation=62, adcPublication=32, keyScan=2)
    extra = event["eventSurchargeCycles"]
    base = ENTRY + event["baseBodyCycles"]
    for path in event["pathClasses"]:
        assert ENTRY + path["bodyCycles"] <= base + sum(extra[k] for k in path["events"])

    # No more than five consecutive B invocations. Key work can cluster
    # twice in a row. Other periodic events occur at most once each.
    def pwm(n):
        if not n:
            return 0
        assert 1 <= n <= 5
        keys = max(sum(bool((start + 2*i) & 4) for i in range(n)) for start in range(256))
        return min(n * own[22], n * base + sum(extra.values()) + (keys - 1) * extra["keyScan"])

    assert all(pwm(i) < pwm(i+1) for i in range(5))
    arm, = (int(s.split()[0], 16) for s in z.read(board + "/symbols.txt").decode().splitlines()
            if " ExtrusionOutput::startTimer(" in s)
    moving, waits, edges = load("arrival-cover"), load("timer-waits"), load("wait-edges")
    results = []
    import intergate
    import phasebounds
    import rx_chain
    import z_retry

    rx_paths, prices, groups, gates, retries = [], {}, [], [], []

    solo = {}

    def inspect(graph, root, ins):
        result = src["timer1_exclusion"](graph, root, ins)
        t1 = q["17"]
        assert result == t1["selfMask"]
        import edge_floor

        landmarks = {}
        edge = edge_floor.check(z, board, src, graph, root, ins, landmarks=landmarks, triple=triple)
        print("EDGE", board, edge, flush=True)
        blocked = src["admission_blocked_states"](graph, ins)
        assert len(blocked) == t1["cumulativeAdmission"]["blockedStates"]
        latency = sample_lower(z, board, src, ins, root, advance, response)
        curves, parts = waits["classes"](z, board, src, graph, root, ins, t1, blocked, arm,
                                         moving["paths"], edges["tail"])
        assert parts["etail_poll"] == 1280
        motion = moving["curves"](z, board, graph, root, ins, src, t1)
        idle_gate = int(t1["pendingAdvanceGate"]["idleCorrectionAdmissionGate"], 16)
        passive = waits["complete_path_subgraph"](graph, root, {u for u in graph if u[0] == arm})
        idle = moving["paths"](passive, root, ins, blocked, {idle_gate}, arm, src["cost"])
        idle_contract(z, board)
        expanded, ordered = include_waits(parts, motion, idle)
        xef = rx_chain.xef_paths(graph, root, ins, blocked, arm, src, moving["paths"], **landmarks)
        pre, resume = intergate.entry(graph, root, ins, t1, src, **landmarks, triple=triple)
        quiet = intergate.entry(graph, root, ins, t1, src, **landmarks, inactive=(z, board), triple=triple)
        tail = intergate.suffix(z, board, graph, ins, src)
        if triple:
            import joint_prefix
            solo.update(joint_prefix.foreground(ins, src["cost"], src["target"], windows))
        gates.append((pre, resume, tail, quiet))
        rx_paths.append((curves, expanded, parts, xef))
        for long in (False, True):
            args = fg, pwm, own.__getitem__, write, latency
            results.append(timed(curves, motion, *args, long=long))
            broad = timed(curves, expanded, *args, long=long, ordered=ordered)
            assert all(x <= y for x, y in zip(results[-1][0], broad[0], strict=True))
            assert results[-1][1] <= broad[1]
            print("WAIT_BOUND", board, "long" if long else "short", broad,
                  "releaseProof=False", flush=True)
            retry = timed(curves, expanded, *args, long=long, ordered=ordered,
                          retry=parts["fast_retry"])
            assert all(x <= y for x, y in zip(broad[0], retry[0], strict=True))
            assert broad[1] <= retry[1]
            print("RETRY_BOUND", board, "long" if long else "short", retry,
                  "releaseProof=False", flush=True)
        retries.append((curves, expanded, ordered, parts, args))
        return result

    capture = rx_chain.pwm_prices(
        tools, src["event_costs"], q["22"], board, src["target"], prices, groups, windows
    )
    with patch.dict(src["inventory"].__globals__, timer1_exclusion=inspect, event_costs=capture):
        src["inventory"](z, board, constant_pwm=True)
    assert len(results) == 2 and len(rx_paths) == 1
    rx_chain.check(z, board, q, own, *rx_paths[0], prices, triple=triple)
    observed = gates[0]
    if triple:
        from joint_timer import conservative
        import joint_prefix
        pre, _, tail, quiet = observed
        end = joint_prefix.check(solo, windows, groups, own, pre, quiet, tail)
        _, _, _, _, (_, _, _, _, latency) = retries[0]
        joint_prefix.arrivals(end, latency, GRID, WRAP, advance)
        observed = conservative(*observed)
    phasebounds.check(board, fg, windows, groups, own, *observed)
    z_retry.check(z, board, timed, *retries[0], prices, triple=triple)
    return results


def check(args, z, irq, ctx, mask, advance, price):
    assert (advance.DIRECTION_DELAY, advance.CHUNK, advance.PRESCALE) == (40, 254, 64)
    assert advance.phase_replay()["earliestFlagAfterCounterReadCycles"] == 129
    boards = ("RF2000-X44",) if args.single else ("RF2000-X44", "RF1000", "RF2000", "RF2000v2")
    for board in boards:
        windows = {}
        q, m, response = price(z, board, irq, ctx, mask, advance, windows=windows)
        bounds = verify(z, args.harness / "tools", board, irq, q, m, advance, response, windows)
        print("INTERVALS", board, "18..254", bounds[0], "255..max", bounds[1],
              "releaseProof=False", flush=True)
