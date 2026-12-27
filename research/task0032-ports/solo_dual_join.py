"""Extend the pinned N238 sweep to N239, including both lead decisions."""
from pathlib import Path
from functools import partial
from hashlib import sha256
from unittest.mock import patch
import json
import sys
import solo_join_sweep as old
from solo_join_sweep import solo_route, PINS, TRACES, GRID, DELAY, Cut


class Follow(old.Branch):
    def boundary(self,pc):
        if self.xyz[0]<=6796:
            return super().boundary(pc)
        act=old.Probe.boundary(self,pc)
        if not act and pc==0x312a8:
            self.rates.append((self.cy,self.pair(22),self.pair(24),self.get(self.pair(24)+58,2)))
        if act and self.xyz[0]>6827:
            raise Cut
        return act

    def write(self,a,v):
        if 0xa35<=a<0xa39:
            self.stores.append((self.cy,self.pc,a,v,int(self.flag(7)),self.irq[-1][0]))
        super().write(a,v)


def extend(src,i):
    q=old.snapshot(src)
    q.__class__=Follow
    q.rates=[]
    q.stores=[]
    t=src.pause_origin+DELAY+640*i
    old.move(q,t+640)
    try:
        q.run(q.pc,1500000)
    except Cut:
        pass
    else:
        raise AssertionError(('missing second edge',i))
    assert q.xyz[0]==6828 and q.sent[223]==(238,t,t+22*640)
    assert q.adc.lost_locked==0 and not q.symget('UsbSerial::lossFlags_')
    rises=[at for at,a,s,r,p,n in q.pulses if at>q.commands[7] and a==0 and r]
    assert len(rises)==8200
    x,y=rises[8167:8169]
    v,w=rises[-2:]
    assert t<q.commands[230]<x<y<v<w
    if i==0:
        d=json.loads(control.read_bytes())
        assert [at for at,a,s,r,p,n in d['pulses'] if d['commands'][7]<at<=w and a==0 and r]==rises
        for key in ('reads','depths','pulses','extruder'):
            before=getattr(q,key if key!='extruder' else 'e_edges')
            assert [list(r) for r in before if r[0]<=w]==[r for r in d[key] if r[0]<=w]
        assert q.commands==d['commands'][:len(q.commands)]
    print('DOUBLE',i,y-x,w-v,flush=True)
    return dict(index=i,start=t,dispatch=q.commands[230],a=x,b=y,
                probes=[row for row in q.events if row[1]==238],
                second=[row for row in q.events if row[1]==239],
                queue=[r for r in q.depths if src.cy<r[0]<w],
                reads=q.reads[4974:5018],commands=q.commands[230:],slots=rises[8167:],
                rates=q.rates,stores=q.stores,edges=[r for r in q.e_edges if src.cy<r[0]<w])


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=9:
        raise SystemExit('Supply FW2992 ZIP2992 BOOT OBJDUMP prepared-dir ZIP2995 stop275.json new-dir')
    *args,root,archive,control,folder=(Path(x).resolve() for x in sys.argv[1:])
    folder.mkdir()
    assert sha256(control.read_bytes()).hexdigest()==TRACES[DELAY]
    old.validate(root,archive)
    start=solo_route.start
    with patch.object(start,'synthetic',partial(start.synthetic,with_bed_pid=True)), \
         patch.object(old,'sample',extend), patch.object(old,'folder',folder,create=True):
        solo_route.simulate(*args,root,'mesh',folder/'control.json',PINS,0x3B2EC,partial(old.Sweep,ms=500))
