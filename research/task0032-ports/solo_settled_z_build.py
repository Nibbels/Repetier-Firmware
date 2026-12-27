"""Measure the settled Z correction path on local X44 experiments."""
from pathlib import Path
import sys
from unittest.mock import patch
import solo_combined_build as combo
from solo_advance_cache import replace
from solo_cruise_build import base


def split(tree):
    root=tree/'Repetier'
    p=root/'ZMotion.h'
    anchor='    uint32_t correctionRetryAt() const;'
    p.write_text(replace(p.read_text(),anchor,anchor+'''
    // Ready driver, no fault, no scan, inside the Timer1 transaction.
    // A settled request still resets the correction cadence.
    INLINE bool resetSettledCadenceLocked() {
        if (!correctionSettledLocked()) return false;
        correctionCadence_.reset();
        return true;
    }'''))
    p=root/'StepExecutor.cpp'
    anchor='            StepExecutor::stepSlowedZCompensation();'
    p.write_text(replace(p.read_text(),anchor,'''#ifdef __AVR__
            // Same closed transaction as the idle correction check.
            // A pending correction still takes the full timing path.
            if (!(energyQueued && motorWake.readyFor(4) &&
                  !Printer::printJob.machineFaulted() && !Printer::zMotion.scanInProgress() &&
                  Printer::zMotion.resetSettledCadenceLocked()))
#endif
            StepExecutor::stepSlowedZCompensation();'''))


def generate(src,tree,group,kind):
    assert kind in ('level','ahead')
    combo.generate(src,tree,group,'steady' if kind=='level' else 'sooner')
    split(tree)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=5 or sys.argv[4] not in ('level','ahead'):
        raise SystemExit('Supply clean-source-at-1b16d032 arduino-cli new-dir level|ahead')
    with patch.object(base,'generate',generate):
        base.build(*(Path(x).resolve() for x in sys.argv[1:4]),1,sys.argv[4])
