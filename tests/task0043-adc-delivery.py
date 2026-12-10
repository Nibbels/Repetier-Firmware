"""Task0043: actual foreground DMS service routes and one delivery point.

Reuse the private ADC event-return candidate and driver effect oracle.
No shipping source changes. Other scheduler work, wait progress, bus and
clock are fixtures; not physical timing or motion eligibility evidence.
"""
import hashlib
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

    def read(name):
        return (fw / name).read_text(encoding="utf-8")

    def section(source, first, last):
        i = source.index(first)
        return source[i:source.index(last, i)]

    commands = read("Commands.cpp")
    header, driver = shared["candidate"](read("StrainGauge.h"), read("StrainGauge.cpp"))
    driver = shared["instrument"](driver[driver.index("namespace {"):])
    anchor = "uint8_t StrainGauge::service(uint32_t now, TriggerMode trigger) {"
    driver = replace(driver, anchor, anchor + "\n    ++oracleVisits;")
    header = replace(header, "    uint16_t sequence_ = 0;", "    uint16_t sequence_ = UINT16_MAX - 1;")
    delivery = section(commands, "void Commands::serviceStrainGauge()", "\nstatic void serviceThermalEmergency()")
    delivery = replace(delivery,
        "    Printer::strainGauge.service(now, mode);",
        "    const auto events = Printer::strainGauge.service(now, mode);\n"
        "    if (Printer::startLine.active() && recognitionRequested) deliver(now, events);")
    fragments = {
        "StrainGauge.h": header,
        "strain-gauge-firmware.inc": driver,
        "delivery.inc": delivery,
        "diagnostic.inc": section(commands, "static void serviceDiagnosticUnit(bool terminal) {", "\nvoid Commands::commandLoop()"),
        "terminal.inc": replace(section(commands, "static void serviceThermalEmergency() {", "\nvoid Commands::checkForPeriodicalActions("),
                                "static void serviceThermalEmergency() {", "static void runTerminalService() {"),
        "periodic.inc": section(commands, "void Commands::checkForPeriodicalActions(", "\n} // checkForPeriodicalActions") + "\n} // checkForPeriodicalActions\n",
        "eeprom.inc": section(read("EepromZoneAvr.cpp"), "void AvrDevice::service()", "\n}\n\n#include \"DiagnosticHistory.h\""),
        "cmp.inc": section(read("Printer.cpp"), "void Printer::disableCMPnow(bool wait)", "\n// The thermal caller"),
    }
    with TemporaryDirectory(prefix="rfx-task0043-adc-delivery-") as temp:
        build = Path(temp)
        for name, content in fragments.items():
            (build / name).write_text(content, encoding="utf-8")
        exe = build / "delivery"
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", str(build), "-I", str(fw), str(tests / "task0043-adc-delivery.cpp"), "-o", str(exe)], check=True)
        off, on, inactive = [subprocess.check_output([str(exe), str(profile)], timeout=30) for profile in (0, 1, 2)]
        assert off == on == inactive, "recognition changed actual ADC trace"
        print(f"Task0043 shared ADC delivery: {len(on.splitlines()) - 1} identical route attempts/profile (off/on/inactive); trace sha256={hashlib.sha256(on).hexdigest()}")
        print(on.splitlines()[-1].decode("ascii"))
        print(subprocess.check_output([str(exe), "entry"], text=True, timeout=30), end="")
        off, on, inactive = [subprocess.check_output([str(exe), str(profile)], timeout=30) for profile in (3, 4, 5)]
        assert off == on == inactive, "recognition changed diagnostic-unit ADC trace"
        print(f"Task0043 diagnostic ADC delivery: {len(on.splitlines()) - 1} identical route attempts/profile (off/on/inactive); trace sha256={hashlib.sha256(on).hexdigest()}")
        print(on.splitlines()[-1].decode("ascii"))
        print(subprocess.check_output([str(exe), "diagnostic-entry"], text=True, timeout=30), end="")
        for route in range(4):
            for cut in range(4):
                print(subprocess.check_output([str(exe), "terminal", str(route), str(cut)], text=True, timeout=10), end="")


if __name__ == "__main__":
    main()
