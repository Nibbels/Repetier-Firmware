"""Measure gaps between IRQ admission opportunities on six unchanged Solo traces."""
from copy import deepcopy
from functools import partial
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch
from solo_rx_admission import Pause, solo_route, snapshot, validate, PINS
from solo_joint_cpu import PINS as TRACES


class History:
    def __init__(self):
        self.last=None
        self.gaps={}
        self.maximum={}
        self.total=0

    def observe(self,q,t,pc,choice,outer):
        if self.last is not None:
            then,oldpc,oldchoice,oldouter=self.last
            width=t-then
            assert 0<width<4096
            self.gaps[width]=self.gaps.get(width,0)+1
            self.total+=width
            region='print' if 8<=len(q.commands)<265 else 'other'
            for key in (region,region+'-'+str(oldchoice)):
                if width>self.maximum.get(key,(0,))[0]:
                    self.maximum[key]=(width,then,t,oldpc,pc,oldchoice,choice,oldouter,outer)
        else:
            self.origin=t
        self.last=t,pc,choice,outer


class Trial(Pause):
    split=False
    delay=0

    def __init__(self,*args,**kwargs):
        self.hist=History()
        super().__init__(*args,**kwargs)

    def queue(self,earliest):
        if len(self.sent)==223 and self.ms is None:
            assert self.pause_origin is None
            self.pause_origin=max(self.ready_next,earliest)
            super(Pause,self).queue(self.pause_origin+self.delay)
        else:
            super().queue(earliest)

    def boundary(self,pc):
        t=self.cy
        admit=self.started and not self.skip and self.flag(7)
        outer=self.irq[-1][0] if self.irq else 0
        act=super().boundary(pc)
        if admit:
            choice=self.pc//4 if act else 0
            assert choice in (0,17,21,22,23,25,26)
            self.hist.observe(self,t,pc,choice,outer)
        if act and not self.split and len(self.sent)==222:
            self.split=True
            assert not self.adc.locked
            for delay in (1986084,3690019,3200000,4400000,8000000):
                alt=snapshot(self)
                alt.hist=deepcopy(self.hist)
                alt.delay=delay
                alt.ms=None if delay%16000 else delay//16000
                try:
                    alt.run(alt.pc,30000000)
                except solo_route.cold_boot.Done:
                    alt.record(alt.ee)
                else:
                    raise AssertionError('unfinished split')
        return act

    def record(self,bank):
        d=super().record(bank)
        if self.ms is None:
            d['pauseTicks']=self.delay
        raw=json.dumps(d,separators=(',',':'))+'\n'
        assert d['packets'][223][1]-d['before']==self.delay
        assert sha256(raw.encode()).hexdigest()==TRACES[self.delay],self.delay
        h=self.hist
        assert h.total==h.last[0]-h.origin==sum(k*v for k,v in h.gaps.items())
        assert h.origin<d['commands'][7]<d['commands'][-2]<h.last[0]
        for key,(width,start,end,*_) in h.maximum.items():
            if key.startswith('print'):
                assert d['commands'][7]<=start<end<=d['commands'][-2]
        print('JOINT',self.delay,h.maximum['print'],h.maximum['other'],flush=True)
        (folder/f'gap{self.delay}.json').write_text(json.dumps(vars(h))+'\n')
        return d


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=8:
        raise SystemExit('Supply FW2992 ZIP2992 BOOT OBJDUMP prepared-dir ZIP2995 new-dir')
    *args,root,archive,folder=(Path(x).resolve() for x in sys.argv[1:])
    folder.mkdir()
    validate(root,archive)
    with patch.object(solo_route.start,'synthetic',partial(solo_route.start.synthetic,with_bed_pid=True)):
        solo_route.simulate(*args,root,'mesh',folder/'replay.json',PINS,0x3B2EC,partial(Trial,ms=0))
