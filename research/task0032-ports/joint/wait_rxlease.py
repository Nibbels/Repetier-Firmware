"""X44 #2995. Observe every Timer5 renewal, including the final unrenewed tail."""
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxwindow as win, wait_rxchain as chain

DIV,TOP,AFTER = 256,12500,0xefd2
PINS = {
    0:'06280fb9d84c6ceee36141d07ee51d277d24d0e211a4ffb2fe4d8ee573d0dd5c',
    200:'8441868f22b010adbd7e94d9bec3d3bd154b70ed60841ae6c3b952c47bf37aa1',
    275:'511a4017c8691b0a390351359a984f2438d14c060d13ae1b1bda95e96f003dbc',
    500:'0546cb9a132d3e26f0f77b8c7c693df3361a65b0a6d4ddc995e73bf7e7cde3c0',
}


class Observer(win.Whole):
    def __init__(self,*args,**kwargs):
        self.renewals = []
        super().__init__(*args,**kwargs)

    def write(self,a,v):
        super().write(a,v)
        if a==0x128 and self.t5 is not None:
            self.renewals.append((self.cy,self.pc,self.get(0x128,2),self.t5.counter))

    def record(self,bank):
        self.t5.advance(self.cy-self.epochs[5])
        assert self.phase==0 and self.loaded==len(self.renewals)
        trace = self.epochs[5],self.cy,self.t5.events[2],self.renewals
        data = super().record(bank)
        with (self.folder/f't5-{self.ms}.json').open('x') as out:
            out.write(json.dumps(trace,separators=(',',':'))+'\n')
        return data


def capture(source,previous,loader,objdump,root,archive,out):
    out.mkdir()
    class Recorder(Observer):
        folder = out
    win.simulate(source,previous,loader,objdump,root,archive,out/'pause-0.json',Recorder)


def periods(start,stop,flags,writes):
    """Model the compare independently on the unwrapped global prescaler grid."""
    assert not flags and 0<start<stop and writes
    base = start//DIV
    then = start
    equality = base+TOP
    margins = []
    for row in [*writes,None]:
        if row is None:
            at = stop
        else:
            at,pc,target,counter = row
            assert pc==AFTER and 0<=target<65536 and 0<=counter<65536
        assert then<at<=stop
        # The compare flag follows equality by one tick. TCNT=OCR-4
        # already fails the five-count guard in the linked routine.
        remaining = (equality+1)*DIV-at
        assert remaining>5*DIV
        margins.append((remaining,then,at))
        if row is not None:
            assert counter==(at//DIV-base)%65536
            distance = (target-counter)%65536
            assert distance in (TOP-1,TOP)
            equality = at//DIV+distance
            then = at
    closest,a,b = min(margins)
    return dict(count=len(writes),minFlag=closest,minGuard=closest-5*DIV,
                closest=[a,b],maxGap=max(t-s for left,s,t in margins),last=margins[-1][0])


def check(out):
    if not __debug__:
        raise ValueError('Assertions required')
    rows = []
    for ms in win.watch.DELAYS:
        assert sha256((out/f'rx-{ms}.json').read_bytes()).hexdigest()==chain.PINS[ms]
        raw = (out/f't5-{ms}.json').read_bytes()
        assert sha256(raw).hexdigest()==PINS[ms]
        record = json.loads(raw)
        assert record[0]==10339106
        rows.append(dict(ms=ms,sha=sha256(raw).hexdigest(),stop=record[1],**periods(*record)))
    assert [r['count'] for r in rows]==[88,89,89,91]
    assert all(r['minGuard']==1463422 and r['maxGap']==1735287 for r in rows)
    return dict(runs=rows,releaseProof=False,physicalAcceptance=False)


if __name__=='__main__':
    parser = win.arguments()
    config = vars(parser.parse_args())
    capture(**config)
    print('WAIT_RXLEASE',json.dumps(check(config['out']),sort_keys=True))
