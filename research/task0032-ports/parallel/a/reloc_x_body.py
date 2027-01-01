"""Run N138 with the other inputs of the X44 ack replay unchanged."""
import json
from joint_rx import snapshot

def trimmed(src):
    # Diagnostic histories are not consumed by firmware. Keep the active
    # interrupt rows, ADC channel and the two independent PWM counters.
    t=snapshot(src)
    for name in ('calls','edges','frames','partitions','t3reads','reads','received','comp_hits','published','polls','restarts','fan','mask','e_controls','e_edges','pulses','trigger','checkpoints','deferred','nested','grants','x4','loops'):
        values=getattr(t,name)
        setattr(t,name,values[-1:])
    for n,r in t.rows.items():
        t.rows[n]=r[-1:] if n!=22 else r[-(1+(len(r)-1)%96):]
    t.pre=t.pre[-(1+(len(t.pre)-1)%125):]
    for timer in (t.t0,t.t3,t.t5):
        timer.events={bit:l[-1:] for bit,l in timer.events.items()}
        timer.clears=timer.clears[-1:]
    t.adc.starts=t.adc.starts[-1:]
    t.adc.completions=t.adc.completions[-1:]
    t.adc.reads=t.adc.reads[-1:]
    return t


R=172094637
LF=172096174
H=0x2bcb0
W=0x3543c
FEED=0x2c876
END=W+4
LATE=64000
KEYS='received reads pulses txevents eBook e_edges retired commands grants bedgrants published'.split()

class Stop(Exception):
    pass

def monitor(q,pc):
    if pc in (H,W,FEED,END) and not q.irq:
        q.points.append((pc,q.cy,len(q.fifo),len(q.reads)-q.base['reads'],q.mem[0xc1],q.mem[0x71]))
        if pc==END:
            q.returned=True
    if q.returned and not q.fifo and not q.irq:
        raise Stop

def trial(src,pc,delay):
    q=snapshot(src)
    q.stage=delay
    q.track=monitor
    q.points=[]
    q.returned=False
    q.base={k:len(getattr(q,k)) for k in KEYS}
    first={k:len(v) for k,v in q.rows.items()}
    try:
        q.run(pc,150000)
    except Stop:
        pass
    else:
        raise AssertionError('missing return')
    rows={k:v[first[k]:] for k,v in q.rows.items()}
    data={k:getattr(q,k)[i:] for k,i in q.base.items()}
    assert q.acked[-1]==(133,LF) and q.sent[-1]==(138,LF+delay,LF+delay+19*640)
    assert not any(data[k] for k in ('commands','retired','eBook','e_edges'))
    assert not rows[21] and not q.fifo and not q.irq
    assert len(data['grants'])==len(data['bedgrants'])==1
    assert [p[0] for p in q.points]==[H,H,W,FEED,END],q.points
    s=q.port(q.pc)
    assert not s['loss'] and not s['tx'] and not s['ctrl']&32
    assert bytes.fromhex(s['rx'])==b''.join(q.packets[119:123])+bytes(c for a,b,c in data['reads'])
    assert data['received']==[(a,c) for a,b,c in data['reads']]
    assert data['received']+list(q.host)==[(LF+delay+i*640,v) for i,v in enumerate(q.packets[123],1)]
    assert len(rows[25])==len(data['reads'])
    for (a,b,c),(f,u,v) in zip(data['reads'],rows[25],strict=True):
        assert a==f and u+33==b and v==u+82 and b-a<1280
    q.t0.advance(q.cy-q.zero)
    assert not q.t0.coalesced[1]
    return dict(delay=delay,stop=q.cy,points=q.points,rows=rows,**data)

def sweep(src,pc):
    assert src.cy==R and pc==0x3516a and not src.fifo and not src.irq and not src.host
    print('PORT',src.port(pc),src.acked[-1],src.sent[-1],flush=True)
    state=trimmed(src)
    for delay in (640,LATE,0):
        raw=trial(src,pc,delay)
        print('CONTROL',delay,raw['points'],raw['rows'][26],flush=True)
        assert raw==trial(state,pc,delay)
    last=trial(state,pc,LATE)['stop']-LF-640
    assert 10000<last<LATE
    with (src.out/'delays.jsonl').open('w') as f:
        for i in [LATE,*range(last+1)]:
            data=trial(state,pc,i)
            f.write(json.dumps(data,separators=(',',':'))+'\n')
            if i%500==0:
                f.flush()
                print('DELAY',i,last,flush=True)
