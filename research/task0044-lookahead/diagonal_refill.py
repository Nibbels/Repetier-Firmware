"""Replay the Q7 refill investigation on scheduled, decoded G1 commands."""
import argparse
from itertools import product
import os
from pathlib import Path
import sys
import tempfile

from diagonal_control import cases, measure
from diagonal_projection import ROOT, prepare, replace

POLICIES = ('stock', 'gentle', 'unbiased', 'precise', 'include-batch', 'precise-unbiased')
ARRIVALS = ('legacy', 'absolute', 'jitter', 'burst')
GENTLE_RESET = ('if (!supply.continues(motor,n,now) || '
                '(!supply.rate && !supply.elapsed && now==supply.last)) {')


def timed_cases(holdout):
    if not holdout:
        return [case for case in cases() if case[5] and case[3]]
    return [(shape, .05, offset, level, .375, us, 0)
            for shape, us, offset, level in product(
                ('exact', 'abs3', 'tilt15'),
                (1450, 1675, 2000, 2225, 2400, 2800, 3200, 3550, 4200, 5000),
                (.0005, .002, .004), (20, 32, 40))]


def instrument(planner, policy, trace, phase):
    text = planner.read_text()
    if policy in ('unbiased', 'precise-unbiased'):
        # Keep the estimator and the existing <=5-slot pacing backstop.
        text = replace(text, '        if (queuedEntries<10) refill-=refill/128;\n', '')
        text = replace(text, '        if (queuedEntries>28) refill+=refill/128;\n', '')
    if policy == 'include-batch':
        text = replace(text, GENTLE_RESET, 'if (!supply.continues(motor,n,now)) {')
    if policy != 'stock' and (policy in ('precise', 'precise-unbiased') or trace or phase):
        text = replace(text, 'namespace {\nstruct ShortRun',
                       'uint64_t diagonalRefillTicks();\nnamespace {\nstruct ShortRun')
    if policy in ('precise', 'precise-unbiased') or (policy != 'stock' and trace):
        text = replace(text, '    uint32_t last;',
                       '    uint32_t last;\n    uint64_t windowStart;')
        text = replace(text, '        supply.axis=motor;',
                       '        supply.axis=motor;\n        supply.windowStart=diagonalRefillTicks();')
        text = replace(text, '        if (++supply.count==9) {',
                       '        if (++supply.count==9) {\n'
                       '            const uint64_t ticks=diagonalRefillTicks()-supply.windowStart;\n'
                       '            supply.windowStart=diagonalRefillTicks();')
    if policy in ('precise', 'precise-unbiased'):
        # Isolate just the sample divisor. Keep the 4 ms acceptance gate,
        # the 8 ms continuity gate, start-batch handling and integer filter.
        text = replace(text, 'uint32_t(supply.steps)*1000/(128UL*supply.elapsed)',
                       'uint64_t(supply.steps)*F_CPU/(128ULL*ticks)')
    if phase:
        # Change only the estimator bucket epoch, never the timer or arrivals.
        clock = f'uint32_t(27+(diagonalRefillTicks()+{phase}*(F_CPU/1000000))/(F_CPU/1000))'
        text = replace(text, 'const uint32_t now=HAL::timeInMilliseconds();',
                       f'const uint32_t now={clock};')
        text = replace(text, 'primarySteps,HAL::timeInMilliseconds()))',
                       f'primarySteps,{clock}))')
    if trace and policy != 'stock':
        text = replace(text, '            supply.count=1;\n            supply.elapsed=supply.steps=0;',
                       '''            std::fprintf(stderr,"sample tick=%llu queue=%u stepsQ7=%u ms=%u ticks=%llu sample=%u rate=%u\\n",
                (unsigned long long)diagonalRefillTicks(),unsigned(queued),unsigned(supply.steps),
                unsigned(supply.elapsed),(unsigned long long)ticks,unsigned(sample),unsigned(supply.rate));
            supply.count=1;
            supply.elapsed=supply.steps=0;''')
        key = '    if (refill && refill<stepProfile.vMax) stepProfile.vMax=refill;'
        text = replace(text, key, key + '''
    if (ordinaryHost)
        std::fprintf(stderr,"ceiling tick=%llu queue=%u estimate=%u refill=%u vmax=%u\\n",
            (unsigned long long)diagonalRefillTicks(),unsigned(queuedEntries),
            unsigned(supply.rate),unsigned(refill),unsigned(stepProfile.vMax));''')
    if policy != 'stock':
        planner.write_text(text)


def main():
    if not __debug__:
        raise SystemExit('Assertions required')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('policy', choices=POLICIES)
    parser.add_argument('--arrival', choices=ARRIVALS, default='absolute')
    parser.add_argument('--holdout', action='store_true')
    parser.add_argument('--trace', type=int, metavar='CASE_ID',
                        help='replay one zero-based case and write its event trace to stderr')
    parser.add_argument('--clock-phase-us', type=int, choices=range(0, 1000, 250), default=0)
    args = parser.parse_args()
    if args.policy == 'stock' and args.clock_phase_us:
        parser.error('clock phase belongs to the Q7 estimator')
    tests = timed_cases(args.holdout)
    start = 0
    env = {key: value for key, value in os.environ.items()
           if key not in ('RFX_DIAG_ARRIVALS', 'RFX_DIAG_TRACE', 'RFX_DIAG_REVERSE')}
    if args.arrival != 'legacy':
        env['RFX_DIAG_ARRIVALS'] = args.arrival
    if args.trace is not None:
        if not 0 <= args.trace < len(tests):
            parser.error('case ID out of range')
        start = args.trace
        tests = [tests[start]]
        env['RFX_DIAG_TRACE'] = env['RFX_DIAG_REVERSE'] = '1'
    if args.policy == 'stock':
        measure(tests, sys.stdout, env=env, start_id=start)
        return
    with tempfile.TemporaryDirectory(prefix='rfx-refill-') as name:
        root = Path(name)
        prepare(root, 'fixed', gentle=True)
        instrument(root/'Repetier/MotionPlanner.cpp', args.policy, args.trace is not None, args.clock_phase_us)
        measure(tests, sys.stdout, root=root, env=env, start_id=start)


if __name__ == '__main__':
    main()
