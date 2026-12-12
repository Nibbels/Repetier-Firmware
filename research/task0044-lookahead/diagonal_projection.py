"""Host counterfactual for 220 diagonal cases or 162 paced variants.

Take the motion experiment from its fixed git revision. Instrument temporary
sources only. Keep the attained energy and lookahead unchanged, transform
the interval and project Advance onto the same virtual distance unit.
There is no production clock selector or supported printer target here.
"""
import argparse
from itertools import product
import math
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
TRIAL = '421da234adf7309d1fa6f96f936e33a706dd740f'
BASE = '64c42da17c0ee4893487846a4f9d5a4b33d03969'


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT, text=True)


def replace(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new)


def prepare(out, model, gentle):
    # Every chord in this fixture has 5 or 6 pulses per axis. The longest
    # primary step covers sqrt(2), the shortest sqrt(61)/6 motor pitches.
    # Measure distance in units of the latter. The alternate sum metric
    # has the same units on the two mixed chords. Both only lengthen time.
    balanced = 12/11 if model == 'sum' else 6*math.sqrt(2/61)
    factor = math.ceil(balanced * (1 << 20))
    if model == 'fixed':
        # Q7 nearest. Bound the second ceiling over every possible sum
        # of roots, including the slowest representable step.
        factor = 139 << 13
        for d in range(1, 2*3639+1):
            t = (32000000+d-1)//d
            assert 11*t+127 < 2**32
            fixed = t + ((11*t+127) >> 7)
            ideal = 32000000*balanced/d
            assert t <= fixed and abs(fixed/ideal-1) < .0005
    # Bound actual XY and E jumps over all four projections at peak U.
    # The fixture has 0 or 1 base E pulse per 5/6 step command.
    chords = list(product((5, 6), (5, 6), (0, 1)))

    def velocity(chord):
        x, y, e = chord
        q = factor/(1 << 20) if x == y else 1
        return [v*3639/(q*max(x, y)) for v in (x, y, e)]

    for a, b in product(chords, repeat=2):
        x, y, e = [abs(u-v) for u, v in zip(velocity(a), velocity(b))]
        assert (x+y+6)/152.38 <= 8 and (e+3)/256 <= 6

    assert git('diff', '--name-only', BASE, TRIAL, '--', 'Repetier').strip().splitlines() == [
        'Repetier/MotionPlanner.cpp', 'Repetier/MoveQueue.cpp', 'Repetier/MoveQueue.h']
    for directory in ('Repetier', 'tests'):
        assert not git('diff', '--name-only', BASE, '--', directory)
    (out/'tests').symlink_to(ROOT/'tests')
    (out/'tools').symlink_to(ROOT/'tools')
    (out/'research').mkdir()
    for path in (ROOT/'research').iterdir():
        if path.name != 'task0044-lookahead':
            (out/'research'/path.name).symlink_to(path)
    scripts = out/'research/task0044-lookahead'
    scripts.mkdir()
    for name in ('diagonal_control.py', 'trace_replay.py', 'trace_replay.inc', 'trace_profile.py'):
        (scripts/name).write_bytes((ROOT/'research/task0044-lookahead'/name).read_bytes())
    (out/'Repetier').mkdir()
    for src in (ROOT/'Repetier').iterdir():
        dst = out/'Repetier'/src.name
        if src.name not in ('MotionPlanner.cpp', 'MoveQueue.cpp', 'MoveQueue.h', 'StepExecutor.cpp'):
            dst.symlink_to(src)
            continue
        text = git('show', TRIAL+':Repetier/'+src.name)
        if src.name == 'StepExecutor.cpp':
            # Reuse of the already prepared period stays inside its chord.
            period = ("""    const uint32_t t=queuedEnergyPeriod(denom);
    const uint32_t delay=x==y ? t+((11UL*t+127)>>7) : t;""" if model == 'fixed' else
                      f"""    const uint64_t q=x==y ? {factor}ULL : 1048576ULL;
    const uint64_t divisor=1048576ULL*denom;
    const uint32_t delay=(32000000ULL*q+divisor-1)/divisor;""")
            text = replace(text, '''    const uint32_t delay=denom?queuedEnergyPeriod(denom):
        queuedRestPeriod(move,scale);''', f'''    const auto x=move.delta[X_AXIS], y=move.delta[Y_AXIS];
    assert(denom && x>=5 && x<=6 && y>=5 && y<=6 && move.delta[E_AXIS]<=1);
    assert(move.isXPositiveMove() && move.isYPositiveMove() && !move.isZMove());
    assert(move.stepProfile.vMax<=3639 && clock.peak<=3639 && nextRoot<=3639);
    assert(Printer::xyJerkLimit()==8 && Extruder::motionJerk()>=6);
    assert(Printer::stepsPerMm(X_AXIS)==152.38f && Printer::stepsPerMm(Y_AXIS)==152.38f);
{period}''')
        if src.name == 'MotionPlanner.cpp':
            if model == 'fixed':
                # Keep the refill estimator in the same time coordinate.
                # 128*(256+64) fits uint16_t, with a 32-bit sample numerator.
                text = replace(text, 'supply.steps+=n;',
                               'supply.steps+=n*(move.delta[X_AXIS]==move.delta[Y_AXIS] ? 139 : 128);')
                text = replace(text, 'supply.steps>256)', 'supply.steps>256*128UL)')
                text = replace(text, '*1000/supply.elapsed', '*1000/(128UL*supply.elapsed)')
            if gentle:
                # Do not let a batch accepted at t=0 inflate the first
                # estimate. Use a smaller occupancy correction in this
                # isolated experiment. Preserve the low-fill backstop.
                text = replace(text, 'if (!supply.continues(motor,n,now)) {',
                               'if (!supply.continues(motor,n,now) || '
                               '(!supply.rate && !supply.elapsed && now==supply.last)) {')
                text = replace(text, 'if (queuedEntries<14) refill-=refill/32;',
                               'if (queuedEntries<10) refill-=refill/128;')
                text = replace(text, 'if (queuedEntries>=MoveQueue::capacity-8) refill+=refill/8;\n'
                               '        else if (queuedEntries>26) refill+=refill/32;',
                               'if (queuedEntries>28) refill+=refill/128;')
            # For the two cheap models use the unrounded diagonal
            # projection. Each model scales a balanced chord by its q.
            distance = {'sum': '(raw+dy)*(6.f/11.f)',
                        'fixed': '(raw+dy)*(139.f/256.f)',
                        'euclidean': 'sqrtf((raw*raw+dy*dy)*(36.f/61.f))'}[model]
            text = replace(text, '                raw=RMath::max(raw,dy);',
                           '                const float virtualSteps='+distance+';\n'
                           '                raw=RMath::max(raw,dy);')
            text = replace(text, '                    advanceSteps=raw;\n                    // Phase-independent',
                           '                    assert(virtualSteps>=5 && virtualSteps<=6);\n'
                           '                    advanceSteps=virtualSteps;\n                    // Phase-independent')
        dst.write_text(text)
    return scripts


def experiment(out, model, paced, gentle):
    scripts = prepare(out, model, gentle)
    subprocess.run([sys.executable, '-B', scripts/'diagonal_control.py',
                    '--paced-only' if paced else '--matrix-only'],
                   cwd=out, check=True)


if __name__ == '__main__':
    if not __debug__ or sys.flags.optimize:
        raise SystemExit('Assertions required')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model', choices=['sum', 'euclidean', 'fixed'])
    parser.add_argument('--paced-only', action='store_true')
    parser.add_argument('--gentle', action='store_true', help='test lower refill correction with Q7')
    args = parser.parse_args()
    if args.gentle and args.model != 'fixed':
        parser.error('--gentle requires the fixed model')
    with tempfile.TemporaryDirectory(prefix='rfx-projection-') as name:
        experiment(Path(name), args.model, args.paced_only, args.gentle)
