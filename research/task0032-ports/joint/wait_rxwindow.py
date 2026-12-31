"""X44 #2995. RX decision intervals for the complete fixed host replays."""
from argparse import ArgumentParser
from functools import partial
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_observe as watch
from joint_rx import snapshot


class Decisions(watch.Pause):
    """Observe priorities without changing the existing CPU or its host."""
    rx_floor = None
    rx_status_count = 0

    def start_decisions(self):
        assert self.mem[0xc1]&0x90==0x90 and not self.host and not self.fifo
        self.rx_floor = self.cy
        self.rx_windows = []

    def read(self,a):
        if self.rx_floor is not None and a in (0xc0,0xc6):
            assert self.irq and self.irq[-1][0]==25 and not self.flag(7)
            assert self.pc==(0x29f80 if a==0xc0 else 0x29f84)
            if a==0xc0:
                self.rx_status_count += 1
        return super().read(a)

    def write(self,a,v):
        if self.rx_floor is not None:
            assert a!=0xc0 and (a!=0xc1 or v&0x90==0x90)
        super().write(a,v)

    def boundary(self,pc):
        if self.rx_floor is None:
            if pc!=self.at_loop or self.skip:
                return super().boundary(pc)
            self.start_decisions()
        t = self.cy
        admit = not self.skip and self.flag(7)
        act = super().boundary(pc)
        if admit:
            choice = self.pc//4 if act else 0
            assert choice in (0,17,21,22,23,25,26)
            if choice==25:
                assert self.rx_floor<=self.fifo[0][0]<=t
                self.rx_windows.append((self.rx_floor,t))
            elif choice in (0,26):
                assert not self.fifo
                self.rx_floor = t+1
        return act


class Whole(Decisions):
    split = False

    def boundary(self,pc):
        act = super().boundary(pc)
        if act and not self.split and len(self.sent)==222:
            self.split = True
            for ms in watch.DELAYS[1:]:
                alt = snapshot(self)
                alt.ms = ms
                try:
                    alt.run(alt.pc,30000000)
                except watch.solo_route.cold_boot.Done:
                    alt.record(alt.ee)
                else:
                    raise AssertionError('unfinished split')
        return act

    def record(self,bank):
        data = super().record(bank)
        raw = json.dumps(data,separators=(',',':'))+'\n'
        from joint import wait_actual as actual
        assert sha256(raw.encode()).hexdigest()==actual.PINS[self.ms][0]
        assert len(self.reads)==len(self.rx_windows)==self.rx_status_count
        with (self.folder/f'rx-{self.ms}.json').open('x') as out:
            json.dump(self.rx_windows,out,separators=(',',':'))
            out.write('\n')
        return data


def bounds(reads,rx_windows,limits,steps):
    """Tight componentwise extrema. steps[i] separates bytes i-1 and i."""
    n = len(reads)
    assert n and n==len(rx_windows)==len(limits)==len(steps) and steps[0]==0
    early,late = [],[]
    for i,((due,read,_),(lo,hi),(a,b),gap) in enumerate(zip(reads,rx_windows,limits,steps)):
        assert lo<=due<=hi and a<=due<=b and read==hi+33
        if i:
            assert due-reads[i-1][0]>=gap>=640
            lo = max(lo,early[-1]+gap)
        early.append(max(lo,a))
        late.append(min(hi,b))
    for i in range(n-1,0,-1):
        late[i-1] = min(late[i-1],late[i]-steps[i])
    for (due,read,_),lo,hi in zip(reads,early,late):
        assert lo<=due<=hi and 33<=read-hi<=read-lo<1280
    return list(zip(early,late))


def metrics(reads,spans):
    """Individual byte windows. A tie is charged as two bytes present."""
    assert len(reads)==len(spans)>0
    return dict(bytes=len(reads),movable=sum(lo<hi for lo,hi in spans),
                maxWidth=max(hi-lo for lo,hi in spans),
                maxAge=max(t-lo for (_,t,_),(lo,_) in zip(reads,spans)),
                twoPending=sum(t>=lo for (_,t,_),(lo,_) in zip(reads,spans[1:])))


def simulate(source,previous,loader,objdump,root,archive,out,trial):
    if not __debug__:
        raise ValueError('Assertions required')
    watch.validate(root,archive)
    with patch.object(watch.solo_route.start,'synthetic',partial(watch.archived_bank,archive=previous)):
        watch.solo_route.simulate(source,previous,loader,objdump,root,'mesh',out,watch.PINS,0x3B2EC,
                                  partial(trial,ms=0))


def capture(source,previous,loader,objdump,root,archive,out):
    out.mkdir()
    class Recorder(Whole):
        folder = out
    simulate(source,previous,loader,objdump,root,archive,out/'pause-0.json',Recorder)


def arguments():
    parser = ArgumentParser(description=__doc__)
    for key in ('source','previous','loader','objdump','root','archive','out'):
        parser.add_argument(key,type=Path)
    return parser


if __name__=="__main__":
    capture(**vars(arguments().parse_args()))
