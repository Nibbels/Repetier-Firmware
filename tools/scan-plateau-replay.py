#!/usr/bin/env python3
"""Test-only replacement of release phases; never part of firmware."""
import csv
import itertools
from pathlib import Path
import runpy
import subprocess
from tempfile import TemporaryDirectory
from statistics import mean

support = runpy.run_path(str(Path(__file__).with_name("scan-drift-replay.py")))
build_fixture = support["build_fixture"]
probe_source = support["probe_source"]


def candidate(source, strong_threshold=15, flat_threshold=10, negative_limit=15, adaptive=True):
    a = source.index("    case PointPhase::ReleaseCoarse:")
    b = source.index("    case PointPhase::ApproachFine:", a)
    source = source[:a] + """    case PointPhase::ReleaseCoarse:
        progress = release(1, digits);
        if (progress == ProbeProgress::Done) {
            pointPhase_ = PointPhase::Baseline;
        }
        return progress;
""" + source[b:]
    a = source.index("ProbeProgress ScanProbe::release(")
    b = source.index("ProbeProgress ScanProbe::retreat()", a)
    original = source[a:b]
    bounds = original[original.index("    const long currentZ"):original.index("    // Check the historical")]
    release = """ProbeProgress ScanProbe::release(uint8_t divisor, short digits) {
    // Diagnostic state only, not a proposed permanent static allocation.
    static long previousZ, lastStrongEnd, lastStrongSpan, recentSlope;
    static short previousDigits;
    static bool strong, flat;
    const long z = Printer::zMotion.scanSteps();
    if (!releaseStarted_) {
        releaseStartZ_ = z;
        releaseStarted_ = true;
        previousZ = z;
        previousDigits = digits;
        strong = flat = false;
        lastStrongSpan = 0;
        recentSlope = 0;
    } else {
        const long dz = z - previousZ;
        const int32_t dd = int32_t(digits) - previousDigits;
        if (dz <= 0 || dd < -NEGATIVE_LIMIT)
            return travelLimit(ScanAbort::StepDeltaOutOfRange);
        if (dz == 1 && dd <= FLAT_THRESHOLD && strong) {
            if (flat) {
                if (lastStrongSpan != 1)
                    return travelLimit(ScanAbort::StepDeltaOutOfRange);
                measuredZ_ = lastStrongEnd;
                releaseStarted_ = false;
                return ProbeProgress::Done;
            }
            flat = true;
        } else {
            flat = false;
            if (dd > STRONG_THRESHOLD) {
                strong = true;
                lastStrongEnd = z;
                lastStrongSpan = dz;
                recentSlope = (dd + 12 + dz - 1) / dz;
            }
        }
        if (!strong && z - releaseStartZ_ >= 4)
            return travelLimit(ScanAbort::StepDeltaOutOfRange);
    }
    const int32_t load = int32_t(idleDigits_) - digits;
    STEP_SELECTION
    if (flat) step = 1;
""" + bounds + """    previousZ = z;
    previousDigits = digits;
    return moveZ(step) ? ProbeProgress::Pending : ProbeProgress::Failed;
}

"""
    selection = ("long step = RMath::max(1L, RMath::min(32L, long((load - 180) / (recentSlope ? recentSlope : 115))));"
                 if adaptive else "(void)recentSlope; long step = RMath::max(1L, RMath::min(16L, long((load - 300) / 160)));")
    release = (release.replace("NEGATIVE_LIMIT", str(negative_limit))
               .replace("FLAT_THRESHOLD", str(flat_threshold))
               .replace("STRONG_THRESHOLD", str(strong_threshold))
               .replace("STEP_SELECTION", selection))
    return source[:a] + release + source[b:]


def cases(exe, arguments):
    rows = []
    for args in arguments:
        raw = subprocess.check_output([str(exe), *map(str, args)], text=True, timeout=10)
        row = [int(x) for x in next(csv.reader([raw.strip()]))]
        if row[1] == 1:
            phase = args[6]/8 if len(args) == 9 else 0
            rows.append((abs(row[2]-phase),row[5]))
    return rows


def report(label, rows, attempted):
    print(label, attempted, len(rows), max((r[0] for r in rows), default=""),
          sum(r[0]>1 for r in rows), sum(r[0]>2 for r in rows),
          round(mean(r[1] for r in rows)) if rows else "", sep=",")


def main():
    source = probe_source()
    with TemporaryDirectory(prefix="rfx-plateau-") as directory:
        root = Path(directory)
        variants = [("reference",source), ("small",candidate(source,adaptive=False)),
                    ("adaptive",candidate(source))]
        variants += [(f"strong{strong}-flat{flat}",candidate(source,strong,flat,24))
                     for strong,flat in ((22,10),(24,10),(24,16),(24,20),(26,16),(26,20),(30,16))]
        print("scenario,attempted,accepted,max_abs_steps,over_one_step,over_two_steps,mean_accepted_ms")
        for name,fragment in variants:
            path=root/name
            path.mkdir()
            exe=build_fixture(path,fragment)
            if name in ("reference","small","adaptive"):
                for drift,mode in itertools.product((-20,-10,-5,-2,-1,0,1,2,5,10,20),(1,0)):
                    args=[(drift,slope,duration,mode,-1,clearance)
                          for slope,duration,clearance in itertools.product((32768,65536,98304,131072),(125,154,190),(256,512,1024,1280))]
                    report(f"{name}/drift{drift}/mode{mode}",cases(exe,args),len(args))
            if name == "adaptive":
                for noise,drift in itertools.product((0,5,10),(-5,-2,0,2,5)):
                    args=[(drift,slope,duration,1,-1,clearance,phase,noise,seed)
                          for slope,duration,clearance,phase,seed in itertools.product((32768,65536,131072),(125,190),(256,1024),(1,3,5,7),range(8))]
                    report(f"{name}/noise{noise}/drift{drift}",cases(exe,args),len(args))
            if name not in ("reference","small"):
                for noise in (5,10):
                    args=[(drift,slope,duration,1,-1,clearance,phase,noise,seed)
                          for drift,slope,duration,clearance,phase,seed in itertools.product((-5,-2,0,2,5),(32768,65536,131072),(125,190),(256,1024),(1,3,5,7),range(4))]
                    report(f"{name}/threshold-sweep/noise{noise}",cases(exe,args),len(args))


if __name__ == "__main__":
    main()
