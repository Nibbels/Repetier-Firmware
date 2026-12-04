"""Compose the conditional Timer0 wrap-to-ack bound for one slow, warm pure-E plateau."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import sys
from zipfile import ZipFile

ARCHIVE = "d6fae8c07356ea17a1be988c3808e977395a8f4f342619729f488be6a7d2e4ca"
REVISION = "e8d5f4d65f8536201630191dd2701c8bb6e4417d"
H = 20000
W = 10000
P_MIN = 42000
P_MAX = 45000
SLOW_TAGS = {"queueExecutor", "queueEnergyPlan", "correctionDeadline"}


def compose(source, archive, cfg):
    directory = source / "tools/task0032"
    sys.path.insert(0, str(directory))
    demand = runpy.run_path(str(directory / "finite-window-demand.py"))
    board = cfg["board"]
    with archive.open("rb") as stream:
        assert hashlib.file_digest(stream, "sha256").hexdigest() == ARCHIVE
    with ZipFile(archive) as images:
        def read(path):
            return json.loads(images.read(path))
        meta = read("summary.json")
        budgets = read("task0032/irq-cpu.json")
        advance = read("task0032/advance-service.json")
        masks = read("a73-linked.json")
        assert meta["sha"] == budgets["testedMerge"] == advance["testedMerge"] == masks["merge"] == REVISION
        elf = hashlib.sha256(images.read(board + "/build/Repetier.ino.elf")).hexdigest()
        assert cfg["candidateSha"] == REVISION
        assert elf == cfg["elfSha256"] == meta["targets"][board]["elf_sha256"]
        q = budgets["boards"][board]
        e = advance["boards"][board]
        assert e["elfSha256"] == elf
        fg = masks["boards"][board]["foregroundMask"]
        hal = images.read(board + "/build/sketch/HAL.cpp").decode()
        start = images.read(board + "/build/sketch/FirmwareMain.cpp").decode()
        assert hal.count("PWM_OCR += 64;") == start.count("OCR0B = 64;") == 1
        assert "TCCR0A = 0;" in start and "TCNT0 = 0;" in start
    path = q["17"]["conditionalOwnCpuBudget"]["pathBudget"]
    assert path["closedConditionalPaths"] and q["17"]["selfMask"]["statePairs"] > 0
    rows = path["byAssumedMaxGroup"]["1"]["classes"]
    def motion(permitted):
        return demand["ENTRY"] + max(r["bodyUpperCycles"] for r in rows if set(r["visitedLinkedWork"]) <= permitted)
    def own(vector):
        r = q[str(vector)]
        assert not r["unresolvedOwnCpuCycles"] and not r["interruptOpenSites"]
        return r["ownCpuBodyCycles"] + demand["ENTRY"]
    def known(window):
        # No normal Timer3 handler (live heater lease); UART count permits
        # both directions at the full wire rate and arbitrary FIFO phase.
        return demand["ledger"](q, window, **demand["uart_wire_envelope"](window),
                                lease_expiries=0)["knownConditionalUpperCycles"]
    assert sorted(q, key=int) == ["17", "21", "22", "23", "25", "26", "32"]
    assert not q["22"]["interruptOpenSites"] and not q["22"]["unresolvedOwnCpuCycles"]
    assert q["22"]["eventCostDiagnostic"]["phaseAndRearmDiagnostic"]["compareSpacingCycles"] == 4096
    assert H // 4096 == (H + 64) // 4096 and W // 4096 == (W + 64) // 4096
    assert fg["maxInFlightInstructionCycles"] <= 5
    assert cfg["maxForegroundClocksByOpenInstructionCount"][0] == fg["largestClosedLocalCycles"]
    assert e["ownInvocationUpperCycles"] == own(21)
    assert e["flagToRearmOrDisarmUpperCycles"] < e["flagToNextUnchangedEqualityCycles"]
    lower = max(own(v) for v in (23, 25, 26, 32))
    normal = {
        **known(H),
        "foregroundInitialBlackout": fg["continuousForegroundHeaterResponseCycles"],
        "timer1WithLeadConservativelyIncluded": motion(SLOW_TAGS | {"advanceLead"}),
        "bothAdvanceInvocations": 2 * own(21),
        "additionalInitialReserve": max(120, lower),
    }
    # Default hotend E clocks on these fixtures; 40 also covers the v2
    # factory 256 steps/mm, 25 mm/s calibration. A positive plateau has
    # one pulse and one closing callback whenever OCIE0A starts quiescent.
    interval = 40 if board == "RF2000v2" else 36
    assert 0 < interval <= 254
    tail = {
        "initialFullTimer0RevolutionAndVisibility": 257 * 64,
        "bothAdvanceResponsesAndInvocations": 2 * (e["pendingAdmission"]["pendingToSelectionUpperCycles"] + own(21)),
        "pulseCooldownAndVisibility": (interval + 2) * 64,
    }
    empty = P_MIN - max(H, sum(tail.values()))
    assert sum(normal.values()) < H < 61000 and P_MAX + H < 65280
    assert P_MIN > H + 128 and W < empty
    n_pwm = W // 4096 + 3
    k = 1 + 1 + 1 + 2 + n_pwm  # in flight, equal/lower carry, T1, COMPA, COMPB
    pending = {
        "timer0Visibility": 64,
        "targetEntryAndAcknowledge": 10,
        "equalOrLowerCarry": lower,
        "oneTimer1": motion(SLOW_TAGS),
        "bothAdvanceInvocations": 2 * own(21),
        "pwm": known(W)["pwm"],
        "allForeground": cfg["maxForegroundClocksByOpenInstructionCount"][k],
        "resumedOrInitialInstructions": 5 * k,
    }
    assert sum(pending.values()) <= W < 16384
    if board == "RF2000":
        assert (sum(normal.values()), sum(tail.values()), empty, k,
                pending["allForeground"], sum(pending.values())) == (19358, 31054, 10946, 10, 1212, 9401)
    return dict(candidateSha=REVISION, canonicalZipSha256=ARCHIVE, board=board, elfSha256=elf,
                periodRangeCycles=[P_MIN, P_MAX], physicalEIntervalTicks=interval,
                normalVectorHorizon=H, normalVectorCharges=normal, normalVectorCover=sum(normal.values()),
                afterAnchorCharges=tail, finalAdvanceCompletionAfterAnchor=sum(tail.values()),
                separationBetweenClusters=empty, wrapResponseHorizon=W, maximumPwmInvocations=n_pwm,
                maximumForegroundAdmissibleInstructions=k, wrapToAckCharges=pending,
                wrapToAckUpperCycles=sum(pending.values()), timer0Revolution=16384,
                conditionalOnDeclaredWarmPlateau=True, releaseProof=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("archive", type=Path)
    parser.add_argument("foreground", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = compose(args.source, args.archive, json.loads(args.foreground.read_text()))
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(result["board"], result["wrapToAckUpperCycles"])
