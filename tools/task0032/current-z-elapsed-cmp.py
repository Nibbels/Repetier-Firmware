#!/usr/bin/env python3
"""Replace callback-counted Z correction on a disposable #252 derivative.

The physical clock belongs to ZMotion; a one-byte cadence state replaces
both legacy bytes. Existing motor wake, stop/scan/limit checks and the
geometric step owner remain. Host fixtures without AVR timers still test
the geometric owner; the same cadence helper has a separate time replay
and the actual AVR path is checked using chained linked GPIO traces.
"""
import argparse
from pathlib import Path


def replace_once(path, old, new):
    source = path.read_text()
    assert source.count(old) == 1, (path, old)
    path.write_text(source.replace(old, new))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    a = p.parse_args()
    src = a.root / "Repetier"
    hdr = src / "CmpCadence.h"
    assert not hdr.exists()
    hdr.write_bytes(Path(__file__).with_name("cmp-cadence.h").read_bytes())
    h = src / "ZMotion.h"
    replace_once(h, '#include "ComparePhaseClock.h"', '#include "ComparePhaseClock.h"\n#include "CmpCadence.h"')
    replace_once(h, '    static ComparePhaseClock physicalClock_;',
                 '    static ComparePhaseClock physicalClock_;\n    static CmpCadence correctionCadence_;')
    cpp = src / "ZMotion.cpp"
    replace_once(cpp, 'ComparePhaseClock ZMotion::physicalClock_;',
                 'ComparePhaseClock ZMotion::physicalClock_;\nCmpCadence ZMotion::correctionCadence_;')
    replace_once(cpp, '''    const int32_t pending = pendingCorrection();
    if (!pending || correctionLimited(pending > 0))
        return 0;

    const int8_t direction = pending > 0 ? 1 : -1;
    startPulse(direction);
    appliedCorrection_ += direction;
    return pending;''', '''    const int32_t pending = pendingCorrection();
    if (!pending) {
#ifdef __AVR__
        correctionCadence_.reset();
#endif
        return 0;
    }
#ifdef __AVR__
    // Timer1 is excluded throughout, with IRQs closed during the coherent
    // counter/flag read and the ensuing physical STEP transaction.
    const uint16_t phase = TCNT1;
    if (TIFR1 & _BV(OCF1A))
        return 0;
    const uint32_t elapsed = physicalClock_.elapsedLowerBound(phase, false);
    const uint8_t level = correctionCadence_.level(pending, elapsed);
    if (elapsed < CmpCadence::ticks(level))
        return 0;
#endif
    if (correctionLimited(pending > 0)) {
#ifdef __AVR__
        correctionCadence_.reset();
#endif
        return 0;
    }

    const int8_t direction = pending > 0 ? 1 : -1;
    startPulse(direction);
    appliedCorrection_ += direction;
#ifdef __AVR__
    correctionCadence_.emitted(pending, level);
#endif
    return pending;''')
    replace_once(cpp, '''bool ZMotion::stepPath(Path path, int8_t direction) {
    if (path == Path::Scan) {''', '''bool ZMotion::stepPath(Path path, int8_t direction) {
#ifdef __AVR__
    // A nominal/scan path owns Z now, even if a geometric cancellation
    // suppresses its physical edge. Resume autonomous CMP from rest.
    correctionCadence_.reset();
#endif
    if (path == Path::Scan) {''')
    e = src / "StepExecutor.cpp"
    source = e.read_text()
    begin = source.index('    // We do not want the zCMP')
    end = source.index('\n}', begin)
    old = source[begin:end]
    assert 'static uint8_t waitSteps = 0;' in old and 'waitSteps = mass + stepsPerTimerCall;' in old
    source = source[:begin] + '''    if (!motorWake.readyFor(4)) {
        if (!Printer::isAxisHomed(Z_AXIS) || !Printer::zMotion.correctionCanMove()
            || !ensureMotorsReady(4))
            return;
    }
    // Time and ramp eligibility now live in the sole physical Z owner.
    // No work/callback credits and no catch-up burst on a late service.
    if (Printer::zMotion.stepCorrection())
        ZMotion::finishPulse();''' + source[end:]
    assert 'waitSteps = mass' not in source and 'massWeight' not in source
    e.write_text(source)
    print("elapsed Z CMP cadence installed; geometry/wake/limits and slot transactions preserved")


if __name__ == "__main__":
    main()
