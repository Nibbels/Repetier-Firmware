"""X44 #2995. Bound a pulse from the very first Timer1 flag and expire its stop."""
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxmorespan as m

s,v,rx,prev,tail = m.s,m.v,m.rx,m.prev,m.tail
pulse=prev.pulse


def prefix(first,calendar,paths,front,clock,cap=2250):
    """Inactive A and empty RX at the entry before both packet and Timer1.

    Include *all* B and O from that entry, even flags before Timer1.
    Charge all RX from byte one, including arrivals before Timer1.
    The prefix ends at P, so OFF itself cannot displace P.
    """
    start=clock['flags'][0]
    b,o=calendar
    owners=[q for q in paths.values() if 'arm' in q]
    if (not owners or type(cap) is not int or cap<=0 or clock['flags'][1]<=start+cap
            or not b or any(c<=0 for seq in (b,o) for _,_,c in seq)
            or clock['pulse']!=start+min(q['read'][0] for q in owners)):
        raise ValueError('Earlier interference or a different pulse owner')
    target=start+cap
    # Another producer cannot run during Timer1. From the flag to the
    # selection there can be one residual UART service, charged separately.
    tx=tail.tx
    assert (tx.FULL,tx.EMPTY,tx.FRAME)==(s.TX,61,v.FRAME)
    sends=2+(cap+tx.FULL)//v.FRAME
    incoming=max(0,(target-first)//v.FRAME+1)
    serial=tx.FULL*(1+sends)+tx.EMPTY+incoming*v.RX
    ready=max(q['read'][1]+pulse.interior(q)['latest'] for q in owners)
    timer=sum(price for events in calendar for _,at,price in events if at<=target)
    work=front[0]+6+ready+serial+timer
    if work>=cap:
        raise ValueError('Pulse might not be selected in time',work,cap)
    lo,hi=tail.off()
    earliest=clock['pulse']+lo
    latest=start+work+hi
    if earliest>latest or hi>=4096:
        raise ValueError('Inconsistent OFF interval')
    return dict(work=work,serial=serial,ready=ready,timer=timer,latestPulse=start+work,
                earliest=earliest,latest=latest,done=latest+clock['service']['compa']+pulse.OFF)


def first_read(t,until,calendar,clock,extra,stop):
    """Only rank zero with both B and O eligible needs a tighter bound."""
    wide=clock['wide']
    fees=sum(c for _,c in extra)
    absent=s.TX+wide[2]+fees+v.READ
    if len(extra)!=2 or until!=t+prev.hot.selection() or not stop['earliest']<=stop['latest']<t:
        raise ValueError('OFF might still be raised after byte end')
    if stop['done']<t:
        return absent
    # If OFF remains pending or active at t, the wait since its
    # flag is continuous. Count B/O from the earliest possible flag.
    begin=stop['earliest']
    for rows,key,item in zip(calendar,('compb','overflow'),extra,strict=True):
        if prev.eligibility(rows,begin,until,clock['service'][key])!=[item]:
            raise ValueError('Unpriced Timer0 carry on approach to RX')
    # No earlier A can remain at the OFF flag. No new A is booked.
    carried=s.TX+wide[3]+fees+pulse.OFF+v.READ-(t-stop['latest'])
    return max(absent,carried)


def reads(first,calendar,clock,stop):
    """As in NEXTJOINT, with a possible upper as well as a lower A date."""
    if rx.p.TAIL-v.READ+pulse.PULSE>=rx.GAP:
        raise ValueError('Possible second A')
    result=[0]*3
    critical=[]
    for i in range(22):
        t=first+i*v.FRAME
        for k in range(min(3,22-i)):
            until=t+prev.rank(k)-v.READ
            extra=[item for seq,key in zip(calendar,('compb','overflow'),strict=True)
                   for item in prev.eligibility(seq,t,until,clock['service'][key])]
            choices=[(0,clock['wide'])]
            if clock['pulse']<=until and t<=stop['latestPulse']+pulse.PULSE:
                choices.append((pulse.PULSE,clock['inside']))
            if stop['earliest']<=until and t<=stop['done']:
                if k==0 and len(extra)==2:
                    wait=first_read(t,until,calendar,clock,extra,stop)
                    critical.append([i,wait])
                    if wait>prev.rank(k):
                        raise ValueError('Carried OFF exceeds first deadline')
                    result[k]=max(result[k],wait)
                else:
                    choices.append((pulse.OFF,clock['wide']))
            for fee,curve in choices:
                if len(curve)!=6 or min(curve)<=0 or curve!=sorted(curve):
                    raise ValueError('Missing opening prices')
                work=curve[k+len(extra)+int(bool(fee))]
                wait=s.TX+v.READ+k*v.RX+fee+sum(c for _,c in extra)+work
                if wait>prev.rank(k):
                    raise ValueError('Unproved read',i,k,fee,wait)
                result[k]=max(result[k],wait)
    return dict(byRun=result,critical=critical,stop=stop)
