"""Reconcile signed short-feed demand, lead, E service stores and real pin edges."""
from bisect import bisect_right
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from solo_e_check import endpoint, geometry, ledger
from solo_primary_run import IMAGES, group


def trace(d,log,drain_pc,timing):
    assert not log['entries']
    assert all(bytes.fromhex(log[k][1])[:4]==bytes(4) for k in ('begin','end'))
    assert log['begin'][0]<d['commands'][7]<d['commands'][-2]<log['end'][0]
    comp=d['rows']['21']
    starts=[a for _,a,b in comp]
    def service(t):
        j=bisect_right(starts,t)-1
        assert j>=0 and starts[j]<t<comp[j][-1]
        return j
    timer=d['rows']['17']
    calls=[a for _,a,b in timer]
    events=[]
    pins=d['controls']
    assert pins[0][1]&0x54==4 and not d['adcLost']
    motor=0
    high=None
    pulses=[]
    for t,b,pc in pins[1:]:
        assert b&4
        sign=1 if b&64 else -1
        service(t)
        if b&16:
            assert high is None and sign==motor
            pulses.append((t,sign))
            events.append((t,'step',sign))
            high=t
        elif high is not None:
            assert t-high==31 and sign==motor and service(t)==service(high)
            high=None
        else:
            assert sign!=motor
            motor=sign
            events.append((t,'dir',sign))
    assert high is None and len(d['extruder'])==len(pulses)*2
    for (t,s),hi,lo in zip(pulses,d['extruder'][::2],d['extruder'][1::2],strict=True):
        assert hi[:3]==[t,s,True] and lo[:3]==[t+31,s,False]
    writes=log['writes']
    changes=[(comp[service(t)][-1]-56,s&255,0,21) for t,k,s in events if k=='dir']
    assert changes==[(t,v,i,k) for t,pc,a,v,i,k in writes if a==0xa42]
    assert all(a[0]<b[0] for a,b in zip(writes,writes[1:]))
    pending=0
    upper=None
    busy=[]
    for t,pc,a,v,i,k in writes:
        if a==0xa36:
            upper=v
        elif a==0xa35:
            assert upper is not None
            pending=(upper<<8)|v
            upper=None
        elif a==0xa43:
            assert not k
            if pc==drain_pc:
                assert not i and v==int(bool(pending))
                busy.append(v)
            else:
                assert not v
    assert busy and not busy[-1]
    flush=[t for t,pc,a,v,i,k in writes if pc==drain_pc and a==0xa43 and not i and not k]
    assert all(t<flush[0] or t>flush[-1] for t,pc,a,v,i,k in writes
               if a==0xa43 and pc!=drain_pc)
    assert d['commands'][-3]<d['depths'][-1][0]<flush[0]<=flush[-1]<d['commands'][-2]
    # Timestamp the observed drain-state store. The threshold test must
    # not straddle any pulse, direction change or demand update.
    ready=flush[0]
    assert not any(ready-36<=t<=ready for t,k,v in events)
    pairs=[r for r in writes if 0xa35<=r[2]<=0xa38]
    carry=lead=debt=paid=0
    bases=[]
    for hi,lo in zip(pairs[::2],pairs[1::2],strict=True):
        t,pc,a,v,i,k=lo
        assert hi[0]+2==t and hi[2]==a+1 and not hi[4] and not i and hi[5]==k
        assert pc-hi[1]==(2 if k==21 else 4) and k in (17,21)
        value=int.from_bytes(bytes([v,hi[3]]),'little',signed=True)
        if k==17:
            j=bisect_right(calls,t)-1
            assert j>=0 and calls[j]<hi[0]<t<timer[j][-1] and t<ready-36
        if a==0xa37:
            assert k==17 and not carry and value!=lead
            carry=value-lead
            lead=value
            changed=t
            continue
        assert a==0xa35
        if k==21:
            tick,sign=pulses[paid]
            assert not carry and tick+4==t and value==debt-sign and debt*sign>0
            assert service(tick)==service(t)
            paid+=1
        elif carry:
            assert value==debt+carry and t==changed+10
            events.append((t,'lead',carry))
            carry=0
        else:
            assert value==debt+1
            events.append((t,'base',1))
            bases.append(t)
        debt=value
    assert not carry and not lead and not debt and paid==len(pulses)
    events.sort()
    assert all(a[0]<b[0] for a,b in zip(events,events[1:]))
    x=geometry(d,bases)
    # The reference bounds are a sensitivity test on local images, not
    # a transfer of #2995's service guarantee to another linked program.
    report=ledger(events,ready,timing,x)
    assert report['paid']==paid
    starts=[0]+[1402+int(152.38*(n-15)/5+.5)-30 for n in range(16,271)]
    reverse=[(bisect_right([x[j] for j in starts],t)+14,t) for t,s in pulses if s<0]
    assert paid==896+2*len(reverse)
    report.update(reverse=reverse,lastToM114=d['commands'][-2]-pulses[-1][0],
                  minSpacing=min(b[0]-a[0] for a,b in zip(pulses,pulses[1:])),
                  maxResponse=max(b-f for f,a,b in comp))
    # Half-open intervals. Independent maxima need not coincide.
    stamps=[]
    prefix=[0]
    for t,k,v in events:
        if k in ('base','lead'):
            stamps.append(t)
            prefix.append(prefix[-1]+abs(v))
    peaks={}
    for width in (640,4096,16384,160000):
        left=0
        high=0
        for right,t in enumerate(stamps):
            while stamps[left]<=t-width:
                left+=1
            high=max(high,prefix[right+1]-prefix[left])
        peaks[width]=high
    assert prefix[-1]==paid+2*report['cancelled']
    rises=[t for t,s in pulses]
    dirs=[t for t,k,v in events if k=='dir']
    assert dirs[0]<rises[0] and dirs[-1]<rises[-1]
    setup=min(rises[bisect_right(rises,t)]-t for t in dirs)
    hold=min(t-rises[bisect_right(rises,t)-1] for t in dirs[1:])
    assert setup>=40*64 and hold>=36*64
    report.update(absolute=prefix[-1],peaks=peaks,setup=setup,holdFromRise=hold)
    assert report['minSpacing']>=36*64 and report['lastToM114']>0
    return report


