"""One byte for alternating admission intervals in place of the high byte of pending steps."""
from pathlib import Path
import sys
from unittest.mock import patch
import solo_group_build as base

original=base.generate


def edit(text):
    def change(before,after):
        nonlocal text
        assert text.count(before)==1
        text=text.replace(before,after)
    change('    uint16_t rate, steps;', '''    uint16_t rate;
    uint8_t steps, phase; // open sum <= 192, alternating ages in units of 4 ms''')
    change('        const uint16_t elapsed=uint16_t(age);','''        const uint16_t elapsed=uint16_t(age);
        // Equal travels can share a slot. One of each pair may then be
        // admitted promptly while its neighbour waits for a slot. For a
        // complete low-rate window track the sum of every other interval.
        // On each update age includes both halves, so subtract the old sum.
        // An age up to 1000 ms takes at most 250 units. 255 means ineligible.
        if (supply.rate<64 && supply.phase!=255) {
            if (queued!=MoveQueue::capacity-1 || (move.joinFlags & (FLAG_JOIN_EXTRUDING|FLAG_JOIN_RETRACTING)))
                supply.phase=255;
            else
                supply.phase=uint8_t(elapsed/4)-supply.phase;
        }''')
    change('                supply.steps=steps;','                supply.steps=uint8_t(steps);')
    change('        supply.rate=supply.nextRate(sample,queued,move.stepProfile.vMax);','''        uint16_t next=supply.nextRate(sample,queued,move.stepProfile.vMax);
        // Below 64 steps/s even the full one-eighth boost can disappear
        // in the one-eighth integer filter. Require strong asymmetry.
        // Four intervals lose less than four units to timestamp rounding.
        if (intervals==8 && supply.rate<64 && next==supply.rate && sample>next && supply.phase!=255) {
            const uint8_t total=elapsed/4;
            const uint8_t shorter=RMath::min(supply.phase,uint8_t(total-supply.phase));
            if (shorter+4<=total/8) ++next;
        }
        supply.rate=next;''')
    change('    supply.steps=0;', '    supply.steps=0;\n    supply.phase=0;')
    return text


def generate(src,tree,group,kind):
    assert group==1 and kind=='phase'
    original(src,tree,group,'plain')
    path=tree/'Repetier/MotionPlanner.cpp'
    path.write_text(edit(path.read_text()))


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit('Supply clean-source-at-1b16d032 arduino-cli new-dir')
    with patch.object(base,'generate',generate):
        base.build(*(Path(x).resolve() for x in sys.argv[1:]),1,'phase')
