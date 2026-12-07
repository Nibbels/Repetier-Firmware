"""Optional source-extraction diagnostic; not an AVR or I2C timing proof.

Compare immediate coarse measurement arming with the prior delayed arm.
The ADC model includes the 125-ms minimum start interval, bounded 20-ms
hold, and 325-ms age limit; I2C time is folded into the tested duration.
A 190-ms conversion is a stress case, not a nominal ADS1100 claim.
"""
import itertools
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

import sys

# CI verifies that the source checkout is unchanged after host replay.
sys.dont_write_bytecode = True
from scan_settings_variant import variant_headers


def main():
    tests = Path(__file__).resolve().parent
    firmware = tests.parent / "Repetier"
    source = (firmware / "ScanProbe.cpp").read_text(encoding="utf-8")
    fragment = source[source.index("namespace Calibration {"):source.index("// Scan phases own")] + "\n}\n"
    marker = "    scanPressure.afterStep(digits, probeSettings().fastStepDelayMs, true);"
    assert fragment.count(marker) == 1
    with TemporaryDirectory(prefix="rfx-probe-cadence-") as directory:
        build = Path(directory)
        gains = []
        aborts = []
        for settle in (100, 180):
            headers = (firmware if settle == 100 else
                       variant_headers(firmware, build / "long-settle", slowStepDelayMs=settle))
            for name, body in (("reference", fragment.replace(marker, "")), ("candidate", fragment)):
                (build / "probe.inc").write_text(body, encoding="utf-8")
                subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2",
                                "-Wall", "-Wextra", "-Werror", "-I", str(build),
                                "-I", str(headers), str(tests / "scan-probe-cadence.cpp"),
                                "-o", str(build / name)], check=True)
            for slope, idle, duration, quantum in itertools.product(
                    (65536, 131072), (-7500, 500, 7500), (87, 125, 154, 190), (1, 5, 10)):
                args = (slope, idle, settle, duration, quantum)
                results = [subprocess.run([str(build / name), *map(str, args)], text=True,
                                          capture_output=True, timeout=10)
                           for name in ("reference", "candidate")]
                assert all(r.returncode in (0, 1) for r in results), (args, results)
                if any(r.returncode for r in results):
                    for r in results:
                        if r.returncode:
                            assert "reason=17" in r.stdout, (args, r)
                    # The candidate must never add an age fault.
                    assert not results[1].returncode or results[0].returncode, (args, results)
                    aborts.append((args, tuple(r.returncode for r in results)))
                    continue
                values = [tuple(int(re.search(key + r"=(\d+)", r.stdout)[1])
                                for key in ("ms", "release", "moves")) for r in results]
                assert values[0][1:] == values[1][1:], (args, values)
                gains.append(values[0][0] - values[1][0])
        assert gains and min(gains) >= 0 and max(gains) > 0
        print(f"successful pairs={len(gains)} faster={sum(x > 0 for x in gains)} "
              f"equal={sum(x == 0 for x in gains)} gain_ms={min(gains)}..{max(gains)}")
        print(f"age-fault pairs={len(aborts)}, candidate-only=0, "
              f"reference-only={sum(c == (1, 0) for _, c in aborts)}")
        for args, codes in aborts:
            print("age fault", args, codes)


if __name__ == "__main__":
    main()
