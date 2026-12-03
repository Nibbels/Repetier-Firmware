#!/usr/bin/env python3
"""Host-only shadow height inference on the ambiguous-stop point replay."""
import argparse
from collections import Counter
import itertools
import os
from pathlib import Path
import runpy
import subprocess
from tempfile import TemporaryDirectory

# Exact rational units: 102400 ticks per Z step, 1280 steps/mm.
# Difference envelope: 22 + 0.005 * dt_ms digits; stiffness 25.6..102.4.
SCALE = 102400
STEPS_MM = 1280
UNBOUNDED = (None, None)
TOLERANCES = ("step", 1, 2, 5)
METHODS = ("coarse", "approach", "release", "joint", "both", "hull", "repeat", "repeat_both", "play1", "play3")


def intersect(a, b):
    if a is None or b is None:
        return None
    lo = max((x for x in (a[0], b[0]) if x is not None), default=None)
    hi = min((x for x in (a[1], b[1]) if x is not None), default=None)
    return None if lo is not None and hi is not None and lo > hi else (lo, hi)


def finite(a):
    return a is not None and None not in a


def hull(a, b):
    return (min(a[0], b[0]), max(a[1], b[1])) if finite(a) and finite(b) else None


def bounds(samples):
    result = UNBOUNDED
    for a, b in itertools.combinations(samples, 2):
        low, high = sorted((a, b), key=lambda s: s[0])
        zl, ql, sl, el = low
        zh, qh, sh, eh = high
        assert sl <= el and sh <= eh
        travel = (zh - zl) * SCALE
        envelope = 22000 + 5 * (max(el, eh) - min(sl, sh))
        delta = 1000 * (qh - ql)
        minimum = max(0, delta - envelope)
        maximum = min(travel, 4 * (delta + envelope))
        if minimum > maximum:
            return None
        result = intersect(result, (zl * SCALE + minimum if minimum > 0 else None,
                                    zl * SCALE + maximum if maximum < travel else None))
        if result is None:
            break
    return result


def loaded(interval):
    return interval is not None and interval[0] is not None


def widen(interval, steps):
    if interval is None:
        return None
    lo, hi = interval
    pad = steps * SCALE
    return (lo - pad if lo is not None else None, hi + pad if hi is not None else None)


def intervals(legs):
    c_in, c_out, f_in, f_out = map(bounds, legs)
    loading = intersect(c_in, f_in)
    unloading = intersect(c_out, f_out)
    joint = intersect(loading, unloading)
    two_directions = loaded(loading) and loaded(unloading)
    both = joint if two_directions else None
    coarse_witness = loaded(c_in) or loaded(c_out)
    repeat = both if coarse_witness and (loaded(f_in) or loaded(f_out)) else None
    repeat_both = both if coarse_witness and loaded(f_in) and loaded(f_out) else None
    return dict(coarse=c_in, approach=loading, release=unloading, joint=joint,
                both=both, hull=hull(loading, unloading), repeat=repeat, repeat_both=repeat_both,
                play1=intersect(loading, widen(unloading, 1)) if two_directions else None,
                play3=intersect(loading, widen(unloading, 3)) if two_directions else None)


def estimate(interval, clear_z, tolerance):
    if not finite(interval) or clear_z is None:
        return None
    lo, hi = interval
    if clear_z * SCALE <= hi:
        return None
    height = (lo + hi + SCALE) // (2 * SCALE)
    radius = max(height * SCALE - lo, hi - height * SCALE)
    limit = SCALE if tolerance == "step" else tolerance * STEPS_MM * SCALE // 1000
    return height if radius <= limit else None


