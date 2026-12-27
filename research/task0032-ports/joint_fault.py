"""Finite witness on the unmodified millisecond ACK schedule, packet index 154."""

import json
import os
import packet_phase as pp


def observe(rx, start, delay, output, *, index=3388, since=17280200,
            cutoff=17284000, limit=17288000):
    assert since < cutoff < limit and index == len(rx.frames)
    from foreground_fixture import Foreground
    from nested_e_linked import NestedE
    pp.child = rx, start, delay, output
    mask, run = Foreground.observe_mask, NestedE.run
    marks = []
    first = start + delay + 616

    def trace(clock, vector, entry, *args, **kw):
        done = run(clock, vector, entry, *args, **kw)
        if vector == 17 and entry >= since:
            z = clock.c.symget("ZMotion::physicalClock_", 4, signed=True)
            marks.append([entry,done,z,list(clock.c.edges)])
        return done

    def boundary(fg, now, enabled):
        mask(fg, now, enabled)
        if now < cutoff:
            return
        assert now < limit and fg.clock.rx is rx
        rows = rx.reads[index:]
        assert rows and rx.peripheral_first
        assert all(r["value"] == rx.frames[r["id"]]["value"] and
                   r["complete"] == first + 640*(r["id"]-index) for r in rows)
        spans = [[v["vector"],v["start"],v["end"]] for v in fg.clock.joint_spans
                 if v["end"]>since]
        t3 = fg.peripherals.t3
        assert not any(c["cycle"]>=since for c in t3.clears if c["bit"]==1)
        assert not fg.peripherals.get("heaterLeaseFailed")
        fg.peripherals.power.check_live()
        result = dict(first=first, now=now, marks=marks, spans=spans,
                      reads=[[r["id"]-index,r["readComplete"],r["status"]] for r in rows],
                      lost=[[t,i-index] for t,i in rx.dropped], hold=rx.max_shift_hold,
                      firmware=fg.c.symget("UsbSerial::lossFlags_"))
        data = json.dumps(result).encode()
        assert len(data)<4096 and os.write(output,data)==len(data)
        os._exit(0)

    Foreground.observe_mask = boundary
    NestedE.run = trace


def choose(host, now, begin):
    assert pp.case == (154,None) and pp.child is None
    assert len(host.scheduled)==154 and host.credit==127 and host.frame_period==14080
    assert len(host.rx.frames)==3388 and 22<=host.outstanding<=110
    ack = host.received[149]
    assert ack["wireComplete"]==17264832 < ack["receivedAt"] == now == 17280000
    assert begin==17280001 and begin>=host.scheduled[-1]["wireStart"]+14080
    print("SPLIT",now,begin,host.outstanding,flush=True)
    for delay in [283,282,284]+[d for d in range(640) if d not in (282,283,284)]:
        rd,wr=os.pipe()
        pid=os.fork()
        if not pid:
            os.close(rd)
            observe(host.rx,begin,delay,wr)
            return begin+delay
        os.close(wr)
        _,code=os.waitpid(pid,0)
        with os.fdopen(rd,"rb") as f:
            assert code==0,(delay,code)
            obj=json.load(f)
        print("WITNESS",delay,json.dumps(obj),flush=True)
    raise pp.Complete


def install():
    pp.choose=choose
