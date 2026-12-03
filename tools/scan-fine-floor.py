#!/usr/bin/env python3
"""Investigate an early fine-approach retry boundary after a coarse stop.

Host-only, no extra motion. The prior stop is an anchor for a veto, not
proof of physical contact or clearance. The original controller remains
in charge of all sensor, force and travel checks.
"""
from collections import Counter
import itertools
import os
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
FLOORS = (None, 0, 5, 20, 40)


def build(joint, sim, path):
    plateau = sim["plateau"]
    original = plateau["build_fixture"]

    def inject(directory, source):
        anchor = "static long retryFloor = 0, priorStop = 0;"
        assert source.count(anchor) == 1
        source = source.replace(anchor, anchor + "\nstatic long fineAnchor = 0;")
        anchor = """    if (digits > contactMax_ || digits < contactMin_)
        return ProbeProgress::Done;"""
        assert source.count(anchor) == 1
        source = source.replace(anchor, """    if (digits > contactMax_ || digits < contactMin_) {
        if (!fine) fineAnchor = currentZ;
        return ProbeProgress::Done;
    }""")
        anchor = "    if (!moveZ(dz))"
        assert source.count(anchor) == 1
        source = source.replace(anchor, """    if (fine) {
        const char* cap = std::getenv("RFX_FINE_FLOOR");
        if (cap) {
            const long allowance = std::strtol(cap, nullptr, 10);
            assert(allowance >= 0 && allowance <= 40);
            const long floor = fineAnchor - allowance;
            if (currentZ <= floor) {
                // In this isolated fixture only, reuse the diagnostic flag
                // for an early fine retry (selected policies have no coarse
                // retry floor). The real retry/abort owner is unchanged.
                observation.floorWithoutTrigger = true;
                return travelLimit(ScanAbort::StepDeltaOutOfRange);
            }
            dz = RMath::max(dz, floor - currentZ);
            assert(dz < 0 && currentZ + dz >= floor);
        }
    }
""" + anchor)
        return original(directory, source)

    plateau["build_fixture"] = inject
    try:
        return joint["build"](sim, path)
    finally:
        plateau["build_fixture"] = original


def trial(joint, sim, exe, args, policy, cap):
    if cap is not None:
        os.environ["RFX_FINE_FLOOR"] = str(cap)
    try:
        return joint["trial"](sim, exe, args, policy, True)
    finally:
        if cap is not None:
            del os.environ["RFX_FINE_FLOOR"]


def score(joint, sim, exe, args_iter, label):
    choices = [(p, cap) for p in ("retry", "envelope-hold") for cap in FLOORS]
    counts = {choice: Counter() for choice in choices}
    for args in args_iter:
        truth8 = -5120 + args[6]
        disturbance = args[9] if len(args) > 9 else ""
        free = disturbance in ("no-contact", "free-force-step", "free-force-pulse")
        nominal = disturbance in ("", "correlated", "jitter")
        reference = {}
        for choice, c in counts.items():
            policy, cap = choice
            r, legs, clear = trial(joint, sim, exe, args, policy, cap)
            if cap is None:
                reference[policy] = r
                assert not r.floor
            old = reference[policy]
            assert (r.first, r.votes, r.supported, r.last, r.retry) == (
                    old.first, old.votes, old.supported, old.last, old.retry), (args, choice)
            c["attempts"] += 1
            c["supported"] += r.supported
            c["ms"] += r.total_ms
            c["adc"] += r.total_adc
            c["max_ms"] = max(c["max_ms"], r.total_ms)
            c["peak"] = max(c["peak"], r.peak_load)
            c["faults"] += bool(r.fault)
            c["gates"] += bool(r.floor)
            if legs[2]:
                depth = max(0, r.last - min(s[0] for s in legs[2]))
                c["max_depth"] = max(c["max_depth"], depth)
                if cap is not None:
                    assert depth <= cap, (args, choice, depth)
            if r.floor:
                assert cap is not None and r.supported and not r.cleared and clear is None
                assert legs[2][-1][0] <= r.last - cap
                c["old_completed_veto"] += old.cleared and not old.fault
                if old.cleared and not old.fault:
                    c["old_good2_veto"] += not free and abs(8*old.height-truth8)*1000 <= 2*8*1280
            if r.supported and r.cleared and not r.fault:
                assert clear is not None
                c["completed"] += 1
                c["old_bad2"] += free or abs(8*r.height-truth8)*1000 > 2*8*1280
                measured = joint["intervals"](legs)
                for method, tol in itertools.product(("joint","repeat"), (1,2,5)):
                    value = joint["estimate"](measured[method], clear, tol)
                    if value is None:
                        continue
                    bad = free or abs(8*value-truth8)*1000 > tol*8*1280
                    if nominal:
                        assert not bad, (args, choice, method, tol, value)
                    c[method,tol] += 1
                    c[method,tol,"bad"] += bad
            if disturbance == "lost":
                assert not (r.supported and r.cleared and not r.fault)
    for (policy, cap), c in counts.items():
        n = max(1,c["attempts"])
        print(label, policy, "none" if cap is None else cap, c["attempts"],
              c["supported"], c["completed"], c["old_bad2"], c["gates"],
              c["old_completed_veto"], c["old_good2_veto"], c["faults"],
              c["peak"], c["max_depth"], round(c["ms"]/n), c["max_ms"],
              round(c["adc"]/n,2),
              *(v for method,tol in itertools.product(("joint","repeat"),(1,2,5))
                for v in (c[method,tol],c[method,tol,"bad"])), sep=",", flush=True)


def main():
    joint = runpy.run_path(str(ROOT / "tools/scan-joint-contact.py"))
    sim = runpy.run_path(str(ROOT / "tools/scan-ambiguous-stop.py"))
    with TemporaryDirectory(prefix="rfx-fine-floor-") as directory:
        exe = build(joint,sim,Path(directory))
        print("matrix,policy,fine_allowance,attempts,supported,completed,old_bad2,"
              "gates,old_completed_veto,old_good2_veto,faults,peak_digits,max_fine_depth,"
              "mean_ms,max_ms,mean_adc,joint1,joint1_bad,joint2,joint2_bad,joint5,joint5_bad,"
              "repeat1,repeat1_bad,repeat2,repeat2_bad,repeat5,repeat5_bad")
        for matrix in ("grazing","matched"):
            for noise in (0,5,10):
                cases = sim["cases"](matrix,noise)
                if noise < 10:
                    cases = (a for a in cases if a[8] == 0)
                score(joint,sim,exe,cases,f"{matrix}-{noise}")
        for disturbance in ("no-contact","free-force-step","free-force-pulse","correlated",
                            "jitter","relax","backlash","adhesion","lost"):
            cases = ((drift,slope,125,1,-1,292,phase,10,seed,disturbance)
                     for drift,slope,phase,seed in itertools.product((-5,0,5),
                              (32768,131072),(1,3,5,7),range(4)))
            score(joint,sim,exe,cases,disturbance)


if __name__ == "__main__":
    main()
