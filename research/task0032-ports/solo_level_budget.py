"""Measure the E service pairs and observed PWM/overflow load on the 80 mm plateau."""
from bisect import bisect_right
from collections import Counter
from itertools import accumulate
from solo_due_floor import COUNT,TARGET,required
from solo_ramp_check import Clock


def observed_windows(rows,a,b,width=TARGET):
    # Every interval of target length inside the observed longer trace.
    # The overlap changes slope only at a service boundary or that boundary
    # minus TARGET. This is measured occupancy, not a rescheduled replay.
    start=[u for u,v in rows]
    end=[v for u,v in rows]
    assert all(u<v for u,v in rows) and all(v<=u for v,u in zip(end,start[1:]))
    prefix=list(accumulate((v-u for u,v in rows),initial=0))
    def used(t):
        k=bisect_right(end,t)
        return prefix[k]+(max(0,t-start[k]) if k<len(start) else 0)
    assert used(a)==0 and used(b)==prefix[-1]
    assert 0<width<=b-a
    cuts={a,b-width}
    for t in start+end:
        cuts.update(k for k in (t,t-width) if a<=k<=b-width)
    samples=[used(t+width)-used(t) for t in cuts]
    return min(samples),max(samples)


def boundary(log,t):
    # State immediately before the X cut, from the signed E observation.
    raw=bytearray.fromhex(log['begin'][1])
    mask=log['begin'][3]
    assert len(raw)==17
    for at,pc,addr,value,_,_ in log['writes']:
        if at>=t:
            break
        if 0xa35<=addr<0xa46:
            raw[addr-0xa35]=value
        if addr==0x6e:
            mask=value
    assert raw[:4]==bytes((0,0,21,0)) and mask==5
    assert raw[5:]==bytes((36,0,0,0,0,0,0,0,1,0,1,0))


def budget(d,report):
    x=[t for t,axis,s,r,*_ in d['pulses'] if t>d['commands'][7] and not axis and r][1000:-1000]
    assert len(x)==COUNT+1 and report['group']==1 and report['minStep']>=1072
    assert report['ledger']==[-2,2,21,896,906]
    a,b=x[0],x[-1]
    core=report['core']
    clock=Clock(d['rows'])
    assert clock.irq(b)==clock.irq(a)+COUNT and core['calls']==COUNT+1
    assert b-a==core['time'] and b-a>TARGET
    assert core['own']==report['entry']+report['tail']
    assert core['own']+core['free']+sum(core['services'].values())==b-a
    log=d['eLog']
    boundary(log,a)
    boundary(log,b)
    writes=[row for row in log['writes'] if a<row[0]<b]
    # Allow only the observed masked foreground clears, the debt pair
    # stores and the cooldown clear. No updates of lead, direction or period.
    debt=[]
    for t,pc,addr,v,enabled,irq in writes:
        if not 0xa35<=addr<0xa46:
            continue
        assert not enabled
        if addr in (0xa43,0xa45):
            assert not v and not irq
        elif 0xa3e<=addr<=0xa41:
            assert not v and irq==21
        else:
            debt.append((addr,v,irq))
    assert debt==[(0xa36,0,17),(0xa35,1,17),(0xa36,0,21),(0xa35,0,21)]*749
    bookings=[t for t,pc,addr,v,_,irq in writes if addr==0xa35 and irq==17]
    indices=[bisect_right(x,t) for t in bookings]
    assert (len(indices),indices[0],indices[-1])==(749,6,10184)
    assert Counter(j-i for i,j in zip(indices,indices[1:]))=={13:294,14:454}
    assert all(x[i-1]<t<x[i] and clock.irq(t)==clock.irq(x[i]) for t,i in zip(bookings,indices))
    pulses=[t for t,sign,r,n in d['extruder'] if a<t<b and r]
    assert all(sign==1 for t,sign,r,n in d['extruder'] if a<t<b and r)
    masks=[(t,v,k) for t,pc,addr,v,_,k in writes if addr==0x6e]
    services=[(u,v) for u,v,k in clock.extra if k==21 and a<u<b]
    assert len(services)==len(masks)==1498 and len(pulses)==749
    gap=[]
    for i,base in enumerate(bookings):
        j=2*i
        (on,v1,k1),(off,v2,k2)=masks[j:j+2]
        (u1,e1),(u2,e2)=services[j:j+2]
        assert (v1,k1,v2,k2)==(7,17,5,21)
        assert base<on<u1<pulses[i]<e1<u2<off<e2
        assert (e1-u1,e2-u2)==(231,145)
        gap.append((bookings[i+1] if i+1<len(bookings) else b)-e2)
    assert min(gap)>0 and core['services'][21]==749*(231+145)
    periodic=[(u,v) for u,v,k in clock.extra if k in (22,23) and a<u<b]
    traffic=sum(v-u for u,v in periodic)
    assert traffic==sum(core['services'][k] for k in (22,23))
    observed=observed_windows(periodic,a,b)
    floor=required(TARGET)
    allowance=TARGET-core['own']
    assert floor==908351 and TARGET-floor==10015329
    assert traffic+core['services'][21]>=required(b-a)
    return dict(target=TARGET,timer1=core['own'],timer0=traffic+core['services'][21],
                timer0Floor=floor,deficit=core['own']-(TARGET-floor),
                pulseAndStop=core['services'][21],minAfterStop=min(gap),
                observedPeriodic=observed,
                observedDeficit=[t+core['services'][21]-allowance for t in observed])


def test_windows():
    # Exhaustive short occupancy traces, including starts or ends inside service.
    from itertools import product
    count=0
    for n in range(1,11):
        for bits in product(range(2),repeat=n):
            starts=[i+3 for i,k in enumerate(bits) if k and (i==0 or not bits[i-1])]
            ends=[i+4 for i,k in enumerate(bits) if k and (i==n-1 or not bits[i+1])]
            rows=list(zip(starts,ends,strict=True))
            for size in range(1,n+1):
                cost=[sum(bits[k:k+size]) for k in range(n-size+1)]
                assert observed_windows(rows,3,3+n,size)==(min(cost),max(cost))
                count+=1
    assert count==18434
    print('WINDOW TESTS',count)
