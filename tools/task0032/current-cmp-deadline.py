#!/usr/bin/env python3
"""Share Timer1 between nominal deadlines and independent Z correction.

Preserve nominal and idle housekeeping events; subevents never consume a
logical slot, alter Advance lead, or retire a queue entry. The existing
stepperWait storage becomes remaining physical ticks, inclusive-TOP aware.
Initially allow early correction only in idle or queued XY (no Z/direct).
No new timer, persistent RAM, or wait loop.
"""
import argparse
from pathlib import Path


def replace_once(path, old, new):
    s=path.read_text()
    assert s.count(old)==1,(str(path),old)
    path.write_text(s.replace(old,new))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,required=True)
    src=p.parse_args().root/'Repetier'
    (src/'CompareDeadline.h').write_bytes(Path(__file__).with_name('compare-deadline.h').read_bytes())
    z=src/'ZMotion.h'
    replace_once(z,'    static INLINE void accountCompare(uint16_t previousTop) {',
        '    uint32_t correctionRetryAt() const;\n    static INLINE void accountCompare(uint16_t previousTop) {')
    z=src/'ZMotion.cpp'
    replace_once(z,'int32_t ZMotion::stepCorrection() {', '''#ifdef __AVR__
uint32_t ZMotion::correctionRetryAt() const {
    const int32_t pending = pendingCorrection();
    if (!pending || correctionLimited(pending > 0))
        return 0;
    const uint16_t phase = TCNT1;
    if (TIFR1 & _BV(OCF1A))
        return 0; // no speculative credit for an ambiguous compare
    const uint32_t elapsed = physicalClock_.elapsedLowerBound(phase, false);
    const uint8_t level = correctionCadence_.level(pending, elapsed);
    const uint32_t retry = physicalClock_.retryAt(phase, false, CmpCadence::ticks(level));
    return retry ? retry : uint32_t(phase) + 1U;
}
#endif

int32_t ZMotion::stepCorrection() {''')
    h=src/'StepExecutor.h'
    replace_once(h,'    static bool needCmpWait();','''    static bool needCmpWait();
#ifdef __AVR__
    static uint32_t correctionDeadline();
    static void serviceCorrectionBetweenSlots();
#endif''')
    e=src/'StepExecutor.cpp'
    replace_once(e,'bool StepExecutor::needCmpWait() {','''#ifdef __AVR__
// Only the existing idle and queued XY-only correction owners may get
// an earlier compare. Direct/scan and nominal Z keep their own deadlines.
static bool cmpBetweenSlotsAllowed(PrintLine* move) {
    if (Printer::blockAll || Printer::zMotion.scanInProgress() || PrintLine::directMoveActive())
        return false;
    return !move || (Printer::pause.allowsQueueAdvance() && move->isXOrYMove() && !move->isZMove());
}
uint32_t __attribute__((noinline)) StepExecutor::correctionDeadline() {
    if (!cmpBetweenSlotsAllowed(PrintLine::queue.active()) || !motorWake.readyFor(4))
        return 0;
    return Printer::zMotion.correctionRetryAt();
}
void StepExecutor::serviceCorrectionBetweenSlots() {
    if (cmpBetweenSlotsAllowed(PrintLine::queue.active()) && motorWake.readyFor(4))
        stepSlowedZCompensation();
}
#endif

bool StepExecutor::needCmpWait() {''')
    h=src/'HAL.cpp'
    replace_once(h,'volatile long __attribute__((used)) stepperWait = 0;', '''// Reuse the legacy long-delay storage; positive means the next vector
// services a subevent and the nominal event still has this many ticks left.
volatile long __attribute__((used)) stepperWait = 0;
#include "CompareDeadline.h"

inline __attribute__((always_inline)) void setMotionTimer(uint32_t delay, bool serviceContinuation = false) {
    // Fast ordinary intervals already offer frequent CMP opportunities.
    // Use the existing idle service cadence as the split boundary, not a
    // new motion rate/packing threshold. Idle explicitly uses this path.
    if (!serviceContinuation && delay < 3000U) {
        // A normal vector is admitted only with zero remainder. Avoid
        // redundant four-byte stores on every physical step. Retain the
        // whole delay if a sticky compare predates the new TOP.
        setTimer(uint16_t(delay));
        if (TIFR1 & _BV(OCF1A))
            stepperWait = delay + 1U;
        return;
    }
    HAL::forbidInterrupts();
    const uint32_t correction = StepExecutor::correctionDeadline();
    const uint16_t first = CompareDeadline::firstTop(delay, correction);
    const uint16_t actual = setTimer(first);
    // Account the actual programmed TOP (including lateness clamp).
    // A sticky flag may refer to a preceding TOP; retain the whole wait.
    stepperWait = CompareDeadline::remaining(delay, actual, TIFR1 & _BV(OCF1A));
}''')
    text=h.read_text()
    begin=text.index('inline void setTimer(uint32_t delay) {')
    finish=text.index('} // setTimer',begin)+len('} // setTimer')
    old_timer=text[begin:finish]
    assert 'sts stepperWait+2,r1' in old_timer and 'ZMotion::observeTopWrite();' in old_timer
    # The scheduler now splits long intervals before reaching this leaf.
    # No long-branch register spills or old 24-bit remainder stores.
    # Keep the existing clamp and clock flag observation. The short tail
    # remains subject to the actual linked strict chronology gate.
    text=text[:begin]+'''static inline __attribute__((always_inline)) uint16_t setTimer(uint16_t top) {
    HAL::forbidInterrupts();
    // Linked #310 compare-tail bound: 128 cycles, including RETI.
    // Recheck the bound on each recovery image after every change.
    const uint16_t earliest = TCNT1 + 128U;
    if (top < earliest) top = earliest;
    OCR1A = top;
    ZMotion::observeTopWrite();
    return top;
} // setTimer'''+text[finish:]
    start=text.index('    uint8_t doExit;\n',text.index('ISR(TIMER1_COMPA_vect)'))
    end=text.index('    if (!PrintLine::hasActiveQueuedMove()',start)
    old=text[start:end]
    assert 'stepperWait+2' in old and 'OCR1A = 61000;' in old
    text=text[:start]+'''    const uint32_t remaining = stepperWait;
    cbi(TIMSK1, OCIE1A); // prevent retrigger; Timer1 owns the scheduler.
    OCR1A = 61000;
    ZMotion::observeTopWrite();
    uint32_t delay = 3000U;
    if (remaining) {
        // A CMP subevent must never consume the nominal slot.
        StepExecutor::serviceCorrectionBetweenSlots();
        delay = remaining - 1U;
    } else {
        bool cmpWait = false;
        if (!PrintLine::hasActiveQueuedMove() && !PrintLine::directMoveActive()) {
            StepExecutor::stepSlowedZCompensation();
            cmpWait = StepExecutor::needCmpWait();
        }
        if (!cmpWait) {
            if (PrintLine::directMoveActive())
                delay = StepExecutor::performDirectMove();
            else if (PrintLine::hasLines() && Printer::pause.allowsQueueAdvance())
                delay = StepExecutor::performQueueMove();
            else
                Printer::extrusionOutput.onIdleTick();
        }
    }
    // One final compare commit for all nonterminal owners.
    setMotionTimer(delay, remaining != 0);
    sbi(TIMSK1, OCIE1A);
'''+text[text.index('} // ISR(TIMER1_COMPA_vect)',end):]
    h.write_text(text)
    # The old test interpreted a now-removed 24-bit assembly block.
    # Exercise the actual replacement helper over every 16-bit delay,
    # randomized 24-bit values, and complete split chains instead.
    tests=src.parent/'tests'
    replay=Path(__file__).with_name('compare-deadline-replay.cpp').read_text()
    replay=replay.replace('#include "compare-deadline.h"', '#include "CompareDeadline.h"')
    replay=replay.replace('    uint64_t vectors=0', '''    uint64_t exhaustive=0;
    for (uint32_t t=0;t<=65535UL;++t) {
        for (uint32_t correction : {0UL, 1UL, 3000UL}) {
            uint32_t left=t+1UL;
            uint64_t elapsed=0;
            while(left) {
                uint16_t top=CompareDeadline::firstTop(left-1,correction);
                // A correction opportunity below the service floor must
                // be clamped just as the real setTimer path does.
                if (top<128) top=128;
                uint32_t next=CompareDeadline::remaining(left-1,top,false);
                assert(next==0 || uint32_t(top)+1+next==left);
                assert(CompareDeadline::remaining(left-1,top,true)==left);
                elapsed+=uint32_t(top)+1;
                left=next;
            }
            assert(elapsed>=uint64_t(t)+1);
            ++exhaustive;
        }
    }
    assert(exhaustive==196608);
    uint64_t vectors=0''')
    # Preserve the canonical replay entry point and explicitly check the
    # actual ISR's scheduling contract before compiling the actual header.
    (tests/'task0027-timer-wait.py').write_text("""from pathlib import Path
import subprocess
import tempfile
root=Path(__file__).resolve().parents[1]
src=(root/'Repetier/HAL.cpp').read_text()
vector=src.split('ISR(TIMER1_COMPA_vect) {',1)[1].split('} // ISR(TIMER1_COMPA_vect)',1)[0]
body=vector.split('if (remaining) {',1)[1].split('} else {',1)[0]
assert 'StepExecutor::serviceCorrectionBetweenSlots();' in body
assert 'delay = remaining - 1U;' in body
assert vector.count('setMotionTimer(delay, remaining != 0);') == 1
assert vector.index('setMotionTimer(delay, remaining != 0);') < vector.rindex('sbi(TIMSK1, OCIE1A);')
assert 'performQueueMove(' not in body and 'performDirectMove(' not in body
assert 'Printer::extrusionOutput.onIdleTick();' not in body
assert 'CompareDeadline::remaining(delay, actual, TIFR1 & _BV(OCF1A))' in src
with tempfile.TemporaryDirectory() as d:
    p=Path(d)/'wait.cpp'; exe=Path(d)/'wait'
    p.write_text("""+repr(replay)+""")
    subprocess.run(['c++','-std=c++11','-O2','-Wall','-Wextra','-Werror','-fsanitize=undefined','-fno-sanitize-recover=all','-I',str(root/'Repetier'),str(p),'-o',str(exe)],check=True)
    subprocess.run([str(exe)],check=True)
""")
    emergency=tests/'task0034-mechanical-emergency.py'
    replace_once(emergency,'vector.index("uint8_t doExit;")',
        'min(vector.index("const uint32_t remaining = stepperWait;"), vector.index("StepExecutor::serviceCorrectionBetweenSlots()"), vector.index("StepExecutor::performDirectMove()"), vector.index("StepExecutor::performQueueMove()"))')
    print('shared Timer1 nominal/CMP deadlines prepared; nominal and idle work preserved')


if __name__=='__main__':main()
