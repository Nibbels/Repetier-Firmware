#!/usr/bin/env python3
"""Replay stationary confirmation of ambiguous HBS stops using actual ADC timing."""
import itertools
from pathlib import Path
import runpy
import subprocess
from tempfile import TemporaryDirectory

comparison = runpy.run_path(str(Path(__file__).with_name("scan-release-comparison.py")))
plateau = comparison["plateau"]

OBSERVER = r"""
#define RFX_AMBIGUOUS_STOP_REPLAY
struct StopObservation {
    uint32_t previousStart = 0;
    long previousZ = 0;
    int previousDigits = 0, idle = 0, votes = 0;
    bool previous = false, settled = false;
    bool support(int digits) const {
        return previous && previousZ > Printer::zMotion.position &&
            (previousDigits - digits) * 1000L > 22000L + 5L * uint32_t(HAL::now - previousStart);
    }
} observation;
"""


def build(path):
    source = plateau["probe_source"]()
    approach = "        progress = approach(false, digits);"
    release = "        progress = release(1, digits);"
    assert source.count(approach) == source.count(release) == 1
    source = source.replace(approach, """
        {
            const long z = Printer::zMotion.position;
            StrainGauge::Sample reading{};
            assert(Printer::strainGauge.latest(now, reading) == StrainGauge::Availability::Ready);
            assert(Printer::strainGauge.correctedDigits(reading) == digits);
            progress = approach(false, digits);
            if (progress == ProbeProgress::Done) {
                observation.idle = idleDigits_;
                observation.votes = observation.support(digits);
            } else if (Printer::zMotion.position < z) {
                observation.previous = true;
                observation.previousZ = z;
                observation.previousDigits = digits;
                observation.previousStart = reading.startedAtMs;
            }
        }""")
    source = source.replace(release, """
        observation.votes += observation.support(digits);
        observation.settled = true;
        return ProbeProgress::Pending;""")
    # The observer terminates before the release move; remove the now
    # unreachable remainder of this case, retaining later switch cases.
    a = source.index("        return ProbeProgress::Pending;", source.index("observation.settled = true;"))
    b = source.index("    case PointPhase::ApproachFine:", a)
    source = source[:a] + "        return ProbeProgress::Pending;\n" + source[b:]
    return plateau["build_fixture"](path, OBSERVER + source)


def cases(matrix, noise):
    if matrix == "matched":
        yield from comparison["cases"](noise)
    else:
        for drift, slope, clearance, phase, seed in itertools.product(
                (-5, 0, 5), (32768, 65536, 131072), (290, 291, 292, 293), (1, 3, 5, 7), range(4)):
            yield (drift, slope, 125, 1, -1, clearance, phase, noise, seed)


def trial(exe, args):
    raw = subprocess.check_output([exe, *map(str, args)], text=True, timeout=10)
    return tuple(map(int, raw.strip().split(",")))


def summarize(exe, matrix, noise):
    ambiguous = confirmed = free = shallow = shallow_ok = elapsed = reads = 0
    for args in cases(matrix, noise):
        reached, first, votes, supported, last, ms, adc, _, _, fault = trial(exe, args)
        assert reached and not fault and last == first
        if votes == 2:
            assert supported and not ms and not adc
            continue
        ambiguous += 1
        penetration = -640 + args[6] / 8 - last
        confirmed += supported
        free += penetration <= 0
        assert not supported or penetration > 0
        shallow += 0 < penetration <= 1
        shallow_ok += supported and 0 < penetration <= 1
        elapsed += ms
        reads += adc
    print(matrix, noise, ambiguous, free, confirmed, shallow, shallow_ok,
          round(elapsed / ambiguous) if ambiguous else 0,
          round(reads / ambiguous, 2) if ambiguous else 0, sep=",", flush=True)


if __name__ == "__main__":
    with TemporaryDirectory(prefix="rfx-ambiguity-") as directory:
        exe = build(Path(directory))
        print("matrix,noise,ambiguous,free,confirmed,shallow,shallow_ok,mean_extra_ms,mean_extra_adc")
        for matrix, noise in itertools.product(("matched", "grazing"), (0, 5, 10)):
            summarize(exe, matrix, noise)
