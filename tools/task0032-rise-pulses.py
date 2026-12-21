"""Locate reverse E runs for the two high-occupancy method-3 counterexamples.

Pass the same production tree as task0032-rise-pairs.py first. Optionally
pass --candidate TREE to check the selected overlay against unmodified source.
--events reports every DIR change and pulse at its ideal compare time.
This is a deterministic ideal Timer1/Timer0 simulation, not an AVR measurement.
"""
import argparse
from collections import namedtuple
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

if not __debug__ or len(sys.argv) < 2:
    raise SystemExit('Pass the baseline checkout with Python assertions enabled')

spec = spec_from_file_location('pairs', Path(__file__).with_name('task0032-rise-pairs.py'))
pairs = module_from_spec(spec)
spec.loader.exec_module(pairs)

CASES = [('alternating', 8000, 2500, 150000, 20, 1),
         ('blocks', 4000, 2500, 150000, 20, 31)]
ORIGINAL = (0, 0, 0)
Edge = namedtuple('Edge', 'at delivered pending lead rate gain before after exitRate')
Arrival = namedtuple('Arrival', 'at x end before after entry')
Pulse = namedtuple('Pulse', 'at x sign delivered pending lead')


def instrument(body):
    key = '        assert(fireAdvanceCompare());'
    body = pairs.sub(body, key, key + r"""
        // serviceEUntil advances to the end of the interval before the
        // COMPA loop. Subtract both the whole ticks left and the final
        // prescaler remainder to recover the actual ideal compare time.
        const auto& out=Printer::extrusionOutput;
        const auto& tool=*Extruder::current;
        const auto at=elapsedCpu-64ULL*ticks-timer0Phase;
        assert(at%64==0 && uint8_t(at/64)==TCNT0 && F_CPU==16000000UL);
        std::printf("C %llu %u %d %d %d %d\n",at,xyPulseRise[X_AXIS],
            int(tool.stepperDirection),tool.deliveredSteps,int(out.pendingSteps()),int(out.leadSteps_));""")
    key = '#include "prime-timer-dispatch.inc"'
    return pairs.sub(body, key, r"""
    const auto* prior=PrintLine::queue.active();
    const unsigned depth=PrintLine::queue.count();
    const unsigned end=prior ? prior->stepProfile.vEnd : 0U;
""" + key + r"""
    const auto& out=Printer::extrusionOutput;
    const auto* active=PrintLine::queue.active();
    std::printf("T %llu %u %d %d %d %u %u %u %u %u\n",(unsigned long long)elapsedCpu,xyPulseRise[X_AXIS],
        Extruder::current->deliveredSteps,int(out.pendingSteps()),int(out.leadSteps_),
        unsigned(StepExecutor::queuedRate),active ? unsigned(active->stepProfile.advanceL) : 0U,
        depth,unsigned(PrintLine::queue.count()),end);""")


def replay(root, mode, candidate=False):
    jobs = [pairs.stimulus(case, m) for case in CASES
            for m in ((ORIGINAL,) if candidate else (ORIGINAL, mode))]
    with tempfile.TemporaryDirectory() as temp:
        tmp = Path(temp)
        (tmp/'research').symlink_to(root/'research')
        for folder in ('tests', 'Repetier'):
            (tmp/folder).mkdir()
            for src in (root/folder).iterdir():
                dst = tmp/folder/src.name
                if src.name == 'start-line-motion-case.inc':
                    dst.write_text(instrument(src.read_text()))
                elif src.name == 'MotionPlanner.cpp' and not candidate:
                    dst.write_text(pairs.planner(src.read_text()))
                else:
                    dst.symlink_to(src)
        body = pairs.fixture((root/'research/task0044-lookahead/trace_replay.inc').read_text())
        key = '        if (!Printer::queueGCodeCoordinates(&c)) ++omitted;'
        body = pairs.sub(body, key, '        const unsigned depth=ring.count();\n' + key)
        key = '        assert(calls==timer1Calls);'
        body = pairs.sub(body, key, key + r"""
        std::printf("A %llu %u %u %u %u %u %u\n",(unsigned long long)elapsedCpu, xyPulseRise[X_AXIS],
            i,ends[i+1],depth,unsigned(ring.count()),unsigned(ring.slot(slotBefore).stepProfile.vStart));
""")
        if candidate:
            # Only supply the fixture's test counters. No planner overlay.
            body = ('static unsigned divisorForTest,holdForTest,methodForTest,'
                    'deepForTest,limitedForTest,heldForTest,resetsForTest;\n' + body)
        (tmp/'trace_replay.inc').write_text(body)
        with patch.multiple(pairs.trace_replay, ROOT=tmp, HERE=tmp):
            output = pairs.trace_replay.replay((), schedules=jobs)
    records, rows = [], []
    for line in output.splitlines():
        if line.startswith(('T ', 'C ', 'A ')):
            records.append((line[0], *map(int, line.split()[1:])))
        elif line.startswith('rise '):
            rows.append((records, line.split()[1:]))
            records = []
    assert not records and len(rows) == len(jobs)
    return rows


