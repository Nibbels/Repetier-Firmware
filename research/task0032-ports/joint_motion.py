"""Finite RF2000-X44 motion replays on the automatic three-opening build.

Use a separate process per mode with Python 3.11/3.12 and assertions.
$THREE is a clean d2be5cec649a1002d8c705218560e2c287bae441 checkout.
$AUTO is the corresponding fresh joint_build.py output. The reference
#2992 ZIP is needed only for joint_build. Run from a fresh report directory
outside both checkouts and $AUTO. Set $R to the harness task0032-ports directory.

    python3 "$R/joint_motion.py" "$THREE" "$AUTO" host host.json
    python3 "$R/joint_motion.py" "$THREE" "$AUTO" advance advance.json
    python3 "$R/joint_motion.py" "$THREE" "$AUTO" energy energy.json
    python3 "$R/joint_motion.py" "$THREE" "$AUTO" nested nested.json
    python3 "$R/joint_motion.py" "$THREE" "$AUTO" chains chains.json
    python3 "$R/joint_motion.py" "$THREE" "$AUTO" bounds bounds.json

Requires the joint_build dependencies, readelf and a C++11 host compiler.
All modes run locally without device access or release authority.
"""
import argparse
import hashlib
import importlib.util
import itertools
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
from unittest.mock import patch

import joint_auto
from joint_build import BOARD, CANDIDATE

sys.dont_write_bytecode = True


