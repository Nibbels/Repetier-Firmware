"""Reprice the shared 9e6e2d97 program using the historical timer lemmas."""

from pathlib import Path
import hashlib, json, runpy, sys, zipfile


def verify(a, ev):
    path = a.current / "tools/task0034"
    for d in (
        path,
        a.current / "tools/task0032",
        a.harness / "tools/task0032-point5",
        a.harness / "tools/task0032-planner",
    ):
        sys.path.insert(0, str(d))
    import advance_service as advance

    # The program still has the historical RF2000-X44 key. Compare its
    # recomputed inequalities against the one-tool service constants.
    b = "RF2000-X44"
    irq = runpy.run_path(str(path / "irq-mask-cfg.py"))
    ctx = runpy.run_path(str(path / "contextual-stack-diagnostic.py"))
    mask = runpy.run_path(str(path / "foreground-irq-masks.py"))
    if a.case == "intervals":
        import intervals

        with zipfile.ZipFile(a.archive) as z:
            return intervals.check(a, z, irq, ctx, mask, advance, price)
    timer = Path(__file__).resolve().parents[2] / "tools" / "task0032-single-timer.py"
    src = timer.read_text().replace(
        "marker+\", 'RF2000-Single': \"+repr(new)", "\"'RF2000-X44': \"+repr(new)"
    )
    assert src != timer.read_text()
    t = dict(__name__="timer", __file__=str(timer))
    exec(compile(src, str(timer), "exec"), t)
    with zipfile.ZipFile(a.archive) as z:
        if a.case == "domain":
            from domain import check

            rows = {}
            for board in ((b,) if a.single else ("RF1000", "RF2000", "RF2000v2", b)):
                _, _, rows[board] = price(z, board, irq, ctx, mask, advance)
            check(rows, single=a.single)
            return
        q, m, response = price(z, b, irq, ctx, mask, advance)
        assert response == 4225
        assert t["verify"](z, a.harness / "tools", b, irq, q, m) == (14266, [3489, 3446, 1875])


def price(z, b, irq, ctx, mask, advance, *, windows=None):
    q = json.loads(z.read("task0032/irq-cpu.json"))["boards"][b]
    assert (
        q["17"]["conditionalOwnCpuBudget"]["elfSha256"]
        == hashlib.sha256(z.read(b + "/build/Repetier.ino.elf")).hexdigest()
    )
    m = mask["inventory"](z, b, ctx["fg"], irq, price_eeprom=True)
    from unittest.mock import patch

    m = {**m, **m["eepromAdmission"]}
    assert (m["maxInFlightInstructionCycles"], m["extraPerVisit"], len(m["sites"])) == (6, 4, 5)
    # Keep the caller contribution too, as in the older E timing check.
    analyze = mask["analyze"]

    class Charged(str):
        pass

    def reprice(ops, labels, contexts, cost, terminal, source, sites):
        assert set(sites) == {int(s, 16) for s in m["sites"]}
        marked = ops.copy()
        for pc in sites:
            n, op, arg = ops[pc]
            assert n == 2
            marked[pc] = (n, Charged(op), arg)

        def charged(op):
            return cost(op) + 4 * isinstance(op, Charged)

        if windows is None:
            return analyze(marked, labels, contexts, charged, terminal, source)
        from mask_windows import foreground
        from grant_mask import measure

        original = analyze.__globals__["cumulative"]

        def collect(ins, contexts, cost, closed):
            assert not windows
            snapshot = mask["heater_snapshot_context"](labels, closed)
            windows.update(foreground(ins, labels, contexts, cost, closed, snapshot, original))
            windows["heater"] = measure(ins, labels, contexts, cost, snapshot, irq["target"])
            return original(ins, contexts, cost, closed)

        with patch.dict(analyze.__globals__, cumulative=collect):
            return analyze(marked, labels, contexts, charged, terminal, source)

    with patch.dict(mask["inventory"].__globals__, analyze=reprice):
        new = mask["inventory"](z, b, ctx["fg"], irq, price_eeprom=True)
    for k in (
        "contexts",
        "states",
        "closedMaskedCallees",
        "maskedContexts",
        "unresolvedContexts",
        "changedReturnIContexts",
        "terminalHeaterOffContexts",
        "terminalHeaterOffProof",
        "explicitSystemRegisterSites",
        "maxInFlightInstructionCycles",
        "largestClosedLocalCycles",
        "continuousForegroundHeaterResponseCycles",
    ):
        assert new[k] == m[k], k
    curve = "maxForegroundClocksByOpenInstructionCount"
    assert new["cumulativeForeground"][curve] == m["cumulativeForeground"][curve]
    admission = advance.pending_admission_upper(q, m)["pendingToSelectionUpperCycles"]
    assert admission == advance.pending_admission_upper(q, new)["pendingToSelectionUpperCycles"]
    response = admission + q["21"]["ownCpuBodyCycles"] + advance.ENTRY
    print("COMPA", b, admission, response, flush=True)
    return q, m, response
