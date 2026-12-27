"""Local X44 trial. Isolate the pre-compare calculation on the cold path only."""
from pathlib import Path
import sys
from unittest.mock import patch
import solo_cruise_build as phase

def isolate(s):
    anchor='inline __attribute__((always_inline)) void setMotionTimer('
    previous='''    const uint32_t correction = StepExecutor::correctionDeadline();
    const uint16_t first = CompareDeadline::firstTop(delay, correction);'''
    assert s.count(anchor)==s.count(previous)==1
    s=s.replace(previous,'    const uint16_t first = motionSplitTop(delay);')
    return s.replace(anchor, '''static __attribute__((noinline,noclone)) uint16_t motionSplitTop(uint32_t delay) {
    return CompareDeadline::firstTop(delay, StepExecutor::correctionDeadline());
}

'''+anchor)

def reuse_decision(s):
    # Closed selection. Re-evaluate only after the open idle-CMP transaction.
    for a,b in (
        ("""        if (!Printer::printJob.machineFaulted() &&
            (Printer::printJob.stopBraking() || directActive || !Printer::pause.allowsQueueAdvance()) &&
            StepExecutor::queuedMotionMoving()) {""",
         """        const bool mayAdvance = !Printer::printJob.stopBraking() && !directActive &&
            Printer::pause.allowsQueueAdvance();
        if (!Printer::printJob.machineFaulted() && !mayAdvance && StepExecutor::queuedMotionMoving()) {"""),
        ("""            if (!PrintLine::hasActiveQueuedMove()) {""",
         """            // An active queue reaches dispatch without opening interrupts.
            // Idle CMP has its own admission points. Check again in that case.
            const bool idle = !PrintLine::hasActiveQueuedMove();
            if (idle) {"""),
        ("""                if (PrintLine::hasLines() && !Printer::printJob.stopBraking() && Printer::pause.allowsQueueAdvance())""",
         """                if (PrintLine::hasLines() && (idle
                    ? !Printer::printJob.stopBraking() && Printer::pause.allowsQueueAdvance()
                    : mayAdvance))""")):
        assert s.count(a)==1
        s=s.replace(a,b)
    return s


def generate(src,tree,group,kind):
    assert kind in ('frame','framefast')
    phase.generate(src,tree,group,'triple')
    hal=tree/'Repetier/HAL.cpp'
    hal.write_text(isolate(hal.read_text()))
    if kind=='framefast':
        hal.write_text(reuse_decision(hal.read_text()))
    h=tree/'Repetier/StepExecutor.h'
    s=h.read_text()
    before='static long performDirectMove();'
    assert s.count(before)==1
    h.write_text(s.replace(before,'static long __attribute__((noinline)) performDirectMove();'))

if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=5 or sys.argv[4] not in ('frame','framefast'):
        raise SystemExit('Supply clean-source-at-1b16d032 arduino-cli new-dir frame|framefast')
    with patch.object(phase.base,'generate',generate):
        phase.base.build(*(Path(x).resolve() for x in sys.argv[1:4]),1,sys.argv[4])
