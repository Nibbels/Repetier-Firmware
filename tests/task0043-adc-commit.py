"""Task0043: real ADC publication and old numeric commit, overlapping starts.

Private overlay; motion/context invalidations and IRQ chronology are supplied.
The old sample-count arithmetic is a comparator, not a selected control law.
"""
import os
from pathlib import Path
import runpy
import subprocess
from tempfile import TemporaryDirectory


def main():
    tests = Path(__file__).resolve().parent
    fw = tests.parent / "Repetier"
    shared = runpy.run_path(str(tests / "task0043-adc-events.py"))
    replace = shared["replace_once"]
    pressure = (fw / "PressureFeatures.cpp").read_text()
    first = pressure.index("static void serviceSenseOffset(")
    pressure = pressure[first:pressure.index("\nvoid handleStrainGaugeFeatures(", first)]
    pressure = replace(pressure, "const bool canLearn = limits.thresholdDigits && Printer::zMotion.compensationEnabled()",
                       "const bool canLearn = endpointEligible && limits.thresholdDigits && Printer::zMotion.compensationEnabled()")
    pressure = replace(pressure, "    InterruptProtectedBlock lock;\n    // A queued pause", "    beforeNumericCommit();\n    InterruptProtectedBlock lock;\n    // A queued pause")
    pressure = replace(pressure, "    if (Printer::pause.allowsSenseOffsetLearning() && Printer::zMotion.compensationEnabled() && controller.limitsMatch(limits))\n        offset.applySenseIncrement(increment);",
                       "    if (!windowInvalid && endpointEligible && Printer::pause.allowsSenseOffsetLearning() && Printer::zMotion.compensationEnabled() && controller.limitsMatch(limits))\n        offset.applySenseIncrement(increment);\n    else { controller.resetWindow(); ++rejectedCommits; }")
    header, driver = shared["candidate"]((fw / "StrainGauge.h").read_text(), (fw / "StrainGauge.cpp").read_text())
    driver = shared["instrument"](driver[driver.index("namespace {"):])
    # Inject independently at the real effect sites, not in event dispatch.
    for old, new in (
        ("    ++oraclePublications;", "    ++oraclePublications;\n    serviceRaceHook(1);"),
        ("            publish(now);", "            publish(now);\n            serviceRaceHook(2);"),
        ("        const uint8_t command = startConversion;", "        serviceRaceHook(3);\n        const uint8_t command = startConversion;"),
        ("            ++oracleStarts;", "            ++oracleStarts;\n            serviceRaceHook(4);"),
        ("        transfer_.service(now);", "        transfer_.service(now);\n        serviceRaceHook(6);"),
    ):
        driver = replace(driver, old, new)
    device = replace((tests / "strain-gauge-device.h").read_text(), "struct InterruptProtectedBlock { ~InterruptProtectedBlock() {} };\n", "")
    outputs, races, demand = [], [], []
    fresh = (tests / "task0043-fresh-window.cpp").read_text()
    first = fresh.index("constexpr int cap=30, P=1500, allowance=500;")
    fresh = fresh[first:fresh.index("void controls() {", first)]
    bound = (tests / "task0043-demand-bound.inc").read_text()
    bound = bound[:bound.index("static void demandBoundControls()")]
    with TemporaryDirectory(prefix="rfx-task0043-adc-commit-") as temp:
        build = Path(temp)
        for name, value in (("commit.inc", pressure), ("strain-gauge-firmware.inc", driver), ("adc-device.inc", device)):
            (build / name).write_text(value)
        (build / "demand-cut-block.inc").write_text(fresh)
        (build / "demand-cut-bound.inc").write_text(bound)
        for capacity in (8, 1):
            for wrap in (False, True):
                h = replace(header, "    static constexpr uint8_t historyCapacity = 8;", f"    static constexpr uint8_t historyCapacity = {capacity};")
                if wrap:
                    h = replace(h, "    uint16_t sequence_ = 0;", "    uint16_t sequence_ = UINT16_MAX - 1;")
                (build / "StrainGauge.h").write_text(h)
                exe = build / "adc-commit"
                subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                                "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", str(build), "-I", str(fw),
                                str(tests / "task0043-adc-commit.cpp"), "-o", str(exe)], check=True)
                rows = [subprocess.check_output([str(exe), str(mode), str(clock), str(case)], timeout=10)
                        for mode in (0, 1) for clock in (0, 1) for case in range(6)]
                outputs.append(b"".join(rows))
                rows = [subprocess.check_output([str(exe), str(mode), str(clock), str(case)], timeout=10)
                        for mode in (0, 1) for clock in (0, 1) for case in range(6, 15)]
                races.append(b"".join(rows))
                # The original candidate service-race cases provide actual
                # driver cut sites and sticky ABA/late/fault invalidations.
                # Six independent supplied ledgers compare conservative
                # inner counts to the complete call-enclosure endpoints.
                rows = [subprocess.check_output([str(exe), str(mode), str(clock), str(case), str(profile)], timeout=10)
                        for mode in (0, 1) for clock in (0, 1)
                        for case in range(13) for profile in range(6)]
                demand.append(b"".join(rows))
    assert all(o == outputs[0] for o in outputs), "storage/sequence initial condition changed commit outcome"
    print(outputs[0].decode(), end="")
    print("Task0043 ADC commit: 96 actual-driver cases; 8/1 history+spare, sequence/clock wrap and trigger modes PASS")
    assert all(o == races[0] for o in races), "storage/sequence changed service-race result"
    print(races[0].decode(), end="")
    print("Task0043 ADC service bracket: 112 candidate cases, 32 unbracketed counterexamples; identical storage/wrap results PASS")
    assert all(o == demand[0] for o in demand), "storage/sequence changed demand-cut result"
    print("Task0043 ADC demand cuts: 1248 supplied-ledger cases on actual service hooks; stale/late/ABA/fault/gap/torn-Q controls, unchanged 8/1+spare and sequence/clock wrap PASS")


if __name__ == "__main__":
    main()

