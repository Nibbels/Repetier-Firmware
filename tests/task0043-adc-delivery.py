"""Task0043: actual foreground DMS service routes and one delivery point.

Reuse the actual ADC event-return driver and independent effect oracle.
Other scheduler work, observer admission, wait progress, bus and
clock are fixtures; not physical timing or motion eligibility evidence.
"""
import hashlib
import os
from pathlib import Path
import runpy
import subprocess
from tempfile import TemporaryDirectory


def replay(exe):
    """Retain complete per-visit traces, session and terminal results."""
    outputs, summary = [], []
    for first in (0, 3):
        off, on, inactive = [subprocess.check_output([str(exe), str(profile)], timeout=30)
                             for profile in range(first, first+3)]
        assert off == on == inactive, "recognition changed actual ADC trace"
        outputs.extend((off, on, inactive))
        label = "shared" if first == 0 else "diagnostic"
        summary.append(f"Task0043 {label} ADC delivery: {len(on.splitlines()) - 1} identical route attempts/profile (off/on/inactive); trace sha256={hashlib.sha256(on).hexdigest()}\n")
        summary.append(on.splitlines()[-1].decode("ascii") + "\n")
        entry = "entry" if first == 0 else "diagnostic-entry"
        result = subprocess.check_output([str(exe), entry], timeout=30)
        outputs.append(result)
        summary.append(result.decode("ascii"))
    for route in range(4):
        for cut in range(4):
            result = subprocess.check_output([str(exe), "terminal", str(route), str(cut)], timeout=10)
            outputs.append(result)
            summary.append(result.decode("ascii"))
    return outputs, "".join(summary)


def main():
    tests = Path(__file__).resolve().parent
    fw = tests.parent / "Repetier"
    shared = runpy.run_path(str(tests / "task0043-adc-events.py"))
    replace = shared["replace_once"]

    def read(name):
        return (fw / name).read_text(encoding="utf-8")

    def section(source, first, last):
        i = source.index(first)
        return source[i:source.index(last, i)]

    commands = read("Commands.cpp")
    header, driver = (read("StrainGauge.h"), read("StrainGauge.cpp"))
    driver = shared["instrument"](driver[driver.index("namespace {"):])
    anchor = "uint8_t StrainGauge::service(uint32_t now, TriggerMode trigger) {"
    driver = replace(driver, anchor, anchor + "\n    ++oracleVisits;")
    header = replace(header, "    uint16_t sequence_ = 0;", "    uint16_t sequence_ = UINT16_MAX - 1;")
    delivery = section(commands, "void Commands::serviceStrainGauge()", "\nstatic void serviceThermalEmergency()")
    delivery = replace(delivery,
        "    finishSenseOffsetService(before, now, events);",
        "    finishSenseOffsetService(before, now, events);\n"
        "    if (Printer::startLine.active() && recognitionRequested) deliver(now, events);")
    delivery = (tests / "task0043-delivery-boundary.h").read_text() + "\n" + delivery
    fragments = {
        "StrainGauge.h": header,
        "strain-gauge-firmware.inc": driver,
        "delivery.inc": delivery,
        "diagnostic.inc": section(commands, "static void serviceDiagnosticUnit(bool terminal) {", "\nvoid Commands::commandLoop()"),
        "terminal.inc": replace(section(commands, "static void serviceThermalEmergency() {", "\nvoid Commands::checkForPeriodicalActions("),
                                "static void serviceThermalEmergency() {", "static void runTerminalService() {"),
        "periodic.inc": section(commands, "void Commands::checkForPeriodicalActions(", "\n} // checkForPeriodicalActions") + "\n} // checkForPeriodicalActions\n",
        "eeprom.inc": section(read("EepromZoneAvr.cpp"), "void AvrDevice::service()", "\n}\n\n#include \"DiagnosticHistory.h\""),
        "cmp.inc": section(read("Printer.cpp"), "void Printer::disableCMPnow(bool wait)", "\n// Only foreground settings transactions"),
    }
    with TemporaryDirectory(prefix="rfx-task0043-adc-delivery-") as temp:
        build = Path(temp)
        for name, content in fragments.items():
            (build / name).write_text(content, encoding="utf-8")
        exe = build / "delivery"
        original, original_summary = None, None
        for capacity in (8, 2, 1):
            # This is the same actual driver, same four production caller
            # bodies and the same session/terminal fixture. Do not recover
            # missed samples from history or change independent polling.
            (build / "StrainGauge.h").write_text(replace(header,
                "    static constexpr uint8_t historyCapacity = 8;",
                f"    static constexpr uint8_t historyCapacity = {capacity};"), encoding="utf-8")
            subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", str(build), "-I", str(fw), str(tests / "task0043-adc-delivery.cpp"), "-o", str(exe)], check=True)
            traces, summary = replay(exe)
            assert len(traces) == 24
            if original is None:
                original, original_summary = traces, summary
                print(summary, end="", flush=True)
            else:
                assert traces == original and summary == original_summary, f"history capacity {capacity} changed foreground delivery"
        print("Task0043 delivery storage: 8/2/1+spare, 432000 route attempts, 1620 session cases and 16 terminal cases per capacity byte-identical PASS")


if __name__ == "__main__":
    main()