class Capture:
    def __init__(self, source, auto):
        self.source = source
        self.auto = auto
        self.tools = source / "tools/task0032"
        self.cfg = source / "tools/task0034"
        sys.path[:0] = [str(self.tools), str(self.cfg)]
        self.stats = json.loads(self.read("stats.json"))
        self.irq = json.loads(self.read("irq.json"))
        self.elf = auto / BOARD / "build/Repetier.ino.elf"
        self.digest = hashlib.sha256(self.elf.read_bytes()).hexdigest()
        proof = self.irq["17"]["conditionalOwnCpuBudget"]
        assert self.digest == self.stats["elf_sha256"] == proof["elfSha256"]
        budget = json.dumps(proof["pathBudget"], sort_keys=True).encode()
        assert hashlib.sha256(budget).hexdigest() == joint_auto.PATH_BUDGET
        assert json.loads(self.read(BOARD + "/verification.json")) == dict(status="verified", recovery=True)
        line, hal = self.read(BOARD + "/build/sketch/HAL.cpp").split(b"\n", 1)
        assert line.startswith(b'#line 1 "') and hal == (source / "Repetier/HAL.cpp").read_bytes()
        joint_auto.local_root = auto
        self.archive = joint_auto.data()  # pinned HEX, symbols and .text listing
        self.summary = dict(sha=CANDIDATE, targets={BOARD: self.stats},
                            build_profile="standard-recovery", failures=[])

    def read(self, name):
        return (self.auto / name).read_bytes()

    def namelist(self):
        return [str(p.relative_to(self.auto)) for p in (self.auto / BOARD).rglob("*") if p.is_file()]

    def module(self, name):
        spec = importlib.util.spec_from_file_location(name, self.tools / (name + ".py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod


def energy(c):
    # The four-board CLI tests one source feature using RF1000's sketch.
    # Read that same source anchor from the actual single image here.
    path = c.tools / "current-direct-energy-linked.py"
    source = path.read_text()
    anchor = "RF1000/build/sketch/StepExecutor.cpp"
    assert source.count(anchor) == 1
    source = source.replace(anchor, BOARD + "/build/sketch/StepExecutor.cpp")
    direct = {"__file__": str(path), "__name__": "local_direct"}
    exec(compile(source, str(path), "exec"), direct)
    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        (root / BOARD).symlink_to(c.auto / BOARD, target_is_directory=True)
        (root / "summary.json").write_text(json.dumps(c.summary))
        (root / "task0032").mkdir()
        (root / "task0032/irq-cpu.json").write_text(json.dumps(dict(boards={BOARD: c.irq})))
        output = root / "energy.json"
        argv = [str(path), "--evidence", str(root), "--out", str(output),
                "--phase-anchor", "--optimized", "--compact", "--extended", "--z-dir-owner"]
        with patch.object(direct["sl"].lt, "BOARDS", (BOARD,)), patch.object(sys, "argv", argv):
            direct["main"]()
        result = json.loads(output.read_text())["boards"][BOARD]
    assert sum(row["calls"] for row in result["paths"]) == 17414
    assert len(result["senseOffset"]["cases"]) == 13
    return result


def host(c):
    def run(*cmd):
        return subprocess.check_output(cmd, text=True).strip()

    result = {"advance": run(sys.executable, c.tools / "advance-potential-replay.py",
                             "--source", c.source / "Repetier")}
    with tempfile.TemporaryDirectory() as work:
        for name in ("physical-e-clock-replay", "physical-schedule-replay"):
            binary = Path(work) / name
            subprocess.run(["c++", "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                            "-fsanitize=undefined", "-fno-sanitize-recover=all",
                            c.tools / (name + ".cpp"), "-o", binary], check=True)
            result[name] = run(binary)
    print(*result.values(), sep="\n", flush=True)
    return result


def linked(c):
    d = c.module("advance-debt-linked")
    el = d.load_energy()
    with patch.object(el.sl.lt, "BOARDS", (BOARD,)):
        mod = el.load_interpreter(c.auto)
    from foreground_fixture import required_layout
    from dms_foreground import required_layout as dms_layout
    from command_foreground import required_layout as command_layout
    from planner_foreground import required_layout as planner_layout
    el.original_layout(c.elf, {**required_layout(BOARD), **dms_layout(),
                               **command_layout(), **planner_layout()})
    img = mod.Image(c.archive, BOARD)
    joint_auto.check_gates(img, c.irq["17"]["pendingAdvanceGate"])
    transport = c.module("current-transport-linked")

    def read(name):
        return json.dumps(c.summary).encode() if name == "summary.json" else c.read(name)

    with patch.object(transport, "BOARDS", (BOARD,)):
        rx = transport.analyze(read)["boards"][BOARD]
    assert rx["elf_sha256"] == c.digest
    assert rx["rx_max_cycles"] == 82 <= c.irq["25"]["ownCpuBodyCycles"] + 8
    assert rx["udre_max_cycles"] == 84 <= c.irq["26"]["ownCpuBodyCycles"] + 8
    return d, el, mod, img, rx


def advance(c):
    from queued_e_wait import replay_queued_e_wait
    d, el, mod, img, rx = linked(c)
    prefix = el.vector_prefix(c.auto, BOARD)
    tail = c.module("current-compare-tail-linked").analyze(img)
    assert prefix == 60 and len(tail["paths"]) == 2 and tail["max_cycles"] == 115
    print("Timer1 prefix", prefix, "tail", tail["max_cycles"], flush=True)
    # Single-tool slices from advance-debt-linked.replay_board.
    args = (mod, el, img)
    both = (False, True)
    debt = [d.trial(*args, *case) for case in itertools.product(
        both, (0, 2500, 16383), both, both, both)]
    pulses = [d.physical_trial(*args, *case) for case in itertools.product(
        both, both, (1, 36, 254, 255, 100000), (0, 17000), (0,))]
    serial = [d.joint_serial_trial(*args, negative, *case) for negative in both
              for case in ((False, 1000, 1, 0), (False, 5000, 0, 0), (False, 10000, 1, 0),
                           (False, 5000, 1, 17000), (True, 10000, 1, 0), (True, 10000, 1, 17000),
                           (False, 5000, 1, 0, 23), (False, 5000, 1, 17000, 23))]
    leads = [d.joint_serial_trial(*args, False, True, rate, ratio, late, steps, gain, 36)
             for rate, ratio, late, steps, gain in (
                 (1000, 0, 0, 100, 1310), (5000, 0, 0, 100, 1310), (5000, 1, 0, 100, 1310),
                 (5000, 1, 0, 23, 301), (5000, 1, 17000, 23, 301), (5000, 1, 0, 100, 16384))]
    assert [len(v) for v in (debt, pulses, serial, leads)] == [48, 40, 16, 6]
    print("E minima", min(p["minimumHighCycles"] for p in pulses),
          min(p["directionSetupCycles"] for p in pulses),
          min(p["riseGapCycles"] for p in pulses if p["intervalTicks"] == 36), flush=True)
    return dict(prefix=prefix, compareTail=tail, transport=rx, debtBoundaryCases=debt,
                physicalCases=pulses, jointSerialCases=serial, nonzeroLeadJointSerialCases=leads,
                ecmpRoundingProof=d.review_ecmp_rounding(img, c.read(BOARD + "/disassembly.txt").decode()),
                ecmpFloatHelperCases=d.replay_ecmp_math(mod, img),
                queuedEWaitRxCases=replay_queued_e_wait(mod, img, c.irq, rx))


def nested(c):
    d, _, mod, img, _ = linked(c)
    stable = d.replay_nested(mod, img, c.irq, stable_cmp=True)
    assert len(stable) == 8 and all(row["finalPending"] == 0 for row in stable)
    assert all(row["cmpPreServiceGateVisits"] == row["cmpServiceGateVisits"] > 0 for row in stable)
    print("Stable Z", {k: sum(row[k] for row in stable) for k in
          ("completedSlots", "physicalRises", "cmpPhysicalRises", "nestedEInvocations")}, flush=True)
    return dict(stableCmpChainCases=stable,
                initialTimer0PhaseCases=d.replay_initial_timer_phase(mod, img, c.irq, stable))


def chains(c):
    d, _, mod, img, rx = linked(c)
    return dict(nestedChainCases=d.replay_nested(mod, img, c.irq),
                continuousChainCases=d.replay_chains(mod, img, c.irq),
                nestedRxCases=d.replay_nested_rx(mod, img, c.irq, rx))


def bounds(c):
    import advance_service as service
    from pwm_sample_state import timer3_prerequisite

    def audit(name):
        return runpy.run_path(str(c.cfg / (name + ".py")))

    fg = audit("contextual-stack-diagnostic")["fg"]
    mask = audit("foreground-irq-masks")
    startup = audit("startup-stack")
    irq = audit("irq-mask-cfg")
    root = BOARD + "/build/sketch/"
    hal, extruder, output = (c.read(root + f).decode() for f in ("HAL.cpp", "Extruder.cpp", "ExtrusionOutput.h"))
    assert "advanceDirectionDelay = 40" in output and "PhysicalEClock::prepareInterval(" in extruder
    assert "advanceStepDelay(" not in hal and "scheduleAdvanceCompare(" not in hal
    for anchor in ("advanceCompareGuard = 2", "EXTRUDER_OCR = TCNT0 + offset;",
                   "PhysicalEClock::takeOffset(remaining)", "TCCR0B = _BV(CS01) | _BV(CS00)", "EXTRUDER_TCCR = 0"):
        assert anchor in hal
    source = service.review_elapsed_arrival_source(c, root)
    image = startup["elf_text"](c.elf.read_bytes())
    listing = c.read(BOARD + "/disassembly.txt").decode()
    crt = startup["verify"](BOARD, image, listing, c.read(BOARD + "/symbols.txt").decode(), fg)
    ins, tables, labels = fg.decode_linked(listing, BOARD, image)
    checked = audit("switch-table-guards")["prove_tables"](ins, tables, labels, fg.target)
    ranges = []
    for site, targets in sorted(tables.items()):
        start = site + ins[site][0]
        ranges.append([start, start + 2 * len(targets)])
    assert len(checked["tables"]) == len(ranges) == 13
    paths, lower = service.linked_compare_paths(listing, ranges)
    assert len(paths) == 4 and lower == 97
    phases, controls = service.phase_replay(), service.self_test()
    mask["self_test"](irq)
    # Retain the unrestricted PWM cost for the response bound. Keep
    # the coherent-sample diagnostic separate as in irq-mask-cfg.
    inventory = irq["inventory"]
    linked = inventory(c, BOARD, constant_pwm=True, timer1_budget=True)
    prerequisite = timer3_prerequisite(linked[22])
    coherent = inventory(c, BOARD, True, True, True, pwm_sample_state=True)[22]["sampleStateDiagnostic"]
    coherent["timer3WrapPrerequisite"] = prerequisite
    reports = json.loads(json.dumps(linked))
    assert all(c.irq[key] == row for key, row in reports.items() if key != "22")
    assert not any(row["maskedDelayReturnChains"] for row in reports.values())
    assert reports["21"]["unresolvedOwnCpuCycles"] == reports["21"]["interruptOpenSites"] == 0
    own = reports["21"]["ownCpuBodyCycles"] + service.ENTRY
    assert own == 262 and reports["22"]["ownCpuBodyCycles"] == 1557
    print("Timer0-A", own, "PWM body", reports["22"]["ownCpuBodyCycles"], flush=True)
    # Conditional site pricing only. No update to any reviewed image list.
    fore = mask["inventory"](c, BOARD, fg, irq, price_eeprom=True)
    kept, = (path["retainedTarget"] for path in paths if "retainedTarget" in path)
    next_edge = (256 - 1) * service.PRESCALE
    results = {}
    for key, extra in (("primary", {}), ("pricedEeprom", fore["eepromAdmission"])):
        admission = service.pending_admission_upper(reports, {**fore, **extra})
        latency = admission["pendingToSelectionUpperCycles"]
        flag = kept["readThroughEnableUpperCycles"] + latency + own
        assert flag < next_edge
        print(key, "pending", latency, "rearm/disarm", flag, "next equality", next_edge, flush=True)
        results[key] = dict(admission=admission, flagToRearmOrDisarmUpperCycles=flag)
    return dict(response=results, ownInvocationUpperCycles=own, linkedComparePaths=paths,
                minimumOwnBodyCycles=lower, flagToNextUnchangedEqualityCycles=next_edge,
                phaseReplay=phases, controls=controls, source=source, crt=crt, switchRanges=ranges,
                foregroundMask=fore, pwm=reports["22"], coherentSample=coherent)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("auto", type=Path)
    modes = {fn.__name__: fn for fn in (host, advance, energy, nested, chains, bounds)}
    parser.add_argument("mode", choices=modes)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    source, auto, output = (x.resolve() for x in (args.source, args.auto, args.output))
    assert not output.exists() and output.parent.is_dir()
    assert all(p not in output.parents for p in (source, auto, Path(__file__).resolve().parents[2]))
    assert subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=source, text=True).strip() == CANDIDATE
    assert not subprocess.check_output(["git", "status", "--porcelain", "--", "Repetier", "tools",
                                        "research/task0032-step-output"], cwd=source)
    capture = Capture(source, auto)
    result = modes[args.mode](capture)
    with output.open("x") as f:
        json.dump(dict(board=BOARD, candidate=CANDIDATE, elfSha256=capture.digest,
                       mode=args.mode, results=result, releaseProof=False), f, indent=2)
        f.write("\n")
    print("PASS", BOARD, args.mode, "releaseProof=False")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable Python assertions")
    main()
