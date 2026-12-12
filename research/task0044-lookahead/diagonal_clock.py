"""Timer0 resolution control for the isolated 5/6-step diagonal experiment.

Change the timestamp in the estimator only. Model immediate overflow service,
no AVR execution cost and no time spent between the two clock reads. No
firmware outputs. The original host timer, supply and motion replays are kept.
"""
import argparse
import csv
import os
from fractions import Fraction
from pathlib import Path
import sys
import tempfile

from diagonal_control import measure
from diagonal_projection import ROOT, prepare, replace
from diagonal_refill import timed_cases

POLICIES = ('stock', 'ms', 'window', 'filtered')
ARRIVALS = ('absolute', 'jitter', 'irregular', 'burst')


def instrument(root, policy, phase):
    prepare(root, 'fixed', gentle=True)
    planner = root / 'Repetier/MotionPlanner.cpp'
    if policy == 'stock':
        for name in ('MoveQueue.cpp', 'MoveQueue.h', 'StepExecutor.cpp', 'MotionPlanner.cpp'):
            path = root / 'Repetier' / name
            assert not path.is_symlink()
            path.write_bytes((ROOT / 'Repetier' / name).read_bytes())
    # Timer0 at 16 MHz / 64. One tick is 4 us. AvrClock.cpp updates
    # elapsedMs at 256 counts, adding 1 ms plus 3/125 ms carried.
    # This host adapter uses a wide reference solely to model that clock.
    text = planner.read_text()
    assert text.count('HAL::timeInMilliseconds()') == 2
    text = text.replace('HAL::timeInMilliseconds()', 'refillMs()')
    adapter = f"""uint64_t diagonalRefillTicks();
namespace {{
static uint64_t refillCounts() {{
    return (diagonalRefillTicks()+uint64_t(27000+{phase})*16)/64;
}}
static uint32_t refillMs() {{
    return uint32_t((refillCounts()/256)*128/125);
}}
struct ShortRun"""
    text = replace(text, 'namespace {\nstruct ShortRun', adapter)
    if policy in ('window', 'filtered'):
        text = replace(text, '    uint32_t last;', '    uint32_t last;\n    uint16_t start4us;\n    uint64_t referenceStart;')
        text = replace(text, '        supply.axis=motor;',
                       '        supply.axis=motor;\n        supply.referenceStart=refillCounts();\n        supply.start4us=uint16_t(refillCounts());')
        # Consecutive samples span at most eight gaps of <=8 reported ms.
        # With prompt overflows they are well inside the 262.144 ms modulus.
        # Keep the 4 ms and 8 ms decisions exactly on the same coarse clock.
        text = replace(text,
            '            uint16_t sample=supply.elapsed>=4 ? uint32_t(supply.steps)*1000/(128UL*supply.elapsed) : 0;',
            '''            const uint16_t now4us=uint16_t(refillCounts());
            const uint16_t dt=uint16_t(now4us-supply.start4us);
            // Host-only oracle guards against a full wrap inside one window.
            assert(refillCounts()-supply.referenceStart==dt);
            supply.referenceStart=refillCounts();
            supply.start4us=now4us;
            assert(supply.steps<=32768 && (supply.elapsed<4 || dt));
            // Q7 units / (128 * dt * 4 us). 32768 * 15625 fits uint32_t.
            uint32_t sample=supply.elapsed>=4 ? uint32_t(supply.steps)*15625/(uint32_t(dt)*8) : 0;
            if (supply.elapsed>=4)
                assert(sample==uint64_t(supply.steps)*1000000/(uint64_t(dt)*4*128));''')
    if policy == 'filtered':
        text = replace(text, 'int16_t(int16_t(sample)-int16_t(supply.rate))/4',
                       'int16_t(int16_t(sample)-int16_t(supply.rate))/8')
    planner.write_text(text)


def spread(row):
    lo, hi = int(row['xy8_min']), int(row['xy8_max'])
    assert 0 < lo <= hi
    return Fraction(hi-lo, hi+lo)


