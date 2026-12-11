"""Task0043 combined actual-source ADC/physical E/prime reference replay.

Reuse the two independent candidate generators; no duplicate driver or
shipping sources. The scheduled motor-demand/context fixture is synthetic.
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
    motor = runpy.run_path(str(tests / "task0043-e-observation.py"))
    gauge = (firmware / "StrainGauge.cpp").read_text(encoding="utf-8")
    header, source = adc["candidate"](
        (firmware / "StrainGauge.h").read_text(encoding="utf-8"),
        gauge[gauge.index("namespace {"):],
    )
    e_header, step, owner = motor["candidate"](*motor["read_owner"](firmware))
    with TemporaryDirectory(prefix="rfx-task0043-combined-") as directory:
        build = Path(directory)
        for name, value in {
            "StrainGauge.h": header,
            "strain-gauge-firmware.inc": adc["instrument"](source),
            "ExtrusionOutput.h": e_header,
            "timed-step.inc": step,
            "physical-e-owner.inc": owner,
        }.items():
            (build / name).write_text(value, encoding="utf-8")
        for tools in (1, 2):
            exe = build / f"prime-aperture-{tools}"
            subprocess.run([
                os.environ.get("CXX", "c++"), "-std=c++11", "-O2",
                "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined",
                "-fno-sanitize-recover=all", "-DE_OBSERVATION_CANDIDATE",
                f"-DNUM_EXTRUDER={tools}", "-I", str(build), "-I", str(firmware),
                str(tests / "task0043-prime-aperture.cpp"), "-o", str(exe),
            ], check=True)
            subprocess.run([str(exe)], check=True, timeout=30)


if __name__ == "__main__":
    main()
