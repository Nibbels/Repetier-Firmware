"""Move one credited N238 burst in one UART-byte increments. Stop after the first X edge."""
from functools import partial
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch
from solo_queue_probe import Probe, Pause, PINS, TRACES, validate, snapshot, solo_route
from solo_rx_peaks import move

DELAY=4400000
GRID=range(-100,51)


class Cut(Exception):
    pass


class Branch(Probe):
    split=True
    def boundary(self,pc):
        act=super().boundary(pc)
        if act and self.xyz[0]>6796:
            raise Cut
        return act


def sample(src,i):
    q=snapshot(src)
    q.__class__=Branch
    delay=DELAY+i*640
    t=src.pause_origin+delay
    move(q,t+640)
    try:
        q.run(q.pc,1500000)
    except Cut:
        pass
    else:
        raise AssertionError('missing X edge')
    assert q.xyz[0]==6797 and q.sent[223]==(238,t,t+22*640)
    assert q.adc.lost_locked==0 and not q.symget('UsbSerial::lossFlags_')
    rises=[at for at,a,s,r,p,n in q.pulses if at>q.commands[7] and a==0 and r]
    assert len(rises)==8169
    x,y=rises[-2:]
    assert t<q.commands[230]<x<y
    trace=dict(index=i,start=t,dispatch=q.commands[230],a=x,b=y,
               probes=[row for row in q.events if row[1]==238],
               queue=[r for r in q.depths if src.cy<r[0]<y],
               reads=q.reads[4974:4996],commands=q.commands[230:])
    if i==0:
        d=json.loads(control.read_bytes())
        assert [at for at,a,s,r,p,n in d['pulses'] if d['commands'][7]<at<=y and a==0 and r]==rises
        for key in ('reads','depths','pulses','extruder'):
            before=getattr(q,key if key!='extruder' else 'e_edges')
            assert [list(r) for r in before if r[0]<=y]==[r for r in d[key] if r[0]<=y]
        assert q.commands==d['commands'][:len(q.commands)]
    print('EDGE',i,t,y-x,flush=True)
    return trace


class Sweep(Pause):
    swept=False
    def boundary(self,pc):
        act=super().boundary(pc)
        if act and not self.swept and self.cy>=147950000 and not self.adc.locked:
            self.swept=True
            assert self.pause_origin==143621339 and self.cy<147957339
            self.events=[]
            with (folder/'grid.jsonl').open('x') as out:
                for i in [0]+[j for j in GRID if j]:
                    out.write(json.dumps(sample(self,i))+'\n')
                    out.flush()
        return act

    def record(self,bank):
        d=super().record(bank)
        raw=json.dumps(d,separators=(',',':'))+'\n'
        assert self.swept and sha256(raw.encode()).hexdigest()==TRACES[8000000]
        return d


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=9:
        raise SystemExit('Supply FW2992 ZIP2992 BOOT OBJDUMP prepared-dir ZIP2995 stop275.json new-dir')
    *args,root,archive,control,folder=(Path(x).resolve() for x in sys.argv[1:])
    folder.mkdir()
    assert sha256(control.read_bytes()).hexdigest()==TRACES[DELAY]
    validate(root,archive)
    start=solo_route.start
    with patch.object(start,'synthetic',partial(start.synthetic,with_bed_pid=True)):
        solo_route.simulate(*args,root,'mesh',folder/'control.json',PINS,0x3B2EC,partial(Sweep,ms=500))
