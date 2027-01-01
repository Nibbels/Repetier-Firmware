"""Reschedule a single credited packet at four measured offsets.
Keep the history from the first missed input through controller entry.
"""
import json
from joint_rx import snapshot
from reloc_x_body import trimmed,Stop,KEYS,H,W,FEED,END

FIRST=182877765
LATE=183450000
B=183340544
RENEW=0x2c846
PINS=[0x3516a,H,H,W,RENEW,FEED,END]


def monitor(q,pc):
    if q.irq:
        k=q.irq[-1][0]
        if k==22 and len(q.rows[22])==42240:
            q.bp.append(pc)
            if pc==0x2b80e:q.fanbyte.append(q.mem[0x7f7])
        if k==21:
            if pc==21*4:q.ap.append([])
            q.ap[-1].append(pc)
    elif not q.returned and pc in PINS:
        q.points.append(q.port(pc))
        if pc==END:q.returned=True
    if not q.returned or q.fifo or q.irq:
        return
    if q.cut is None:
        q.cut=dict(start=q.stage,stop=q.port(pc),points=q.points,
                   rows={k:v[q.first[k]:] for k,v in q.rows.items()},
                   **{k:getattr(q,k)[i:] for k,i in q.base.items()})
    if q.stage!=LATE and q.cy<=q.stage+12160+1280:
        return
    if min(q.t,q.b,q.o)<=q.cy or q.mem[0x6e]&2 and q.next_a<=q.cy:
        return
    raise Stop


def trial(src,pc,start):
    q=snapshot(src)
    q.stage=start
    q.track=monitor
    q.points=[]
    q.returned=False
    q.base={k:len(getattr(q,k)) for k in KEYS}
    q.ap=[];q.bp=[];q.fanbyte=[];q.cut=None
    q.first=first={k:len(v) for k,v in q.rows.items()}
    packet=q.packets[182]
    assert len(packet)==19
    assert q.sent[-1]==(197,LATE,LATE+12160) and q.ready_next==LATE+12160
    assert q.host==[(LATE+i*640,v) for i,v in enumerate(packet,1)]
    assert start>=q.cy and start>=FIRST-640
    q.ready_next=start+12160
    q.sent[-1]=(197,start,q.ready_next)
    q.host=[(start+i*640,v) for i,v in enumerate(packet,1)]
    try:
        q.run(pc,250000)
    except Stop:
        pass
    else:
        raise AssertionError('missing return')
    rows={k:v[first[k]:] for k,v in q.rows.items()}
    data={k:getattr(q,k)[i:] for k,i in q.base.items()}
    assert q.sent[-1][0]==197 and q.acked[-1][0]==192
    assert [s['pc'] for s in q.points]==PINS
    assert not rows[26]
    assert len(data['grants'])==len(data['bedgrants'])==1
    s=q.port(q.pc)
    assert not s['loss'] and not s['tx'] and not s['ctrl']&32
    assert len(data['reads'])==(0 if start==LATE else 19)
    assert data['received']==[(a,c) for a,b,c in data['reads']]
    assert data['received']+list(q.host)==[(start+i*640,v) for i,v in enumerate(packet,1)]
    assert len(rows[25])==len(data['reads'])
    for (a,b,c),(f,u,v) in zip(data['reads'],rows[25],strict=True):
        assert a==f and u+33==b and v==u+82 and b-a<1280
    q.t0.advance(q.cy-q.zero)
    assert not q.t0.coalesced[1] and not q.adc.lost_locked
    assert q.cut is not None
    tail=dict(start=start,stop=s,ap=q.ap,bp=q.bp,fan=q.fanbyte,
              rows={k:v[len(q.cut['rows'][k]):] for k,v in rows.items()},
              **{k:v[len(q.cut[k]):] for k,v in data.items()})
    return q.cut,tail


def starts(control):
    r,a,b=[s['t'] for s in control['points'][:3]]
    # Put byte 10 within one byte-time of each control point.
    groups=[r,a-6400,B-6400,b-6400]
    assert all(r<=x for x in groups)
    assert len({x+k for x in groups for k in range(640)})==2560
    return groups


def sweep(src,pc):
    assert pc==0x3516a and not src.fifo and not src.irq
    print('PORT',src.port(pc),src.acked[-1],src.sent[-1],flush=True)
    state=trimmed(src)
    state.rows[22]=src.rows[22][:]
    state.published=src.published[:]
    ctrl,late=trial(src,pc,LATE)
    print('CONTROL',[(s['pc'],s['t'],s['motion']) for s in ctrl['points']],
          ctrl['e_edges'],ctrl['published'],flush=True)
    groups=starts(ctrl)
    for start in [LATE,*groups]:
        raw=trial(src,pc,start)
        assert raw==trial(state,pc,start)
        print('CHECK',start,raw[1]['fan'],len(raw[1]['bp']),[len(x) for x in raw[1]['ap']],flush=True)
    prefix={k:getattr(src,k) for k in ('received','reads','commands','acked','sent','eBook','retired',
                                        'e_edges','pulses','grants','bedgrants','txevents','published')}
    prefix.update(rows=src.rows,port=src.port(pc),cut=src.cy)
    (src.out/'prefix.json').write_text(json.dumps(prefix,separators=(',',':'))+'\n')
    with (src.out/'samples.jsonl').open('w') as f,(src.out/'tail.jsonl').open('w') as g:
        g.write(json.dumps(late,separators=(',',':'))+'\n')
        f.write(json.dumps(ctrl,separators=(',',':'))+'\n')
        for origin in groups:
            for i in range(640):
                data,tail=trial(state,pc,origin+i)
                g.write(json.dumps(tail,separators=(',',':'))+'\n')
                f.write(json.dumps(data,separators=(',',':'))+'\n')
                if i%80==0:
                    f.flush();g.flush()
                    print('GROUP',origin,i,flush=True)
