"""Timer0 induction on the standard Solo #2995 graph. No release claim.

Run with assertions, Python 3.11+ and NetworkX 3.4.2. Arguments are the
clean 1b16d032 checkout and the complete Arduino #2995 zip, in that order.
See solo_timer_carry.md for the scope, proof and cut conventions.
"""
from hashlib import file_digest, sha256
import json
from pathlib import Path
import runpy
import subprocess
import sys
from unittest.mock import patch
from zipfile import ZipFile

import networkx as nx

import intervals
from solo_clock_words import signatures
from solo_m400_timing import ARCHIVE, BOARD, COMMIT, ELF, HEX

ARM = 0x2ee72
ENTRY, A, B, LOWER = 10, 262, 1567, 111
GRID, WRITE_BY, WRAP = 4096, 4032, 16384
LIMIT = 23


def foreground(z, ctx, mask, irq, *, review=None):
    """Fold in EEPROM stalls and a full extra A selection per arm store."""
    analyze, cumulative = mask["analyze"], mask["cumulative"]
    curves = {}

    def intercept(ins, labels, contexts, cost, terminal, source, sites):
        main = contexts[0x359cc, 0]["graph"]
        assert {0x35aa6, 0x35aa8, 0x36146, 0x3614e} <= {u[0][0] for u in main}
        assert all(not u[1] for u in main if 0x36146 <= u[0][0] <= 0x3614e)
        assert len(contexts) == 680 and len(sites) == 5

        def measured(ins, contexts, cost, closed):
            assert len(closed) == 60

            def priced(weights):
                class Priced(str):
                    pass

                marked = ins.copy()
                for pc in sites | weights.keys():
                    width, op, arg = ins[pc]
                    tag = Priced(op)
                    tag.extra = weights.get(pc, 0) + 4 * (pc in sites)
                    marked[pc] = (width, tag, arg)

                def price(op):
                    return cost(op) + getattr(op, "extra", 0)

                # Reprice every fully masked callee bottom up. Charging
                # the entire outermost masked call covers an interior cut.
                bounds = {}
                for key in closed:
                    graph, calls = contexts[key]["graph"], contexts[key]["calls"]
                    path = {}
                    for u in nx.topological_sort(graph):
                        child = bounds[calls[u]] if u in calls else 0
                        own = price(marked[u[0][0]][1])
                        path[u] = child + own + max((path[v] for v in graph.pred[u]), default=0)
                    bounds[key] = max(path.values())
                walk = cumulative(marked, contexts, price, bounds, limit=LIMIT)
                assert walk["states"] == 107545
                return walk["maxForegroundClocksByOpenInstructionCount"]

            # A large additional charge counts visits to the arm store.
            for bonus in (A, 65536):
                curves[bonus] = priced({ARM: bonus})
            if review is not None:
                review(ins, contexts, priced)
            return cumulative(ins, contexts, cost, closed)

        with patch.dict(analyze.__globals__, cumulative=measured):
            return analyze(ins, labels, contexts, cost, terminal, source, sites)

    with patch.dict(mask["inventory"].__globals__, analyze=intercept):
        row = mask["inventory"](z, BOARD, ctx["fg"], irq, price_eeprom=True)
    m = {**row, **row["eepromAdmission"]}
    assert (m["maxInFlightInstructionCycles"], m["extraPerVisit"]) == (6, 4)
    assert m["maskedCalleesAllClosed"] and not m["changedReturnIContexts"] and not m["unresolvedContexts"]
    assert max(curves[65536]) // 65536 == 2
    assert (curves[A][0], curves[A][-1]) == (1202, 1455)
    print("FOREGROUND", "arm<=2", curves[A], flush=True)
    return m, curves[A]


