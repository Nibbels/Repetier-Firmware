"""Reconstruct local group traces from timer selections, GPIO and signed E writes."""
from bisect import bisect_right
from collections import Counter
import json
from math import isqrt
from pathlib import Path
import sys
from unittest.mock import patch
from solo_ramp_check import Clock, printed, packets, solo_first, total


def account(d, x, clock, amount=224):
    # Reconstruct a signed target from *pairs* of stores. A change in the lead
    # requires the corresponding signed addition, not a base step. COMPA must
    # settle exactly the pulse visible four clocks before the low-byte store.
    log=d['eLog']
    assert all(bytes.fromhex(log[k][1])[:4]==bytes(4) for k in ('begin','end'))
    stores=[w for w in log['writes'] if 0xa35<=w[2]<0xa39]
    signed=lambda n:n-65536 if n>=32768 else n
    paid=base=lead=debt=carry=0
    peak=[0]
    leads=[0]
    edges=d['extruder'][::2]
    for hi,lo in zip(stores[::2],stores[1::2],strict=True):
        t,pc,a,v,i,k=lo
        assert hi[0]+2==t and hi[2]==a+1 and not hi[4] and not i and hi[5]==k
        value=signed(256*hi[3]+v)
        assert k in (17,21)
        if k==17:
            clock.irq(t)
            assert t<d['commands'][10]
        if a==0xa37:
            assert k==17 and not carry and abs(value-lead)==1
            carry=value-lead
            lead=value
            leads.append(lead)
            continue
        assert a==0xa35
        if k==21:
            assert not carry and paid<len(edges)
            tick,sign,rise,n=edges[paid]
            assert tick+4==t and rise and value==debt-sign and sign*debt>0
            paid+=1
        elif carry:
            assert value==debt+carry
            carry=0
        else:
            assert base<amount and value==debt+1
            j=base*len(x)//amount
            assert j==bisect_right(x,t) and clock.irq(t)==clock.irq(x[j])
            base+=1
        debt=value
        peak.append(value)
    assert not carry and not lead and not debt and paid==len(edges)
    if d['case']=='dry':
        assert not stores and not paid and not d['rows']['21']
    else:
        assert base==amount and min(leads)==0 and max(leads)==21
        assert Counter(s for t,s,r,n in edges)=={1:amount+5,-1:5}
        assert d['rows']['21'][-1][-1]<d['commands'][10]
        assert all(t[0]-s[0]>=36*64 for s,t in zip(edges,edges[1:]))
    return [min(peak),max(peak),max(leads),base,paid]


