"""Profile local, space-separated metric G1 files. No device I/O.

Use commanded XY chords and positive logical E before step rounding. Every
non-printing command splits a series, but comments and blank lines do not.
Model numbered Binary V2 with the fields actually present in each G1.
Nominal times exclude acceleration, pauses, background work and transport.
"""
import argparse
from collections import Counter
import json
import math
from pathlib import Path
import re
from typing import NamedTuple

LIMITS = (10, 25, 50, 100, 200)  # strict upper bounds in micrometres
WINDOWS = (8, 16, 24, 32, 40, 48)
BUDGET = 20_000
WORD = re.compile(r"([XYZEF])([+-]?)([0-9]+)(?:\.([0-9]+))?")


def fields(words):
    result = {}
    for word in words:
        match = WORD.fullmatch(word)
        if not match:
            raise ValueError(f"unsupported word {word!r}")
        axis, sign, whole, fraction = match.groups("")
        digits = 5 if axis in "EF" else 3
        fraction = fraction.rstrip("0")
        if axis in result or len(fraction) > digits:
            raise ValueError(f"duplicate or over-precise word {word!r}")
        result[axis] = int(sign + whole + fraction.ljust(digits, "0"))
    return result


class Move(NamedTuple):
    start: tuple  # XY in micrometres, E in 1e-5 mm
    end: tuple
    square: int   # XY length squared in micrometres squared
    feed: int     # 1e-5 mm/min
    line: int
    wire: int


def events(path):
    x = y = None
    e = feed = 0
    relative = relative_e = False
    with Path(path).open(encoding="latin1") as source:
        for line, text in enumerate(source, 1):
            words = text.partition(";")[0].upper().split()
            if not words:
                continue
            cmd, *args = words
            if cmd in ("G90", "G91"):
                relative = cmd == "G91"
            elif cmd in ("M82", "M83"):
                relative_e = cmd == "M83"
            elif cmd in ("T0", "T1"):
                # Tool changes split runs. The firmware shares one logical
                # E position, with resets specified explicitly by G92.
                pass
            elif cmd == "G28":
                axes = {word[0] for word in args} or set("XYZ")
                if "X" in axes:
                    x = None
                if "Y" in axes:
                    y = None
            elif cmd == "G92":
                data = fields(args)
                x, y = data.get("X", x), data.get("Y", y)
                e = data.get("E", e)
            elif cmd in ("G0", "G1"):
                data = fields(args)
                before = (x, y, e)
                feed = data.get("F", feed)
                if relative:
                    if x is not None:
                        x += data.get("X", 0)
                    if y is not None:
                        y += data.get("Y", 0)
                else:
                    x, y = data.get("X", x), data.get("Y", y)
                if "E" in data:
                    # Repetier GCodeModes::relativeE combines G91 and M83.
                    e = data["E"] + (e if relative or relative_e else 0)
                if cmd == "G0":
                    yield "other", None
                elif "X" not in data and "Y" not in data:
                    yield "no_xy", None
                elif None in (x, y, before[0], before[1]):
                    yield "unknown_xy", None
                else:
                    square = (x-before[0])**2 + (y-before[1])**2
                    if not square:
                        kind = "stationary_xy"
                    elif "E" not in data:
                        kind = "no_e"
                    elif e == before[2]:
                        kind = "zero_e"
                    elif e < before[2]:
                        kind = "retract"
                    else:
                        if feed <= 0:
                            raise ValueError(f"missing positive feed at line {line}")
                        kind = "print"
                    yield kind, Move(before, (x, y, e), square, feed, line, 10+4*len(data))
                continue
            elif cmd not in ("G4", "G21") and not cmd.startswith("M"):
                raise ValueError(f"unsupported command {cmd} at line {line}")
            yield "other", None


def blocks(path, counts):
    run = []
    for kind, move in events(path):
        if kind != "other":
            counts[kind] += 1
        if kind == "print":
            run.append(move)
        elif run:
            yield run
            run = []
    if run:
        yield run


def short_runs(block, microns):
    start = 0
    for i, move in enumerate(block):
        if move.square >= microns * microns:
            if i > start:
                yield block[start:i]
            start = i+1
    if start < len(block):
        yield block[start:]


def longest(path, microns):
    """First longest positive G1 run strictly below microns, in mm and mm/min."""
    runs = (run for block in blocks(path, Counter()) for run in short_runs(block, microns))
    result = []
    for move in max(runs, key=len, default=[]):
        x, y, e = move.start
        X, Y, E = move.end
        result.append((x/1000, y/1000, e/100000, X/1000, Y/1000, E/100000,
                       move.feed/100000, move.line))
    return result


