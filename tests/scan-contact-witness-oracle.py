#!/usr/bin/env python3
"""Independent all-pairs oracle for the host-only contact witness.

Consumes only software-visible events. Geometry/force truth and scenario
parameters never enter the decision. Positive differences prove conditional
contact evidence, not a correct height. The analytic controls deliberately
retain free-space contact imitations outside the assumed disturbance bound.
"""
import argparse
from collections import Counter, namedtuple
from itertools import combinations
import json
import math
from pathlib import Path

MODULUS, HALF = 1 << 32, 1 << 31
Sample = namedtuple("Sample", "z raw digits sequence started read")
Observed = namedtuple("Observed", "sample start read")
MODES = {"observe": 0, "directional_both": 1, "directional_repeat_both": 2,
         "both": 1, "repeat_both": 2}


def identity(sample):
    return sample.sequence, sample.started, sample.read


def positive_pair(a, b):
    """Ordinary integer-time intervals: no C++ modular pair arithmetic."""
    if identity(a.sample) == identity(b.sample) or a.sample.z == b.sample.z:
        return False
    low, high = sorted((a, b), key=lambda x: x.sample.z)
    span = max(a.read, b.read) + 1 - min(a.start, b.start)
    return (0 < span < HALF and
            1000 * (high.sample.digits - low.sample.digits) > 22000 + 5 * span)


def permits(mode, mask):
    coarse_in, coarse_out, fine_in, fine_out = (bool(mask & (1 << i)) for i in range(4))
    if mode == 1:
        return (coarse_in or fine_in) and (coarse_out or fine_out)
    if mode == 2:
        return (coarse_in or coarse_out) and fine_in and fine_out
    return mode == 0


class Evidence:
    """Normalize clocks against use time, then evaluate all unordered pairs."""
    def __init__(self, began):
        self.began, self.valid, self.offset = began, True, None
        self.legs, self.seen, self.previous = [[], [], [], []], {}, None

    def observe(self, leg, sample, used):
        use = (used - self.began) % MODULUS
        start_age, read_age = ((used - t) % MODULUS for t in (sample.started, sample.read))
        if not (0 <= leg < 4 and use < HALF and read_age <= start_age < HALF):
            self.valid = False
            return
        current = Observed(sample, use - start_age, use - read_age)
        correction = sample.digits - sample.raw
        if self.offset is not None and correction != self.offset:
            self.valid = False
        self.offset = correction
        key = identity(sample)
        if key in self.seen and self.seen[key] != sample:
            self.valid = False
        self.seen[key] = sample
        if self.previous is not None:
            old_leg, old_use, old = self.previous
            if (leg < old_leg or use < old_use or
                    not 0 <= current.start - old.start < HALF or
                    not 0 <= current.read - old.read < HALF):
                self.valid = False
        if self.legs[leg]:
            previous_z = self.legs[leg][-1].sample.z
            if (sample.z - previous_z) * (1 if leg % 2 else -1) < 0:
                self.valid = False
        self.legs[leg].append(current)
        self.previous = leg, use, current

    def mask(self):
        if not self.valid:
            return 0
        return sum(1 << leg for leg, samples in enumerate(self.legs)
                   if any(positive_pair(a, b) for a, b in combinations(samples, 2)))


