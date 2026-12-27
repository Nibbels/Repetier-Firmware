"""Measure unchanged integral lead at the original locked observation point."""
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch
import sys
import solo_primary_build as xy


def generate(src,tree,group,kind):
    assert group==1 and kind in ('lead','both')
    (xy.generate if kind=='both' else xy.original)(src,tree,group,'plain')
    path=tree/'Repetier/ExtrusionOutput.h'
    assert sha256(path.read_bytes()).hexdigest()=='ee2a36b444032f5aa1cc4af5dbad35a6d1ab37272508bcabc2e96cb26cda2cae'
    text=path.read_text()
    old='        if (uint16_t(q) && steps<leadSteps_ && pendingSteps_<=0) ++steps;'
    assert text.count(old)==1
    path.write_text(text.replace(old,'''        // A held fraction may still be absorbed when the base pulse arrives.
        const int16_t current=leadSteps_;
        if (steps==current) return;
        if (uint16_t(q) && steps<current && pendingSteps_<=0) ++steps;'''))


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=5 or sys.argv[4] not in ('lead','both'):
        raise SystemExit('Supply clean #2995 root, arduino-cli, new directory and lead|both')
    with patch.object(xy.base,'generate',generate):
        xy.base.build(*(Path(x).resolve() for x in sys.argv[1:4]),1,sys.argv[4])
