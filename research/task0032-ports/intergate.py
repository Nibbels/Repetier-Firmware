"""Upper time to an RX opportunity on the linked active planar E path."""

from functools import cache


def idle_path(z, board, root, gate, idle, ins, target):
    """Inactive queue gate, saturated edge age and settled Z compensation."""
    base = board + "/build/sketch/"
    assert "if (ageAtEpoch_ == maxAge)" in z.read(base + "ComparePhaseClock.h").decode()
    assert (
        "return pending && !correctionLimited(pending > 0);"
        in z.read(base + "ZMotion.cpp").decode()
    )
    # With saturating age and no new Z pulse, the clock can either skip
    # accounting or take its early return. Never charge the add path here.
    (age,) = {
        pc
        for pc in ins
        if root[0] < pc < gate and ins[pc][1] == "lds" and "<ZMotion::physicalClock_>" in ins[pc][2]
    }
    for i in range(4):
        _, op, arg = ins[age + 4 * i]
        symbol = "ZMotion::physicalClock_" + (f"+{i:#x}" if i else "")
        assert op == "lds" and arg.startswith(f"r{24+i}, ") and f"<{symbol}>" in arg
    assert ins[age + 16][1] == "cpi" and ins[age + 16][2].startswith("r24, 0xFF")
    assert ins[age + 18][1] == "ldi" and ins[age + 18][2].startswith("r16, 0xFF")
    assert [ins[age + i][1:] for i in (20, 22, 24)] == [
        ("cpc", "r25, r16"),
        ("cpc", "r26, r16"),
        ("cpc", "r27, r1"),
    ]
    assert ins[age + 26][1] == "brne" and ins[age + 28][1] == "rjmp"
    assert "maxAge = 0xffffffL" in z.read(base + "ComparePhaseClock.h").decode()
    assert [ins[idle + i][1] for i in (0, 2, 4, 6, 8)] == ["sei", "nop", "nop", "cli", "call"]
    assert "stepSlowedZCompensation" in ins[idle + 8][2]
    slow = target(ins[idle + 8][2])
    # The locked operands match. The sleeping arm also returns false
    # from correctionCanMove, so ensureMotorsReady is not reached.
    for i in range(8):
        _, op, arg = ins[slow + 42 + 4 * i]
        reg = 8 + i if i < 4 else 20 + i
        assert (
            op == "lds" and arg.startswith(f"r{reg}, ") and f"<Printer::zMotion+{12+i:#x}>" in arg
        )
    for i in range(4):
        assert ins[slow + 74 + 2 * i][1:] == ("sbc" if i else "sub", f"r{8+i}, r{24+i}")
    assert ins[slow + 82][1] == "brne"
    assert ins[slow + 100][1] == "call" and "correctionCanMove()" in ins[slow + 100][2]
    assert ins[slow + 104][1:] == ("and", "r24, r24") and ins[slow + 106][1] == "breq"
    assert target(ins[slow + 106][2]) == slow + 118
    assert ins[slow + 110][1] == "call" and "ensureMotorsReady(" in ins[slow + 110][2]
    assert ins[idle + 24][1] == "cli"
    return idle + 24, {age + 26: age + 28}, {slow + 82: slow + 84, slow + 106: slow + 118}


