#!/usr/bin/env python3
"""Check which supported contacts survive real fine release, and challenge free-space evidence."""
from collections import Counter
import itertools
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory

sim = runpy.run_path(str(Path(__file__).with_name("scan-ambiguous-stop.py")))


def follow_through(exe, matrix):
    policies = ("hold", "retry", "envelope-hold", "envelope-fine")
    counts = {p: Counter() for p in policies}
    for args in sim["cases"](matrix, 10):
        first = sim["trial"](exe, args, "stop")
        if first.votes == 2:
            continue
        truth = -640 + args[6] / 8
        for policy, c in counts.items():
            r = sim["trial"](exe, args, policy, finish=True)
            assert (r.first, r.votes) == (first.first, first.votes)
            assert not r.supported or r.last < truth
            c["attempts"] += 1
            c["supported"] += r.supported
            c["elapsed"] += r.total_ms
            if r.supported and r.cleared:
                c["finished"] += 1
                error = abs(r.height - truth)
                c["bad_height"] += error > 1
                c["max_error"] = max(error, c["max_error"])
    for policy, c in counts.items():
        print(matrix, policy, c["attempts"], c["supported"], c["finished"], c["bad_height"],
              c["max_error"] if c["finished"] else "-", round(c["elapsed"]/c["attempts"]), sep=",", flush=True)


def challenges(exe):
    for disturbance in ("no-contact", "free-force-step", "confirmation-bus-fault", "correlated", "jitter"):
        n = supported = false_contact = faults = 0
        for drift, phase, seed in itertools.product((-5, 0, 5), (1, 3, 5, 7), range(4)):
            args = (drift, 32768, 125, 1, -1, 292, phase, 10, seed, disturbance)
            policy = "hold-retry" if disturbance == "confirmation-bus-fault" else "envelope-hold"
            r = sim["trial"](exe, args, policy)
            n += 1
            supported += r.supported
            if r.supported:
                false_contact += disturbance in ("no-contact", "free-force-step") or r.last >= -640 + phase/8
            faults += bool(r.fault)
            if r.fault:
                assert not r.retry and not r.supported and not r.cleared
            if disturbance != "free-force-step":
                assert not false_contact
        if disturbance == "free-force-step":
            assert false_contact > 0
        if disturbance == "confirmation-bus-fault":
            assert faults > 0
        print(disturbance, n, supported, false_contact, faults, sep=",", flush=True)


if __name__ == "__main__":
    with TemporaryDirectory(prefix="rfx-stop-outcomes-") as directory:
        exe = sim["build"](Path(directory))
        print("disturbance,trials,supported,false_contact,faults")
        challenges(exe)
        print("matrix,policy,ambiguous,supported,finished,over_one_step,max_error,mean_all_ms")
        for matrix in ("grazing", "matched"):
            follow_through(exe, matrix)
