"""Task 0032. Test monotone startup pacing with one preceding supply window.

Use beside solo_start_conflict.py and solo_reserve.py. Pass the unmodified
1b16d032 checkout and #2995 Arduino ZIP. Only temporary host sources change.
"""
from itertools import product
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

from pace_study import replace, stimulus
from solo_recovery import SIG, WARM_SIG
from solo_reserve import ANCHORS, GRID, LABELS, PHASES, solo
from solo_start_conflict import paths


EXTRA = tuple(k for k in product(
    (8,16,24,32,38,64), (240,600,1200,2400,6000,9000), (1100,4000,12000,20000),
    (2,4,8,16), (0,32000,64000,80000,150000))
    if (k[4] or k[3] == 2) and k not in GRID)
assert len(EXTRA) == 2240
assert len(set(GRID+EXTRA)) == 3176
A_PLUS, B = (38,'A+'), (38,'B')
SPECIAL = {A_PLUS: paths()[1], B: paths()[2]}


def duration(text):
    # Identical integer budget to solo_recovery's 'budget'. Keep current
    # timing and axis fences outside the ordinary short XY host domain.
    call = 'paceShortMove(float(F_CPU) * lookahead.distance / feedrate, queuedEntries);'
    return replace(text, call, """(ordinaryHost && queuedEntries<2 && move.primaryAxis<=Y_AXIS &&
         !move.isZMove() && ShortRun::accepts(primarySteps)) ?
            RMath::max(float(F_CPU)*lookahead.distance/feedrate,
                       float((3UL*LOW_TICKS_PER_MOVE-2048UL*primarySteps)/(queuedEntries+1))) :
            """+call)


def measurement(text):
    text = replace(text, SIG, WARM_SIG)
    text = replace(text, '    uint16_t rate, steps;', '''    uint16_t rate, steps;
    uint16_t lastSteps, lastElapsed;''')
    mark = '    if (!supply.active(motor,age) || (!supply.rate && !age)) {'
    text = replace(text, mark, mark+'\n        supply.lastSteps=0;')
    mark = '        if (intervals<8 && steps<=256-ShortRun::maxSteps) {'
    text = replace(text, mark, '''        const uint32_t span=elapsed*(F_CPU/1000UL);
        const uint32_t budget=LOW_TICKS_PER_MOVE*intervals;
        const bool seedWindow=!supply.rate && queued<=3 && span>=budget;
        const bool gap=seedWindow || (!queued && span>=budget) ||
                       ((restarted || queued==1) && span>=2*budget);
        if (!gap && intervals<8 && steps<=256-ShortRun::maxSteps) {''')
    mark = '        supply.rate=supply.nextRate(sample,queued,move.stepProfile.vMax);'
    return replace(text, mark, '''        if (gap && sample && sample<supply.rate) {
            if (supply.lastSteps) {
                sample=uint32_t(steps+supply.lastSteps)*1000/(elapsed+supply.lastElapsed);
                if (sample>supply.rate) sample=supply.rate;
            }
            supply.rate=sample;
        } else {
            supply.rate=seedWindow ? sample : supply.nextRate(sample,queued,move.stepProfile.vMax);
        }
        supply.lastSteps=sample?steps:0;
        supply.lastElapsed=elapsed;''')


def sample(case):
    if case in SPECIAL:
        return SPECIAL[case]
    words = stimulus(case[:5]).split()
    if len(case) == 6:
        assert int(words[14]) == case[2]
        words[14] = str(case[5])
    return ' '.join(words)+'\n'


CHECKS = (ANCHORS[0],A_PLUS,B,(38,9000,12000,8,64000),(64,2400,1100,8,150000),
          (64,600,20000,2,64000),(8,3600,20000,8,64000))


