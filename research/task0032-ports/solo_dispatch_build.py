"""Private host build of active-queue dispatch on X44. Inputs stay read-only."""
from pathlib import Path
import sys
from unittest.mock import patch
import solo_settled_z_build as z
from solo_advance_cache import replace
from solo_cruise_build import base

ORIGIN={'branch':'ahead','directcheck':'ahead','branchdue':'due'}


def generate(src,tree,group,kind):
    assert group==1 and kind in ORIGIN
    source=ORIGIN[kind]
    if source=='ahead':
        z.generate(src,tree,group,source)
    else:
        z.combo.due.generate(src,tree,group,source)
    p=tree/'Repetier/HAL.cpp'
    s=p.read_text()
    old='''        if (!Printer::printJob.machineFaulted() &&
            (Printer::printJob.stopBraking() || directActive || !Printer::pause.allowsQueueAdvance()) &&
            StepExecutor::queuedMotionMoving()) {'''
    new='''        // An active line reaches the next queue decision with I still
        // clear. Never reuse that decision across the idle CMP openings.
        const bool healthy = !Printer::printJob.machineFaulted();
        const bool ordinary = healthy && !Printer::printJob.stopBraking()
            && !directActive && Printer::pause.allowsQueueAdvance();
        if (healthy && !ordinary && StepExecutor::queuedMotionMoving()) {'''
    s=replace(s,old,new)
    s=replace(s,'            bool cmpWait = false;','''            bool cmpWait = false;
            bool reuseDecision = false;''')
    s=replace(s,'                cmpWait = StepExecutor::needCmpWait();','''                cmpWait = StepExecutor::needCmpWait();
            } else {
                reuseDecision = ordinary;''')
    s=replace(s,'                if (PrintLine::hasLines() && !Printer::printJob.stopBraking() && Printer::pause.allowsQueueAdvance())','''                if (PrintLine::hasLines() && (reuseDecision ||
                    (!Printer::printJob.stopBraking() && Printer::pause.allowsQueueAdvance())))''')
    p.write_text(s)
    if kind=='directcheck':
        p=tree/'Repetier/PrintJob.h'
        p.write_text(replace(p.read_text(),'    bool stopBraking() const {',
                             '    __attribute__((always_inline)) bool stopBraking() const {'))


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=5 or sys.argv[4] not in ORIGIN:
        raise SystemExit('Supply clean-source-at-1b16d032 arduino-cli fresh-dir and trial name')
    with patch.object(base,'generate',generate):
        base.build(*(Path(x).resolve() for x in sys.argv[1:4]),1,sys.argv[4])
