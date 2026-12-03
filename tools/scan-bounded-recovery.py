#!/usr/bin/env python3
"""Compare bounded coarse retry search windows on actual ADC/ScanProbe paths.

Host-only: stop triggers, original fine measurement, safety admission and
ordinary retry budget are untouched. A previous stop is NOT a known height.
"""
import argparse
from collections import Counter
import itertools
import os
from pathlib import Path
import runpy
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
FIRMWARE = ROOT / "Repetier"
TESTS = ROOT / "tests"

# (coarse request cap, lookback before previous stop, extra depth after it)
# All distances are physical fixture steps at 1280 steps/mm.
SEARCHES = (
    (4, 80, 20),
    (8, 80, 20),
    (8, 80, 80),
    (16, 80, 80),
    (16, 160, 160),
    (16, 32768, 160),
    (32, 80, 160),
)


def replace_once(source, old, new):
    assert source.count(old) == 1, old
    return source.replace(old, new)


def build_fixture(path, source):
    source = replace_once(source, "static long retryFloor = 0, priorStop = 0;",
                          """static long retryFloor = 0, priorStop = 0;
static long searchCap = 0, searchLookback = 0, searchWindow = 0;""")
    source = replace_once(source,
        """        const long bound = currentZ > priorStop ? priorStop : retryFloor;
        dz = RMath::max(dz, bound - currentZ);""",
        """        long bound = currentZ > priorStop ? priorStop : retryFloor;
        if (searchCap) {
            const long zone = priorStop + searchLookback;
            if (currentZ > zone)
                bound = RMath::max(bound, zone);
            else
                dz = RMath::max(dz, -searchCap);
        }
        dz = RMath::max(dz, bound - currentZ);
        assert(dz < 0 && currentZ + dz >= retryFloor);
        if (searchCap && currentZ <= priorStop + searchLookback)
            assert(-dz <= searchCap);""")
    header = (TESTS / "scan-ambiguous-stop.h").read_text()
    header = replace_once(header, '    const auto origin = Printer::zMotion.position;',
        '''    if (policy == "envelope-search") {
        const auto cap = std::getenv("RFX_SEARCH_CAP");
        const auto lookback = std::getenv("RFX_SEARCH_LOOKBACK");
        const auto window = std::getenv("RFX_SEARCH_WINDOW");
        assert(cap && lookback && window);
        searchCap = std::strtol(cap, nullptr, 10);
        searchLookback = std::strtol(lookback, nullptr, 10);
        searchWindow = std::strtol(window, nullptr, 10);
        assert(searchCap > 0 && searchCap <= 75);
        assert(searchLookback >= 0 && searchLookback <= 32768);
        assert(searchWindow > 0 && searchWindow <= 160);
    }
    const auto origin = Printer::zMotion.position;''')
    header = replace_once(header, 'policy == "fine" || policy == "envelope-fine") &&',
                          'policy == "fine" || policy == "envelope-fine" || policy == "envelope-search") &&')
    header = replace_once(header,
        """            retryFloor += settings.slowApproachSteps;
        }
        supported = reachStop""",
        """            retryFloor += settings.slowApproachSteps;
        }
        if (policy == "envelope-search") {
            limitRetry = true;
            retryFloor = priorStop - searchWindow;
        }
        supported = reachStop""")
    # Keep the canonical fixture untouched. Only this executable uses the
    # injected search policy and the same original driver/probe sources.
    gauge = (FIRMWARE / "StrainGauge.cpp").read_text()
    (path / "gauge.inc").write_text(gauge[gauge.index("namespace {"):])
    (path / "probe.inc").write_text(source)
    (path / "scan-point-reuse.cpp").write_text((TESTS / "scan-point-reuse.cpp").read_text())
    (path / "scan-ambiguous-stop.h").write_text(header)
    exe = path / "recovery"
    subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2",
                    "-Wall", "-Wextra", "-Werror", "-I", str(path),
                    "-I", str(FIRMWARE), str(path / "scan-point-reuse.cpp"),
                    "-o", str(exe)], check=True)
    return exe


def build(joint, sim, path):
    plateau = sim["plateau"]
    original = plateau["build_fixture"]
    plateau["build_fixture"] = build_fixture
    try:
        return joint["build"](sim, path)
    finally:
        plateau["build_fixture"] = original


