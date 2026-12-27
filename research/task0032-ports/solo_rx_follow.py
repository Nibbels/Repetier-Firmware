"""Re-run all long credited selections to the first gap in back-to-back RX."""
from functools import partial
import json
from pathlib import Path
import sys
from unittest.mock import patch
from solo_rx_nested import Window, Settled, trimmed, snapshot, Pause, validate, solo_route, PINS


def probe(s,first,selection,values):
    q=snapshot(s)
    q.__class__=Window
    q.packet=False
    q.fifo=[]
    q.mem[0xc0]&=127
    q.host=[(first+640*i,v) for i,v in enumerate(values)]
    q.reads=[]
    q.received=[]
    q.rows[25]=[]
    try:
        q.run(q.pc,6000)
    except Settled:
        pass
    else:
        raise AssertionError('no idle RX boundary')
    assert not q.fifo and not q.mem[0xc0]&128 and not q.symget('UsbSerial::lossFlags_')
    assert q.received==[(due,v) for due,t,v in q.reads]
    h=s.mem[s.rx+256]
    assert q.mem[q.rx+256]==(h+len(q.reads))%256 and q.adc.lost_locked==s.adc.lost_locked==0
    assert 2<=len(q.reads)<len(values) and q.rows[25][0][1]==selection
    ages=[]
    for i,((due,t,v),(d,when,end)) in enumerate(zip(q.reads,q.rows[25],strict=True)):
        assert d==due==first+640*i and when+33==t and 33<=t-due<1280
        assert t<end and v==q.mem[q.rx+(h+i)%256]==values[i]
        assert (end<due+640)==(i==len(q.reads)-1)
        ages.append((t-due,end-due))
    return ages


class Follow(Pause):
    split=False
    last=None
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.branches=[]

    def boundary(self,pc):
        if not self.sent:
            return super().boundary(pc)
        t=self.cy
        prev=self.last
        admit=not self.skip and self.flag(7)
        state=None
        if admit and prev is not None and t-prev>=559:
            i=len(self.reads)
            if 68<=i<5700:
                n,pos=divmod(i-68,22)
                if n<5 or n-5<len(self.acked):
                    grant=(self.sent[0][1]+640*(i-67) if n<5 else
                           self.acked[n-5][1]+1280+pos*640)
                    due,r,_=self.reads[-1]
                    first=max(prev+1,grant,due+640,r+1)
                    if first<=t-558:
                        # Both slots can already contain bytes of the old suffix.
                        assert len(self.fifo)<=2 and self.pc==pc
                        assert all(v==data[i+j] for j,(_,v) in enumerate(self.fifo))
                        state=trimmed(self)
        act=super().boundary(pc)
        if admit and (not act or self.pc//4 in (25,26)):
            self.last=t
            if state is not None:
                rows=[probe(state,x,t,data[i:i+8]) for x in range(first,t-558+1)]
                self.branches.append((prev,t,i,first,rows))
                assert rows[0][0][0]==t+33-first
                if len(self.branches)%20==1:
                    print('FOLLOW',self.ms,len(self.branches),i,t,flush=True)
        if act and not self.split and len(self.sent)==222:
            self.split=True
            assert self.pause_origin is None
            for ms in (200,275,500):
                alt=snapshot(self)
                alt.ms=ms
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
        total=sum(len(r[-1]) for r in self.branches)
        print('MATCH',self.ms,len(self.branches),total,flush=True)
        (folder/f'follow{self.ms}.json').write_text(json.dumps(self.branches,separators=(',',':'))+'\n')
        return d


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=9:
        raise SystemExit('Supply FW2992 ZIP2992 BOOT OBJDUMP prepared-dir ZIP2995 traces-dir new-dir')
    *args,root,archive,source,folder=(Path(x).resolve() for x in sys.argv[1:])
    folder.mkdir()
    data=bytes(b for _,_,b in json.loads((source/'stop0.json').read_bytes())['reads'])
    validate(root,archive)
    start=solo_route.start
    with patch.object(start,'synthetic',partial(start.synthetic,with_bed_pid=True)):
        solo_route.simulate(*args,root,'mesh',folder/'replay.json',PINS,0x3B2EC,partial(Follow,ms=0))
