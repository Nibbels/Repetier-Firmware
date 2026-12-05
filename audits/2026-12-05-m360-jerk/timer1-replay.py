#!/usr/bin/env python3
"""Replay two pinned four-board CI artifacts using the repository's AVR instruction interpreter."""
import argparse
import hashlib
import importlib.util
import json
import struct
import zipfile
from pathlib import Path

BOARDS = ("RF1000", "RF2000", "RF2000v2", "RF2000-X44")
PINS = {
    "baseline": ("157251bf1d01988f58a43f5f9a2b301d6e75ff38",
                 "b2a2489869517af60c65be32043243ac30543a4fd245dff6d1ee9aa2135d7914",
                 "2a5626c895c16c4106dec28b1822335b8e980cd98acac98e897bb9436de1a753"),
    "candidate": ("8b01f87365c2b37d9066c6abb04047e20365ea2e",
                  "13dcc1b9c98be67a84dde659641a5569d82a299c16808f14f59bb9907d9071b4",
                  "855e7dc63d897f20f00fecc757e127130e4f1a6710c1b8a72e4415f3ed9eee09"),
}
N = 240
CLOCK = 16_000_000
RATE = 5000
PERIOD = CLOCK // RATE
STEPS_PER_MM = 1280
ACCELERATION = 128000
# This is a shared user setting, above the old calculated floor, so both
# linked planners exercise the same physical endpoint on both revisions.
Z_JERK = 0.40


def sha(data):
    return hashlib.sha256(data).hexdigest()


def float_bits(v):
    return int.from_bytes(struct.pack("<f", v), "little")


def prepare_guard(cpu, image, direct):
    cpu.symput("Printer::axisMMPerSteps_", float_bits(1 / STEPS_PER_MM), 4, 8)
    cpu.symput("Printer::axisStepsPerMM_", float_bits(STEPS_PER_MM), 4, 8)
    cpu.symput("Printer::maxFeedrate_", float_bits(9), 4, 8)
    cpu.symput("Printer::maxXYJerk_", float_bits(10), 4)
    cpu.symput("Printer::maxZJerk_", float_bits(Z_JERK), 4)
    cpu.symput("Extruder::motionJerk_", float_bits(10), 4)
    cpu.symput("Printer::maxTravelAccelerationStepsPerSquareSecond_", ACCELERATION, 4, 8)
    cpu.mem[direct:direct + 69] = bytes(69)
    cpu.put(direct + 68, 1)  # DIRECT_PREPARING, as reserved by runGuardedMoveTo.
    steps = 0x2000
    assert image.addr("__bss_end") < steps and steps + 16 < cpu.sp
    cpu.mem[steps:steps + 16] = bytes(16)
    cpu.put(steps + 8, N, 4)
    # AVR ABI: steps, stoppable=false, feedrateSource=false, explicitFeedrate, Distance.
    cpu.setpair(24, steps)
    cpu.r[22] = cpu.r[20] = 0
    cpu.r[16:20] = struct.pack("<f", RATE / STEPS_PER_MM)
    cpu.r[14] = 96
    cpu.timer_live = False
    cpu.sreg = 128
    cpu.run(image.find("PrintLine::prepareDirectMove("))
    fields = {name: cpu.get(direct + offset, size) for name, offset, size in (
        ("joinFlags", 0, 1), ("flags", 1, 1), ("primaryAxis", 2, 1),
        ("deltaZ", 12, 4), ("fAcceleration", 52, 4), ("vMax", 56, 2),
        ("vStart", 58, 2), ("vEnd", 60, 2), ("stepsRemaining", 64, 4), ("task", 68, 1))}
    assert list(fields.values()) == [7, 112, 2, N, 2097, RATE, 256, 256, N, 4], fields
    return fields


def prepare_scan(cpu, image, direct):
    # Isolate the consumer with the fixed-rate slot published by runScanMove.
    # Both original reciprocal lookup and current scan lookup yield 3200 at 5000/s.
    cpu.put(direct, 0)
    cpu.put(direct + 1, 96 | 16 | 8 | 2)  # Distance + abort + scan + referenced
    cpu.put(direct + 20, float_bits(RATE / STEPS_PER_MM), 4)
    cpu.put(direct + 24, 0, 4)
    cpu.put(direct + 28, 0, 4)
    cpu.put(direct + 24 + 17, PERIOD, 4)  # new plateau member, unused by old scan
    cpu.put(direct + 52, 0, 4)
    for offset in (56, 58, 60):
        cpu.put(direct + offset, RATE, 2)
    cpu.put(direct + 68, 4)  # DIRECT_PREPARED
    return {"flags": 122, "vMax": RATE, "vStart": RATE, "vEnd": RATE, "task": 4}