def verify_observations(path, expected_mode=None):
    """Check every C++ W event against an independent reconstruction.

    Passive files have no W events and still receive offline decisions.
    A/S matching also checks that non-shortcut inputs were really accepted.
    D/T/P order checks the completed-measurement/retreat publication boundary.
    """
    if isinstance(expected_mode, str):
        expected_mode = MODES[expected_mode]
    totals, masks, modes = Counter(), Counter(), set()
    for line in Path(path).open():
        row = json.loads(line)
        label = row.get("trial", row.get("control", "unnamed trial"))
        row_mode = MODES.get(row.get("mode"), expected_mode)
        totals["trials"] += 1
        accepted, evidence = {}, None
        attempt = measured = retreated = pending = last_decision = None
        row_publications = row_decisions = 0
        fault_armed, injected_retries = False, []
        for event in row["events"]:
            kind, *v = event
            totals["events_" + kind] += 1
            if kind == "A":
                _, sequence, start, read, at, z, raw, digits = v
                accepted[sequence, start, read] = (at, z, raw, digits)
            elif kind == "B":
                attempt, _, now, *_ = v
                evidence = Evidence(now)
                measured = retreated = pending = last_decision = None
            elif kind == "R":
                evidence = None
                measured = retreated = pending = last_decision = None
            elif kind == "S":
                epoch, leg, sequence, start, read, used, z, raw, digits, at, shortcut = v
                assert evidence is not None and epoch == attempt, (label, event)
                assert (used - at) % MODULUS < HALF
                if not shortcut:
                    assert accepted.get((sequence, start, read)) == (at, z, raw, digits), event
                evidence.observe(leg, Sample(z, raw, digits, sequence, start, read), used)
            elif kind == "D":
                epoch, _, z = v
                assert evidence is not None and epoch == attempt
                measured, retreated = (epoch, z), None
            elif kind == "T":
                epoch, _, _ = v
                assert measured is not None and measured[0] == epoch == attempt
                retreated = epoch
            elif kind == "P":
                epoch, now, _, _, z, _ = v
                assert measured == (epoch, z) and retreated == epoch == attempt
                assert evidence is not None
                mask = evidence.mask()
                pending = epoch, now, mask, evidence.valid
                row_publications += 1
                masks[mask] += 1
                totals["offline_both"] += evidence.valid and permits(1, mask)
                totals["offline_repeat_both"] += evidence.valid and permits(2, mask)
                totals["invalid_epochs_at_publication"] += not evidence.valid
            elif kind == "W":
                epoch, now, mode, mask, allow, valid = v
                assert mode in (1, 2) and (expected_mode is None or mode == expected_mode)
                assert pending == (epoch, now, mask, bool(valid)), (label, pending, event)
                assert bool(allow) == (bool(valid) and permits(mode, mask)), event
                modes.add(mode)
                totals["cpp_allowed"] += bool(allow)
                totals["cpp_vetoed"] += not allow
                row_decisions += 1
                last_decision = epoch, now, bool(allow)
                pending = None
            elif kind == "F":
                epoch, _, control = v
                assert epoch == attempt and 1 <= control <= 5
                assert measured is not None and measured[0] == epoch
                fault_armed = True
            elif kind == "I":
                epoch, now, control, retries = v
                assert control in (6, 7)
                if row_mode == 0:
                    assert pending is not None and pending[:2] == (epoch, now)
                else:
                    assert last_decision == (epoch, now, True)
                # This is a separate harness veto, not a C++ rule decision.
                totals["injected_vetoes"] += 1
                injected_retries.append(retries)
            elif kind == "M" and fault_armed:
                assert v[-1] > 0, (label, "descent after injected terminal fault", event)
            elif kind not in ("M", "H"):
                raise AssertionError(("unknown observer event", event))
        if expected_mode in (1, 2) or row_decisions:
            assert row_decisions == row_publications, (label, row_decisions, row_publications)
        if expected_mode == 0:
            assert not row_decisions
        if fault_armed:
            assert row_publications == row_decisions == 0
        if row.get("control") == "veto-once":
            assert len(injected_retries) == 1
        elif row.get("control") == "veto-persistent":
            assert injected_retries and injected_retries == list(range(injected_retries[0], -1, -1))
        totals["prepublications"] += row_publications
        totals["cpp_decisions"] += row_decisions
    return dict(totals, leg_masks=dict(sorted(masks.items())), modes=sorted(modes))


def wave_bound_check():
    """Analytic extremum, not a sampled parameter search.

    Across any support span h, the continuous 12/1700 sinusoid (also its
    continuous zero-before-onset extension) has oscillation at most
    24*sin(pi*min(h,850)/1700). Positive aperture averages cannot enlarge
    that range. Include two digits of quantization allowance conservatively.
    h already includes the upper read-time millisecond edge.
    """
    amplitude, period, drift = 12.0, 1700.0, 0.005
    angle = math.acos(drift * period / (2 * amplitude * math.pi))
    span = period * angle / math.pi
    chord = 2 * amplitude * math.sin(angle)
    slack = 22 + drift * span - chord - 2
    assert 0 < span < period / 2 and slack > 0.09
    assert 22 + drift * period / 2 >= 2 * amplitude + 2
    return dict(span_ms=span, minimum_slack_digits=slack,
                assumptions="Only the specified continuous 12-digit/1700-ms wave; not hardware bounds")


