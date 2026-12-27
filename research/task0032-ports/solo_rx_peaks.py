"""Move N238 into each of the two maximum credited gaps after voluntary delay."""
from functools import partial
import json
from pathlib import Path
import sys
from unittest.mock import patch
from solo_rx_nested import Window, Settled, trimmed, snapshot, Pause, validate, solo_route, PINS

# Last opportunity, next opportunity, fixed trace sharing this prefix.
PEAKS=((145608062,145609013,200),(147311997,147313019,275))


def move(q,first):
    assert q.cy<first-640 and len(q.host)==110 and not q.fifo
    assert len(q.sent)==228 and len(q.acked)==223 and len(q.reads)==4974
    assert q.acked[-1][-1]+1280<=first
    delta=q.host[0][0]-first
    assert delta>0 and q.sent[223][1]==q.pause_origin+500*16000
    q.host=[(when-delta,b) for when,b in q.host]
    q.sent[223:]=[(n,a-delta,b-delta) for n,a,b in q.sent[223:]]
    q.ready_next-=delta
    q.ms=None


def packet(s,first,selection):
    q=snapshot(s)
    q.__class__=Window
    q.packet=True
    q.host=[(first+640*i,v) for i,v in enumerate(q.packets[223])]
    q.reads=[]
    q.received=[]
    q.rows[25]=[]
    try:
        q.run(q.pc,40000)
    except Settled:
        pass
    else:
        raise AssertionError('no idle RX boundary')
    assert not q.host and not q.fifo and not q.symget('UsbSerial::lossFlags_')
    assert q.received==[(due,v) for due,t,v in q.reads]
    h=s.mem[s.rx+256]
    assert q.mem[q.rx+256]==(h+22)%256 and q.adc.lost_locked==s.adc.lost_locked==0
    assert q.rows[25][0][1]==selection
    ages=[]
    for i,((due,t,v),(d,when,end),b) in enumerate(zip(q.reads,q.rows[25],s.packets[223],strict=True)):
        assert d==due==first+640*i and when+33==t and 33<=t-due<1280
        assert t<end and v==q.mem[q.rx+(h+i)%256]==b
        ages.append(t-due)
    return ages


class Sweep(Pause):
    index=0
    def boundary(self,pc):
        act=super().boundary(pc)
        if act and self.index<len(PEAKS) and self.cy>=PEAKS[self.index][0]-4096:
            prev,t,label=PEAKS[self.index]
            self.index+=1
            q=snapshot(self)
            q.__class__=Pause
            move(q,prev+1)
            try:
                q.run(q.pc,30000000)
            except solo_route.cold_boot.Done:
                trace=q.record(q.ee)
                trace['pauseTicks']=prev+1-640-q.pause_origin
                assert trace['reads'][4974][:2] in ([prev+1,t+33],(prev+1,t+33))
                (folder/f'peak{label}.json').write_text(json.dumps(trace,separators=(',',':'))+'\n')
            else:
                raise AssertionError('unfinished split')
            print('BRANCH',label,self.cy,len(q.reads),flush=True)
            small=trimmed(self)
            rows=[packet(small,x,t) for x in range(prev+1,t+1)]
            for i in (0,-1):
                assert rows[i]==packet(self,(prev+1 if i==0 else t),t)
            assert rows[0]==[r-d for d,r,_ in q.reads[4974:4996]]
            (folder/f'ages{label}.json').write_text(json.dumps(rows,separators=(',',':'))+'\n')
            print('SWEEP',label,len(rows),max(map(max,rows)),flush=True)
        return act

    def record(self,bank):
        d=super().record(bank)
        assert self.index==len(PEAKS)
        assert json.dumps(d,separators=(',',':'))+'\n'==(source/'stop500.json').read_text()
        return d


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=9:
        raise SystemExit('Supply FW2992 ZIP2992 BOOT OBJDUMP prepared-dir ZIP2995 traces-dir new-dir')
    *args,root,archive,source,folder=(Path(x).resolve() for x in sys.argv[1:])
    folder.mkdir()
    validate(root,archive)
    start=solo_route.start
    with patch.object(start,'synthetic',partial(start.synthetic,with_bed_pid=True)):
        solo_route.simulate(*args,root,'mesh',folder/'replay.json',PINS,0x3B2EC,partial(Sweep,ms=500))
