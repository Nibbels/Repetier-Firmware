"""Move only the third extra wait in the 98 mm/s block schedule, including five credits."""
from functools import partial
import json
from unittest.mock import patch
from solo_block_serial import Blocks,Combined,group,IMAGES,addresses,run,trial,snapshot

GAPS=(150,175,200,225,240,250,255,260,265,270,275,280,285,290,295,300,305,310,315,320,330,350)


class Through(Exception):
    pass


def resume(src,delay):
    q=snapshot(src)
    q.test=True
    assert len(q.host)==110 and not q.fifo
    assert len(q.sent)==166 and len(q.acked)==161 and len(q.reads)==71+161*22
    start=q.sent[160][1]+40000+delay
    assert q.cy<start and q.acked[-1][-1]+640<=start
    delta=q.sent[161][1]-start
    assert delta>0 and q.sent[161][0]==176
    q.host=[(when-delta,b) for when,b in q.host]
    q.sent[161:]=[(n,a-delta,b-delta) for n,a,b in q.sent[161:]]
    q.ready_next-=delta
    return q


def sample(src,ms,*,shift=0,detail=None):
    q=resume(src,16000*ms+shift)
    start=q.sent[161][1]
    try:
        q.run(q.pc,15000000)
    except Through:
        pass
    else:
        raise AssertionError(('missing G1 162',ms))
    assert q.xyz[0]==1524+4938 and not q.adc.lost_locked and not q.symget('UsbSerial::lossFlags_')
    x=[at for at,a,s,r,p,n in q.pulses if at>q.commands[7] and a==0 and r]
    assert len(x)==4938
    first=x[4875]
    bases=[t for t,pc,*_ in q.observed if pc==0x2d454]
    assert len(bases)>=567 and x[4897]<bases[563]<x[4898]
    cut=next(i for i,row in enumerate(q.rates) if row[0]>x[4898])
    print('GAP',ms,start,q.rates[cut],q.locked[cut],x[-1]-x[-2],flush=True)
    record=dict(ms=ms,start=start,split=src.cy,prefix=q.sent[160:166],depths=q.depths[-100:],
        x=x[4875:],bases=bases[560:],writes=[row for row in q.observed if row[0]>=first],
        rates=q.rates[cut-23:],locked=q.locked[cut-23:],entries=[row for row in q.visits if row[0]>=first],
        edges=[row for row in q.e_edges if row[0]>=first],reads=q.reads[71+161*22:71+166*22],
        timer=[row for row in q.rows[17] if row[-1]>=first],comp=[row for row in q.rows[21] if row[-1]>=first],
        pre=q.offered[159:163],commands=q.commands[166:170])
    if detail is not None:
        detail(q,record)
    return record


class Gap(Blocks):
    test=False
    item=0

    def send(self):
        if self.idx==2:
            assert self.feed==5880 and self.intervals[161]==2440000
            self.intervals[161]=6440000
        Combined.send(self)

    def boundary(self,pc):
        act=super().boundary(pc)
        if act:
            if self.test:
                if self.xyz[0]>=1524+4938:
                    raise Through
            elif self.item<len(GAPS) and len(self.sent)==166 and not self.adc.locked:
                ms=GAPS[self.item]
                if self.cy>=self.sent[160][1]+16000*ms+16000:
                    self.item+=1
                    data=sample(self,ms)
                    (group.folder/f'wait{ms}.json').write_text(json.dumps(data,separators=(',',':'))+'\n')
        return act


if __name__=='__main__':
    args,root,target=group.inputs()
    with patch.dict(group.HEX,{key:v[0] for key,v in IMAGES.items()}):
        name=group.identify(root)
        assert name in ('1a','half')
        planner,run.advance,run.guards=addresses(root)
        assert run.advance==0x312a8
        with patch.object(trial,'pauses',(),create=True):
            group.run(partial(Gap,ms=0,planner=planner),args,root,target)
        (target/'wet.json').rename(target/'wait400.json')
        assert len(list(target.glob('wait*.json')))==len(GAPS)+1