def contains(interval, truth8):
    if interval is None:
        return False
    lo, hi = interval
    truth = truth8 * (SCALE // 8)
    return (lo is None or lo <= truth) and (hi is None or truth <= hi)


def self_test():
    def leg(zs, h, k):
        return [(z, -round(max(0, h-z)*k), i*150, i*150+125) for i, z in enumerate(zs)]
    for phase in (1, 3, 5, 7):
        for k1, k2 in itertools.product((25.6, 51.2, 102.4), repeat=2):
            h = -640 + phase/8
            a = leg(range(-635, -648, -1), h, k1)
            b = leg(range(-647, -634), h, k2)
            values = intervals([a, b, [], []])
            assert values["repeat"] is None and values["repeat_both"] is None
            for name, i in values.items():
                if name in ("repeat", "repeat_both"):
                    continue
                assert contains(i, -5120+phase)
                for tol in TOLERANCES:
                    v = estimate(i, -630, tol)
                    if v is not None:
                        err = abs(v-h)
                        assert err <= (1 if tol == "step" else tol*STEPS_MM/1000)
    free = [(z, (-1)**i * 10, i*150, i*150+125) for i, z in enumerate(range(8))]
    assert bounds(free)[0] is None
    a = leg(range(-635, -648, -1), -640, 102.4)
    b = leg(range(-647, -630), -637, 102.4)
    i = intervals([a, b, [], []])
    assert i["joint"] is None and finite(i["hull"])
    assert contains(i["play3"], -5120)
    assert estimate(i["hull"], -630, 1) is None
    assert bounds([(0, 0, 0, 125), (0, 50, 150, 275)]) is None
    assert estimate((0, SCALE), 1, 1) is None  # not strictly above U
    print("Exact interval self-tests passed", flush=True)


def instrument(source):
    def replace(old, new):
        nonlocal source
        assert source.count(old) == 1, old
        source = source.replace(old, new)
    observer = r'''static uint32_t jointSampleStart;
static void jointRecord(int leg, int digits) {
    std::fprintf(stderr, "S,%d,%ld,%d,%u,%u\n", leg,
        Printer::zMotion.scanSteps(), digits,
        unsigned(jointSampleStart - driftStartedAt), unsigned(HAL::now - driftStartedAt));
}
'''
    replace("namespace Calibration {", observer + "namespace Calibration {")
    replace("    idleDigits_ = baseline;", '    std::fputs("R\\n", stderr);\n    idleDigits_ = baseline;')
    replace("    if (firstApproach && now - phaseStartedAt_ <= 20 &&",
            "    bool jointShortcut = false;\n    if (firstApproach && now - phaseStartedAt_ <= 20 &&")
    replace("        digits = gauge.correctedDigits(sample);", "        digits = gauge.correctedDigits(sample);\n        jointShortcut = true;")
    replace("    ProbeProgress progress;\n    switch (pointPhase_)",
            "    jointSampleStart = jointShortcut ? sample.startedAtMs : acceptedAt;\n    ProbeProgress progress;\n    switch (pointPhase_)")
    replace("ProbeProgress ScanProbe::approach(bool fine, short digits) {",
            "ProbeProgress ScanProbe::approach(bool fine, short digits) {\n    jointRecord(fine ? 2 : 0, digits);")
    replace("ProbeProgress ScanProbe::release(uint8_t divisor, short digits) {",
            "ProbeProgress ScanProbe::release(uint8_t divisor, short digits) {\n    jointRecord(divisor == 1 ? 1 : 3, digits);")
    replace("        retreatPhase_ = RetreatPhase::Idle;\n        if (result == PressureResult::Stable)\n            return ProbeProgress::Done;",
            '        retreatPhase_ = RetreatPhase::Idle;\n        if (result == PressureResult::Stable) {\n'
            '            std::fprintf(stderr, "C,%ld\\n", Printer::zMotion.scanSteps());\n'
            '            return ProbeProgress::Done;\n        }')
    return source


def build(sim, path):
    # Reuse the previous experiment's exact classification/retry code.
    plateau = sim["plateau"]
    original = plateau["probe_source"]
    plateau["probe_source"] = lambda: instrument(original())
    try:
        return sim["build"](path)
    finally:
        plateau["probe_source"] = original


def trial(sim, exe, args, policy, finish):
    run = subprocess.run([str(exe), *map(str, args)], text=True, timeout=10, check=False,
                         capture_output=True, env={**os.environ, "RFX_STOP_ACTION": policy,
                                                  "RFX_STOP_FINISH": str(int(finish))})
    if run.returncode:
        raise RuntimeError(f"fixture failed: {args}, {policy}, finish={finish}, rc={run.returncode}\n"
                           f"{run.stderr[-4000:]}\n{run.stdout[-1000:]}")
    r = sim["Result"](*map(int, run.stdout.strip().split(",")))
    legs, clear = [[], [], [], []], None
    for row in run.stderr.splitlines():
        tag, *parts = row.split(",")
        if tag == "R":
            legs, clear = [[], [], [], []], None  # never mix retry zeroes
        elif tag == "S":
            leg, z, q, start, end = map(int, parts)
            assert start <= end
            if legs[leg]:
                prev = legs[leg][-1]
                assert start >= prev[2] and (z-prev[0]) * (1 if leg % 2 else -1) >= 0
            legs[leg].append((z, q, start, end))
        elif tag == "C":
            assert clear is None
            clear = int(parts[0])
        else:
            raise AssertionError(row)
    return r, legs, clear


def score(sim, exe, cases, label, policies, ambiguous_only):
    totals = {p: Counter() for p in policies}
    detail = {p: Counter() for p in policies}
    for args in cases:
        ref = trial(sim, exe, args, "stop", False)[0]
        if ambiguous_only and ref.votes == 2:
            continue
        truth8 = -5120 + args[6]
        disturbance = args[9] if len(args) > 9 else ""
        nominal = disturbance in ("", "nominal", "correlated", "jitter")
        free = disturbance in ("no-contact", "free-force-step", "free-force-pulse")
        for policy in policies:
            r, legs, clear = trial(sim, exe, args, policy, True)
            assert (r.first, r.votes) == (ref.first, ref.votes)
            c, d = totals[policy], detail[policy]
            c["attempts"] += 1
            c["supported"] += r.supported
            c["ms"] += r.total_ms
            c["adc"] += r.total_adc
            c["peak"] = max(c["peak"], r.peak_load)
            if disturbance == "lost":
                assert not (r.supported and r.cleared and not r.fault), (args, r)
            if not (r.supported and r.cleared and not r.fault):
                continue
            assert clear is not None
            c["completed"] += 1
            measured = intervals(legs)
            if nominal:
                for name in ("coarse", "approach", "release", "joint"):
                    assert contains(measured[name], truth8), (args, name, measured[name], legs)
            c["disjoint"] += measured["joint"] is None
            for tol in TOLERANCES:
                for method, v in [("old", r.height)] + [(n, estimate(i, clear, tol)) for n, i in measured.items()]:
                    if v is None:
                        continue
                    error8 = abs(8*v-truth8)
                    bad = free or (error8 > 8 if tol == "step" else error8*1000 > tol*8*STEPS_MM)
                    if nominal and method != "old":
                        assert not bad, (args, method, tol, v)
                    d[method, tol, "accepted"] += 1
                    d[method, tol, "bad"] += bad
                    d[method, tol, "max8"] = max(d[method, tol, "max8"], error8)
    for policy, c in totals.items():
        print("summary", label, policy, c["attempts"], c["supported"], c["completed"], c["disjoint"],
              round(c["ms"]/max(1,c["attempts"])), round(c["adc"]/max(1,c["attempts"]), 2), c["peak"], sep=",", flush=True)
        d = detail[policy]
        for tol, method in itertools.product(TOLERANCES, ("old", *METHODS)):
            n = d[method,tol,"accepted"]
            print("height", label, policy, tol, method, n, d[method,tol,"bad"],
                  round(d[method,tol,"max8"]*1000/(8*STEPS_MM), 5) if n and label not in ("no-contact", "free-force-step", "free-force-pulse") else "-", sep=",", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true", help="only exact arithmetic checks")
    parser.add_argument("--quick", action="store_true", help="smoke subset of the case grid")
    args = parser.parse_args()
    self_test()
    if args.self_test:
        return
    sim = runpy.run_path(str(Path(__file__).with_name("scan-ambiguous-stop.py")))
    with TemporaryDirectory(prefix="rfx-joint-contact-") as directory:
        exe = build(sim, Path(directory))
        print("summary,matrix,policy,attempts,supported,completed,disjoint,mean_ms,mean_adc,peak_load")
        print("height,matrix,policy,tolerance,method,accepted,bad,max_error_um")
        policies = ("hold", "retry", "envelope-hold", "envelope-fine")
        for matrix in ("grazing", "matched"):
            cases = sim["cases"](matrix, 10)
            if args.quick:
                cases = itertools.islice(cases, 48)
            score(sim, exe, cases, matrix, policies, True)
        for disturbance in ("nominal", "no-contact", "free-force-step", "free-force-pulse", "correlated", "jitter", "relax", "backlash", "adhesion", "lost"):
            cases = ((drift, slope, 125, 1, -1, 292, phase, 10, seed, disturbance)
                     for drift, slope, phase, seed in itertools.product((-5,0,5), (32768,131072), (1,3,5,7), range(4)))
            if args.quick:
                cases = itertools.islice(cases, 8)
            score(sim, exe, cases, disturbance, ("retry", "envelope-hold"), False)


if __name__ == "__main__":
    main()