def timer1(z, irq, q, graph, root, ins, advance, response):
    from foreground_open_budget import path_bounds

    t = q["17"]
    gate = irq["pending_advance_gate"](z, BOARD + "/", graph, root, ins)
    assert gate == t["pendingAdvanceGate"] and gate["gateEntry"] == "0xe7a0"
    assert (gate["entryBeforeGateUpperCycles"], gate["bodyToPendingAdmissionUpperCycles"]) == (390, 392)
    assert intervals.sample_lower(z, BOARD, irq, ins, root, advance, response) == 101
    first, = (u for u in graph if u[0] == 0xe7a0)
    assert not any(u[0] == ARM for u in nx.ancestors(graph, first))
    blocked = irq["admission_blocked_states"](graph, ins)
    part = graph.subgraph(nx.descendants(graph, first) | {first})
    assert (len(graph), len(part)) == (38254, 38007)
    assert all(part.out_degree(u) or ins[u[0]][1] == "reti" for u in part)
    assert sorted(u[0] for u in part if 0xe7a0 <= u[0] <= 0xe7a8 and u not in blocked) == [
        0xe7a4, 0xe7a6, 0xe7a8]
    index = {u: i for i, u in enumerate(part)}
    edges = [[index[v] for v in part[u]] for u in part]
    closed = [u in blocked for u in part]

    def walks(price):
        fragment, prefix = path_bounds(edges, closed, price, LIMIT, root=index[first])
        suffix, full = path_bounds(edges, closed, price, LIMIT, root=index[first], return_only=True)
        assert full[:3] == [None] * 3 and full[3] is not None
        return fragment, prefix, suffix

    arms = [int(u[0] == ARM) for u in part]
    assert [max(x) for x in walks(arms)] == [2, 1, 1]
    result = walks([irq["cost"](ins[u[0]][1]) + A * arm for u, arm in zip(part, arms, strict=True)])
    assert result[1][:3] == [2, 3, 4]
    print("TIMER1", "arm<=2/1/1", [max(x) for x in result], flush=True)
    return result


def anchors(ins):
    """Check direct writers and the two initial straight-line sequences."""
    def op(pc):
        return ins[pc][1], ins[pc][2].split(";")[0].strip().lower()

    writes = {pc for pc in ins if op(pc)[0] == "sts" and op(pc)[1].startswith("0x006e,")}
    assert writes == {0xd9de, 0xdaf8, 0x1ec6e, ARM, 0x359e0, 0x35aa8, 0x3613c, 0x3614e, 0x36e82}
    # The pinned signatures cover CLI, timer stop, TCNT0=0, OCR0B=64,
    # flag clear and the writes at restart. Check the two value producers
    # reaching the latter stores, with no control transfer or intervening use
    # as a destination. r1 is zero by ABI.
    values = {}
    pc = 0x359f2
    while pc < 0x35aa6:
        code, arg = op(pc)
        assert code in ("ldi", "out", "sts")
        if code == "ldi":
            reg, literal = arg.split(", ")
            values[reg] = int(literal, 0)
        pc += ins[pc][0]
    assert pc == 0x35aa6 and (values["r24"], values["r25"]) == (1, 3)
    # Subsequent setup rewrites normal /64, clears OCF0B with I low,
    # enables OCIE0B, then restores SREG. No timer reset or TOIE0 gap.
    assert [op(p) for p in (0x36122, 0x36134, 0x36144, 0x36146, 0x3614c, 0x3614e, 0x36152)] == [
        ("ldi", "r25, 0x04"), ("out", "0x25, r24"), ("cli", ""), ("out", "0x15, r25"),
        ("ori", "r24, 0x04"), ("sts", "0x006e, r24"), ("out", "0x3f, r18")]


