"""Task0043: compare actual ADC service with an event-return candidate.

Only generated host sources are changed. This is not a second shipping
driver or a change to the acquisition/polling contract on AVR.
"""
import hashlib
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


def replace_once(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f"review event candidate source anchor: {old!r}")
    return source.replace(old, new, 1)


def candidate(header, source):
    header = replace_once(
        header, "    void service(uint32_t now, TriggerMode trigger = TriggerMode::Free);",
        """    // Started denotes accepted TWI trigger submission, not ADC acknowledgement.
    enum ServiceEvent : uint8_t { None = 0, Started = 1, Published = 2, Failed = 4 };
    uint8_t service(uint32_t now, TriggerMode trigger = TriggerMode::Free);""",
    )
    first = source.index("void StrainGauge::service(")
    end = source.index("\nvoid StrainGauge::startTransfer(", first)
    service = source[first:end]
    service = replace_once(
        service, "void StrainGauge::service(uint32_t now, TriggerMode trigger) {",
        """uint8_t StrainGauge::service(uint32_t now, TriggerMode trigger) {
    uint8_t events = None;""",
    )
    service = replace_once(
        service, "            completeTransfer(now);",
        """            completeTransfer(now);
            if (phase_ == Phase::Configure)
                events |= Failed;
            else if (reading && phase_ == Phase::Trigger)
                events |= Published;""",
    )
    service = replace_once(
        service, "        } else\n            retry(now);",
        """        } else {
            retry(now);
            events |= Failed;
        }""",
    )
    if service.count("return;") != 4:
        raise ValueError("review changed service early returns")
    service = service.replace("return;", "return events;")
    service = replace_once(
        service, "    startTransfer(now);",
        """    const bool starting = phase_ == Phase::Trigger;
    startTransfer(now);
    if (starting && awaitingTransfer_)
        events |= Started;
    return events;""",
    )
    return header, source[:first] + service + source[end:]


def instrument(source):
    # Test-only independent event oracle: count actual effect sites, rather
    # than duplicating the service-phase predicate used in the candidate.
    for old, new in [
        ("void StrainGauge::retry(uint32_t now) {",
         "void StrainGauge::retry(uint32_t now) {\n    ++oracleRetries;"),
        ("void StrainGauge::publish(uint32_t now) {",
         "void StrainGauge::publish(uint32_t now) {\n    ++oraclePublications;"),
        ("            startedAt_ = now;",
         "            ++oracleStarts;\n            startedAt_ = now;"),
    ]:
        source = replace_once(source, old, new)
    return source


def main():
    tests = Path(__file__).resolve().parent
    firmware = tests.parent / "Repetier"
    header = (firmware / "StrainGauge.h").read_text(encoding="utf-8")
    gauge = (firmware / "StrainGauge.cpp").read_text(encoding="utf-8")
    gauge = gauge[gauge.index("namespace {"):]
    variants = [(header, gauge), candidate(header, gauge)]
    traces = []
    with TemporaryDirectory(prefix="rfx-task0043-events-") as directory:
        for index, (h, s) in enumerate(variants):
            build = Path(directory) / str(index)
            build.mkdir()
            (build / "StrainGauge.h").write_text(h, encoding="utf-8")
            (build / "strain-gauge-firmware.inc").write_text(instrument(s), encoding="utf-8")
            executable = build / "event-replay"
            subprocess.run([
                os.environ.get("CXX", "c++"), "-std=c++11", "-O2",
                "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined",
                "-fno-sanitize-recover=all", "-I", str(build), "-I", str(firmware),
                *([] if index == 0 else ["-DEVENT_CANDIDATE"]),
                str(tests / "task0043-adc-events.cpp"), "-o", str(executable),
            ], check=True)
            traces.append(subprocess.run(
                [str(executable)], check=True, stdout=subprocess.PIPE, timeout=30
            ).stdout)
    assert traces[0] == traces[1], "ADC candidate changed actual service trace"
    print(f"Task0043 ADC event oracle: {len(traces[0].splitlines()) - 1} identical service visits; "
          f"trace sha256={hashlib.sha256(traces[0]).hexdigest()}")
    print(traces[0].splitlines()[-1].decode("ascii"))


if __name__ == "__main__":
    main()
