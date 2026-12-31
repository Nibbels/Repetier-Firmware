"""X44 #2995. Regenerate dispatcher and interrupt-return samples after N237."""
from copy import copy
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxforkboot as boot, wait_rxforkgrid as grid

tc,win=boot.tc,boot.win
HEAD=0x36304
FIRST=23147637


def label(mem,depths):
    """Count retirements from the latest common verified queue position."""
    n=190+sum(old>new and t-tc.p.C>boot.motion.prior.CUTS[-1] for t,old,new,_ in depths)
    # Use the actual front index even between the two queue writes.
    return n+(mem[0x168d]-5-n+20)%40-20


def record(cpu,pc):
    n=label(cpu.mem,cpu.depths)
    # sample() advances only a private timer copy. Trim the append-only
    # Timer0 logs on a shallow probe first. The timer never consults them
    # to update counter0, ocrA, pending matches or flags.
    probe=copy(cpu)
    probe.t0=copy(cpu.t0)
    probe.t0.clears=[]
    probe.t0.events={k:[] for k in cpu.t0.events}
    with patch.object(tc.h,'slot',lambda k:3171+65*((k+5)%40)):
        row=tc.h.sample(probe,pc,n)
    raw=bytes(cpu.mem)+bytes(cpu.r)
    assert len(raw)==8736 and row['memory']==sha256(raw).hexdigest()
    if row['at']==boot.motion.CUTS[cpu.ms][0]:
        boot.checked(cpu.ms,row,raw)
    return row,raw


def validate(ms,rows):
    """Split A returns inside Timer1 from real foreground openings."""
    if ms not in boot.PINS or not rows or sorted(rows)!=list(rows):
        raise ValueError('Different pause or unordered cuts')
    counts=[0,0,0,0]
    for t,row in rows.items():
        if (row['at']!=t or not row['enabled'] or row['skip'] or row['irq'] not in (0,1)
                or not FIRST+ms*16000-18000<=t<=grid.ENDS[ms]):
            raise ValueError('Different or masked cut')
        if row['pc']==HEAD and not row['irq']:
            if row['sp']!=8687:
                raise ValueError('Not the outer loop')
            slot=0
        elif row['irq']:
            if len(row['last17'])!=2 or not 0<t-row['compa'][-1][-1]<=5:
                raise ValueError('Missing interrupted Timer1')
            slot=3
        elif len(row['last17'])==3 and 0<t-row['last17'][2]<=5:
            slot=1
        elif 0<t-row['compa'][-1][-1]<=5:
            slot=2
        else:
            raise ValueError('Expected first enabled instruction after a return')
        counts[slot]+=1
    return counts


def read(directory,ms,pin):
    data=(directory/f'{ms}.json').read_bytes()
    if sha256(data).hexdigest()!=pin:
        raise ValueError('Different fork observations')
    rows={int(k):v for k,v in json.loads(data).items()}
    validate(ms,rows)
    for t,row in rows.items():
        raw=(directory/f'{ms}-{t}').read_bytes()
        if len(raw)!=8736 or sha256(raw).hexdigest()!=row['memory']:
            raise ValueError('Different register or RAM bytes')
    at=boot.motion.CUTS[ms][0]
    boot.checked(ms,rows[at],(directory/f'{ms}-{at}').read_bytes())
    return rows


def capture(directory,*args):
    if not __debug__ or len(args)!=6:
        raise ValueError('Expected six boot inputs with assertions enabled')
    directory.mkdir()
    histories={}
    def finish(ms):
        rows=histories[ms]
        assert boot.motion.CUTS[ms][0] in rows
        raw=(json.dumps(rows,sort_keys=True)+'\n').encode()
        (directory/f'{ms}.json').write_bytes(raw)
        print('BRANCH',ms,len(rows),sha256(raw).hexdigest(),flush=True)
    class Capture(win.watch.Pause):
        split=False
        seen=()

        def observe_fork(self,pc):
            t=self.cy-tc.p.C
            if t<FIRST+16000*self.ms-18000:
                return
            if t>grid.ENDS[self.ms]:
                raise boot.Captured
            if self.skip or not self.flag(7):
                return
            # Keep the first enabled boundary after each Timer1 or A RETI.
            # A can return into Timer1. Never classify that as foreground.
            tag=(len(self.rows[17]),len(self.rows[21]),bool(self.irq))
            if pc!=HEAD and tag==self.seen:
                return
            if self.irq and (self.irq[-1][0]!=17 or len(self.rows[21][-1])!=3 or
                             not 0<self.cy-self.rows[21][-1][2]<=5):
                return
            v=21 if self.irq else 17
            if pc!=HEAD and not (0<self.cy-self.rows[v][-1][2]<=5 or
                                 not self.irq and 0<self.cy-self.rows[21][-1][2]<=5):
                return
            self.seen=tag
            row,raw=record(self,pc)
            histories[self.ms][t]=row
            (directory/f'{self.ms}-{t}').write_bytes(raw)
            if t==boot.motion.CUTS[self.ms][0] or t<FIRST+16000*self.ms+110000:
                print('STATE',self.ms,t,hex(pc),row['irq'],row['xyz'][0]+1372,flush=True)

        def boundary(self,pc):
            if self.split:
                self.observe_fork(pc)
            act=super().boundary(pc)
            if act and not self.split and len(self.sent)==222:
                self.split=True
                self.reference=bytes(self.mem)
                for ms in (275,200,500):
                    alt=win.snapshot(self)
                    alt.ms=ms
                    histories[ms]={}
                    try:
                        alt.run(alt.pc,30000000)
                    except boot.Captured:
                        finish(ms)
                        continue
                    raise AssertionError('Incomplete branch')
                histories[0]={}
            return act
    # Common boot and split are identical to the four N238 entry samples.
    try:
        win.simulate(*args,None,Capture)
    except boot.Captured:
        finish(0)
        return
    raise AssertionError('Incomplete common run')


if __name__=='__main__':
    capture(*(Path(f).resolve() for f in sys.argv[1:]))