def simulate(lt, mod, image, scan):
    assert image.sizes["PrintLine::direct"] == 69 and image.sizes["StepExecutor::stepClocks"] == 22
    c, _, direct, _, offset = mod.setup(image, owner=0, delta=(0, 0, N, 0), rate=RATE, n=1,
                                        phase="accel", advance=False, ratio=0, zcor=0, remaining=N)
    assert offset == -34
    c.symput("motorWake", 31, 1, 4)
    c.symput("motorWake", 31, 1, 5)
    c.symput("Printer::zMotion", N if not scan else 0, 4, 24)
    c.symput("Printer::zMotion", int(scan), 1, 40)
    preparation = (prepare_scan if scan else prepare_guard)(c, image, direct)
    rows = []
    edges_total = elapsed = 0
    for _ in range(N + 28):
        c.timeline, c.edges, c.calls, c.timer_writes = [], [], [], []
        c.cy = 5  # existing linked vector fixture's interrupt-entry cost
        c.timer_live, c.sreg, c.mem[0x6f] = True, 0, 2
        c.timer0_phase = c.timer0_reads = c.timer0_flag_cleared_at_wrap = 0
        c.run(17 * 4)  # TIMER1_COMPA vector including all code through RETI.
        top = c.get(0x88, 2)
        assert not c.return_stack and c.sp == 0x21ff and c.cy < top + 1
        z_edges = [value for pin, value, _ in c.edges if pin == "Z"]
        assert z_edges in ([], [1, 0]) and all(pin == "Z" for pin, _, _ in c.edges)
        rises = [elapsed + t for pin, value, t in c.edges if pin == "Z" and value]
        edges_total += len(rises)
        assert N - c.get(direct + 64, 4) == edges_total
        mask = max((b - a for a, b in lt.windows(c.timeline, c.cy)), default=0)
        rows.append((edges_total, c.cy, mask, rises[0] if rises else None, top))
        elapsed += top + 1  # ATmega2560 CTC TOP is inclusive.
        if not c.get(direct + 68):
            break
    assert not c.get(direct + 68) and edges_total == N
    samples = {}
    for name, lo, hi in (("acceleration", 2, 64), ("plateau", 105, 135), ("braking", 178, 234)):
        selected = [r for r in rows if lo <= r[0] <= hi and r[3] is not None]
        assert len(selected) == hi - lo + 1
        spacings = [n[3] - p[3] for p, n in zip(selected, selected[1:])]
        samples[name] = {"pulseIndices": [lo, hi],
                         "cyclesThroughReti": [min(r[1] for r in selected), max(r[1] for r in selected)],
                         "maxIclearClocks": max(r[2] for r in selected),
                         "ocr1a": [min(r[4] for r in selected), max(r[4] for r in selected)],
                         "risingEdgeSpacing": [min(spacings), max(spacings)]}
    return {"preparation": preparation, "phaseSamples": samples, "pulses": edges_total,
            "vectorCalls": len(rows), "firstVectorClocks": rows[0][1], "firstVectorIclearMax": rows[0][2],
            "maxIclearClocksAcrossAllVectors": max(r[2] for r in rows)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True, help="Checkout containing the pinned linked interpreter.")
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--check-cadence", action="store_true", help=(
        "Compare each candidate plateau to the baseline. Reports failure for the research image. "
        "Accepts a replacement candidate archive with the same supported fixture layout and ABI."))
    args = parser.parse_args()
    interp = args.repo / "research/task0032-step-output/linked_timer1.py"
    spec = importlib.util.spec_from_file_location("lt", interp)
    lt = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lt)
    mod = lt.load_interpreter()
    result = {"scope": "Isolated full AVR TIMER1_COMPA through RETI with emulated GPIO and CTC. "
                       "No nested interrupts, foreground interference, ADC, heater, UART or physical motor.",
              "productionCandidate": "634ef72b839cedd9a568d62b067ae33d468077a1",
              "inputs": {"stepsZ": N, "maximumStepsPerSecond": RATE, "stepsPerMM": STEPS_PER_MM,
                         "accelerationStepsPerSecond2": ACCELERATION, "zJerkMMPerSecond": Z_JERK,
                         "boardClockHz": CLOCK, "direction": "positive", "guard": "Distance",
                         "queueEntries": 0, "maxZMMPerSecond": 9}, "artifacts": {}, "cadenceRegressions": []}
    for label, path in (("baseline", args.baseline), ("candidate", args.candidate)):
        digest = sha(path.read_bytes())
        with zipfile.ZipFile(path) as archive:
            commit = json.loads(archive.read("summary.json"))["sha"]
            members = ["summary.json"] + [f"{board}/{name}" for board in BOARDS for name in
                                          ("symbols.txt", "disassembly.txt", "build/Repetier.ino.hex")]
            member_digests = {name: sha(archive.read(name)) for name in sorted(members)}
            signature = sha("".join(f"{h}  {n}\n" for n, h in member_digests.items()).encode())
            pinned_sha, original_digest, pinned_members = PINS[label]
            if label == "baseline" or not args.check_cadence:
                assert commit == pinned_sha and signature == pinned_members, (label, commit, signature)
            details = {"testedSha": commit, "inputArchiveSha256": digest,
                       "pinnedOriginalArchiveSha256": original_digest, "membersSignatureSha256": signature,
                       "boards": {}}
            for board in BOARDS:
                image = mod.Image(path, board)
                details["boards"][board] = {
                    "applicationHexSha256": sha(archive.read(board + "/build/Repetier.ino.hex")),
                    "M3028DistanceReturn": simulate(lt, mod, image, False),
                    "fixedScan": simulate(lt, mod, image, True)}
        result["artifacts"][label] = details
    for board in BOARDS:
        for path in ("M3028DistanceReturn", "fixedScan"):
            def cadence(version):
                case = result["artifacts"][version]["boards"][board][path]
                return case["phaseSamples"]["plateau"]["risingEdgeSpacing"]
            before, after = cadence("baseline"), cadence("candidate")
            if before != after:
                result["cadenceRegressions"].append({"board": board, "path": path, "before": before, "after": after})
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    return int(args.check_cadence and bool(result["cadenceRegressions"]))


if __name__ == "__main__":
    raise SystemExit(main())
