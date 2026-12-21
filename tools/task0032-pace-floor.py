"""Measure nondecreasing pacing alternatives on short ordinary host XY moves.

Arguments as for task0032-second-exit.py, with policies lower, midpoint,
upper, slot1..slot4 and reference. For nominal duration t below T=250000 the old formula
is 3T-2t at depth zero and 1.5T-0.5t at depth one. Evaluate it at T, T/2
or zero to get a fixed time floor. Use the longer of that floor and t,
including nominal durations above T to preserve monotonicity at T.
The slot policies instead use 1..4 times the minimum 512-cycle period
per primary step as the fixed argument for both floor calculations.
Prefix a policy with keep- to retain a too-fast first interval for the
next measurement without publishing it as the initial rate.
Use half- or bounded- for faster recovery from a low seed once two
unprotected slots are available, still below reserve depth. Bounded caps
the rise with the same 3/16 as at high occupancy.
All other preparations retain the original arithmetic. No AVR timing.
"""
from pathlib import Path
import runpy
import sys


def experiment(text, policy):
    if policy.startswith(('half-', 'bounded-')):
        recovery, policy = policy.split('-',1)
        key = '            uint16_t rise=(sample-rate)/8;'
        assert text.count(key)==1
        text = text.replace(key, key+'''
            const bool recovering=count==8 && queued>=4 && queued<reserveDepth;
            if (recovering) rise=(sample-rate)/2;''')
        if recovery == 'bounded':
            key = 'if (count==8 && queued>=MoveQueue::capacity-8) {'
            assert text.count(key)==1
            text = text.replace(key,'if (recovering || (count==8 && queued>=MoveQueue::capacity-8)) {')
    if policy.startswith('keep-'):
        policy = policy[5:]
        key = '        supply.rate=supply.nextRate(sample,queued,move.stepProfile.vMax);'
        assert text.count(key) == 1
        text = text.replace(key, key+'''
        if (intervals==1 && queued==1 && sample && !supply.rate) {
            supply.steps=steps;
            supply.count=2;
            return;
        }''')
    if policy == 'reference':
        return text
    # In all three alternatives the first two floors are at least T.
    # No loosening at any other depth or for other types of motion.
    if policy in ('slot1','slot2','slot3','slot4'):
        duration = 512*int(policy[-1])
        first = f'750000.0f - {duration*2}.0f * primarySteps'
        second = f'375000.0f - {duration//2}.0f * primarySteps'
    else:
        first, second = dict(lower=('250000.0f','250000.0f'), midpoint=('500000.0f','312500.0f'),
                             upper=('750000.0f','375000.0f'))[policy]
    key = 'paceShortMove(float(F_CPU) * lookahead.distance / feedrate, queuedEntries);'
    assert text.count(key) == 1
    return text.replace(key, f'''(ordinaryHost && queuedEntries<2 && move.primaryAxis<=Y_AXIS &&
         !move.isZMove() && ShortRun::accepts(primarySteps)) ?
            RMath::max(float(F_CPU)*lookahead.distance/feedrate,
                       queuedEntries ? {second} : {first}) :
            {key}''')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) not in (4,5):
        raise SystemExit(__doc__)
    compare = runpy.run_path(str(Path(__file__).with_name('task0032-second-exit.py')))['compare']
    compare(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), sys.argv[3], experiment)