def audit(d,name,g):
    assert (d['case'],d['adc13'],d['adcLost'])==(name,107,0)
    assert len(d['packets'])==len(d['acknowledgements'])==5
    with patch.object(solo_first,'packets',packets):
        rx=solo_first.wire(d,name)
    overflow=printed.base.clocks(d)
    et,net,width=printed.motor(d)
    assert width==(31 if et else None)
    cmd=d['commands']
    assert len(cmd)==12 and all(t<u for t,u in zip(cmd,cmd[1:]))
    clock=Clock(d['rows'])
    x=[t for t,a,s,r,pc,n in d['pulses'] if t>cmd[7] and a==0 and r]
    assert len(x)==3048 and cmd[9]<x[0]<x[-1]<cmd[10]
    where=[clock.irq(t) for t in x]
    groups=Counter(where)
    assert list(groups)==list(range(where[0],where[-1]+1))
    assert min(groups.values())>=1 and max(groups.values())==g
    if name=='split':
        assert where[1523]!=where[1524]
    speed=[min(14939,isqrt(457140*min(k,3048-k))) for k in range(3049)]
    periods=[(32000000+a+b-1)//(a+b) for a,b in zip(speed,speed[1:])]
    assert periods[489:2559]==[1072]*2070 and sum(periods)==4312912
    inside=[]
    outside=[]
    margin=[]
    for i,(l,r) in enumerate(zip(x,x[1:]),1):
        gap=r-l-periods[i]
        assert gap>=0,(name,g,i,gap)
        margin.append(gap)
        if where[i]==where[i-1]:
            assert 489<=i<2559
            inside.append(r-l)
        elif 489<=i<2559:
            outside.append(r-l)
    assert len(inside)+len(outside)==2070
    assert all(t<cmd[10] for t,axis,s,r,*_ in d['pulses'] if t>cmd[7])
    coords=[36,28,40]
    high=[None]*3
    hits=[]
    positions=[coords.copy()]
    last=[None]*3
    widths=[]
    lows=[]
    for t,axis,s,r,pc,n in d['pulses']:
        assert 0<=axis<=2 and (not hits or t>hits[-1]) and n==bisect_right(cmd,t)
        if r:
            assert high[axis] is None
            high[axis]=s
            coords[axis]+=1 if s else -1
            if last[axis] is not None:
                lows.append(t-last[axis])
        else:
            assert high[axis]==s
            widths.append(t-last[axis])
            high[axis]=None
        last[axis]=t
        if t>=cmd[7]:
            assert (axis,s) in ((0,True),(2,False))
        hits.append(t)
        positions.append(coords.copy())
    assert min(widths)>=31 and min(lows)>=31
    assert high==[None]*3 and coords==[4480,0,251]
    assert [s['commands'] for s in d['states']]==[0,1,1,7,7,12,12]
    for s in d['states']:
        assert s['edges']==bisect_right(hits,s['at']) and s['xyz']==positions[s['edges']]
        assert not (s['lines'] or s['queued'] or s['e'] or s['loss'] or s['terminal'])
    assert d['states'][-1]['active']==1 and d['states'][-1]['z']==[251,256,0,-5,-5]
    for n,(t,row) in enumerate(zip(cmd,d['checkpoints'],strict=True),1):
        j=bisect_right(et,t)
        assert row==[n,t,*positions[bisect_right(hits,t)],net[j],j]
    assert d['checkpoints'][7][2:]==[1432,0,256,0,0]
    assert d['checkpoints'][-2][2:]==[4480,0,251]+([0,0] if name=='dry' else [224,468])
    ledger=account(d,x,clock)
    start,stop=x[488],x[2558]
    wall=stop-start
    assert wall==sum(inside)+sum(outside)
    timers=clock.calls[where[488]:where[2558]+1]
    t1=sum(min(e,stop)-max(s,start) for _,s,e in timers)
    other=Counter()
    nested=0
    for s,e,v in clock.extra:
        if start<=s<stop:
            assert e<=stop
            other[v]+=e-s
            if clock.calls[bisect_right(clock.begin,s)-1][-1]>s:
                nested+=e-s
    own=t1-nested
    free=wall-own-sum(other.values())
    assert min(free,own,nested)>=0
    return dict(case=name,g=g,groups=dict(Counter(groups.values())),inside=total(inside),
                outside=total(outside),wall=wall,speed=round(16000000*2070/152.38/wall,3),
                minMargin=min(margin),minHigh=min(widths),minLow=min(lows),ledger=ledger,
                timer1=own,nested=nested,services=dict(other),free=free,maxCall=max(e-s for _,s,e in timers),
                rx=rx,overflow=overflow,pwm=max(w-t for t,s,w,e in d['rows']['22']),
                minSP=d['minsp'],lastX=x[-1],settled=cmd[10]-max(x[-1],et[-1] if et else 0),
                full=x[-1]-x[0])


if __name__=='__main__':
    if not __debug__ or len(sys.argv)<3:
        raise SystemExit('Supply 1|2|3|4 trace-dir/dry.json ...')
    for path in sys.argv[2:]:
        f=Path(path)
        print(json.dumps(audit(json.loads(f.read_text()),f.stem,int(sys.argv[1]))))
