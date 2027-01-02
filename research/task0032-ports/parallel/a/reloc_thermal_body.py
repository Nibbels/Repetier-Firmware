"""Reschedule only the unstarted N58 burst. Follow the actual heater and UART paths."""
from joint_rx import snapshot
from reloc_x_body import trimmed,Stop
from reloc_x_adc_body import PINS,END
from reloc_fan_body import pack

ADC=146509312
ANCHOR=146400000
GRID=tuple(range(ANCHOR-62*640,ANCHOR+170*640,640))
KEYS='storage guards depths commands received reads eBook e_edges pwm retired sent acked txevents pulses grants bedgrants published controllers offers temps txs'.split()

def port(q,pc):
    q.snapshot_port(q.cy,'tap',pc)
    return q.marks.pop()

def sample(q,pc):
    # Before instruction. Observe the actual reserved stamp separately
    # from the newest stamp, even when both ADC readings are identical.
    def word(i):
        return q.r[i]+256*q.r[i+1]
    def mem(i,k):
        return int.from_bytes(bytes(q.mem[i:i+k]),'little')
    reading=pc<0x20000
    ch=q.r[11] if reading else q.r[17]
    ptr=word(8 if reading else 14)
    assert ch in (0,1)
    q.samples32.append((q.cy,pc,ch,ptr,mem(ptr,1),mem(ptr+1,2),q.mem[0x894+ch],
                        mem(0x88e+2*ch,2),mem(0x879+ch*4,4),
                        word(2)+65536*word(4) if reading else word(18),word(24)))

def tap(q,pc):
    if q.irq:return
    if pc in (0x1db26,0x1dbb4,0x2bd14,0x2bd3a):sample(q,pc)
    if not q.after_feed and pc in PINS:
        q.points.append(port(q,pc))
        if pc==END:q.after_feed=True
    if q.after_feed and q.cy>ADC+2816 and not q.fifo and min(q.t,q.b,q.o)>q.cy:
        raise Stop

def trial(src,pc,start):
    q=snapshot(src)
    q.thermal_trial=start
    q.profile=str(start)
    q.points=[]
    q.samples32=[]
    q.after_feed=False
    q.tap_thermal=tap
    q.retime(start)
    base={k:len(getattr(q,k)) for k in KEYS}
    first={k:len(v) for k,v in q.rows.items()}
    try:
        q.run(pc,420000)
    except Stop:
        pass
    else:raise AssertionError(('missing cut',q.cy,start))
    assert q.cy<146680000 and not q.adc.lost_locked and not q.mem[0x631] and not q.fifo and not q.irq
    assert [s['pc'] for s in q.points]==PINS
    q.t5.advance(q.cy-q.epochs[5])
    q.t0.advance(q.cy-q.zero)
    assert not q.t5.events[2] and not q.t0.coalesced[1]
    data={k:getattr(q,k)[i:] for k,i in base.items()}
    rows={k:v[first[k]:] for k,v in q.rows.items()}
    data['sent']=q.sent[43:]
    assert data['received']==[(a,c) for a,b,c in data['reads']]
    assert len(rows[25])==len(data['reads']) and len(data['grants'])==len(data['bedgrants'])==1
    return dict(data,start=start,stop=port(q,q.pc),rows=rows,points=q.points,
                clock=q.t5.due(2)+q.epochs[5],tx=bytes(q.output[len(src.output):]).hex(),
                next=q.host[:1],samples=q.samples32,releaseProof=False)

def rank(d):
    r,h1,h2,w,*_=d['points']
    t,end=r['t'],w['t']
    a,=[v for n,v,i,stamp in d['published'] if n==33248]
    rx=[(x,u) for x,u,c in d['reads'] if t<=x<end]
    tx=[u for f,u,*_ in d['rows'][26] if t<=u<end]
    in_adc=t<=a<end
    distance=min((abs(x-a) for x,u in rx),default=1000000)
    # Prefer the same real controller window with on-wire data and
    # ADC publication. A transmitting IRQ wins over a silent sender.
    return (int(in_adc and bool(rx)),int(bool(rx and tx)),int(bool(rx)),
            int(in_adc),-distance,len(rx),-d['start'])

def sweep(src,pc):
    assert not src.irq and not src.fifo and src.hold==124399451
    assert len(src.acked)==43 and len(src.sent)==48 and src.pwm
    assert src.sent[43][1]==src.hold+32000000 and src.cy<GRID[0]
    assert list(src.host)==[(s+640*i,v) for (_,s,_),frame in
                zip(src.sent[43:],src.packets[43:48],strict=True) for i,v in enumerate(frame,1)]
    probe=snapshot(src)
    probe.t5.advance(probe.cy-probe.epochs[5])
    prefix=dict(port=port(src,pc),last=src.retired[-1],previous=src.rows[17][-1],
                b=len(src.rows[22]),pub=src.published[-1],heat=src.grants[-1],
                bed=src.bedgrants[-1],epoch=src.epochs[3],due=probe.t5.due(2)+probe.epochs[5],
                epochs=src.epochs,fan=src.pwm[-1],ports=list(src.mem[0x62e:0x630]))
    (src.out/'initial.json').write_text(pack(prefix))
    state=trimmed(src)
    state.rows[22]=src.rows[22][:]
    state.published=src.published[:]
    for s in (ANCHOR,GRID[0],GRID[-1]):
        raw=trial(src,pc,s)
        print('CONTROL',s,[r['t'] for r in raw['points']],raw['published'],rank(raw),flush=True)
        assert raw==trial(state,pc,s)
        (src.out/str(s)).write_text(pack(raw))
    best=None
    with (src.out/'grid.jsonl').open('x') as out:
        for i,s in enumerate(GRID):
            d=trial(state,pc,s)
            out.write(pack(d))
            value=rank(d)
            if best is None or value>best:
                best=value
                print('BEST',s,best,flush=True)
            if i%16==0:
                out.flush()
                print('GRID',i,s,flush=True)
    lo=-best[-1]-320
    print('DENSE',lo,best,flush=True)
    for s in (lo,lo+639):
        assert trial(src,pc,s)==trial(state,pc,s)
    with (src.out/'dense.jsonl').open('x') as out:
        for i in range(640):
            row=trial(state,pc,lo+i)
            out.write(pack(row))
            if i%32==0:
                out.flush()
                print('DENSE',i,lo+i,flush=True)
