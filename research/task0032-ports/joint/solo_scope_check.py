"""Reconcile the two remaining F5880 tails with X and E port times, RF2000-X44 #2995."""
from bisect import bisect_right
from hashlib import sha256
import json
from pathlib import Path
import sys
from joint import solo_scope as watch
from advance import tail
from solo_endpoint_print_check import motor
from solo_route_check import audit_wire

# X rises, net E, final XYZ, initial travel before M400 and N14
PROFILES = {'long': (12191,896,[13623,0,255],'X9.4'),
            'mixed': (6392,734,[7916,1524,254],'X10 Y10')}


def wire(d,name):
    packets,gaps=watch.job(name)
    travel=PROFILES[name][-1]
    assert [s for _,s in d['sender']]==['G28\n',
        f'M104 S210\nM105\nG1 Z0.2 F300\nG1 {travel} F5880\nM400\nM114\nN14 M110*22\n']
    raw=[[t+i*640,v] for t,s in d['sender'] for i,v in enumerate(s.encode())]
    assert len(d['commands'])==7+len(packets)
    assert all(term not in d['tx'] for term in ('Resend','Skip','Error:'))
    assert [r for r in d['tx'].splitlines() if r.startswith('ok ')]==['ok 0']*7+[
        'ok '+str(n) for n in range(15,15+len(packets))]
    origin=d['states'][4]['at']+10000
    prior=0
    rows=zip(d['packets'],d['acks'],packets,gaps,strict=True)
    for i,((n,t,end),(ack,done),block,gap) in enumerate(rows):
        assert n==ack==i+15 and end==t+640*len(block) and end<done
        assert t==max(origin if i<5 else d['acks'][i-5][1]+640,raw[-1][0],prior+gap)
        raw.extend([t+(j+1)*640,v] for j,v in enumerate(block))
        prior=t
    return audit_wire(d,raw)


def check(d,name,limits):
    count,amount,end,_=PROFILES[name]
    assert d['case']==name and d['bank']==watch.boot.BANK and not d['adcLost']
    latency=wire(d,name)
    assert d['checkpoints'][-2][2:6]==end+[amount] and d['states'][-1]['xyz']==end
    assert not any(d['states'][-1][k] for k in ('lines','queued','e','loss','terminal'))
    x=[t for t,axis,sign,rise,*_ in d['pulses'] if t>d['commands'][7] and axis==0 and rise]
    assert len(x)==count and all(a<b for a,b in zip(x,x[1:]))
    assert all(sign for t,axis,sign,rise,*_ in d['pulses'] if t>=x[0] and axis==0)
    et,net,width=motor(d)
    m400,m114=d['commands'][-3:-1]
    assert net[-1]==amount and width==31 and m400<x[-1]<m114 and et[-1]<m114
    start,cut,_,_=case=tail.CASES[name]
    calls,lead=d['updates'],d['lead']
    assert len(calls)==len(lead)==len(x)+1
    assert all(prev[0]<rise<t[0]<p[0] for prev,rise,t,p in
               zip(lead[:-1],x,calls[1:],lead[1:],strict=True))
    assert calls[0][1]==calls[-1][1]==0 and all(r[1]>0 for r in calls[1:-1])
    assert {row[-1] for row in lead}=={36}
    timer=d['rows']['17']
    ticks=[t for _,t,_ in timer]
    assert x[-1]-x[-2]>=tail.t.LAST
    rates,delays,entry=[],[],[]
    # Last base booking already posted. Independently recompute the new lead
    # using the old lead, the port balance and the observed call argument.
    for left in reversed(range(start+1)):
        j=-1-left
        t,v,k,vmax,accel=calls[j]
        p,balance,h,e,i=lead[j]
        idx=bisect_right(ticks,x[j])-1
        assert idx>=0 and ticks[idx]<x[j]<t<p<timer[idx][2]<(x[j+1] if left else m114)
        if cut<=left<start-1:
            entry.append(ticks[idx]-x[j-1])
        assert k==limits['line'][2] and 2*accel==tail.G and v<=vmax
        assert e==net[bisect_right(et,p)] and balance-h==amount-e
        assert h==tail.lead(amount-e,lead[j-1][2],k,v)
        assert 0<=v<=tail.root(left)
        if left:
            delays.append(p-x[j])
        if cut<left<start:
            assert v>=limits['minimum'] and h>=2
            rates.append(v)
    assert max(delays)<=tail.t.PUBLICATION
    gaps=[x[-d]-x[-d-1] for d in range(cut+1,start)]
    # The interrupt that raises the next pin must also wait for the full
    # period. Its service start omits the work from vector entry to X.
    # Even just the 27 clocks from the rise to the anchor suffice, using
    # the #2995 graph in solo_booking_scope.py and only the pin times.
    anchor=tail.infer([gap-27 for gap in gaps],case)
    lower=tail.infer(entry[::-1],case)
    port=[tail.t.ceil(2*tail.t.old.CLOCK,gap)-tail.root(n-1) for n,gap in enumerate(gaps,cut+1)]
    assert all(0<a<=b<=c for a,b,c in zip(port,anchor,lower,strict=True))
    assert all(r>=a for r,a in zip(reversed(rates),lower,strict=True))
    release,pending,h,_,i=lead[-1]
    assert not h and limits['pending'][0]<=pending<=0
    direction=next(1 if value&64 else -1 for t,value,_ in reversed(d['controls']) if t<release)
    assert pending!=-1 or direction==-1
    after=[s for t,s,rise,_ in d['extruder'] if rise and t>=release]
    assert after==[-1]*(-pending) and et[-2]-release<=limits['periods'][i]['lastStep']
    j=next(j for j,r in enumerate(d['waits']) if r[1]==watch.DRAIN)
    check,drain=d['waits'][j-1:j+1]
    assert check[1:3]==[watch.CHECK,0] and drain[2:]==check[2:]
    assert m400<release<check[0]<drain[0]<m114 and drain[0]-check[0]<=150
    assert drain[3]==net[bisect_right(et,drain[0])] and drain[4:]==[amount-drain[3],0]
    drains=[r for r in d['waits'] if r[1]==watch.DRAIN]
    assert drains[-1][0]<m114 and drains[-1][2:]==[0,amount,0,0]
    return dict(x=count,e=amount,span=x[-1]-x[0],rx=latency,rates=rates,
                lower=lower[::-1],anchor=anchor[::-1],gaps=gaps[::-1],
                port=port[::-1],entry=entry,publication=max(delays),interval=i,pending=pending,dir=direction,
                lastStep=et[-2]-release,drain=drain[0]-release,locked=drain[0]-check[0],
                atDrain=drain[4],m114=m114-release)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=2:
        raise SystemExit('Supply directory with long.json and mixed.json and enable assertions')
    limits=tail.bounds()
    result={}
    for name in PROFILES:
        raw=(Path(sys.argv[1])/(name+'.json')).read_bytes()
        result[name]=dict(check(json.loads(raw),name,limits[name]),sha256=sha256(raw).hexdigest())
    print(json.dumps(dict(runs=result,releaseProof=False),sort_keys=True))
