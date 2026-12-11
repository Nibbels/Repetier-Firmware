"""Task0043: compare actual ADC service with an event-return candidate.

Only generated host sources are changed. This is not a second shipping
driver or a change to the acquisition/polling contract on AVR.
"""
import hashlib
import contextlib
import io
import runpy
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
    # Compare only the storage capacity, using the same actual driver and
    # the previously checked event candidate. Capacity one is one published
    # slot plus its spare, not in-place overwrite of the latest sample.
    event_header, event_source = variants[1]
    for capacity in (2, 1):
        variants.append((replace_once(event_header,
            "    static constexpr uint8_t historyCapacity = 8;",
            f"    static constexpr uint8_t historyCapacity = {capacity};"), event_source))
    # Repeat all event/storage variants at a forced sequence wrap. This
    # test-only initial condition does not alter any publication arithmetic.
    variants += [(replace_once(h, "    uint16_t sequence_ = 0;",
        "    uint16_t sequence_ = UINT16_MAX - 1;"), s) for h, s in variants[1:]]
    traces = []
    multi = []
    fresh = (tests / "task0043-fresh-window.cpp").read_text(encoding="utf-8")
    first = fresh.index("constexpr int cap=30, P=1500, allowance=500;")
    last = fresh.index("void controls() {", first)
    fresh = fresh[first:last].rstrip() + "\n"
    with TemporaryDirectory(prefix="rfx-task0043-events-") as directory:
        for index, (h, s) in enumerate(variants):
            build = Path(directory) / str(index)
            build.mkdir()
            (build / "StrainGauge.h").write_text(h, encoding="utf-8")
            (build / "strain-gauge-firmware.inc").write_text(instrument(s), encoding="utf-8")
            (build / "fresh-block.inc").write_text(fresh, encoding="utf-8")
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
            if index:
                multi.append(b"".join(subprocess.check_output([str(executable), str(case)], timeout=10)
                                      for case in range(10)))
    assert traces[0] == traces[1], "ADC candidate changed actual service trace"
    print(f"Task0043 ADC event oracle: {len(traces[0].splitlines()) - 1} identical service visits; "
          f"trace sha256={hashlib.sha256(traces[0]).hexdigest()}")
    print(traces[0].splitlines()[-1].decode("ascii"))
    assert all(t == traces[0] for t in traces[2:4]), "latest-only storage changed service trace"
    assert all(t == traces[4] for t in traces[5:]), "storage changed sequence-wrap trace"
    published = [int(fields[8]) for row in traces[4].splitlines()[:-1]
                 for fields in [row.split(b",")] if int(fields[2]) & 2]
    assert published[:2] == [65535, 0] and len(published) == 398
    assert all((b-a) % 65536 == 1 for a, b in zip(published, published[1:]))
    print("Task0043 latest-only storage: 8/2/1 retained plus spare; "
          "60000 identical service visits each at initial sequence zero and forced wrap; "
          f"{len(published)} publications/variant; wrap trace sha256={hashlib.sha256(traces[4]).hexdigest()} PASS")

    # Use the already generated exact event traces; no additional ADC run.
    yield_oracle = runpy.run_path(str(tests.parent / "research/task0043/block-yield-oracle.py"))
    yield_oracle["self_test"]()
    reports = []
    for trace in (traces[0], traces[4]):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            yield_oracle["report"](trace)
        reports.append(output.getvalue())
    assert reports[0] == reports[1], "block yield changed at sequence wrap"
    print(reports[0], end="")
    print("Task0043 block yield: initial sequence and forced wrap identical PASS")
    assert len(multi)==6 and all(m==multi[0] for m in multi), "multisample changed with storage or sequence wrap"
    print(multi[0].decode("ascii"), end="")
    print("Task0043 multisample: 60 directed executions, 8/2/1 retained plus spare and wrap identical PASS")


if __name__ == "__main__":
    main()
