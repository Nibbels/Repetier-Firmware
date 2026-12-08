"""Task0043 actual gauge/TWI chronology with directed register events.

Reuse the existing TWI register fixture and ADC event generator; no second
bus service or sensor driver. This is not a timed AVR/peripheral replay.
"""
import os
from pathlib import Path
import runpy
import subprocess
from tempfile import TemporaryDirectory


def main():
    tests = Path(__file__).resolve().parent
    firmware = tests.parent / "Repetier"
    adc = runpy.run_path(str(tests / "task0043-adc-events.py"))
    fixture = (tests / "twi-transfer.cpp").read_text(encoding="utf-8")
    end = '#include "twi-transfer-firmware.inc"\n'
    assert fixture.count(end) == 1
    fixture = fixture[:fixture.index(end)+len(end)]
    # The shared block-transfer replay now owns a test clock and includes
    # EEPROM-only headers. Keep its register fixture, but use this replay's
    # own clock and omit the unused block-transfer dependencies.
    fixture = adc["replace_once"](fixture, '#include "ExternalEeprom.h"\n#include "Eeprom.h"\n', "")
    fixture = adc["replace_once"](fixture,
        "uint32_t testClock = 0;\nbool clockRuns = false;\n"
        "uint32_t millis() { return clockRuns ? testClock++ : testClock; }", "uint32_t millis();")
    gauge = (firmware / "StrainGauge.cpp").read_text(encoding="utf-8")
    header, source = adc["candidate"](
        (firmware / "StrainGauge.h").read_text(encoding="utf-8"), gauge[gauge.index("namespace {"):])
    twi = (firmware / "TwiTransfer.cpp").read_text(encoding="utf-8")
    with TemporaryDirectory(prefix="rfx-task0043-twi-aperture-") as temp:
        build = Path(temp)
        for name, value in {
            "twi-register-fixture.inc": fixture,
            "twi-transfer-firmware.inc": twi[twi.index("namespace {"):],
            "strain-gauge-firmware.inc": adc["instrument"](source),
        }.items():
            (build / name).write_text(value, encoding="utf-8")
        exe = build / "twi-aperture"
        traces = []
        for capacity in (8, 1):
            selected = header if capacity == 8 else adc["replace_once"](header,
                "    static constexpr uint8_t historyCapacity = 8;",
                "    static constexpr uint8_t historyCapacity = 1;")
            (build / "StrainGauge.h").write_text(selected, encoding="utf-8")
            subprocess.run([
                os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", str(build), "-I", str(firmware),
                str(tests / "task0043-twi-aperture.cpp"), "-o", str(exe),
            ], check=True)
            traces.append(subprocess.check_output([str(exe)], timeout=10))
        assert traces[0] == traces[1], "latest-only storage changed actual TWI chronology"
        print(traces[0].decode("ascii"), end="")
        print("Task0043 actual TWI chronology: 8/1 retained plus spare identical PASS")


if __name__ == "__main__":
    main()
