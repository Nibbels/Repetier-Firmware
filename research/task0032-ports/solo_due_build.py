"""One E phase subtraction before capacity admission. Local #2995 builds only."""
from pathlib import Path
import sys
from unittest.mock import patch
import solo_cruise_build as phase


def edit(s):
    old='''        if (move->isEMove() &&
            !Printer::extrusionOutput.blocked() &&
            !Printer::extrusionOutput.canAcceptBaseSteps(move->isEPositiveMove()) &&
            errors.value[E_AXIS] < move->delta[E_AXIS]) {
            return minimumStepIntervalTicks;
        }

        if (move->isEMove()) {
            HAL::allowInterrupts();
            bool doESteps = forQueue
                ? errors.advanceQueued(E_AXIS, move->delta[E_AXIS], queuedPrimarySteps)
                : errors.advance(E_AXIS, move->delta[E_AXIS]);
            if (doESteps && !forQueue)
                errors.account(E_AXIS, directPrimarySteps);'''
    new='''        if (move->isEMove()) {
            // Timer1 alone owns the phase and the active line. Do not
            // publish a rejected slot. Both owners normalize E even if
            // a later guard cancels the physical extrusion.
            int32_t nextE=errors.value[E_AXIS]-move->delta[E_AXIS];
            bool doESteps=nextE<0;
            if (doESteps && !Printer::extrusionOutput.blocked() &&
                !Printer::extrusionOutput.canAcceptBaseSteps(move->isEPositiveMove()))
                return minimumStepIntervalTicks;
            HAL::allowInterrupts();
            if (doESteps)
                nextE+=forQueue ? queuedPrimarySteps : directPrimarySteps;
            errors.value[E_AXIS]=nextE;'''
    assert s.count(old)==1
    return s.replace(old,new)


def generate(src,tree,group,kind):
    assert group==1
    if kind=='due':
        phase.original(src,tree,1,'plain')
    else:
        assert kind=='stack'
        phase.generate(src,tree,1,'triple')
    f=tree/'Repetier/StepExecutor.cpp'
    f.write_text(edit(f.read_text()))


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=5 or sys.argv[4] not in ('due','stack'):
        raise SystemExit('Supply clean-source-at-1b16d032 arduino-cli new-dir due|stack')
    with patch.object(phase.base,'generate',generate):
        phase.base.build(*(Path(x).resolve() for x in sys.argv[1:4]),1,sys.argv[4])
