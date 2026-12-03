#!/usr/bin/env python3
"""Retrospective two-sided evidence at existing clearance, without a new descent."""
from collections import Counter
import itertools
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory

sim = runpy.run_path(str(Path(__file__).with_name("scan-ambiguous-stop.py")))


def score(exe, name, noise, cases):
    c = Counter()
    for args in cases:
        r = sim["trial"](exe, args, "reversible")
        free = args[-1] in ("no-contact", "free-force-step", "free-force-pulse") or r.first >= -640 + args[6]/8
        c["all"] += 1
        c["initial"] += r.votes == 2
        if r.supported:
            assert r.cleared and not r.retry
            c["after"] += 1
            c["new"] += r.votes < 2
            c["false"] += free
        c["lost"] += r.votes == 2 and not r.supported
    if name != "free-force-pulse":
        assert not c["false"]
    else:
        assert c["false"] > 0
    print(name, noise, *(c[k] for k in ("all", "initial", "after", "new", "lost", "false")), sep=",", flush=True)


if __name__ == "__main__":
    with TemporaryDirectory(prefix="rfx-unload-witness-") as directory:
        exe = sim["build"](Path(directory))
        print("matrix,noise,trials,original_supported,retrospective_supported,new,lost,false")
        for matrix, noise in itertools.product(("matched", "grazing"), (0, 5, 10)):
            score(exe, matrix, noise, sim["cases"](matrix, noise))
        for mode in ("no-contact", "free-force-step", "free-force-pulse"):
            cases = ((d, 32768, 125, 1, -1, 292, p, 10, s, mode)
                     for d, p, s in itertools.product((-5, 0, 5), (1, 3, 5, 7), range(4)))
            score(exe, mode, 10, cases)