def scenarios(root, one, policy):
    assert policy in ('reference','duration','measurement','both')
    estimates = policy in ('measurement','both')
    inputs = GRID+PHASES+EXTRA+(A_PLUS,B) if one else ANCHORS
    if policy in ('duration','measurement'):
        inputs = CHECKS
    with tempfile.TemporaryDirectory() as work:
        tmp = Path(work)
        for folder in ('research','tests'):
            (tmp/folder).symlink_to(root/folder)
        rep = tmp/'Repetier'
        rep.mkdir()
        for src in (root/'Repetier').iterdir():
            dst = rep/src.name
            if estimates and src.name == 'MotionPlanner.h':
                dst.write_text(replace(src.read_text(),SIG,WARM_SIG))
            elif estimates and src.name == 'Motion.cpp':
                dst.write_text(replace(src.read_text(),'MotionPlanner::recordSupply(*p);',
                                       'MotionPlanner::recordSupply(*p,warmup);'))
            elif src.name == 'MotionPlanner.cpp':
                text = src.read_text()
                if policy in ('duration','both'):
                    text = duration(text)
                if estimates:
                    text = measurement(text)
                dst.write_text(text)
            else:
                dst.symlink_to(src)
        with patch.object(solo,'CASES',inputs), patch.object(solo.study,'stimulus',sample):
            result = solo.scenarios(tmp,'reference',one)
    return dict(zip((*inputs,*(k for k,_ in solo.MIXED)),result,strict=True))


def report(ref, trial, one):
    assert ref.keys() == trial.keys() and all(ref[k][1:3] == trial[k][1:3] for k in ref)
    print('solo' if one else 'control',len(ref))
    for k in ANCHORS:
        print('anchor',k,ref[k],trial[k])
        assert all(trial[k][i] <= ref[k][i] for i in (3,4,5))
    for k,bounds in solo.MIXED:
        print('mixed',k[0],ref[k],trial[k])
        if not one:
            for series in (ref,trial):
                assert series[k][1:3] == bounds[:2]
                assert all(a <= b for a,b in zip(series[k][3:],bounds[2:],strict=True))
    if not one:
        return
    for series in (ref,trial):
        for k in ANCHORS:
            assert series[k] == series[(*k,k[2])]
    for k in (A_PLUS,B):
        print('witness',k,ref[k],trial[k])
        assert trial[k][0] == 904
    assert (ref[A_PLUS][0],ref[B][0]) == (1523,909)
    assert ref[A_PLUS][3:6] == (11,1,7) and trial[A_PLUS][3:6] == (12,1,8)
    assert ref[B][3:6] == (11,0,2) and trial[B][3:6] == (12,0,2)
    for name,cases,counts in [
            ('grid',GRID,[(63,561),(0,409),(36,578),(123,435),(715,183)]),
            ('phase',PHASES,[(8,147),(0,96),(9,130),(25,153),(135,69)]),
            ('extra',EXTRA,[(169,1081),(2,698),(84,1176),(313,770),(1544,503)])]:
        for i,(label,expected) in enumerate(zip(LABELS,counts,strict=True),3):
            larger = {k for k in cases if trial[k][i] > ref[k][i]}
            smaller = [k for k in cases if trial[k][i] < ref[k][i]]
            assert (len(larger),len(smaller)) == expected
            worst = max(cases,key=lambda k:trial[k][i]-ref[k][i])
            print(name,label,'more/less',*expected,'totals',sum(ref[k][i] for k in cases),
                  sum(trial[k][i] for k in cases),'worst',worst,ref[worst][i],trial[worst][i])
            if i == 4 and name == 'extra':
                assert larger == {(38,9000,12000,8,64000),(64,2400,1100,8,150000)}
                for k in sorted(larger):
                    print('extra drain',k,ref[k],trial[k])
        worst = max(cases,key=lambda k:trial[k][-1]/ref[k][-1])
        print(name,'ratio',worst,ref[worst][-1],trial[worst][-1])
    print('Rejected. No firmware or linked timing claim.')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    root, archive = (Path(arg).resolve() for arg in sys.argv[1:])
    solo.verify(root,archive)
    sys.path.insert(0,str(root/'research/task0044-lookahead'))
    for one in (False,True):
        ref = scenarios(root,one,'reference')
        both = scenarios(root,one,'both')
        report(ref,both,one)
    clock = scenarios(root,True,'duration')
    rate = scenarios(root,True,'measurement')
    for key in clock:
        assert ref[key][1:3] == clock[key][1:3] == rate[key][1:3]
    for key,counts in zip(CHECKS,[(1,5,1,1),(1,5,1,1),(0,0,0,0),(0,1,0,1),
                                  (3,2,3,5),(1,1,1,1),(1,1,0,0)],strict=True):
        group = [table[key] for table in (ref,clock,rate,both)]
        assert tuple(row[4] for row in group) == counts
        print('isolation',key,[row[3:6] for row in group])
    assert [r[CHECKS[5]][3] for r in (ref,clock,rate,both)] == [11,11,35,35]
    print('6808 host jobs, releaseProof=False')
