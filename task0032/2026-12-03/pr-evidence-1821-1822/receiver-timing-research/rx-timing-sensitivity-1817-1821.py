#!/usr/bin/env python3
"""Finite RF2000 USART event-timing sensitivity on unchanged 9f70 modules.

Only externally supplied UsartRx frame timestamps and equal-cycle read/event
order vary. Call the existing actual-RX trial directly, preserving all its
motion/byte/stack/timer assertions. Old-image losses are measured; every
candidate case additionally requires 96 retained bytes. No production files,
acceptance assertions, receiver algorithm or CPU instructions are changed.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import traceback
import zipfile

sys.dont_write_bytecode = True
MODEL = "9f70cb948a9325c1a8fd3a88b3b1ace3addc8a22"
MERGES = {1817: "f132031fb7721a3e4e367095e3a0248ebffcb981",
          1821: "95e6c4f1a02da82ba81db09f2ee23fb4552f8d30"}
BOARDS = ("RF1000", "RF2000", "RF2000v2", "RF2000-X44")
BOARD = "RF2000"
MODULES = (
    "tools/task0032/nested_e_linked.py",
    "tools/task0032/usart_rx.py",
    "tools/task0032/advance_chain_linked.py",
    "tools/task0032/advance_arrival.py",
    "tools/task0032/advance_service.py",
    "tools/task0032/timer0_compare.py",
    "tools/task0032/current-direct-energy-linked.py",
    "tools/task0032/current-stop-tail-linked.py",
    "research/task0032-step-output/linked_timer1.py",
    "tools/avr-motion-diagnostics/linked_motion.py",
)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def verify_modules(repo):
    result = {}
    for relative in MODULES:
        actual = (repo / relative).read_bytes()
        pinned = subprocess.check_output(["git", "-C", str(repo), "show", f"{MODEL}:{relative}"])
        assert actual == pinned, (relative, "model source differs from 9f70")
        result[relative] = sha256(actual)
    return result


def persist(path, result):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    temporary.replace(path)


def loss_details(rx):
    rows = []
    for cycle, frame_id in rx.dropped:
        trigger, = [f for f in rx.frames if f["start"] == cycle]
        future_reads = [r for r in rx.reads if r["readComplete"] >= cycle]
        next_read = min(future_reads, key=lambda r: r["readComplete"]) if future_reads else None
        rows.append(dict(droppedFrame=rx.frames[frame_id], detectedStartCycle=cycle,
                         triggerFrameId=trigger["id"], nextRead=next_read,
                         cyclesUntilNextRead=(next_read["readComplete"] - cycle if next_read else None)))
    return rows


def checked_motion_and_bytes(row, frames, run):
    assert row["completedSlots"] == 576
    assert row["physicalRises"] == 812
    assert row["cmpPhysicalRises"] == 32 and row["stableCmpTarget"] == -32
    assert row["finalPending"] == 0
    assert row["intervalTicks"] == 36 and row["ratioUnits"] == 419430
    assert row["minimumObservedDirectionSetupCycles"] >= 31
    assert row["observedPrimaryEdgeTiming"]["allEdgeGaps"]["gaps"] == 575
    assert row["maximumAtomicPending"] == row["signedEpochTrace"]["maximumAtomicPending"]
    rx = row["actualRx"]
    ids = [r["id"] for r in rx["byteReads"]]
    assert rx["offeredFrames"] == 96
    assert rx["udrReads"] == rx["rxInvocations"] == len(ids)
    assert sorted(ids + rx["lostByteIds"]) == list(range(96))
    assert ids == sorted(set(ids)) and rx["dorEvents"] == len(rx["lostByteIds"])
    assert rx["softwareRingInitialBytes"] == 0 and rx["nestedRxInvocations"] > 0
    for r in rx["byteReads"]:
        start, complete, value = frames[r["id"]]
        assert (r["start"], r["complete"], r["value"]) == (start, complete, value)
        assert r["readComplete"] == r["readAccess"] + 1
        assert r["readComplete"] >= r["complete"]
    assert rx["maximumFrameCompleteToUdrCycles"] == max(
        r["readComplete"] - r["complete"] for r in rx["byteReads"])
    assert row["releaseProof"] is False and rx["releaseProof"] is False
    candidate_retains_all = (rx["udrReads"] == rx["softwareRingNewBytes"] == 96
                             and not rx["dorEvents"] and not rx["firmwareLossFlags"])
    if run == 1821:
        assert row["cmpServiceGateVisits"] > 0
    # Keep the candidate acceptance assertion at the caller after saving
    # the full result, so any counterexample is immediately reviewable.
    return candidate_retains_all


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True, type=Path)
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--run", required=True, type=int, choices=tuple(MERGES))
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--completions", nargs="+", type=int, default=[612, 620, 616])
    parser.add_argument("--orders", nargs="+", choices=("read-first", "peripheral-first"),
                        default=["read-first", "peripheral-first"])
    parser.add_argument("--detected-start-shift", type=int, default=0)
    args = parser.parse_args()
    assert not sys.flags.optimize, "assertions must remain enabled"
    assert args.detected_start_shift in (0, 32, 36)
    assert all(c in (612, 616, 620) for c in args.completions)
    assert len(args.completions) == len(set(args.completions))
    assert len(args.orders) == len(set(args.orders))
    started = time.monotonic()
    script_hash = sha256(Path(__file__).read_bytes())
    modules = verify_modules(args.repo)
    sys.path.insert(0, str(args.repo / "tools/task0032"))
    spec = importlib.util.spec_from_file_location("timing_sensitivity_energy",
                                                args.repo / "tools/task0032/current-direct-energy-linked.py")
    el = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(el)
    el.FAST_PROFILE = el.COMPACT = el.QUEUE_ENERGY = True
    el.sl.LAYOUT["ExtrusionOutput"] = (17, {"pendingSteps_": 0, "leadSteps_": 2,
        "relaxTicks_": 4, "stepInterval_": 5, "cooldownRemaining_": 9,
        "direction_": 13, "draining_": 14, "advanceEnabled_": 15, "inhibitMask_": 16})
    import nested_e_linked as nested

    result = dict(
        sourceRun=args.run, firmwareSourceSha=MERGES[args.run], modelSourceSha=MODEL,
        modelModulesSha256=modules, analysisScriptSha256=script_hash,
        archiveSha256=sha256(args.archive.read_bytes()), archive=str(args.archive),
        board=BOARD, pythonVersion=sys.version, assertionsEnabled=True,
        scope="Finite receiver event-timing sensitivity of the actual linked T1/E/RX fixture; no silicon-exact DOR/ADC/oscillator or general UART admission claim",
        fixture=dict(segments=[[192, 192, 1, 1310]] * 3, maximum=5000,
                     ratioUnits=419430, advance=True, intervalTicks=36,
                     deferSregRestore=False, stableCmpTarget=-32,
                     phases=[0, 32], baseStartsByPhase={0: 49151, 32: 49152},
                     framePeriod=640, offeredFrames=96,
                     completionFromBaseStart=args.completions,
                     detectedStartShift=args.detected_start_shift,
                     equalCycleOrders=args.orders,
                     analogSamplingValidated=False),
        unchangedModel=True, complete=False, cases=[], releaseProof=False)
    with zipfile.ZipFile(args.archive) as z, tempfile.TemporaryDirectory(prefix="rfx000-rx-sensitivity-") as temporary:
        summary = json.loads(z.read("summary.json"))
        assert not summary["failures"] and summary["sha"] == MERGES[args.run]
        assert summary["build_profile"] == "standard-recovery"
        prefix = BOARD + "/"
        elf_bytes = z.read(prefix + "build/Repetier.ino.elf")
        elf_hash = sha256(elf_bytes)
        assert summary["targets"][BOARD]["elf_sha256"] == elf_hash
        irq_bytes = z.read("task0032/irq-cpu.json")
        transport_bytes = z.read("task0032/linked-transport.json")
        irq, transport = json.loads(irq_bytes), json.loads(transport_bytes)
        assert irq["testedMerge"] == transport["candidate_sha"] == MERGES[args.run]
        board_irq, board_transport = irq["boards"][BOARD], transport["boards"][BOARD]
        assert board_irq["17"]["conditionalOwnCpuBudget"]["elfSha256"] == elf_hash
        assert board_transport["elf_sha256"] == elf_hash
        inputs = {prefix + name: sha256(z.read(prefix + name)) for name in (
            "symbols.txt", "disassembly.txt", "build/Repetier.ino.hex", "build/Repetier.ino.elf")}
        inputs["task0032/irq-cpu.json"] = sha256(irq_bytes)
        inputs["task0032/linked-transport.json"] = sha256(transport_bytes)
        # The existing setup adapter inspects the actual ECMP representation
        # in all four archived headers. No setup/CPU monkey patch is added.
        temp = Path(temporary)
        for board in BOARDS:
            name = board + "/build/sketch/ExtrusionCompensation.h"
            contents = z.read(name)
            path = temp / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(contents)
            inputs[name] = sha256(contents)
        elf = temp / "RF2000.elf"
        elf.write_bytes(elf_bytes)
        result["linkedLayout"] = el.checked_layout(elf)
        result["inputMemberSha256"] = inputs
        result["elfSha256"] = elf_hash
        mod = el.load_interpreter(temp)
        img = mod.Image(args.archive, BOARD)
        charge = nested.MotionPathCharge(board_irq)
        bounds = nested.receiver_bounds(board_transport)
        result["receiverBounds"] = bounds
        persist(args.output, result)
        for order_name in args.orders:
            for completion in args.completions:
                for phase in (0, 32):
                    base_start = 49151 if phase == 0 else 49152
                    frames = [(base_start + i * 640 + args.detected_start_shift,
                               base_start + i * 640 + completion,
                               (73 * i + 19) & 255) for i in range(96)]
                    rx = nested.UsartRx(frames, peripheral_first=order_name == "peripheral-first")
                    case = dict(initialPhase=phase, completionFromBaseStart=completion,
                                detectedStartShift=args.detected_start_shift,
                                completionAfterDetectedStart=completion - args.detected_start_shift,
                                peripheralBeforeReadAtEqualCycle=rx.peripheral_first)
                    case_start = time.monotonic()
                    try:
                        row = nested.trial(mod, img, charge, ((192, 192, 1, 1310),) * 3,
                            5000, 419430 / (1 << 23), True, 36, False, -32,
                            initial_phase=phase, phase_probe=True, rx=rx, rx_bounds=bounds)
                        retained = checked_motion_and_bytes(row, frames, args.run)
                        case.update(result=row, lossDetails=loss_details(rx),
                                    hardwareTransfers=rx.transfers, statusReads=rx.status_reads,
                                    retainsAll96=retained, elapsedSeconds=round(time.monotonic() - case_start, 3))
                        result["cases"].append(case)
                        persist(args.output, result)
                        print(json.dumps(dict(run=args.run, phase=phase, completion=completion,
                            detectorShift=args.detected_start_shift, peripheralFirst=rx.peripheral_first,
                            udrReads=row["actualRx"]["udrReads"], lost=row["actualRx"]["lostByteIds"],
                            ringBytes=row["actualRx"]["softwareRingNewBytes"],
                            firmwareLossFlags=row["actualRx"]["firmwareLossFlags"],
                            maximumCompleteToUdr=row["actualRx"]["maximumFrameCompleteToUdrCycles"],
                            lossMargins=[r["cyclesUntilNextRead"] for r in case["lossDetails"]],
                            candidateCounterexample=args.run == 1821 and not retained,
                            seconds=case["elapsedSeconds"])), flush=True)
                        if args.run == 1821:
                            assert retained, "candidate failed to retain all 96 bytes"
                    except Exception:
                        result["failure"] = dict(case=case, traceback=traceback.format_exc())
                        persist(args.output, result)
                        raise
    assert modules == verify_modules(args.repo), "model changed during experiment"
    assert script_hash == sha256(Path(__file__).read_bytes()), "driver changed during experiment"
    result["complete"] = True
    result["elapsedSeconds"] = round(time.monotonic() - started, 3)
    persist(args.output, result)
    print(json.dumps(dict(output=str(args.output), cases=len(result["cases"]),
                          complete=True, elapsedSeconds=result["elapsedSeconds"])), flush=True)


if __name__ == "__main__":
    main()
