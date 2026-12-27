"""Credited N20 during the three #2995 Solo ramp replays. No original suffix overwritten."""
from functools import partial
import json
from pathlib import Path
import struct
import sys
from unittest.mock import patch
from solo_ramp import Ramp, encoded, PINS, validate, solo_route
from solo_rx_follow import probe, trimmed
from solo_rx_nested import snapshot, Settled, Window


data=b''.join(encoded(struct.pack('<HHHH',0x1083,0,n,105)) for n in range(20,23))


def burst(s,first):
    q=snapshot(s)
    q.__class__=Window
    q.packet=True
    assert not q.host and not q.fifo
    q.host=[(first+640*i,v) for i,v in enumerate(data)]
    q.reads=[]
    q.received=[]
    q.rows[25]=[]
    try:
        q.run(q.pc,40000)
    except Settled:
        pass
    else:
        raise AssertionError('no idle RX boundary')
    assert not q.host and not q.fifo and not q.mem[0xc0]&128
    assert not q.symget('UsbSerial::lossFlags_') and q.adc.lost_locked==0
    assert q.received==[(due,v) for due,t,v in q.reads] and len(q.reads)==len(data)
    h=s.mem[s.rx+256]
    assert q.mem[q.rx+256]==(h+len(q.reads))%256
    result=[]
    for i,((due,t,v),(d,when,end)) in enumerate(zip(q.reads,q.rows[25],strict=True)):
        assert d==due==first+640*i and when+33==t and 33<=t-due<1280
        assert t<end and v==q.mem[q.rx+(h+i)%256]==data[i]
        result.append((t-due,end-due))
    return result


class Audit(Ramp):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        d=json.loads(source.read_bytes())
        self.x=[t for t,a,s,r,p,n in d['pulses'] if t>d['commands'][7] and a==0 and r]
        assert len(self.x)==3048
        self.prev=None
        self.brackets=[]
        self.histo=[0]*1280
        self.follow=[]
        self.peak=None
        self.status=0
        self.stores=0

    def read(self,a):
        if self.started and a in (0xc0,0xc6):
            assert self.irq and self.irq[-1][0]==25 and not self.flag(7)
            assert self.pc==(0x29f80 if a==0xc0 else 0x29f84)
            if a==0xc0:
                self.status+=1
        return super().read(a)

    def write(self,a,v):
        if self.started:
            if a==0xc1:
                assert v&0x90==0x90
                self.stores+=1
            assert a!=0xc0
        super().write(a,v)

    def boundary(self,pc):
        if not self.sent or len(self.brackets)==len(self.x):
            return super().boundary(pc)
        t=self.cy
        prev=self.prev
        admit=not self.skip and self.flag(7)
        state=None
        if admit and prev is not None and t>=self.x[0]:
            first=max(prev+1,self.x[0])
            if t-first>=558 and first<=self.x[-1]:
                assert not self.host and not self.fifo and self.pc==pc
                state=trimmed(self)
        act=super().boundary(pc)
        if admit and (not act or self.pc//4 in (25,26)):
            self.prev=t
            if prev is not None and t>=self.x[0]:
                assert self.mem[0xc1]&0x90==0x90 and not act
                assert len(self.acked)==3 and self.acked[-1][1]+1280<=first
                assert self.reads[-1][0]+640<=first and self.reads[-1][1]<first
                last=min(t,self.x[-1])
                assert 0<=t-first<1247 and first<=last
                self.histo[t-first+1]+=1
                edge=self.x[len(self.brackets)]
                if edge<=t:
                    assert prev<edge
                    self.brackets.append((prev,edge,t))
                if state is not None:
                    rows=[probe(state,d,t,data) for d in range(first,min(last,t-558)+1)]
                    self.follow.append((prev,t,first,rows))
                    if self.peak is None or t-first>self.peak[0]:
                        self.peak=t-first,first,burst(state,first)
                        print('PEAK',self.case,t-first+33,first,len(rows),flush=True)
        return act

    def record(self,bank):
        d=super().record(bank)
        raw=json.dumps(d,separators=(',',':'))+'\n'
        assert raw.encode()==source.read_bytes()
        audit=dict(case=self.case,status=self.status,stores=self.stores,brackets=self.brackets,
                   histo=self.histo,follow=self.follow,peak=self.peak)
        (folder/f'{self.case}-rx.json').write_text(json.dumps(audit,separators=(',',':'))+'\n')
        print('MATCH',self.case,len(self.brackets),len(self.follow),sum(len(f[-1]) for f in self.follow),flush=True)
        return d


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=10 or sys.argv[1] not in ('wet','dry','split'):
        raise SystemExit('Supply wet|dry|split FW2992 ZIP2992 BOOT OBJDUMP prepared-dir ZIP2995 traces-dir new-dir')
    *args,root,archive,traces,folder=(Path(x).resolve() for x in sys.argv[2:])
    folder.mkdir(exist_ok=True)
    source=traces/(sys.argv[1]+'.json')
    path=folder/source.name
    assert not path.exists() and not (folder/f'{sys.argv[1]}-rx.json').exists()
    validate(root,archive)
    start=solo_route.start
    with patch.object(start,'synthetic',partial(start.synthetic,with_bed_pid=True)):
        solo_route.simulate(*args,root,'mesh',path,PINS,0x3B2EC,partial(Audit,case=sys.argv[1]))
