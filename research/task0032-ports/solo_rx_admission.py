"""Measure every RX opportunity on the intact boot-to-print prefix of each replay."""
from copy import deepcopy
from functools import partial
import json
from pathlib import Path
import sys
from unittest.mock import patch
from joint_rx import snapshot
from solo_endpoint_pause import Pause, solo_route, PINS, validate


class Stats:
    def __init__(self):
        self.origin=self.last=self.lastpc=None
        self.raw=[0]*4096
        self.eligible=[0]*4096
        self.credit=[0]*4096
        self.rx=[]
        self.picks=[]
        self.maxima={}
        self.status=0
        self.stores=0
        self.wide=[]

    def observe(self,q,t,pc,choice):
        if self.last is None:
            self.origin=self.last=t
            self.lastpc=pc
            return
        prev=self.last
        lastpc=self.lastpc
        self.last=t
        self.lastpc=pc
        n=len(q.reads)
        lower=prev+1
        if n:
            due,read,_=q.reads[-1]
            lower=max(lower,due+640,read+1)
        if choice==25:
            self.rx.append((n,prev,t))
        if choice==26:
            self.picks.append((n,prev,t))
        gap=t-prev
        assert 0<gap<4096
        self.raw[gap]+=1
        allowed=max(0,t-lower+1)
        self.eligible[allowed]+=1
        # The previous issued byte and the four other in-flight packets
        # are fixed. A later host response may replace a voluntary pause.
        grant=t+1
        if q.sent and 68<=n<5700:
            packet,pos=divmod(n-68,22)
            if packet<5:
                grant=q.sent[0][1]+640*(n-67)
            elif packet-5<len(q.acked):
                grant=q.acked[packet-5][1]+1280+640*pos
        credited=max(0,t-max(lower,grant)+1)
        self.credit[credited]+=1
        if gap<100:
            return
        region='home' if len(q.commands)<=1 else ('pre' if not q.sent else ('print' if n<5700 else 'end'))
        for kind,count in (('all',gap),('idle',allowed),('v2',credited)):
            key=region+'-'+kind
            if count and (key not in self.maxima or self.maxima[key][0]<count):
                self.maxima[key]=(count,prev,t,lastpc,pc,choice,n)
        if gap>=1200:
            self.wide.append((prev,t,lastpc,pc,choice,n,allowed,credited))
            if len(self.wide)<6:
                print('WIDE',self.wide[-1],flush=True)


class Admission(Pause):
    split=False
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.stats=Stats()

    def read(self,a):
        if self.started and a in (0xc0,0xc6):
            assert self.irq and self.irq[-1][0]==25 and not self.flag(7)
            assert self.pc==(0x29f80 if a==0xc0 else 0x29f84)
            if a==0xc0:
                self.stats.status+=1
        return super().read(a)

    def write(self,a,v):
        if self.started:
            if a==0xc1:
                assert v&0x90==0x90
                self.stats.stores+=1
            assert a!=0xc0
        super().write(a,v)

    def boundary(self,pc):
        t=self.cy
        admit=self.started and not self.skip and self.flag(7)
        act=super().boundary(pc)
        if admit:
            assert self.mem[0xc1]&0x90==0x90
            choice=self.pc//4 if act else 0
            assert choice in (0,17,21,22,23,25,26)
            if choice in (0,25,26):
                self.stats.observe(self,t,pc,choice)
        if act and not self.split and len(self.sent)==222:
            self.split=True
            assert not self.adc.locked
            for ms in (200,275,500):
                alt=snapshot(self)
                alt.stats=deepcopy(self.stats)
                alt.ms=ms
                print('FORK',alt.cy,ms,flush=True)
                try:
                    alt.run(alt.pc,30000000)
                except solo_route.cold_boot.Done:
                    alt.record(alt.ee)
                else:
                    raise AssertionError('unfinished split')
        return act

    def record(self,bank):
        d=super().record(bank)
        raw=json.dumps(d,separators=(',',':'))+'\n'
        assert raw.encode()==(source/f'stop{self.ms}.json').read_bytes()
        s=vars(self.stats)
        print('ADMISSION',self.ms,s['maxima'],len(s['wide']),flush=True)
        (folder/f'opportunities{self.ms}.json').write_text(json.dumps(s,separators=(',',':'))+'\n')
        return d


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=9:
        raise SystemExit('Supply FW2992 ZIP2992 BOOT OBJDUMP prepared-dir ZIP2995 traces-dir new-dir')
    *args,root,archive,source,folder=(Path(x).resolve() for x in sys.argv[1:])
    folder.mkdir()
    validate(root,archive)
    start=solo_route.start
    with patch.object(start,'synthetic',partial(start.synthetic,with_bed_pid=True)):
        solo_route.simulate(*args,root,'mesh',folder/'replay.json',PINS,0x3B2EC,partial(Admission,ms=0))
