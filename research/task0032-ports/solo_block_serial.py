"""X44 mixed blocks. Binary V2 offers with five credits, full application and real timer order."""
from functools import partial
import json
import struct
from unittest.mock import patch
from joint_rx import snapshot
import solo_endpoint_binary as stream
import solo_reserve_run as run
from solo_reserve_run import Combined,group,trial,IMAGES,addresses
from solo_block_edges import job

FEEDS=(5880,6000,6060,6120,6180,6660,7200,7260)


def commands(f):
    words=job(f).split()
    assert len(words)==1289 and words[:9]==['2','256','0','20','10','10','0','0','0']
    intervals=[int(words[9+i*5])*16 for i in range(256)]
    packets=[]
    for i in range(256):
        x,y,e,v=map(float,words[10+i*5:14+i*5])
        assert y==10 and v==f
        packets.append(stream.encoded(struct.pack('<HHHHfff',0x11cd,0,15+i,1,x,e,v)))
    return packets+stream.packets()[-3:],intervals+[0]*3


class Blocks(Combined):
    def __init__(self,*args,**kw):
        super().__init__(*args,**kw)
        prefix=b'G1 X9.4 F5880'
        assert self.batches[1].count(prefix)==1
        self.batches[1]=self.batches[1].replace(prefix,b'G1 X10 Y10 F5880')
        self.locked=[]
        self.configure(FEEDS[0])

    def configure(self,f):
        self.feed=f
        self.packets,self.intervals=commands(f)

    def send(self):
        if self.idx==2 and self.feed==FEEDS[0]:
            assert not self.irq and not self.sent and self.before_e is None
            for f in FEEDS[1:]:
                alt=snapshot(self)
                alt.configure(f)
                alt.send()
                try:
                    alt.run(alt.pc,90000000)
                except group.solo_route.cold_boot.Done:
                    data=alt.record(alt.ee)
                    (group.folder/f'f{f}.json').write_text(json.dumps(data,separators=(',',':'))+'\n')
                else:
                    raise AssertionError(('incomplete',f))
        super().send()

    def queue(self,earliest):
        # The host can control the interval between packet starts, but
        # cannot observe the instant a G1 is admitted to the planner.
        if self.sent:
            earliest=max(earliest,self.sent[-1][1]+self.intervals[len(self.sent)])
        stream.Stream.queue(self,earliest)

    def boundary(self,pc):
        act=super().boundary(pc)
        if not act and self.sent and pc==0x312e6:
            assert self.irq[-1][0]==17 and not self.flag(7)
            self.locked.append((self.cy,self.get(0xa35,2),self.get(0xa37,2)))
        return act

    def record(self,bank):
        data=super().record(bank)
        data.update(blockFeed=self.feed,locked=self.locked)
        assert len(self.rates)==len(self.locked)
        print('BLOCK',self.feed,self.nete,self.xyz,len(self.rates),data['tx'][-150:],flush=True)
        return data


if __name__=='__main__':
    args,root,target=group.inputs()
    with patch.dict(group.HEX,{key:v[0] for key,v in IMAGES.items()}):
        name=group.identify(root)
        assert name in ('1a','half')
        planner,run.advance,run.guards=addresses(root)
        assert run.advance==0x312a8
        with patch.object(trial,'pauses',(),create=True):
            group.run(partial(Blocks,ms=0,planner=planner),args,root,target)
        (target/'wet.json').rename(target/'f5880.json')
