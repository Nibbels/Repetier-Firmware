"""Task0043 actual gauge/TWI chronology with directed register events.

Reuse the existing TWI register fixture and actual ADC driver; no second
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
    header, source = (
        (firmware / "StrainGauge.h").read_text(encoding="utf-8"), gauge[gauge.index("namespace {"):])
    # Independent observation/injected races validate public Confirmed:
    # successful completion is later than the prescribed TW_MT_DATA_ACK.
    source = adc["replace_once"](source,
        "    case Phase::Trigger:\n        phase_ = Phase::CheckConversion;",
        "    case Phase::Trigger:\n        task0043TriggerConfirmed();\n        phase_ = Phase::CheckConversion;")
    bound = (tests / "task0043-demand-bound.inc").read_text(encoding="utf-8")
    bound = bound[:bound.index("static void demandBoundControls()")]
    twi = (firmware / "TwiTransfer.cpp").read_text(encoding="utf-8")
    with TemporaryDirectory(prefix="rfx-task0043-twi-aperture-") as temp:
        build = Path(temp)
        for name, value in {
            "twi-register-fixture.inc": fixture,
            "twi-transfer-firmware.inc": twi[twi.index("namespace {"):],
            "strain-gauge-firmware.inc": adc["instrument"](source),
            "ack-demand-bound.inc": bound,
        }.items():
            (build / name).write_text(value, encoding="utf-8")
        exe = build / "twi-aperture"
        traces, ack_traces = [], []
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
            rows = []
            for profile in range(7):
                output = subprocess.check_output([str(exe), str(profile)], timeout=10)
                assert output.startswith(traces[-1]), "ACK diagnostic changed original chronology/assertions"
                rows.append(output[len(traces[-1]):])
            ack_traces.append(b"".join(rows))
        assert traces[0] == traces[1], "latest-only storage changed actual TWI chronology"
        print(traces[0].decode("ascii"), end="")
        print("Task0043 actual TWI chronology: 8/1 retained plus spare identical PASS")
        assert ack_traces[0] == ack_traces[1], "history capacity changed ACK demand admission"
        print("Task0043 ACK demand fence via public Confirmed: 14 profile/storage runs; ordinary/external/borrowed completion, delayed ACK/confirmation, pre-ACK/return-cut/Started-ABA marks and both NACKs PASS")


if __name__ == "__main__":
    main()