def controls(d,log,pc,timing):
    def store(addr,owner):
        return next(row for row in log['writes'] if row[2]==addr and row[5]==owner)
    drain=next(row for row in log['writes'] if row[1]==pc and row[2]==0xa43)
    cases=[(drain,3),(store(0xa42,21),5),(store(0xa35,17),3),(store(0xa36,17),4),(store(0xa37,17),0),
           (store(0xa35,21),3),(store(0xa42,21),3),(d['controls'][2],0),
           (d['extruder'][0],1),(d['extruder'][1],0)]
    for row,index in cases:
        original=row[index]
        row[index]=original^1
        try:
            trace(d,log,pc,timing)
        except AssertionError:
            pass
        else:
            raise AssertionError(('accepted damaged trace',row,index))
        finally:
            row[index]=original
    return len(cases)


def check(booking,root,previous,observed):
    endpoint.terms(booking)
    timing=json.loads(booking.read_bytes())['timing']
    board=root/group.joint_auto.BOARD
    digest=sha256((board/'build/Repetier.ino.hex').read_bytes()).hexdigest()
    pins={'1a':group.HEX['1a'],**{n:IMAGES[n][0] for n in ('plain','lead','both','growth','xygrowth')}}
    name,=[k for k in pins if pins[k]==digest]
    entry,=re.findall(r'^([0-9a-f]+) 00000040 [tT] ExtrusionOutput::drain\(\).*$',(board/'symbols.txt').read_text(),re.M)
    pc=int(entry,16)+32
    assert re.search(rf'^\s*{pc-4:x}:\s+80 93 43 0a\s+sts\s+0x0A43, r24', (board/'disassembly.txt').read_text(),re.M)
    d=json.loads(observed.read_bytes())
    log=d.pop('eLog')
    assert d==json.loads(previous.read_bytes()) and d['ms'] in (0,275)
    result=trace(d,log,pc,timing)
    result['controls']=controls(d,log,pc,timing)
    print(name,json.dumps(result),flush=True)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=5:
        raise SystemExit('Supply booking report, local build directory, audited feed trace, observed trace')
    check(*(Path(x).resolve() for x in sys.argv[1:]))
