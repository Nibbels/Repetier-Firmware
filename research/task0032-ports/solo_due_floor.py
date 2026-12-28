"""Necessary budget under retained Timer1 work and regular Timer0 service."""
from math import ceil
from solo_ramp_check import Clock

COUNT=10190
TARGET=COUNT*1072


def required(span):
    # At most the two last occurrences of each periodic source are free.
    b,o=span//4096-2,span//16384-2
    keys=2*(b//4)+max(0,b%4-2)
    assert b>=keys>=0 and o>=0
    return (b-keys)*232 + keys*301 + o*80 + (749-4)*195


def retained_cost(d,long):
    # Run after signed-store, pulse and IRQ-ownership reconciliation.
    x=[t for t,a,s,r,p,n in d['pulses'] if t>d['commands'][7] and a==0 and r][1000:-1000]
    assert len(x)==COUNT+1
    a,b=x[0],x[-1]
    core=long['core']
    assert core['time']==b-a and long['minStep']>=1072 and long['group']==1
    assert long['ledger']==[-2,2,21,896,906]
    c=Clock(d['rows'])
    first=c.irq(a)
    assert c.irq(b)==first+COUNT
    writes=[row for row in d['eLog']['writes'] if a<row[0]<b and row[-1]==17]
    assert not any(w[2]==0xa37 for w in writes)
    assert sum(w[2]==0xa35 for w in writes)==749
    pulses=[s for t,s,r,n in d['extruder'] if a<t<b and r]
    assert pulses==[1]*749
    # Cut at X rising edges. Other handlers cannot be active at either
    # cut. Bound only whole Timer0 handlers, with no UART or main loop.
    measured=sum(core['services'][v] for v in (21,22,23))
    assert measured>=required(b-a)
    assert required(TARGET)==908351
    ceiling=TARGET-required(TARGET)
    excess=core['own']-ceiling
    assert excess>0
    floor=TARGET
    while True:
        t=core['own']+required(floor)
        if t==floor:
            break
        assert floor<t<=b-a
        floor=t
    assert floor> TARGET
    return dict(measuredTimer0=measured,minimumTimer0=required(TARGET),
                timer1Ceiling=ceiling,deficit=excess,perSlot=ceil(excess/COUNT),
                after26=excess-26*COUNT,floor=floor,
                upperSpeed=round(COUNT*16e6/152.38/floor,3))


def cost(d,long):
    result=retained_cost(d,long)
    assert result['after26']>0
    return result