def self_test():
    # Exact threshold, polarity, ADC identity, rollover and invalid metadata.
    def sample(z, q, seq, start, read, raw=None):
        return Sample(z, q if raw is None else raw, q, seq, start % MODULUS, read % MODULUS)

    def release(low_q=475, shift=0):
        e = Evidence(shift % MODULUS)
        e.observe(1, sample(-10, low_q, 1, shift, shift + 125), (shift + 125) % MODULUS)
        e.observe(1, sample(-5, 500, 2, shift + 274, shift + 399), (shift + 399) % MODULUS)
        return e

    assert release().valid and release().mask() == 2
    assert release(476).mask() == 0  # 24 == 22 + .005 * (399+1), strict inequality
    assert release(525).mask() == 0  # tensile change has the wrong direction
    assert release(475, MODULUS - 128).mask() == 2
    e = Evidence(129)  # initial shortcut uses a completed pre-baseline sample
    e.observe(0, sample(100, 500, 1, 0, 125), 129)
    e.observe(0, sample(95, 450, 2, 150, 275), 275)
    assert e.valid and e.mask() == 1
    e = release()
    e.observe(1, sample(-4, 500, 2, 274, 399), 399)
    assert not e.valid and e.mask() == 0  # same ADC conversion at two positions
    e = release()
    e.observe(1, sample(-5, 501, 2, 274, 399), 399)
    assert not e.valid  # same identity with changed raw/corrected payload
    e = release()
    e.observe(1, sample(-4, 501, 3, 400, 525, raw=500), 525)
    assert not e.valid and e.mask() == 0  # correction/zero epoch changed
    e = release()
    e.observe(0, sample(-4, 500, 3, 400, 525), 525)
    assert not e.valid  # backwards leg
    e = release()
    e.observe(1, sample(-6, 500, 3, 400, 525), 525)
    assert not e.valid  # backwards commanded Z
    e = release()
    e.observe(1, sample(-4, 500, 3, 200, 300), 525)
    assert not e.valid  # older acquisition reintroduced
    e = Evidence(0)
    e.observe(0, sample(0, 500, 1, 0, 125), 100)
    assert not e.valid  # read in the future
    e = Evidence(0)
    e.observe(0, sample(0, 500, 1, 0, HALF), HALF)
    assert not e.valid
    e = Evidence(0)
    e.observe(0, sample(100, 500, 1, -HALF + 1, -HALF + 126), 0)
    e.observe(0, sample(95, 450, 2, 1, 126), 126)
    assert not e.valid  # ambiguous half-range jump between acquisition stamps
    e = Evidence(0)
    e.observe(1, sample(-10, 475, 1, 0, 125), 125)
    e.observe(1, sample(-5, 500, 1, 274, 399), 399)
    assert e.mask() == 2  # sequence alone can wrap; complete identity differs
    assert Evidence(0).mask() == 0  # reset carries no contact evidence

    # Free-space, motion-correlated -50-digit offsets, deliberately outside
    # E(h). Both cases are analytic input controls, not physical plant runs.
    # A one-shot offset imitates only the coarse cycle; a repeatable offset
    # supplies the exact same observations as repeated real contacts.
    masks = []
    for repeated in (False, True):
        e = Evidence(0)
        readings = [sample(100, 500, 1, 0, 125), sample(95, 450, 2, 150, 275),
                    sample(95, 450, 3, 300, 425), sample(100, 500, 4, 450, 575),
                    sample(95, 450 if repeated else 500, 5, 600, 725),
                    sample(100, 500, 6, 750, 875)]
        for leg, indexes in enumerate(((0, 1), (2, 3), (3, 4), (4, 5))):
            for index in indexes:
                s = readings[index]
                e.observe(leg, s, s.read)
        assert e.valid
        masks.append(e.mask())
    assert masks == [3, 15]
    assert permits(1, masks[0]) and not permits(2, masks[0])
    assert permits(1, masks[1]) and permits(2, masks[1])
    return dict(wave=wave_bound_check(), free_offset_masks=masks,
                free_offset_hull_assumption_valid=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("observations", nargs="*", type=Path)
    parser.add_argument("--mode", choices=tuple(MODES))
    args = parser.parse_args()
    print(json.dumps(dict(self_test=self_test()), sort_keys=True))
    for path in args.observations:
        print(json.dumps(dict(file=str(path), result=verify_observations(path, args.mode)), sort_keys=True))


if __name__ == "__main__":
    main()
