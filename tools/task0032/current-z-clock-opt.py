#!/usr/bin/env python3
"""Optimize the qualified #252 phase clock without changing ownership."""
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
    hdr = src / "ComparePhaseClock.h"
    old = hdr.read_text()
    assert "retryAt(" not in old and "ageAtEpoch_ + int32_t(previousTop) + 1" in old
    hdr.write_bytes(Path(__file__).with_name("compare-phase-clock.h").read_bytes())
    h = src / "ZMotion.h"
    replace_once(h, '''        const uint16_t phase = TCNT1;
        const bool pending = TIFR1 & _BV(OCF1A);
        if (pending)
            return uint32_t(phase) + minimumTicks;
        const uint32_t elapsed = physicalClock_.elapsedLowerBound(phase, false);
        return elapsed >= minimumTicks ? 0 : uint32_t(phase) + minimumTicks - elapsed;''',
        '''        const uint16_t phase = TCNT1;
        const bool pending = TIFR1 & _BV(OCF1A);
        // If a match separated the first phase and flag observations,
        // re-sample after that flag. Never credit a pending compare.
        return physicalClock_.retryAt(pending ? uint16_t(TCNT1) : phase, pending, minimumTicks);''')
    replace_once(h, '''        const uint16_t phase = TCNT1;
        physicalClock_.afterPhysicalEdge(phase, TIFR1 & _BV(OCF1A));''',
        '''        const uint16_t phase = TCNT1;
        const bool pending = TIFR1 & _BV(OCF1A);
        physicalClock_.afterPhysicalEdge(pending ? uint16_t(TCNT1) : phase, pending);''')
    print("optimized saturated accounting, direct retry and post-flag phase resampling")


if __name__ == "__main__":
    main()
