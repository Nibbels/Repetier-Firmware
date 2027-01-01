"""One timeline for the regulator, TX selections, old contents and RX ends."""
from bisect import bisect_right as count

from . import credit_reg
from .current_join import cost
from .current_samples import decoded
from .current_ledger import FRAME as F


def wire(rx,start,stop):
    entries=[]
    for i in range(count(rx['ends'],start),count(rx['ends'],stop)):
        end,byte=rx['wire'][i]
        n,j=rx['loc'][i]
        assert rx['irq'][i][0]==end
        entries.append([n,j,byte,end,rx['irq'][i][1],rx['udr'][i],rx['head'][i],
                        rx['irq'][i][-1],rx['tail'][i] if i<len(rx['tail']) else None])
    return entries


def stream(rx,t,limit):
    k=count(rx['ends'],t)
    ends=rx['ends'][k:count(rx['ends'],limit)]
    if not ends:
        return dict(n=0,x=None,gaps=[],z=None)
    pauses=[[a,b-a-F] for a,b in zip(ends,ends[1:]) if b>a+F]
    x=ends[0]-t
    z=x+sum(g for _,g in pauses)
    assert (len(ends),z)==credit_reg.remaining(ends,t)
    return dict(n=len(ends),x=x,gaps=pauses,z=z)


def phase(d,rx,tx,at,win):
    # All R from the first M105 start through the publication of ACK59.
    ack58,ack59=win['ack58'],win['ack59']
    rows=[]
    for r,used in d['controllers']:
        if not d['start']<=r<ack59[4]:
            continue
        a,= [p for p in d['samples'] if p['t']==r and p['event']=='regulator']
        heater=[v for v in d['temperatures'] if r<v[0]<r+100000]
        h=heater[0][0]
        assert h<d['stop'] and used==len(a['tx'])//2
        pay=cost(d,r,h)
        # Reconstruct the residual to N63 and new grants independently.
        part=stream(rx,r,win['end63'])
        index=win['statusIndex']
        if r>=ack58[6]:
            g=count(tx['ends'],r)-index
            assert 0<=g<=win['statusBytes']
            assert part['n']<=credit_reg.limits(credit_reg.profile(),58,g)['anyStart']
            if part['n']:
                assert part['z']<=F+max(0,ack58[6]+F-r)
        else:
            g=None
        services=[s for s in tx['services'] if r<=s[0]<h]
        assert sum(z[3]-z[0] for z in services)==pay.get(26,0)
        edges=wire(rx,r,max(h,win['end63']))
        assert all(t<=i and i+33==u and u<head<ret for _,_,_,t,i,u,head,ret,_ in edges)
        timers=[t for t in d['rows']['17'] if r<=t[1]<h]
        nested=[]
        for s,pc,v,ret,w,byte,q in services:
            if v!=17:
                continue
            before=at(s)
            timer,=[z for z in timers if z[1]<s<ret<z[-1]]
            # The next data credit has not been used merely by publishing a busy.
            over=stream(rx,s,s+4084)
            assert not before['fifo']
            if s<ack59[4]:
                assert win['start64']>=s+5120
            nested.append(dict(selection=s,pc=hex(pc),cycles=ret-s,byte=byte,timer=timer,
                               old=before,until4084=over))
        rows.append(dict(R=r,H=h,heater=heater,paid=pay,remaining=part,entry=at(r),
                         e=decoded(a),statusSent=g,adc=a['adc'],ends=edges,
                         tx=services,nested=nested,timer=timers,
                         sentBeforeH=count(tx['ends'],h)-count(tx['ends'],r)))
    return rows