def adc(graph, root, ins, target, event):
    """Verify the ADC count transitions after any publication, even with skips."""
    def op(pc):
        return ins[pc][1], ins[pc][2].split(";")[0].strip().lower()

    def chain(pcs):
        for a, b in zip(pcs, pcs[1:]):
            assert {p[0] for u in graph if u[0] == b for p in graph.pred[u]} == {a}

    reset = int(event["eventSites"]["adcPublication"], 16)
    assert reset == 0xe102
    assert {pc for pc in ins if op(pc)[0] == "sts" and op(pc)[1].startswith("0x04cd,")} == {
        reset, 0xe34a, 0x35ece}
    assert op(reset) == op(0x35ece) == ("sts", "0x04cd, r1")
    assert not any(u[0] == 0x35ece for u in graph)
    assert all(dict(u[4]).get(1) == 0 for u in graph if u[0] == reset)
    assert [op(p) for p in (0xe036, 0xe03a, 0xe03c)] == [
        ("lds", "r24, 0x04cd"), ("subi", "r24, 0xff"), ("cpi", "r24, 0x20")]
    assert op(0xe03e)[0] == "brcc" and target(ins[0xe03e][2]) == 0xe042
    assert op(0xe040)[0] == "rjmp" and target(ins[0xe040][2]) == 0xe342
    assert [op(p) for p in (0xe342, 0xe346, 0xe34a)] == [
        ("sts", "0x04cf, r15"), ("sts", "0x04ce, r14"), ("sts", "0x04cd, r24")]
    chain([0xe036, 0xe03a, 0xe03c, 0xe03e, 0xe040, 0xe342, 0xe346, 0xe34a])
    chain([0xe03e, 0xe042])
    without = graph.subgraph(u for u in graph if u[0] != 0xe042)
    assert not any(u[0] == reset for u in nx.descendants(without, root))
    hits = {}
    for u in nx.topological_sort(graph):
        hits[u] = int(u[0] in (reset, 0xe34a)) + max((hits[v] for v in graph.pred[u]), default=0)
    assert max(hits.values()) == 1


def linked(z, irq, q, advance, m):
    response = advance.pending_admission_upper(q, m)["pendingToSelectionUpperCycles"] + A
    assert response == 4225
    assert (advance.DIRECTION_DELAY, advance.CHUNK, advance.PRESCALE) == (40, 254, 64)
    assert advance.phase_replay()["earliestFlagAfterCounterReadCycles"] == 129
    outputs = []

    def exclusion(graph, root, ins):
        result = irq["timer1_exclusion"](graph, root, ins)
        assert result == q["17"]["selfMask"]
        outputs.append(timer1(z, irq, q, graph, root, ins, advance, response))
        return result

    def pwm(z, p, graph, root, ins, labels, cost, target):
        event = irq["event_costs"](z, p, graph, root, ins, labels, cost, target)
        assert event == q["22"]["eventCostDiagnostic"]
        anchors(ins)
        adc(graph, root, ins, target, event)
        return event

    with patch.dict(irq["inventory"].__globals__, timer1_exclusion=exclusion, event_costs=pwm):
        report = irq["inventory"](z, BOARD, constant_pwm=True)
    assert set(report) == {17, 21, 22, 23, 25, 26, 32}
    for v, row in report.items():
        # The CI run with timer1_budget retains an extra witness for its maximum.
        for key, value in json.loads(json.dumps(row)).items():
            expected = q[str(v)][key]
            if key == "admissionBoundaries" and v == 17:
                path = expected["maximumMaskedCfgPath"]
                assert path["upperCycles"] == row["acyclicAdmissionMaskedBodyCycles"]
                expected = {k: v for k, v in expected.items() if k != "maximumMaskedCfgPath"}
            assert value == expected, (v, key)
        if v != 17:
            assert not row["interruptOpenSites"] and not row["unresolvedOwnCpuCycles"]
            if v != 21:
                assert all(register != "TIMSK0" for _, register, _ in row["explicitSystemRegisterSites"])
    assert [ENTRY + report[v]["ownCpuBodyCycles"] for v in (21, 22, 23, 25, 26, 32)] == [
        A, B, 87, 86, 90, LOWER]
    event = report[22]["eventCostDiagnostic"]
    phase = event["phaseAndRearmDiagnostic"]
    assert phase["compareSpacingCycles"] == GRID and phase["compareFlagDelayCycles"] == 64
    assert phase["visibleFlagToNextEqualityCycles"] == WRITE_BY
    assert phase["bodyThroughOcr0bWriteUpperCycles"] + ENTRY == 112
    forbidden = set(phase["excludedEventCombination"])
    assert forbidden == {"heaterFrame", "keyScan"}
    peak = [max(ENTRY + row["bodyCycles"] for row in event["pathClasses"]
                if not forbidden.issubset(row["events"]) and ("adcPublication" in row["events"]) == pub)
            for pub in (False, True)]
    assert peak == [690, 1402]
    result, = outputs
    return result


