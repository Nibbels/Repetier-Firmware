"""Actual secondary service and an exclusion test for masked pairs on #2995 Solo.

Run after solo_ramp_check.py. Supply CURRENT ARDUINO ramp-traces-dir.
"""
from bisect import bisect_right
from functools import lru_cache
import json
from pathlib import Path
import sys
from unittest.mock import patch
from zipfile import ZipFile

import solo_ramp_floor as floor
import solo_ramp_check as ramps


def transport(archive):
    with ZipFile(archive) as z:
        board=floor.entry.BOARD
        irq=json.loads(z.read('task0032/irq-cpu.json'))['boards'][board]
        uart=json.loads(z.read('task0032/linked-transport.json'))['boards'][board]
    assert uart['elf_sha256']==floor.entry.ELF
    assert {v:irq[v]['interruptOpenSites'] for v in ('21','22','23','25','26')}==dict.fromkeys(('21','22','23','25','26'),0)
    assert [(r['first_read'],r['cycles']) for r in uart['rx']]==[([33],[66,79]),([33],[82])]
    assert [(r['first_write'],r['cycles']) for r in uart['udre']]==[([],[61]),([42],[74,78,84])]
    return uart['rx'][1]['first_read'][0]


def peaks(slots,start,end):
    # For exact moving-window occupancy, test every potential increase
    # to decrease transition. F(t)=busy(t+h)-busy(t) is piecewise linear.
    times=[s for s,e in slots]
    totals=[0]
    prev=start
    for s,e in slots:
        assert prev<=s<e<=end
        totals.append(totals[-1]+e-s)
        prev=e

    def busy(t):
        k=bisect_right(times,t)
        return totals[k]-(max(0,slots[k-1][1]-t) if k else 0)

    result={}
    for h in (640,1072,2144,4096,16384):
        points={start,end-h}
        for s,e in slots:
            points.update((s,e,s-h,e-h))
        result[h]=max(busy(t+h)-busy(t) for t in points if start<=t<=end-h)
    return result


def trace(d,name):
    assert d['case']==name
    with patch.object(ramps.solo_first,'packets',ramps.packets):
        assert ramps.solo_first.wire(d,name)==948
    ramps.printed.base.clocks(d)
    x=[t for t,a,s,r,p,n in d['pulses'] if t>d['commands'][7] and a==0 and r]
    assert len(x)==3048 and d['commands'][9]<x[0]<x[-1]<d['commands'][10]
    rows=d['rows']
    assert set(rows)=={'17','21','22','23','25','26'}
    # LF completions on the wire, accounting for a busy shifter.
    sent=[]
    end=0
    for _,s,e in rows['26']:
        assert e-s in (61,74,78,84)
        if e-s!=61:
            end=max(s+42,end)+640
            sent.append(end)
    assert len(sent)==len(d['tx'])
    for n,ack in d['acknowledgements']:
        line=f'ok {n}\r\n'
        assert d['tx'].count(line)==1 and ack==sent[d['tx'].index(line)+len(line)-1]
    assert [n for n,t in d['acknowledgements'] if t+1280<=x[0]]==[15,16,17]
    assert d['reads'][-1][0]+640<x[0] and d['reads'][-1][1]<x[0]
    assert all(t<x[0] or t>x[-1] for t in sent)
    assert all(e<=x[0] or s>=x[-1] for v in ('25','26') for _,s,e in rows[v])
    service={}
    slots=[]
    for v in ('21','22','23'):
        within=[r for r in rows[v] if x[0]<r[-1] and r[1]<x[-1]]
        windows=[(s,e) for _,s,*_,e in within]
        slots.extend(windows)
        if within:
            # A is allowed to be re-enabled against a past target.
            # Report selection-to-RETI cost, B store age and OVF ACK age.
            service[v]=(len(within),sum(e-s for s,e in windows),max(e-s for s,e in windows))
            if v=='22':
                service['B-store']=max(w-due for due,s,w,e in within)
            if v=='23':
                service['OVF-ack']=max(s+5-due for due,s,e in within)
    service['peaks']=peaks(sorted(slots),x[0],x[-1])
    return x,service


def limit(period,jitter,before_reti,read):
    # No vector can be selected in the core of the masked interval.
    # B becomes pending inside it and must run before ordinary RX.
    lag=period-2*jitter-1+before_reti+read
    assert lag>=2*640
    return lag


@lru_cache(None)
def matches(forbidden):
    # Every forbidden edge separates two components of a path.
    cuts=[-1,*forbidden,2069]
    best=sum((b-a)//2 for a,b in zip(cuts,cuts[1:]))
    # Cross-check independently by a left-to-right maximum matching.
    skip=set(forbidden)
    i=count=0
    while i<2069:
        if i in skip:
            i+=1
        else:
            count+=1
            i+=2
    assert count==best
    return best


def grid(cost,read):
    # Vertices X[488]..X[2557] inclusive: 2070 rises, 2069 internal
    # gaps available for pairing. Ignore all flags exactly on a boundary.
    for j in (0,15):
        lag=limit(1072,j,cost,read)
        by_phase=[]
        for phase in range(4096):
            blocked=[]
            for b in range(phase,2069*1072,4096):
                i,phase_in_gap=divmod(b,1072)
                if j<phase_in_gap<1072-j:
                    blocked.append(i)
            odd=sum(i%2 for i in blocked)
            best=matches(tuple(blocked))
            by_phase.append((len(blocked)-odd,odd,best))
        ranges=[(min(q),max(q)) for q in zip(*by_phase)]
        assert ranges==([(264,278),(264,277),(986,987)] if j==0 else
                        [(256,270),(256,269),(986,987)])
        print('MASKED',j,'lag >=',lag,'even,odd,maximum matching',ranges)


def quota(k,slots,j=15,available=None):
    # First byte at the first pair start +1, all others at +640.
    # Work in the guaranteed interval (start, start+span).
    span=2144*k-2*j
    completions=1+(span-2)//640
    assert 1+(completions-1)*640<span<=1+completions*640
    if available is not None:
        completions=min(completions,available)
    rx=completions-2
    b=max(0,(span-4032)//4096)
    ovf=max(0,(span-16384)//16384)
    required=rx+b+ovf
    assert required>slots*k
    return completions,rx,b,ovf


def reject(fn,*args):
    try:
        fn(*args)
    except AssertionError:
        return
    raise AssertionError('accepted altered input')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    root,archive,folder=(Path(x).resolve() for x in sys.argv[1:])
    cost=floor.lower(root,archive)[22]
    read=transport(archive)
    assert (cost,read)==(206,33)
    grid(cost,read)
    # Restrict the first trial to three credited ten-byte packets.
    assert quota(9,3,available=30)==(30,28,3,0) and 28>3*9
    assert quota(963,4)==(3227,3225,503,125)
    reject(quota,963,4,16)
    reject(quota,963,5)
    reject(limit,1072,16,cost,read)
    reject(limit,1072,15,cost-1,read)
    reject(limit,1072,15,cost,read-1)
    for name in ('dry','wet','split'):
        d=json.loads((folder/f'{name}.json').read_bytes())
        x,service=trace(d,name)
        print(name,service)
    for row,k in ((d['acknowledgements'][0],1),(d['rows']['22'][-1],0),
                  (d['rows']['23'][-1],0),(d['rows']['26'][-1],2)):
        row[k]+=1
        reject(trace,d,name)
        row[k]-=1
    print('9 negative controls, releaseProof=False')
