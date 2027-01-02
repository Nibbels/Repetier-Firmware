"""Continue selected fan/ADC phases to normal shutdown on both images.
Use the same boot arguments as reloc_fan.py, with a fresh output directory.
"""
from contextlib import ExitStack
from hashlib import sha256
import os
from pathlib import Path
import sys
import traceback
from unittest.mock import patch

from joint_rx import cold_boot,snapshot
from reloc_fan import Fan,LATE,cc
from reloc_fan_body import body,pack,prefix

STARTS=(183328959,183330879,183328574,183334698)


def observe(q,pc):
    if not q.irq and pc in (q.tag,0x20c5c,0x20910,0x2c846,0x2c876,0x35440):
        q.post.append(q.port(pc))


def capture(q,pc):
    if not q.irq and pc in (0x2c846,0x2c876,0x35440):observe(q,pc)
    try:body.monitor(q,pc)
    except body.Stop:
        # Keep running in the same interpreter invocation at the WDR
        # return, without a second selection at this instruction boundary.
        assert q.cut['stop']==q.port(pc)==q.points[-1]
        assert len(q.cut['reads'])==19 and q.cy>q.stage+12160+1280
        assert all(len(q.rows[k])==q.first[k]+len(v) for k,v in q.cut['rows'].items())
        q.track=observe


def follow(src,pc,start):
    q=snapshot(src)
    q.stage=start
    q.track=capture
    q.points=[];q.post=[];q.returned=False
    q.base={k:len(getattr(q,k)) for k in body.KEYS}
    q.ap=[];q.bp=[];q.fanbyte=[];q.cut=None
    q.first={k:len(v) for k,v in q.rows.items()}
    packet=q.packets[182]
    assert len(packet)==19
    assert q.sent[-1]==(197,LATE,LATE+12160) and q.ready_next==LATE+12160
    assert q.host==[(LATE+i*640,v) for i,v in enumerate(packet,1)]
    assert start>=q.cy and start>=q.acked[-1][1]+640
    q.ready_next=start+12160
    q.sent[-1]=(197,start,q.ready_next)
    q.host=[(start+i*640,v) for i,v in enumerate(packet,1)]
    original=q.ee[:]
    old=type(q).write
    transitions=[]
    def record(self,a,v):
        before=self.mem[a] if a in (0x1697,0x16f4,0x128) else None
        old(self,a,v)
        if before is not None:
            transitions.append([self.cy,self.pc-4,a,before,v,len(self.commands),
                                self.mem[0x1697],self.mem[0x16f4],self.get(0x128,2)])
    type(q).write=record
    try:
        q.run(pc,150000000)
    except cold_boot.Done:
        pass
    else:raise AssertionError('missing job end')
    q.t5.advance(q.cy-q.epochs[5])
    assert not q.t5.events[2] and not q.adc.lost_locked
    state=q.port(q.pc)
    assert not state['loss'] and not state['rx'] and not state['tx'] and not state['motion']
    print('END',state,flush=True)
    data=q.record(original)
    data.update(start=start,changes=transitions,finish=state,marks=q.post,pwm=q.pwm,
                fan_writes=q.fan_writes,epoch5=q.epochs[5],timer5=q.t5.events[2],
                cut=q.cut,bp=q.bp,ap=q.ap,fanbyte=q.fanbyte)
    (q.out/str(start)).write_text(pack(data))
    print('POST',start,state['t'],state['xyz'],state['net'],len(q.post),flush=True)


def sweep(src,pc):
    assert sha256(pack(prefix(src,pc)).encode()).hexdigest()=='08283d0ba32d0c476421bb8e9b3c3136bdd667887ca96654c4303a0a2452022a'
    for start in STARTS:
        pid=os.fork()
        if pid:
            status=os.waitpid(pid,0)[1]
            assert not status,(start,status)
            continue
        try:
            sys.stdout=sys.stderr=(src.out/(str(start)+'.log')).open('x')
            follow(src,pc,start)
        except BaseException:
            traceback.print_exc()
            os._exit(1)
        os._exit(0)


class Follow(Fan):
    def boundary(self,pc):
        if self.stage is None and pc==0x3516a and self.cy>=183000000:
            sweep(self,pc)
            raise cc.c.pair.Finished
        return super().boundary(pc)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=8:raise SystemExit(__doc__)
    from solo_endpoint_print import Print
    assert Print.write.__code__.co_consts.count(0x28)==1
    with ExitStack() as stack,patch.object(cc,'Probe',Follow):
        cc.site.replace(stack,Print.write,{0x28:0x08})
        cc.run(*(Path(x).resolve() for x in sys.argv[1:]))
