"""Measure actual receive queue occupancy at the #2995 planner entry.

Use the existing unmodified 1a ELF. Initial host windows are 1, 2 and 5 V2 frames.
Only the number sent at the outset differs. Every ACK frees exactly one packet.
"""
from functools import partial
import json
import re
from unittest.mock import patch
import solo_rate_run as trial
from solo_rate_run import group, snapshot


class Credit(trial.Trace):
    def __init__(self,*args,**kw):
        super().__init__(*args,**kw)
        self.credit=5
        self.rx_size=[]
        self.rx=self.img.addr('UsbSerial::rx_')
        assert self.rx==0x526

    def send(self):
        if self.idx!=2:
            return super().send()
        assert not self.sent and not self.irq
        if self.credit==5:
            for c in (1,2):
                saved=group.folder
                group.folder=saved/f'credit{c}'
                group.folder.mkdir()
                alt=snapshot(self)
                alt.credit=c
                alt.send()
                try:
                    alt.run(alt.pc,60000000)
                except group.solo_route.cold_boot.Done:
                    record=alt.record(alt.ee)
                    (group.folder/'wet.json').write_text(json.dumps(record,separators=(',',':'))+'\n')
                else:
                    raise AssertionError('credit window unfinished')
                group.folder=saved
            return super().send()
        assert not self.host and not self.fifo
        self.snapshot()
        self.idx+=1
        for _ in range(self.credit):
            self.queue(self.cy+10000)

    def queue(self, earliest):
        super().queue(earliest)
        assert 1<=len(self.sent)-len(self.acked)<=self.credit

    def boundary(self,pc):
        result=super().boundary(pc)
        if not result and pc==self.planner and self.sent:
            rx=self.rx+256
            self.rx_size.append((self.cy,self.mem[rx],self.mem[rx+1]))
        return result

    def record(self,bank):
        d=super().record(bank)
        assert len(self.rx_size)==len(self.offered)==256
        d['rxSize']=self.rx_size
        d['credit']=self.credit
        return d


if __name__=='__main__':
    args,root,target=group.inputs()
    assert group.identify(root)=='1a'
    symbols=(root/group.joint_auto.BOARD/'symbols.txt').read_text()
    pc,=re.findall(r'^([0-9a-f]+) [0-9a-f]+ [tT] MotionPlanner::prepareCheckedMove\(',symbols,re.M)
    with patch.object(trial,'pauses',(200,275,500),create=True):
        group.run(partial(Credit,ms=0,planner=int(pc,16)),args,root,target)
