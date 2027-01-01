"""Optional detailed transport evidence for A and D, same clock as the summary."""
from bisect import bisect_right as count

from .current_ledger import FRAME
from .current_reg import wire
from .current_samples import decoded


def events(d,rx,tx,at,marks,win,plan):
    start=d['start']
    ix=win['rxIndex']
    j=win['statusIndex']-7
    end64=d['packets'][49][2]
    first64=win['start64']+FRAME
    endAck59=win['ack59'][6]
    assert end64<=d['stop'] and first64>=endAck59+2*FRAME
    assert rx['loc'][ix+102]==(64,1) and first64==rx['ends'][ix+102]
    ends=wire(rx,start,end64)
    assert len(ends)==121 and ends[-1][:2]==[64,19]
    frames=[[n,b,t,t0,u,h,back,tail] for n,b,_,t,t0,u,h,back,tail in ends]
    assert all(t<=s and s+33==u and s+55==h and s+82==back
               for n,b,t,s,u,h,back,tail in frames)
    credited=[]
    for n,s,e in d['packets'][43:50]:
        parent=n-5
        lf=d['acks'][parent-15][1]
        prev=d['packets'][n-16][2]
        credited.append([n,prev,parent,lf,s,e,s-max(prev,lf+FRAME)])
    assert all(r[-1]==0 for r in credited[1:])
    # Only the ACKs belonging to these responses may release an additional slot.
    sequence=[]
    for k in range(j,tx['ends'].index(win['ack60'][6])+1):
        w=tx['writes'][k]
        sel,=[r for r in tx['services'] if r[4]==w]
        assert sel[5]==tx['raw'][k] and sel[0]+42==w
        assert w<tx['tails'][k]<sel[3]
        sequence.append([tx['raw'][k],tx['pubs'][k],sel[0],hex(sel[1]),sel[2],w,
                         tx['tails'][k],sel[3],tx['ends'][k],sel[6]])
    samples=[]
    for s in d['samples']:
        t=s['t']
        if (start<=t<=max(end64,plan['published']) or abs(t-plan['retire57'])<=4096
                or s['event'] in ('regulator','heater')):
            samples.append(dict(s,pc=hex(s['pc']),decoded=decoded(s),uart=at(t)))
    return dict(credits=credited,commands=marks[43:50],rx=ends,tx=sequence,
                before=at(start),atSelection=at(plan['selected']),atPublish=at(plan['published']),
                cuts=samples,nextEnd=first64,
                adc=[x for x in d['published'] if start-262144<=x[1]<=plan['retire59']])
