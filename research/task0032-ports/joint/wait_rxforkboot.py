"""X44 #2995. Regenerate the four pre-RX states from one common simulated boot."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxturncut as tc, wait_rxforkx as motion

win=tc.p.r.j.cut.wake.state.x.win
PINS={
    0:'8ed0c4e5e888ed89de3d43e02e6071399504438d6695fdc810c89c6c3a2eb884',
    200:'f6665553228b57e14f5ab5b0ab98261464fddd6458540f0d83d5e9acf14a9010',
    275:'c0e5e99daba4e617804b6bede31c8b512a8d5e890d5cd12d6ff494a58d40d417',
    500:'2fc0dc6d02b6ed7c877b311690b0028e94d2066d50f9a5d85c7c39abec957c2d',
}


class Captured(Exception):
    pass


def checked(ms,row,raw):
    at,pin=motion.CUTS[ms]
    if (len(raw)!=8736 or sha256(raw).hexdigest()!=pin or row['at']!=at or row['memory']!=pin
            or sha256(json.dumps(row,sort_keys=True).encode()).hexdigest()!=PINS[ms]):
        raise ValueError('Different N238 entry',ms)
    return row


def capture(directory,*args):
    if not __debug__ or len(args)!=6:
        raise ValueError('Expected six boot inputs with assertions enabled')
    directory.mkdir()
    class Capture(win.watch.Pause):
        split=False

        def boundary(self,pc):
            if self.split:
                at=self.cy-tc.p.C
                stop=motion.CUTS[self.ms][0]
                if at>stop:
                    raise ValueError('Missed input state')
                if at==stop:
                    assert not self.irq and self.flag(7) and not self.skip
                    raw=bytes(self.mem)+bytes(self.r)
                    n=motion.START[self.ms][3] or 236
                    with patch.object(tc.h,'slot',lambda k:3171+65*((k+5)%40)):
                        row=tc.h.sample(self,pc,n)
                    checked(self.ms,row,raw)
                    (directory/f'{self.ms}-{at}').write_bytes(raw)
                    (directory/f'{self.ms}.json').write_text(json.dumps(row,sort_keys=True)+'\n')
                    raise Captured
            act=super().boundary(pc)
            if act and not self.split and len(self.sent)==222:
                self.split=True
                self.reference=bytes(self.mem)
                for ms in (200,275,500):
                    alt=win.snapshot(self)
                    alt.ms=ms
                    try:
                        alt.run(alt.pc,30000000)
                    except Captured:
                        continue
                    raise AssertionError('Incomplete branch')
            return act
    try:
        win.simulate(*args,None,Capture)
    except Captured:
        for ms,(t,_) in motion.CUTS.items():
            checked(ms,json.loads((directory/f'{ms}.json').read_text()),(directory/f'{ms}-{t}').read_bytes())
        return
    raise AssertionError('Incomplete common run')


if __name__=='__main__':
    capture(*(Path(f).resolve() for f in sys.argv[1:]))
    print('WAIT_RXFORKBOOT',json.dumps(PINS,sort_keys=True))
