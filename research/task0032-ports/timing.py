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
    timer = Path(__file__).resolve().parents[2] / "tools" / "task0032-single-timer.py"
    src = timer.read_text().replace(
        "marker+\", 'RF2000-Single': \"+repr(new)", "\"'RF2000-X44': \"+repr(new)"
    )
    assert src != timer.read_text()
    t = dict(__name__="timer", __file__=str(timer))
    exec(compile(src, str(timer), "exec"), t)
    with zipfile.ZipFile(a.archive) as z:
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
            return analyze(
                marked, labels, contexts, lambda x: cost(x) + 4 * isinstance(x, Charged), terminal, source
            )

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
        assert admission == 3963 and admission + q["21"]["ownCpuBodyCycles"] + advance.ENTRY == 4225
        print("admission", admission, "response", admission + q["21"]["ownCpuBodyCycles"] + advance.ENTRY)
        assert t["verify"](z, a.harness / "tools", b, irq, q, m) == (14266, [3489, 3446, 1875])
