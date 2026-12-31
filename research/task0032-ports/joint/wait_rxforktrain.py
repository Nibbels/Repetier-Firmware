"""X44 #2995. Rank consecutive bytes across multiple bookings and packet boundaries."""
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxforkrank as rank, wait_rxleveltail as tail

s,v,rx,prev=rank.s,rank.v,rank.rx,rank.prev
pulse=prev.pulse


def window(cut,stop,paths,front):
    if (not paths or min(q['minimum'] for q in paths.values())<=5 or
            not cut['at']<cut['firstByte']<stop or cut['flags']&cut['mask'] or
            cut['fifo'] or cut['sticky'] or cut['irq'] or not cut['enabled'] or cut['skip']):
        raise ValueError('Different starting state or insufficient Timer1 openings')
    b,o=rank.grid.calendar(cut['at'],stop)
    if not b or not o or (cut['nextB'],cut['nextO'])!=(b[0][1],o[0][1]):
        raise ValueError('Missing initial flag or different phase')
    wide=rx.costs(paths,front,True)
    heavy=max(p for _,_,p in b)
    if heavy>498 or max(p for _,_,p in o)>85:
        raise ValueError('Unexpected Timer0 service')
    service=tail.tail.n.response(wide,heavy,85,rx.GAP)
    if (service['compb']>rank.SERVICE[0] or service['overflow']>rank.SERVICE[1]
            or max(rank.SERVICE)+rx.p.TAIL-v.READ>=4032 or
            pulse.PULSE+rx.p.TAIL-v.READ>=rx.GAP):
        raise ValueError('Multiple Timer0 services possible')
    return (b,o),dict(wide=wide,service=service,heavy=heavy)


def eligible(t,until,calendar,service):
    b,o=calendar
    return (prev.eligibility(b,t,until,service['compb'])+
            prev.eligibility(o,t,until,service['overflow']))


def stop_pair(calendar,cut,clock,paths,owners,front):
    """The first OFF is after the first booking. Old/fresh paths in the
    exceptional triple therefore belong to that booking or a later step.
    Check every eligible pair, including its predecessor, independently.
    """
    b,o=calendar
    proof=tail.bound(paths,owners,front,339,(270,80),clock['heavy'],85)
    if proof['wide']!=clock['wide'] or proof['service']!=clock['service']:
        raise ValueError('Different service in the OFF calculation')
    pairs=[]
    for j,g,fee in o:
        if g+clock['service']['overflow']+prev.hot.selection()<clock['off']:
            continue
        i,f,price=next((r for r in b if r[1]==g+64),(None,None,None))
        if f is None and g+64>clock['stop']:
            continue
        if (fee!=80 or price!=270 or (i-1,f-4096,339) not in b or
                f-proof['geometry']['bLatest']-proof['geometry']['last']<=cut):
            raise ValueError('Unpriced pair or predecessor',j)
        pairs.append([[i,price],[j,fee]])
    return dict(pairs=pairs,**proof)


def reads(first,count,calendar,clock,proof=None):
    """Continuous wire. Never restart at the next packet number."""
    if (type(count) is not int or not 1<=count<=154 or
            clock['stop']!=first+(count-1)*v.FRAME+rx.p.TAIL or
            clock['off']<clock['pulse']+rx.GAP):
        raise ValueError('Incomplete burst or early second A')
    critical=[]
    prices={fee:[0]*3 for fee in (0,pulse.PULSE,pulse.OFF)}
    for i in range(count):
        t=first+i*v.FRAME
        for k in range(min(3,count-i)):
            until=t+prev.rank(k)-v.READ
            extra=eligible(t,until,calendar,clock['service'])
            for fee in prices:
                curve=clock['wide']
                if fee==pulse.PULSE:
                    if until<clock['pulse']:
                        continue
                    curve=clock['inside']
                if fee==pulse.OFF:
                    if until<clock['off']:
                        continue
                    if k==0 and len(extra)==2:
                        if not proof or [list(r) for r in extra] not in proof['pairs']:
                            raise ValueError('Missing paired stop proof',i)
                        curve=proof['prices']
                        critical.append(i)
                base=s.TX+v.READ+k*v.RX+fee+sum(p for _,p in extra)
                if len(curve)!=6 or list(curve)!=sorted(curve) or min(curve)<=0:
                    raise ValueError('Incomplete opening curve')
                wait=base+curve[k+len(extra)+int(bool(fee))]
                if wait>prev.rank(k):
                    raise ValueError('Unproved read',i,k,fee,wait,extra)
                prices[fee][k]=max(wait,prices[fee][k])
    return dict(byRun=list(map(max,zip(*prices.values()))),classes=prices,critical=critical)


def review(data,first,count,limits,offset=4974):
    """Compare with the pinned stream only after producing the proof."""
    if len(limits)!=3 or any(not 0<x<=prev.rank(k) for k,x in enumerate(limits)):
        raise ValueError('Invalid read limits')
    peak,joined,cross=rank.observed(first,count,data,offset)
    previous=None
    maxima=[0]*3
    for i in range(count):
        end,read,_=data['reads'][offset+i]
        if previous is None or previous<end:
            start,k=end,0
        else:
            k+=1
        if read-start>limits[k] or read-end>prev.rank(0):
            raise ValueError('Observed read exceeds bound',i)
        maxima[k]=max(maxima[k],read-start)
        previous=read
    return dict(peak=peak,joined=joined,cross=cross,byRun=maxima)
