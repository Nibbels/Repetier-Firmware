"""Reschedule only the credited N88. Compare every byte and IRQ through WDR return."""
from joint_rx import snapshot
from reloc_thermal_body import PINS,KEYS,END,port,sample,pack,trimmed,Stop
from reloc_active_fan import HOLD

FLAG=148082176
SLOTS=(1,10,19)
REG=148114560

def tap(q,pc):
    if q.irq:return
    if pc in (0x1db26,0x1dbb4,0x2bd14,0x2bd3a):sample(q,pc)
    if not q.after_feed and pc in PINS:
        q.points.append(port(q,pc))
        if pc==END:q.after_feed=True
    if not q.after_feed or q.fifo or q.cy<=FLAG+2816:return
    if q.trial!=HOLD and q.cy<=q.trial+12160:return
    if min(q.t,q.o,q.b)<=q.cy or q.mem[0x6e]&2 and q.next_a<=q.cy:return
    raise Stop

def trial(src,pc,start):
    q=snapshot(src)
    q.trial=start
    q.tap=tap
    q.samples32=[]
    q.points=[]
    q.after_feed=False
    q.sent[-1]=(88,start,start+12160)
    q.ready_next=start+12160
    q.host=[(start+640*j,v) for j,v in enumerate(q.packets[73],1)]
    base={k:len(getattr(q,k)) for k in KEYS}
    first={k:len(v) for k,v in q.rows.items()}
    try:
        q.run(pc,250000)
    except Stop:
        pass
    else:raise AssertionError(('no cut',q.cy,start))
    assert not q.irq and not q.fifo and not q.mem[0x631] and not q.adc.lost_locked
    assert [r['pc'] for r in q.points]==PINS
    q.t5.advance(q.cy-q.epochs[5])
    q.t0.advance(q.cy-q.zero)
    assert not q.t5.events[2] and not q.t0.coalesced[1]
    data={k:getattr(q,k)[i:] for k,i in base.items()}
    rows={k:v[first[k]:] for k,v in q.rows.items()}
    assert data['received']==[(x,c) for x,u,c in data['reads']]
    assert len(rows[25])==len(data['reads']) and len(data['grants'])==len(data['bedgrants'])==1
    return dict(data,start=start,stop=port(q,q.pc),rows=rows,points=q.points,samples=q.samples32,
                clock=q.t5.due(2)+q.epochs[5],next=q.host[:1],releaseProof=False)

def sweep(src,pc,heater=False):
    assert src.sent[-1]==(88,HOLD,HOLD+12160) and src.acked[-1]==(83,148018989)
    assert list(src.host)==[(HOLD+j*640,v) for j,v in enumerate(src.packets[73],1)]
    assert not src.fifo and src.cy<FLAG-12160
    probe=snapshot(src)
    probe.t5.advance(probe.cy-probe.epochs[5])
    prefix=dict(port=port(src,pc),last=src.retired[-1],previous=src.rows[17][-1],
                b=len(src.rows[22]),ovf=len(src.rows[23]),pub=src.published[-4:],
                heat=src.grants[-1],bed=src.bedgrants[-1],epoch=src.epochs[3],
                due=probe.t5.due(2)+probe.epochs[5],fan=src.pwm[-1],
                schedule=src.sent[43:],acks=src.acked[43:],ports=list(src.mem[0x62e:0x630]),
                rows={k:[e for e in v if e[0]>=146359003] for k,v in src.rows.items()},
                **{k:getattr(src,k) for k in ('commands','storage','reads','retired','eBook','e_edges')})
    print('PORT',prefix['port'],flush=True)
    (src.out/'initial.json').write_text(pack(prefix))
    state=trimmed(src)
    state.rows[22]=src.rows[22][:]
    state.published=src.published[:]
    windows=([('heater',REG)] if heater else
             [('position-%02d'%k,FLAG-640*k) for k in SLOTS])
    controls=[HOLD,REG,REG+319,REG+639] if heater else [HOLD,FLAG-12160,FLAG-5846,FLAG-1]
    for s in controls:
        raw=trial(src,pc,s)
        print('CONTROL',s,[r['t'] for r in raw['points']],raw['published'],raw['e_edges'],
              raw['sent'],raw['acked'],len(raw['reads']),flush=True)
        assert raw==trial(state,pc,s)
        (src.out/str(s)).write_text(pack(raw))
    for k,begin in windows:
        with (src.out/(k+'.jsonl')).open('x') as out:
            for j in range(640):
                row=trial(state,pc,begin+j)
                out.write(pack(row))
                if j%128==0:
                    out.flush()
                    print('GROUP',k,j,flush=True)