def analyze(records, row, detail):
    arrivals, edges, pulses, directions = [], {}, [], []
    last = x = delivered = pending = lead = direction = since = 0
    base = []
    for kind, at, pos, *args in records:
        assert at >= last
        last = at
        if kind == 'A':
            i, *fields = args
            assert pos == x and i == len(arrivals)
            arrivals.append(Arrival(at, x, *fields))
        elif kind == 'C':
            sign, new, debt, pressure = args
            assert pos == x and lead == pressure and new+debt == delivered+pending
            if direction != sign:
                assert new == delivered and sign in (-1, 1)
                directions.append((at, x, sign, debt))
                if detail:
                    print('DIR', *directions[-1])
                direction = sign
                since = at
            if new != delivered:
                assert new-delivered == sign and at-since >= 40*64
                since = at
                pulses.append(Pulse(at, x, sign, new, debt, pressure))
                if detail:
                    print('STEP', *pulses[-1])
            delivered, pending = new, debt
        else:
            edge = Edge(at, *args)
            assert delivered == edge.delivered and pos-x in (0, 1)
            nominal = delivered + edge.pending - edge.lead
            assert 0 <= nominal-(delivered+pending-lead) <= pos-x
            if pos > x:
                edges[pos] = edge
                base.append(nominal)
            pending, lead, x = edge.pending, edge.lead, pos

    assert len(arrivals) == 256 and x == arrivals[-1].end == int(row[7])
    assert not pending and not lead and delivered == base[-1] == int(row[8])
    assert delivered == sum(p.sign for p in pulses)
    reverse = [p for p in pulses if p.sign < 0]
    assert len(reverse) == int(row[9])
    gaps = {i: edges[i+1].at-e.at for i, e in edges.items() if arrivals[0].end <= i < x}
    assert max(gaps.values()) == int(row[12])
    assert sum(not edges[i].after for i in gaps) == int(row[10])
    zeros = [i for i in gaps if not edges[i].rate]
    print('X', x, 'E', delivered, 'reverse', len(reverse), 'DIR writes', len(directions),
          'zero exits', zeros, 'worst gap after X', max(gaps, key=gaps.get), max(gaps.values()))
    print('reverse pulses (X, cycle)', [(p.x, p.at) for p in reverse])
    return base, arrivals, edges, gaps


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('baseline', type=Path)
    parser.add_argument('--method', type=int, default=3)
    parser.add_argument('--divisor', type=int, default=128, choices=(32, 64, 128, 256, 512, 1024))
    parser.add_argument('--candidate', type=Path)
    parser.add_argument('--events', action='store_true')
    args = parser.parse_args()
    assert args.baseline.resolve() == pairs.ROOT
    mode = (args.divisor, 0, args.method)
    runs = replay(pairs.ROOT, mode)
    if args.candidate:
        for i, (events, row) in enumerate(replay(args.candidate.resolve(), mode, True)):
            expected, summary = runs[2*i+1]
            assert events == expected and row[6:15] == summary[6:15]
        print('Candidate admissions, Timer1 and COMPA traces identical to overlay')
    for i, case in enumerate(CASES):
        results = []
        for j, choice in enumerate((ORIGINAL, mode)):
            events, row = runs[2*i+j]
            assert tuple(map(int, row[:3])) == choice
            print(case, choice)
            results.append(analyze(events, row, args.events))
        assert results[0][0] == results[1][0], 'base E changed along X'
        for point in ((5280, 5286, 5294, 5305) if not i else (3718, 4925, 4933, 6156)):
            for label, (_, commands, edges, gaps) in zip(('before', 'after'), results):
                print(label, 'X', point, edges[point], 'next gap', gaps[point])
                if point == 6156:
                    assert commands[224].end == point
                    print('G1 225', commands[225])


if __name__ == '__main__':
    main()
