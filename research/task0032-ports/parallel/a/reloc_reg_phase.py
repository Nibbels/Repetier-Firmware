"""X44 #3006/#1442: genuine forks, no TX from R0 to watchdog entrance.

Inputs as C current_capture.py; starts R0 through R0+639, or explicit
phase indices 0..639. Only the scheduled host burst moves. Results
are partial controller prefixes, not full command/print proofs.
"""
import json
import os
from pathlib import Path
import sys
import traceback
from unittest.mock import patch

from parallel.c import current_capture as cc
import reloc_reg_queue as reg

R0=144860601
CUT=R0-20
PHASES=tuple(range(640))

class Sweep(cc.Probe):
    def __init__(self,*args,out):
        super().__init__(*args,out=out)
        self.next_cut=CUT
        self.anchor=None
        self.heaters=[]
        self.first=None
        self.base=None

    def partition(self):
        assert CUT<=self.cy<CUT+10 and self.profile=='pause'
        assert self.hold==cc.p.ORIGIN and len(self.acked)==43 and len(self.sent)==48
        assert not self.fifo and self.sent[43][1]==cc.p.ORIGIN+32000000
        assert list(self.host)==[(s+640*i,v) for (_,s,_),frame in
                zip(self.sent[43:],self.packets[43:48],strict=True) for i,v in enumerate(frame,1)]
        print('CUT',self.cy,flush=True)
        for phase in PHASES:
            start=R0+phase
            pid=os.fork()
            if pid==0:
                try:
                    sys.stdout=sys.stderr=(self.out/(str(start)+'.log')).open('x')
                    self.profile=str(start)
                    self.start=start
                    self.next_cut=1<<60
                    self.retime(start)
                    self.base=(len(self.received),len(self.reads),len(self.commands),
                               len(self.acked),len(self.eBook),len(self.e_edges),
                               len(self.retired),len(self.output))
                    self.first={k:len(v) for k,v in self.rows.items()}
                    self.schedule_bytes=list(self.host)
                    return
                except BaseException:
                    traceback.print_exc()
                    os._exit(1)
            assert os.waitpid(pid,0)[1]==0 and (self.out/str(start)).is_file(),start
            print('END',phase,flush=True)
        raise cc.c.pair.Finished

    def snap(self,event,pc):
        self.snapshot_port(self.cy,event,pc)
        return self.marks.pop()

    def boundary(self,pc):
        if self.cy>=self.next_cut:
            self.partition()
        act=cc.c.Refill.boundary(self,pc)
        if not self.start or act:
            return act
        if not self.anchor:
            if pc==reg.R:
                assert self.cy==R0
                self.anchor=self.snap('regulator',pc)
                assert self.anchor['ctrl']==0x98 and self.anchor['motion']==2
                assert self.anchor['xyz']==[5054,194,666] and self.anchor['irq']==[]
                assert not any(self.anchor[k] for k in ('rx','tx','fifo','lines','loss'))
                assert self.anchor['z']==(666,668,0,-1,-2) and self.anchor['timsk0']==5
            else:
                assert self.cy<R0
            return act
        assert self.cy<R0+100000, (self.cy,pc)
        assert not self.mem[0xc1]&32
        if pc==0x2bcb0:
            self.heaters.append(self.snap('heater',pc))
        if pc==reg.WATCH and not self.irq:
            self.finish()
        return act

    def finish(self):
        assert self.img.flash.reads>0 and len(self.heaters)==2
        n,m,cmd,ack,e,edges,ret,tx=self.base
        assert (len(self.commands),len(self.acked),len(self.eBook),len(self.e_edges),
                len(self.retired),len(self.output))==(cmd,ack,e,edges,ret,tx)
        final=self.snap('watchdog',reg.WATCH)
        received=self.received[n:]
        reads=self.reads[m:]
        pending=list(self.fifo)
        assert received==self.schedule_bytes[:len(received)]
        assert received==[(a,c) for a,b,c in reads]+pending
        assert not final['loss'] and not final['tx'] and not final['ctrl']&32
        assert bytes.fromhex(final['rx'])==bytes(c for a,b,c in reads)
        self.t0.advance(self.cy-self.zero)
        assert not self.t0.coalesced[1]
        rows={k:v[self.first[k]:] for k,v in self.rows.items()}
        assert not rows[21] and not rows[26]
        data=dict(start=self.start,anchor=self.anchor,heaters=self.heaters,
                  stop=final,received=received,reads=reads,rows=rows,
                  pending=pending,next=self.host[0],releaseProof=False)
        (self.out/self.profile).write_text(json.dumps(data,separators=(',',':'))+'\n')
        raise cc.c.pair.Finished


def run(paths,phases):
    global PHASES
    PHASES=tuple(phases)
    assert PHASES and len(set(PHASES))==len(PHASES) and all(0<=p<640 for p in PHASES)
    with patch.object(cc,'Probe',Sweep):
        cc.run(*paths)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)<8:raise SystemExit(__doc__)
    run(tuple(Path(x).resolve() for x in sys.argv[1:8]),map(int,sys.argv[8:]) if len(sys.argv)>8 else PHASES)
