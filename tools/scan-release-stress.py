#!/usr/bin/env python3
"""Challenge load-bounded release, including cases outside its proof model."""
import itertools
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory

comparison = runpy.run_path(str(Path(__file__).with_name("scan-release-comparison.py")))


def stress(exe, disturbance):
    accepted = wrong = faults = trials = 0
    worst = 0
    slopes = (32768, 65536, 131072)
    if disturbance == "soft":
        slopes = (16384,)
    if disturbance == "stiff":
        slopes = (147456,)
    for slope, drift, phase, seed in itertools.product(slopes, (-2, 0, 2), (1, 3, 5, 7), range(4)):
        args = (drift, slope, 125, 1, -1, 256, phase, 5, seed, disturbance)
        row, samples = comparison["replay"](exe, args)
        trials += 1
        faults += bool(row[3])
        if row[1] == 1:
            assert samples
            accepted += 1
            error = abs(row[2] - phase / 8)
            worst = max(worst, error)
            wrong += disturbance == "no-contact" or error > 1
    print(disturbance, trials, accepted, wrong, faults, worst if accepted else "-", sep=",")
    if disturbance in ("no-contact", "correlated", "jitter", "lost", "nominal"):
        assert not wrong
    if disturbance == "lost":
        assert not accepted and faults > 0
    if disturbance == "backlash":
        assert wrong > 0  # Reversal invalidates motor Z as a physical coordinate.


if __name__ == "__main__":
    with TemporaryDirectory(prefix="rfx-release-stress-") as directory:
        exe = comparison["build_policy"](Path(directory), True)
        print("disturbance,trials,accepted,wrong,aborted,max_error_steps")
        for disturbance in ("nominal", "no-contact", "correlated", "jitter", "lost", "jump",
                            "relax", "adhesion", "backlash", "soft", "stiff"):
            stress(exe, disturbance)
