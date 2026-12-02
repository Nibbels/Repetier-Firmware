#!/usr/bin/env python3
"""Diagnostic sweep using the existing actual-source probe/ADC fixture.
No hardware, full HBS orchestration, or new acceptance threshold.
"""
import csv
import itertools
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
FIRMWARE = ROOT / "Repetier"


def build_fixture(build, probe):
    gauge = (FIRMWARE / "StrainGauge.cpp").read_text(encoding="utf-8")
    (build / "gauge.inc").write_text(gauge[gauge.index("namespace {"):], encoding="utf-8")
    (build / "probe.inc").write_text(probe, encoding="utf-8")
    exe = build / "drift"
    subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                    "-I", str(build), "-I", str(FIRMWARE), str(ROOT / "tests/scan-point-reuse.cpp"), "-o", str(exe)], check=True)
    return exe


def probe_source():
    probe = (FIRMWARE / "ScanProbe.cpp").read_text(encoding="utf-8")
    return probe[probe.index("namespace Calibration {"):probe.index("// Scan phases own")] + "\n}\n"


def main():
    with TemporaryDirectory(prefix="rfx-drift-") as directory:
        exe = build_fixture(Path(directory), probe_source())
        print("drift_digits_s,mode,trials,prepared,measured,retry,abort,max_abs_steps,over_one_step,mean_ms")
        for drift, mode in itertools.product((-20,-10,-5,-2,-1,0,1,2,5,10,20), (1,0)):
            results = []
            for slope, duration, clearance in itertools.product((32768,65536,98304,131072), (125,154,190), (256,512,1024,1280)):
                args = (drift, slope, duration, mode, -1, clearance)
                raw = subprocess.check_output([str(exe), *map(str,args)], text=True, timeout=10)
                row = [int(x) for x in next(csv.reader([raw.strip()]))]
                results.append(row)
            ok = [r for r in results if r[1] == 1]
            if drift == 0:
                assert len(ok) == len(results) and all(abs(r[2]) <= 1 for r in ok)
            print(drift, mode, len(results), sum(r[0]==1 for r in results), len(ok), sum(r[4] for r in results),
                  sum(bool(r[3]) for r in results), max((abs(r[2]) for r in ok), default=""),
                  sum(abs(r[2])>1 for r in ok), round(mean(r[5] for r in results)), sep=",")


if __name__ == "__main__":
    main()
