"""Probe the two eligibility checks for N238 on the intact #2995 Solo program."""
from functools import partial
from pathlib import Path
from unittest.mock import patch
from hashlib import sha256
import json
import sys
from solo_joint_admit import Trial,TRACES,Pause,solo_route,validate,PINS,snapshot


class Probe(Trial):
    def __init__(self,*args,**kwargs):
        self.events=[]
        Pause.__init__(self,*args,**kwargs)

    def boundary(self,pc):
        act=Pause.boundary(self,pc)
        if not act and pc in (0x170ee,0x170f2,0x175e4,0x175e8,0x175ec,0x17600,0x17604,0x171f4):
            self.events.append([self.cy,len(self.commands)+7,pc,self.mem[0x168f],self.r[24],self.pair(18),self.pair(30),int(self.flag(7))])
        if act and not self.split and len(self.sent)==222:
            self.split=True
            assert not self.adc.locked
            for delay in (4400000,1986084,3690019,3200000,8000000):
                alt=snapshot(self)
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
        d=Pause.record(self,bank)
        if self.ms is None:
            d['pauseTicks']=self.delay
        raw=json.dumps(d,separators=(',',':'))+'\n'
        assert d['packets'][223][1]-d['before']==self.delay
        assert sha256(raw.encode()).hexdigest()==TRACES[self.delay],self.delay
        print('PROBE',self.delay,[e for e in self.events if e[1]==238],flush=True)
        (folder/f'probe{self.delay}.json').write_text(json.dumps(self.events)+'\n')
        return d


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=8:
        raise SystemExit('Supply FW2992 ZIP2992 BOOT OBJDUMP prepared-dir ZIP2995 new-dir')
    *args,root,archive,folder=(Path(x).resolve() for x in sys.argv[1:])
    folder.mkdir()
    validate(root,archive)
    with patch.object(solo_route.start,'synthetic',partial(solo_route.start.synthetic,with_bed_pid=True)):
        solo_route.simulate(*args,root,'mesh',folder/'replay.json',PINS,0x3B2EC,partial(Probe,ms=0))
