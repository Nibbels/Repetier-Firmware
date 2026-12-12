"""Bounded beta probe contracts against actual source; optional host fixture."""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


def main():
    tests = Path(__file__).resolve().parent
    firmware = tests.parent / "Repetier"
    source = (firmware / "ScanProbe.cpp").read_text(encoding="utf-8")
    fragment = source[source.index("namespace Calibration {"):source.index("// Scan phases own")] + "\n}\n"
    # Keep the existing independent mean assertions without a production
    # output argument or diagnostic state. The wrapper returns the same value.
    mean = "const short digits = analysis_.drift.mean();"
    assert fragment.count(mean) == 1
    fragment = fragment.replace(mean, "const short digits = observeStabilityMean(analysis_.drift.mean());")
    with TemporaryDirectory(prefix="rfx-beta-probe-") as temp:
        build = Path(temp)
        (build / "probe.inc").write_text(fragment, encoding="utf-8")
        exe = build / "probe"
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                        "-I", str(build), "-I", str(firmware), str(tests / "scan-beta-probe.cpp"),
                        "-o", str(exe)], check=True)
        for scenario in (
            "normal", "stiff", "negative-idle", "shallow-landing", "wrong-sign", "no-contact", "insufficient", "capacity",
            "relative-negative", "relative-positive", "absolute-negative", "absolute-positive",
            "discarded-headroom", "plateau-shift", "clearance-fault", "drift-settles", "drift-timeout",
            "fit-cancel", "fit-sensor-fault", "fit-overload", "fit-reset", "storage-reuse",
        ):
            subprocess.run([str(exe), scenario], check=True, timeout=10)
        count = 0
        for stiffness in (32768, 65536, 98304, 131072):
            for idle in (-7500, 0, 7500):
                for contact in (-0.1, -0.75, -2.7, -5.1, -36.3, -70.1, -72.7, -72.95):
                    result = subprocess.run([str(exe), "normal", str(stiffness), str(idle), str(contact)],
                                            capture_output=True, text=True, timeout=10)
                    assert result.returncode == 0, (stiffness, idle, contact, result.stdout, result.stderr)
                    count += 1
        print(f"beta landing/preload/stiffness controls={count}; raw ceilings retained")


if __name__ == "__main__":
    main()
