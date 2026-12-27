"""One-byte exact period reuse test on a private copy of Solo #2995."""
from pathlib import Path
import sys
from unittest.mock import patch
import solo_group_build as base
import solo_lead_build as paired
original=base.generate


def change(s):
    edits=[
        ('static bool queuedOnRamp;', '''enum class QueuedPhase : uint8_t { Transition, Braking, Cruise };
static QueuedPhase queuedPhase;'''),
        ('    queuedOnRamp=false;', '    queuedPhase=QueuedPhase::Transition;'),
        ('        queuedOnRamp=true;', '        queuedPhase=QueuedPhase::Braking;'),
        ('    if (queuedOnRamp) {', '    if (queuedPhase==QueuedPhase::Braking) {'),
        ('''    clock.ticks=end;
    clock.peak=nextRoot;
    stepIntervalTicks=delay;''','''    // The delay is a cruise period exactly when its input root and
    // output energy both match the positive unbraked target. Retain the
    // braking latch when the endpoint meets the cap at this boundary.
    if (queuedPhase!=QueuedPhase::Braking)
        queuedPhase=(targetRate && clock.peak==targetRate && end==targetEnergy)
            ? QueuedPhase::Cruise : QueuedPhase::Transition;
    clock.ticks=end;
    clock.peak=nextRoot;
    stepIntervalTicks=delay;'''),
        ('''        const bool reuse=completedRate && queuedRate==completedRate
            && completedRate==queuedCadencePeriod''','''        const bool reuse=queuedPhase==QueuedPhase::Cruise'''),
        ('''            && !queuedBrakeRequested()
            && clock.ticks==uint32_t(completedRate)*completedRate;''','''            && !queuedBrakeRequested();''')]
    for old,new in edits:
        assert s.count(old)==1,old
        s=s.replace(old,new)
    return s


def generate(src,tree,group,kind):
    assert group==1 and kind in ('cruise','triple')
    if kind=='triple':
        paired.generate(src,tree,group,'both')
    else:
        original(src,tree,group,'plain')
    p=tree/'Repetier/StepExecutor.cpp'
    p.write_text(change(p.read_text()))


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=5 or sys.argv[4] not in ('cruise','triple'):
        raise SystemExit('Supply clean-source-at-1b16d032 arduino-cli new-dir cruise|triple')
    with patch.object(base,'generate',generate):
        base.build(*(Path(x).resolve() for x in sys.argv[1:4]),1,sys.argv[4])
