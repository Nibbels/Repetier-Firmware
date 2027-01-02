"""One-byte phase proof inputs. Trace the RX cursor, guards and timer calls."""
from joint_rx import snapshot
from reloc_x_body import trimmed,Stop
from reloc_fan_body import pack
from pathlib import Path
import json

KEYS='storage guards depths commands received reads eBook e_edges pwm retired sent acked txevents pulses'.split()
BEGIN=144056501
NEAR=(144056820,144056821)
PARSER=(0x2cd24,0x2cdd6,0x2cdda,0x2cdde,0x2cde0,0x2cde2,0x2ce5c,
        0x2ce60,0x2ce64,0x2ce66,0x2ce68,0x2cebc,0x2cec0,0x2cec4,0x2cec6,
        0x2cec8,0x2ceca,0x2ced6,0x2cd8a,0x2cdb8)

def monitor(q,pc):
    if q.irq:return
    if q.cy<=144074500 and pc in PARSER:
        q.cursor.append([q.cy,pc,q.r[24],q.r[25],q.mem[0x62e],q.mem[0x62f]])
    if q.cy>=144175000 and not q.fifo:
        raise Stop

def trial(src,pc,start):
    q=snapshot(src)
    q.seam_trial=start
    q.profile=str(start)
    q.cursor=[]
    q.seam_tap=monitor
    q.retime(start)
    base={k:len(getattr(q,k)) for k in KEYS}
    first={k:len(v) for k,v in q.rows.items()}
    try:
        q.run(pc,200000)
    except Stop:
        pass
    else:raise AssertionError('missing cut')
    assert not q.adc.lost_locked and not q.mem[0x631] and not q.irq and not q.fifo
    q.t5.advance(q.cy-q.epochs[5])
    assert not q.t5.events[2]
    data={k:getattr(q,k)[i:] for k,i in base.items()}
    rows={k:v[first[k]:] for k,v in q.rows.items()}
    data['sent']=q.sent[43:]
    assert q.acked[44][0]==59 and data['retired']
    assert data['received']==[(a,c) for a,b,c in data['reads']]
    assert len(data['reads'])==len(rows[25]) and data['reads'][6][0]==start+4480
    return dict(data,start=start,stop=q.cy,rows=rows,cursor=q.cursor)

def sweep(src,pc):
    assert not src.irq and not src.fifo and src.hold==124399451
    assert len(src.acked)==43 and len(src.sent)==48 and src.pwm
    assert src.sent[43][1]==src.hold+32000000
    assert list(src.host)==[(s+640*i,v) for (_,s,_),frame in
                zip(src.sent[43:],src.packets[43:48],strict=True) for i,v in enumerate(frame,1)]
    first=max(BEGIN+1,src.cy+1)
    assert first<=NEAR[0]<NEAR[1]<first+640
    state=trimmed(src)
    for start in NEAR:
        raw=trial(src,pc,start)
        assert raw==trial(state,pc,start)
        print('ANCHOR',start,raw['guards'][:6],len(raw['cursor']),flush=True)
        (src.out/str(start)).write_text(pack(raw))
    with (src.out/'phase.jsonl').open('x') as out:
        for i in range(640):
            row=trial(state,pc,first+i)
            out.write(pack(row))
            if i%32==0:
                out.flush()
                print('PHASE',i,first+i,flush=True)
