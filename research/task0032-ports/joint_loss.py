"""Stop each branch on a demonstrated RX loss or the last read.

Leave every unrelated simulator assertion enabled. Never run through
an unmodelled recovery owner to infer the rest of a damaged packet.
"""
import json
import os
import packet_phase as pp


def send(data):
    payload = json.dumps(data).encode()
    assert len(payload)<4096 and os.write(pp.child[3],payload) == len(payload)
    os._exit(0)


def finish(rx):
    original(rx)
    if pp.child is None or pp.child[0] is not rx:
        return
    first = pp.case[0]*22
    if not rx.dropped and len(rx.reads)<first+22:
        return
    assert rx.peripheral_first
    rows = rx.reads[first:]
    assert all(r["value"] == rx.frames[r["id"]]["value"] and
               r["complete"] == pp.child[1] + pp.child[2] + 616 + 640*(r["id"]-first) for r in rows)
    data = [(r["id"]-first,r["readComplete"],r["status"]) for r in rows]
    lost = [(t,i-first) for t,i in rx.dropped]
    send(dict(reads=data,lost=lost,hold=rx.max_shift_hold))


def choose(host, now, begin):
    packet, requested = pp.case
    assert requested is None and pp.child is None and packet==len(host.scheduled)==154
    assert host.credit==127 and host.frame_period==14080
    assert len(host.rx.frames)==packet*22 and 22<=host.outstanding<=110
    ack = host.received[packet-5]
    assert ack["wireComplete"]==17264832 < ack["receivedAt"] <= now < begin
    assert begin==17279859 and begin>=host.scheduled[-1]["wireStart"]+14080
    print("SPLIT",now,begin,host.outstanding,flush=True)
    for delay in range(640):
        rd,wr=os.pipe()
        pid=os.fork()
        if not pid:
            os.close(rd)
            pp.child=host.rx,begin,delay,wr
            return begin+delay
        os.close(wr)
        _,code=os.waitpid(pid,0)
        with os.fdopen(rd,"rb") as f:
            assert code==0,(delay,code)
            obj=json.load(f)
        print("BRANCH",delay,json.dumps(obj),flush=True)
    raise pp.Complete


def install():
    global original
    from usart_rx import UsartRx
    original=UsartRx.finish_read
    UsartRx.finish_read=finish
    pp.choose=choose