def entry(graph, root, ins, t1, src, rise, direction, *, inactive=None, triple=False):
    """Match edge_floor's direction tests, and the zero-remainder dispatch.

    Require either a queued X rise without the idle gate, or the inactive
    gate through its second CLI. No fault, retreat, queued braking branch
    or old motion wait. Price each branch by the actual successor.
    """
    from pwm_sample_state import edge_cycles
    from foreground_open_budget import complete_path_subgraph

    gates = t1["pendingAdvanceGate"]
    gate = int(gates["gateEntry"], 16)
    idle = int(gates["idleCorrectionAdmissionGate"], 16)
    blocked = src["admission_blocked_states"](graph, ins)
    # With stepperWait == 0 the pre-gate stopBraking call is skipped.
    (call,) = {
        u[0]
        for u in graph
        if u[0] < gate
        and ins[u[0]][1] == "call"
        and "::stopBraking(" in ins[u[0]][2]
        and ins[u[0] - 2][1] == "breq"
    }
    for i in range(4):
        load = call - 26 + 4 * i
        assert ins[load][1] == "lds" and "stepperWait" in ins[load][2]
        assert ins[load][2].startswith(f"r{12+i}, ")
        assert ins[call - 10 + 2 * i][1:] == ("cpc" if i else "cp", f"r{12+i}, r1")
    assert src["target"](ins[call - 2][2]) > call

    if inactive:
        rise, saturated, settled = idle_path(*inactive, root, gate, idle, ins, src["target"])

    def excluded(node):
        pc = node[0]
        _, op, arg = ins[pc]
        abnormal = (
            "failHeaterLease()",
            "::mechanicalRetreatActive()",
            "::queuedMotionMoving()",
            "::suspendQueuedEnergy()",
        )
        if inactive:
            # The idle body may call suspendQueuedEnergy after the
            # second gate. Its suffix must still be able to reach RETI.
            abnormal = abnormal[:-1]
        return (
            pc == call
            or (not inactive and pc == idle)
            or (op == "call" and any(tag in arg for tag in abnormal))
        )

    normal = complete_path_subgraph(graph, root, {u for u in graph if excluded(u)})

    def trace(direction):
        # Keep only prefixes that reach the requested rise or idle gate.
        stack = [u for u in normal if u[0] == rise]
        reaches = set(stack)
        while stack:
            u = stack.pop()
            for v in normal.pred[u]:
                if v not in reaches and direction.get(v[0], u[0]) == u[0]:
                    stack.append(v)
                    reaches.add(v)
        assert root in reaches

        @cache
        def openings(u, count):
            # All requested opportunities precede the required endpoint. Never
            # prune a path that needs a later instruction or returns too early.
            assert u[0] != rise
            if u not in blocked:
                if not count:
                    return 0, frozenset([u])
                count -= 1
            worst, endpoints = 0, set()
            for v in normal[u]:
                if v not in reaches or direction.get(u[0], v[0]) != v[0]:
                    continue
                cycles, last = openings(v, count)
                step = edge_cycles(ins, src["cost"], src["target"], u, v)
                worst = max(worst, step + cycles)
                endpoints.update(last)
            assert endpoints
            return worst, frozenset(endpoints)

        (first,) = openings(root, 0)[1]
        assert first[0] == gate + 4
        body = [openings(root, k)[0] for k in range(7 if inactive or triple else 6)]
        rest = [openings(first, j)[0] for j in range(len(body))]
        # All paths to every later opportunity go through the same first
        # context. Reprice the suffix independently from that gate.
        assert [v - body[0] for v in body] == rest
        return [10 + v for v in body], rest

    if inactive:
        quiet = trace(saturated | settled)
        any_age = trace(settled)
        correction = trace({})
        if triple:
            assert quiet[0] == [145, 146, 147, 210, 212, 372, 374]
            assert any_age[0] == [172, 173, 174, 237, 239, 399, 401]
            assert correction[0] == [172, 173, 174, 237, 239, 859, 861]
            assert quiet[1] == any_age[1] == [0, 1, 2, 65, 67, 227, 229]
            return quiet, any_age, correction
        assert quiet[0][:3] == [145, 208, 210] and quiet[0][3:] in (
            [370, 372, 373, 374],
            [372, 374, 375, 376],
        )
        assert quiet[1][2] == 65 and quiet[1] == any_age[1]
        assert any_age[0][0] == quiet[0][0] + 27
        assert correction[0][:3] == any_age[0][:3] and correction[0][3] > any_age[0][3]
        return quiet, any_age, correction
    pre, resume = trace(direction)
    if triple:
        assert pre == [172, 173, 174, 349, 432, 434, 436] and resume[1] == 1
    else:
        assert pre == [172, 347, 430, 432, 434, 436] and resume[1] == 175
    return pre, resume