def cover(fg, fragment, prefix, suffix):
    """Bound a continuous busy window. The previous B carry is separate."""
    def window(gap, horizon, b, b_work, final):
        # At most one autonomous arrival chain, plus an extra selection per
        # new arm. Include a started A by extending the horizon to the left.
        autonomous = 1 + (horizon + A) // gap
        assert A + B + 2 < gap  # Even A,B,A cannot fill the three slots.
        passed = b // 2
        # One old T1, all fresh crossings and all foreground work. A first
        # prefix to exceed LIMIT can only use starts from shorter prefixes.
        n = autonomous + 2 + passed + 2
        kt = 1 + n + b
        kf = kt + 1 + passed
        assert kt <= kf <= LIMIT
        # Up to an old RETI there is neither foreground nor a fresh T1.
        # An arbitrary old fragment may arm twice, a returning suffix once.
        old = 1 + autonomous + b
        stays = fragment[old + 2]
        leaves = suffix[old + 1] + fg[kf] + passed * (ENTRY + 390 + prefix[kt]) + ENTRY + 390 + 4
        # A lower non-nesting service already in progress, one instruction
        # at the cut, autonomous A, all prior/displacing B, and the target.
        fixed = LOWER + 6 + autonomous * A + b_work + final
        return (fixed + max(stays, leaves), autonomous, passed, kt, kf)

    def evaluate(minimum):
        gap = 101 + 64 * (min(minimum, 40) + 1) + 1
        # First missed OCR0B: no earlier B active, or step one grid back.
        # The latter includes a further full B carry at the earlier cut.
        direct = window(gap, WRITE_BY, 0, 0, 112)
        prior = window(gap, WRITE_BY + GRID, 1, 2 * B, 112)
        writes = direct[0], prior[0] - GRID
        assert max(writes) < WRITE_BY and B < GRID
        # Arbitrary B phase at overflow. One old service, one pending flag,
        # four further releases. A publication resets the count for 32 B.
        overflow = window(gap, WRAP, 1 + WRAP // GRID, 1402 + 5 * 690, 64 + ENTRY)
        assert overflow[0] < WRAP
        print("TIMER0", minimum, "gap", gap, "OCR0B", writes, "wrap", overflow[0],
              "windows", direct, prior, overflow, "releaseProof=False")
        return max(writes), overflow[0]

    wide = evaluate(31)
    solo = evaluate(36)
    assert wide == (3965, 15879) and solo == (3965, 15615)
    # This first-failure proof stops working one tick lower. A loose upper
    # bound is not an observed miss or a firmware configuration limit.
    assert window(101 + 64 * 31 + 1, WRITE_BY, 0, 0, 112)[0] >= WRITE_BY


def run(root, archive):
    assert subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip() == COMMIT
    assert not subprocess.check_output(["git", "status", "--porcelain", "--",
                                        "tools", "Repetier", "research"], cwd=root)
    with archive.open("rb") as f:
        assert file_digest(f, "sha256").hexdigest() == ARCHIVE
    cfg = root / "tools/task0034"
    sys.path[:0] = [str(cfg), str(root / "tools/task0032")]
    import advance_service as advance

    def tool(name):
        return runpy.run_path(str(cfg / (name + ".py")))

    with ZipFile(archive) as z:
        assert len(z.namelist()) == len(set(z.namelist()))
        info = json.loads(z.read("summary.json"))
        assert info["sha"] == COMMIT and not info["failures"] and info["build_profile"] == "standard-recovery"
        elf = z.read(BOARD + "/build/Repetier.ino.elf")
        assert sha256(elf).hexdigest() == ELF
        assert sha256(z.read(BOARD + "/build/Repetier.ino.hex")).hexdigest() == HEX
        signatures(elf[148:])  # Direct TIMSK0, OCR0A/B and TIFR0 sequences.
        audit = json.loads(z.read("task0032/irq-cpu.json"))
        assert audit["testedMerge"] == COMMIT
        q = audit["boards"][BOARD]
        irq = tool("irq-mask-cfg")
        m, fg = foreground(z, tool("contextual-stack-diagnostic"), tool("foreground-irq-masks"), irq)
        curves = linked(z, irq, q, advance, m)
        cover(fg, *curves)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
