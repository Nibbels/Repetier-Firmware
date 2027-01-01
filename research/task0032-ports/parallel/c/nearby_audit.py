"""Audit N58..64, N55 release and both decisions for a short nearby trace."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from . import nearby, planner, planner_restart, transition, transport, windows_ack


def source(early):
    # Independent reference, clipped from the complete reset run.
    data=Path(early).read_bytes()
    assert sha256(data).hexdigest()==transition.PINS[nearby.ZERO]
    d=json.loads(data)
    z=nearby.ZERO
    keys=('depths','guards','storage','txevents','pulses','extruder')
    result={k:[r for r in d[k] if r[0]>=z] for k in keys}
    result.update(start=z, reads=d['reads'][857:], commands=d['commands'][50:],
                  packets=d['packets'][43:], acks=d['acks'][43:], retired=d['retired'][42:46],
                  rows={k:[r for r in v if r[1]>=z] for k,v in d['rows'].items()})
    return result


def compare(d,ref):
    assert d['start']==nearby.ZERO
    for k in ('depths','guards','storage','pulses','extruder','txevents','commands',
              'reads','packets','acks','retired'):
        assert d[k]==ref[k][:len(d[k])], k
    for k,events in d['rows'].items():
        # The very last call may still be in progress at the stop boundary.
        complete=ref['rows'][k]
        assert events and events[:-1]==complete[:len(events)-1]
        assert events[-1]==complete[len(events)-1][:len(events[-1])]


def response(d):
    # Temperature line and busy are observations, not fixed sender credits.
    writes=[(t,v) for t,pc,tag,v,*_ in d['txevents'] if tag==0xc6]
    prefix=bytes(v for t,v in writes).split(windows_ack.ACK59)[0]
    assert prefix in (windows_ack.ACK58+windows_ack.TEMP,
                      windows_ack.ACK58+windows_ack.TEMP+windows_ack.BUSY)
    required=prefix+windows_ack.ACK59
    assert bytes(v for t,v in writes[:len(required)])==required
    lf=[0]
    for t,v in writes[:len(required)]:
        assert t>=lf[-1]-640
        lf.append(max(t,lf[-1])+640)
    assert d['acks'][:2]==[[58,lf[len(windows_ack.ACK58)]],[59,lf[-1]]]
    posted=[t for t,pc,tag,v,h,*_ in d['txevents'] if tag==0x66a and (v-h)%64==7]
    assert posted[0]<lf[len(windows_ack.ACK58)] and posted[1]<lf[-1]
    return posted[1],lf[-1],len(prefix)-len(windows_ack.ACK58)


def wire(d):
    s=d['start']
    frames=planner.profile()
    block=b''.join(frames[i] for i in range(58,64))
    assert len(block)==102
    times=s
    for i in range(7):
        n=i+58
        if n>=63:
            assert d['acks'][i-5][0]==n-5
            times=max(times,d['acks'][i-5][1]+640)
        end=times+640*len(frames[n])
        assert d['packets'][i]==[n,times,end]
        times=end
    head=[t for t,a,*_ in d['storage'] if a==transport.RX]
    tail=[t for t,a,*_ in d['storage'] if a==transport.TAIL]
    entries=[t for t,a,old,new,pc,q in d['storage'] if a==transport.CMD and new==old+1]
    assert len(head)>=102 and len(tail)>=102
    for i,v in enumerate(block):
        end,read,value=d['reads'][i]
        due,irq,back=d['rows']['25'][i]
        assert end==due==s+(i+1)*640 and value==v
        assert end<=irq and irq+33==read<head[i]<back and head[i]<tail[i]
        assert read-end<1280
    assert tail[6]<entries[0]<d['commands'][0]<tail[7]
    assert tail[25]<entries[1]<d['commands'][1]<tail[26]
    return entries[1],head[25],tail[25]


def audit(d):
    s=d['start']
    adm,stored,consumed=wire(d)
    pending,lf,between=response(d)
    assert s+16640<stored<consumed<adm<pending<lf
    dispatch=d['commands'][1]
    checks=[r for r in d['guards'] if r[1]==59]
    how=planner.decision(checks)
    first=checks[0][0]
    second=None if how=='first' else checks[2][0]
    pubs=[r for r in d['depths'] if r[2]==0x1707a and r[3]==59]
    assert len(pubs)==1
    pub=pubs[0][0]
    assert pending<dispatch<first<=checks[-1][0]<pub
    timer=d['rows']['17']
    w55,w56,w57,w59=d['retired']
    assert [r[2:5] for r in d['retired']]==[[5054,194,561],[5054,194,715],
                                            [5134,194,717],[5213,194,717]]
    w=w55[0]
    ints=[r for r in timer if r[1]<w<r[-1]]
    assert len(ints)==1
    i=ints[0][1]
    assert w55[1]==(3 if pub<i else 2) and pub<w56[0]
    if how=='pair':
        assert first<second<=i-19 and checks[2][3]==3
    elif how=='second':
        assert first<i<w<second and checks[0][3]==3 and checks[2][3]==2
    else:
        assert how=='first' and w<first and checks[0][3]==2
    # Up to the actual instant of the unsuccessful decision. Do not
    # estimate how the remaining control flow would shift on success.
    decision=second or first
    lo,hi=sorted((i,decision))
    rows={k:[r for r in v if r[1]<hi] for k,v in d['rows'].items()}
    free=sum(b-a for a,b,v in planner.partition(rows,lo,hi) if not v)
    if how=='pair':
        assert free>=19
    else:
        free=-free
    if s==144042000:
        assert second==i-24 and free==24 and pub==w+4572
    if s==144050000:
        assert how=='second' and lf<i and first<i and checks[2][5]==6009
    edges=[t for t,a,pos,high,*_ in d['pulses'] if high and a==0 and w56[0]<t<w59[0]]
    assert len(edges)==159
    a,b=edges[79:81]
    assert a<w57[0]<b and w57[1]>0
    calls=[r for r in timer if r[1]<b and r[-1]>a]
    assert calls[0][1]<a<w57[0]<calls[0][-1] and calls[-1][1]<b<calls[-1][-1]
    if how=='pair':
        assert len(calls)==2
    else:
        assert len(calls)==3 and pub<planner_restart.activated(calls)
    return dict(start=s,wireEnd=s+16640,stored=stored,consumed=consumed,admit=adm,
                ack=pending,lf=lf,middle=between,call=dispatch,first=first,second=second,
                chosen=i,release=w,published=pub,decision=how,stepGap=b-a,
                depthAt57=w57[1],ownDelta=free,releaseProof=False)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)<2:
        raise SystemExit('Supply full early trace followed by optional short traces')
    original=source(sys.argv[1])
    print(json.dumps(audit(original)))
    series={}
    for arg in sys.argv[2:]:
        data=Path(arg).read_bytes()
        d=json.loads(data)
        if d['start']==nearby.ZERO:
            compare(d,original)
        row=audit(d)
        assert row['start'] not in series
        series[row['start']]=(sha256(data).digest(),row)
        print(sha256(data).hexdigest(),json.dumps(row))
    if len(series)==len(nearby.STARTS):
        assert tuple(sorted(series))==nearby.STARTS
        signature=sha256(b''.join(series[s][0] for s in nearby.STARTS)).hexdigest()
        assert signature=='118b86424ac426eb0fa559b1182c3477db4c6f4d0744011fae0c268ae2cc915a'
        rows=[series[s][1] for s in nearby.STARTS]
        assert [r['decision'] for r in rows]==7*['pair']+2*['second']+2*['first']
        assert all(r['admit']<r['chosen'] and r['depthAt57']>0 for r in rows)
        assert [r['lf']<r['chosen'] for r in rows]==[True]*10+[False]
        assert rows[6]['admit']==rows[5]['admit']-2189
        assert rows[7]['ownDelta']==-2252 and rows[7]['chosen']-rows[7]['lf']==24527
        print(signature,'all 11 starts PASS releaseProof=False')