def describe(index, run):
    mm = sum(math.sqrt(m.square) for m in run)/1000
    fil = (run[-1].end[2]-run[0].start[2])/100000
    return dict(file=index, lines=[run[0].line, run[-1].line], count=len(run),
                length_mm=mm, feed_mm_min=sorted({m.feed/100000 for m in run}),
                nominal_ms=sum(math.sqrt(m.square)*6_000_000/m.feed for m in run),
                filament_mm=fil, e_per_mm=fil/mm, wire_B=sum(m.wire for m in run))


def profile(path, index, durations=None):
    counts, totals, peaks = Counter(), Counter(), {}
    for limit in LIMITS:
        totals[f"lt_{limit}_um"] = totals[f"lt_{limit}_um_mm"] = 0

    def record(label, score, first, last):
        if label not in peaks or score > peaks[label]["value"]:
            peaks[label] = dict(value=score, file=index, lines=[first.line, last.line])

    for block in blocks(path, counts):
        # Time and byte prefixes for each uninterrupted print sequence.
        elapsed, wire = [0.0], [0]
        debt = start = 0
        for i, move in enumerate(block):
            mm = math.sqrt(move.square)/1000
            seconds = mm*6_000_000/move.feed
            if durations is not None:
                filament = (move.end[2]-move.start[2])/100000
                durations.append((filament/seconds, seconds))
            elapsed.append(elapsed[-1]+seconds)
            wire.append(wire[-1]+move.wire)
            totals["xy_mm"] += mm
            totals["nominal_s"] += seconds
            totals["wire_B"] += move.wire
            # Compare exactly, including single G1s right on a wire limit.
            demand = (move.wire*move.feed)**2
            totals["over_20k"] += int(demand > (6000*BUDGET)**2 * move.square)
            totals["over_25k"] += int(demand > (6000*25_000)**2 * move.square)
            record("max_feed_mm_min", move.feed/100000, move, move)
            if "min_um" not in peaks or math.sqrt(move.square) < peaks["min_um"]["value"]:
                peaks["min_um"] = dict(value=math.sqrt(move.square), file=index, lines=[move.line]*2)
            for width in WINDOWS:
                j = i+1-width
                if j >= 0:
                    rate = (wire[-1]-wire[j])/(elapsed[-1]-elapsed[j])
                    record(f"max_Bps_{width}", rate, block[j], move)
            # Largest positive prefix deficit over any contiguous subrange.
            debt += move.wire-BUDGET*seconds
            if debt > 0:
                record("max_deficit_B", debt, block[start], move)
            else:
                start, debt = i+1, 0
        for limit in LIMITS:
            for run in short_runs(block, limit):
                totals[f"lt_{limit}_um"] += len(run)
                totals[f"lt_{limit}_um_mm"] += sum(math.sqrt(m.square) for m in run)/1000
                label = f"longest_lt_{limit}_um"
                if label not in peaks or len(run) > peaks[label]["value"]:
                    peaks[label] = dict(value=len(run), **describe(index, run))
    return dict(g1=sum(counts.values()), g1_types=counts, print_totals=totals, print_extrema=peaks)


def summarize(reports):
    counts, totals, peaks = Counter(), Counter(), {}
    for report in reports:
        counts.update(report["g1_types"])
        totals.update(report["print_totals"])
        for label, item in report["print_extrema"].items():
            choose = min if label == "min_um" else max
            peaks[label] = choose(peaks.get(label, item), item, key=lambda x: x["value"])
    return dict(g1=sum(counts.values()), g1_types=counts, print_totals=totals, print_extrema=peaks)


def nominal_advance(durations):
    """Time-weighted XY deposition estimates before ramp and step quantization."""
    total = sum(dt for _, dt in durations)
    result = {}
    if total:
        ordered = sorted(durations)
        for percentile in (50, 95, 99, 100):
            elapsed = 0.0
            for speed, dt in ordered:
                elapsed += dt
                if elapsed >= total*percentile/100:
                    break
            result[percentile] = dict(filament_mm_s=speed, L20_mm=speed*0.02, L40_mm=speed*0.04)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", type=Path, nargs="+", help="Local G-code files, numbered from 1")
    args = parser.parse_args()
    durations = []
    reports = [profile(p, i, durations) for i, p in enumerate(args.paths, 1)]
    print(json.dumps(dict(budget_Bps=BUDGET, files=reports, total=summarize(reports),
                          time_percentiles=nominal_advance(durations)), indent=2))