def suffix(z, board, graph, ins, src):
    """From the final CLI before correctionDeadline to the old Timer1 RETI.

    Settled correction and a nominal top below the long threshold.
    The control keeps all compare and correction paths.
    """
    from pwm_sample_state import edge_cycles

    (call,) = {
        u[0]
        for u in graph
        if ins[u[0]][1] == "call" and "StepExecutor::correctionDeadline()" in ins[u[0]][2]
    }
    stop = call - 2
    assert ins[stop][1] == "cli"
    assert {v[0] for u in graph if u[0] == stop for v in graph[u]} == {call}
    starts = [u for u in graph if u[0] == stop]

    sketch = board + "/build/sketch/"
    code = z.read(sketch + "StepExecutor.cpp").decode()
    assert "if (Printer::zMotion.correctionSettledLocked()) return 0;" in code
    assert (
        "return appliedCorrection_ == correctionTarget_;" in z.read(sketch + "ZMotion.h").decode()
    )
    assert "longThreshold = 65280;" in z.read(sketch + "CompareDeadline.h").decode()

    # Pin all branch decisions to this image. At a settled correction
    # r20..23 == r24..27. The early return sets r22..25 to zero.
    start = src["target"](ins[call][2])
    for i in range(8):
        _, op, arg = ins[start + 24 + 4 * i]
        offset = 16 + i if i < 4 else 8 + i
        assert op == "lds" and arg.startswith(f"r{20+i}, ")
        assert f"<Printer::zMotion+{offset:#x}>" in arg
    for i in range(4):
        op = "cpc" if i else "cp"
        assert ins[start + 56 + 2 * i][1:] == (op, f"r{20+i}, r{24+i}")
        assert ins[stop + 34 + 2 * i][1:] == (op, f"r{22+i}, r1")
    for i in range(2):
        _, op, arg = ins[start + 66 + 2 * i]
        assert op == "ldi" and arg.startswith(f"r{22+i}, 0x00")
    assert ins[start + 70][1:] == ("movw", "r24, r22")
    assert all(ins[start + 72 + i * 2][1:] == ("pop", f"r{15-i}") for i in range(12))
    assert ins[start + 96][1] == "ret"
    # r12..15 < 0xff00 unsigned. A long remainder is excluded here.
    assert [ins[stop + i][1:] for i in (10, 14, 16, 18)] == [
        ("cp", "r12, r1"),
        ("cpc", "r13, r17"),
        ("cpc", "r14, r1"),
        ("cpc", "r15, r1"),
    ]
    assert ins[stop + 12][1] == "ldi" and ins[stop + 12][2].startswith("r17, 0xFF")
    assert ins[start + 64][1] == "brne"
    assert ins[stop + 20][1] == "brcs" and ins[stop + 42][1] == "breq"
    choices = {start + 64: start + 66, stop + 20: stop + 32, stop + 42: stop + 56}
    assert all(src["target"](ins[pc][2]) == choices[pc] for pc in (stop + 20, stop + 42))

    @cache
    def cost(u, settled):
        pc = u[0]
        if not graph[u]:
            assert ins[pc][1] == "reti"
            return src["cost"]("reti")
        values = []
        for v in graph[u]:
            if settled and pc in choices and v[0] != choices[pc]:
                continue
            end = cost(v, settled)
            if end is not None:
                values.append(end + edge_cycles(ins, src["cost"], src["target"], u, v))
        return max(values, default=None)

    tight, wide = (max(cost(u, limit) for u in starts) for limit in (True, False))
    assert tight == 215 and wide in (501, 503), (tight, wide)
    return stop, tight, wide