def search_trial(joint, sim, exe, args, policy, config):
    if config is not None:
        for key, value in zip(("CAP", "LOOKBACK", "WINDOW"), config):
            os.environ["RFX_SEARCH_" + key] = str(value)
    try:
        return joint["trial"](sim, exe, args, policy, True)
    finally:
        if config is not None:
            for key in ("CAP", "LOOKBACK", "WINDOW"):
                del os.environ["RFX_SEARCH_" + key]


def score(joint, sim, exe, cases, matrix, ambiguous_only):
    choices = [(p, None) for p in ("retry", "envelope-hold", "envelope-fine")]
    choices += [("envelope-search", x) for x in SEARCHES]
    counts = {choice: Counter() for choice in choices}
    for args in cases:
        ref, _, _ = joint["trial"](sim, exe, args, "stop", False)
        if ambiguous_only and ref.votes == 2:
            continue
        truth8 = -5120 + args[6]
        disturbance = args[9] if len(args) > 9 else ""
        free = disturbance in ("no-contact", "free-force-step", "free-force-pulse")
        nominal = disturbance in ("", "nominal", "correlated", "jitter")
        for choice, c in counts.items():
            policy, config = choice
            r, legs, clear = search_trial(joint, sim, exe, args, policy, config)
            assert (r.first, r.votes) == (ref.first, ref.votes), (args, choice)
            if config is not None and r.retry:
                assert r.last >= r.first - config[2], (args, choice, r)
            c["attempts"] += 1
            c["retries"] += r.retry
            c["supported"] += r.supported
            c["floor"] += bool(r.floor)
            c["faults"] += bool(r.fault)
            c["peak"] = max(c["peak"], r.peak_load)
            c["ms"] += r.total_ms
            c["adc"] += r.total_adc
            c["extra_steps"] += r.extra_travel
            if r.supported and r.cleared and not r.fault:
                assert clear is not None
                c["completed"] += 1
                c["old_bad2"] += free or abs(8*r.height-truth8)*1000 > 2*8*1280
                measured = joint["intervals"](legs)
                for method, tol in itertools.product(("joint", "repeat"), (1, 2, 5)):
                    value = joint["estimate"](measured[method], clear, tol)
                    if value is None:
                        continue
                    bad = free or abs(8*value-truth8)*1000 > tol*8*1280
                    if nominal:
                        assert not bad, (args, choice, method, tol, value)
                    c[method, tol] += 1
                    c[method, tol, "bad"] += bad
            if disturbance == "lost":
                assert not (r.supported and r.cleared and not r.fault)
    for (policy, config), c in counts.items():
        n = max(1, c["attempts"])
        label = policy if config is None else "search-%d-%d-%d" % config
        print(matrix, label, c["attempts"], c["retries"], c["supported"],
              c["completed"], c["old_bad2"], c["floor"], c["faults"], c["peak"],
              round(c["ms"]/n), round(c["adc"]/n,2), round(c["extra_steps"]/n,2),
              *(v for method,tol in itertools.product(("joint","repeat"),(1,2,5))
                for v in (c[method,tol],c[method,tol,"bad"])), sep=",", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quick", action="store_true")
    args = parser.parse_args()
    joint = runpy.run_path(str(ROOT / "tools/scan-joint-contact.py"))
    sim = runpy.run_path(str(ROOT / "tools/scan-ambiguous-stop.py"))
    with TemporaryDirectory(prefix="rfx-bounded-retry-") as directory:
        exe = build(joint, sim, Path(directory))
        print("matrix,policy,attempts,retries,supported,completed,old_bad2,floor,faults,"
              "peak_digits,mean_ms,mean_adc,mean_extra_z_steps,"
              "joint1,joint1_bad,joint2,joint2_bad,joint5,joint5_bad,"
              "repeat1,repeat1_bad,repeat2,repeat2_bad,repeat5,repeat5_bad")
        for matrix in ("grazing", "matched"):
            for noise in (5,10):
                cases = sim["cases"](matrix, noise)
                if args.quick:
                    cases = itertools.islice(cases, 48)
                score(joint, sim, exe, cases, f"{matrix}-{noise}", True)
        for disturbance in ("no-contact", "free-force-step", "free-force-pulse",
                            "correlated", "jitter", "relax", "backlash", "adhesion", "lost"):
            cases = ((drift, slope, 125, 1, -1, 292, phase, 10, seed, disturbance)
                     for drift,slope,phase,seed in itertools.product((-5,0,5),
                              (32768,131072),(1,3,5,7),range(4)))
            if args.quick:
                cases = itertools.islice(cases, 8)
            score(joint, sim, exe, cases, disturbance, False)


if __name__ == "__main__":
    main()
