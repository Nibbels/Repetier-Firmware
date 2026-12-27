"""One isolated pacing experiment using the existing ShortRun storage."""
from hashlib import sha256
from pathlib import Path
import sys
from unittest.mock import patch
import solo_primary_build as xy


def change(text,rule):
    assert rule in ('growth','reference')
    if rule=='reference':
        return text
    edits=(('uint16_t rate, steps;\n    uint8_t axis, count;',
            '''uint16_t rate;
    // The accumulator is stored only up to 256 - maxSteps. The sum
    // including the next command still needs the full 16-bit temporary.
    uint8_t steps, initial, axis, count;'''),
           ('supply.windowStart=now;', 'supply.initial=queued;\n    supply.windowStart=now;'),
           ('return rate-(rate-sample)/4;', '''// Do not take a fully growing publication window as an
        // unrestricted estimate of external supply. Keep the low-buffer
        // and deep-buffer rules intact.
        const uint16_t fall=(rate-sample)/4;
        if (queued>=reserveDepth && queued==initial+count && fall>rate/8)
            return withReserve(rate);
        return rate-fall;'''),
           ('supply.steps=steps;', '''static_assert(256-ShortRun::maxSteps<=UINT8_MAX, "stored short window");
                supply.steps=uint8_t(steps);'''))
    for old,new in edits:
        assert text.count(old)==1
        text=text.replace(old,new)
    return text


def generate(src,tree,group,kind):
    assert group==1 and kind in ('growth','xygrowth')
    (xy.generate if kind=='xygrowth' else xy.original)(src,tree,group,'plain')
    path=tree/'Repetier/MotionPlanner.cpp'
    assert sha256(path.read_bytes()).hexdigest()=='f605ae95aa912cde195acbcc2383363effb0e1079dcee3e321e328f9607efbcf'
    path.write_text(change(path.read_text(),'growth'))


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=5 or sys.argv[4] not in ('growth','xygrowth'):
        raise SystemExit('Supply clean #2995 root, arduino-cli, new directory and growth|xygrowth')
    with patch.object(xy.base,'generate',generate):
        xy.base.build(*(Path(x).resolve() for x in sys.argv[1:4]),1,sys.argv[4])