def compare(folder):
    keys = 'commands shape length offset L carry us pause net'.split()
    print('arrival n policy wider-than-stock more-reverses-than-stock narrower-than-ms wider-than-ms')
    for tag in (*ARRIVALS, 'phase256', 'phase512', 'phase768', 'prefix'):
        runs = {}
        for policy in POLICIES:
            with (folder / f'{tag}-{policy}.csv').open() as f:
                rows = list(csv.DictReader(f))
            assert len(rows) == (472 if tag == 'prefix' else 432)
            if tag == 'prefix':
                assert [int(r['commands']) for r in rows] == list(range(29, 501))
            if policy != 'stock':
                for ref, row in zip(runs['stock'], rows):
                    assert all(ref.get(key) == row.get(key) for key in keys)
                    assert int(row['middle_reverse']) == int(row['empty']) == 0
            if policy in ('window', 'filtered'):
                assert all(a['reverse'] == b['reverse'] for a, b in zip(rows, runs['ms']))
            runs[policy] = rows
        if tag == 'prefix':
            print('prefix', *POLICIES)
            for n in (95, 273, 500):
                print(n, *(round(float(spread(rows[n-29])*100), 3) for rows in runs.values()))
            continue
        for start, end in ((0, 162), (162, 432)):
            baseline, ms = runs['stock'][start:end], runs['ms'][start:end]
            for policy in POLICIES[1:]:
                rows = runs[policy][start:end]
                deltas = [spread(a)-spread(b) for a, b in zip(rows, ms)]
                print(tag, end-start, policy,
                      sum(spread(a) > spread(b) for a, b in zip(rows, baseline)),
                      sum(int(a['reverse']) > int(b['reverse']) for a, b in zip(rows, baseline)),
                      sum(d < 0 for d in deltas), sum(d > 0 for d in deltas))


def main():
    if not __debug__:
        raise SystemExit('Assertions required')
    parser = argparse.ArgumentParser(description=__doc__)
    operation = parser.add_mutually_exclusive_group(required=True)
    operation.add_argument('policy', choices=POLICIES, nargs='?')
    operation.add_argument('--compare', type=Path, metavar='FOLDER')
    parser.add_argument('--arrival', choices=ARRIVALS, default='absolute')
    parser.add_argument('--phase-us', type=int, default=0, choices=(0, 256, 512, 768))
    parser.add_argument('--prefixes', action='store_true',
                        help='measure case 12 with 29 through 500 commands')
    parser.add_argument('--trace-prefix', type=int, metavar='N',
                        help='trace case 12 with N commands (29 through 500) to stderr')
    args = parser.parse_args()
    if args.compare:
        compare(args.compare)
        return
    if args.trace_prefix is not None and (args.prefixes or not 29 <= args.trace_prefix <= 500):
        parser.error('trace requires a single prefix of 29 through 500')
    env = {k:v for k,v in os.environ.items() if not k.startswith('RFX_DIAG_')}
    env['RFX_DIAG_ARRIVALS'] = args.arrival
    tests = timed_cases(False) + timed_cases(True)
    assert len(tests) == 432
    with tempfile.TemporaryDirectory(prefix='rfx-diagonal-clock-') as name:
        root = Path(name)
        instrument(root, args.policy, args.phase_us)
        if args.trace_prefix is not None:
            env['RFX_DIAG_TRACE'] = env['RFX_DIAG_REVERSE'] = '1'
            measure([tests[12]], sys.stdout, root=root, env=env, start_id=12,
                    prefix_lengths=[args.trace_prefix])
        elif args.prefixes:
            lengths = range(29, 501)
            measure([tests[12]]*len(lengths), sys.stdout, root=root, env=env,
                    start_id=12, prefix_lengths=lengths)
        else:
            measure(tests, sys.stdout, root=root, env=env)


if __name__ == '__main__':
    main()
