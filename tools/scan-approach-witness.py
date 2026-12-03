#!/usr/bin/env python3
"""Score the two already-acquired coarse-stop samples, without changing motion."""
import itertools
from pathlib import Path
import runpy
import subprocess
from tempfile import TemporaryDirectory

comparison = runpy.run_path(str(Path(__file__).with_name("scan-release-comparison.py")))
plateau = comparison["plateau"]


def build(path):
    source = plateau["candidate"](plateau["probe_source"]())
    start = '    case PointPhase::ApproachCoarse:\n        progress = approach(false, digits);'
    end = '    case PointPhase::ReleaseCoarse:\n        progress = release(1, digits);'
    assert source.count(start) == source.count(end) == 1
    log = r"""
        std::fprintf(stderr, "%c,%ld,%d,%d,%u,%u\n", TAG, Printer::zMotion.scanSteps(),
                     int(digits), int(idleDigits_), unsigned(acceptedAt - driftStartedAt),
                     unsigned(now - driftStartedAt));
"""
    source = source.replace(start, start.replace('        progress', log.replace("TAG", "'A'") + '        progress'))
    source = source.replace(end, end.replace('        progress', log.replace("TAG", "'R'") + '        progress'))
    return plateau["build_fixture"](path, source)


def score(exe, noise, grazing=False):
    # For each rule count supported loaded stops and supported still-free stops.
    totals = [0, 0]
    shallow = shallow_supported = 0
    supported = [[0, 0] for _ in range(2)]
    cases = comparison["cases"](noise)
    if grazing:
        cases = ((drift, slope, 125, 1, -1, clearance, phase, noise, seed)
                 for drift, slope, clearance, phase, seed in itertools.product(
                     (-5, 0, 5), (32768, 65536, 131072), (290, 291, 292, 293), (1, 3, 5, 7), range(4)))
    for args in cases:
        run = subprocess.run([exe, *map(str, args)], capture_output=True, check=True, text=True, timeout=10)
        approach = []
        for line in run.stderr.splitlines():
            tag, *values = line.split(",")
            reading = tuple(map(int, values))
            if tag == "A":
                approach.append(reading)
            else:
                break
        else:
            raise AssertionError("matrix expects a coarse stop and a settled read")
        stop, settled = approach[-1], reading
        assert stop[0] == settled[0] and settled[3] > stop[3]
        free = int(stop[0] >= -640 + args[6] / 8)
        totals[free] += 1
        signed = min(stop[2] - stop[1], settled[2] - settled[1]) > 10
        witness = False
        if len(approach) > 1:
            previous = approach[-2]
            assert previous[0] > stop[0]
            witness = all(previous[1] - current[1] > 22 + 0.005 * (current[4] - previous[3])
                          for current in (stop, settled))
        penetration = -640 + args[6] / 8 - stop[0]
        if 0 < penetration <= 1:
            shallow += 1
            shallow_supported += int(witness)
        for index, verdict in enumerate((signed, witness)):
            supported[index][free] += int(verdict)
    assert not supported[1][1]
    print("grazing" if grazing else "matched", noise, *totals, *supported[0], *supported[1], shallow, shallow_supported, sep=",", flush=True)


if __name__ == "__main__":
    with TemporaryDirectory(prefix="rfx-approach-") as directory:
        exe = build(Path(directory))
        print("matrix,noise,loaded,free,signed_loaded,signed_free,paired_loaded,paired_free,shallow,shallow_supported")
        for noise in (0, 5, 10):
            score(exe, noise)
            score(exe, noise, grazing=True)
