"""Audit the optional #2995 two-heater replay without loading the AVR emulator."""
from bisect import bisect_right
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from solo_route_check import audit_wire,clocks

EXPECTED=['G28\n','M104 S210\nM140 S60\n',
          'M105\nG1 Z0.2 F300\nG1 X12 E0.5 F2400\n',
          'M114\nM400\nM114\n','M140 S0\nM104 S0\n']
BANK='749f01aaf0dc51d71932fc56b11069310cad3c2d50ea86ef6ce3c7b265689eae'


def power(d):
    # Reconstruct the two TIMSK3 bits and pin levels separately. During a
    # revoke the interrupt may be disabled just before the pin is cleared.
    events=[(t,0,v) for t,v in d['leaseMask']]
    for bit,pin,grants in ((2,'x4','grants'),(4,'x10','bedGrants')):
        assert d[grants] and d[pin] and d[grants][0][0]<d[pin][0][0]
        events.extend((t,bit,v) for t,v in d[pin])
    mask=high=both=previous=0
    history=[]
    for t,bit,v in sorted(events):
        assert t>previous
        if mask==high==6:
            both+=t-previous
        if bit:
            assert isinstance(v,bool) and bool(high&bit)!=v
            if v:
                assert mask&bit
            high^=bit
        else:
            assert v in (0,2,4,6)
            mask=v
        history.append((t,mask,high))
        previous=t
    assert not mask and not high and both>0
    times=[t for t,_,_ in history]
    def state(t):
        j=bisect_right(times,t)
        return history[j-1][1:] if j else (0,0)
    return both,state


def serial(d,state):
    assert [s for _,s in d['sender']]==EXPECTED
    wire=[[t+i*640,v] for t,s in d['sender'] for i,v in enumerate(s.encode())]
    age=audit_wire(d,wire)
    dual=[read-end for end,read,_ in d['reads'] if state(read)[0]==6]
    active=[read-end for end,read,_ in d['reads'] if state(read)==(6,6)]
    assert dual
    return dict(bytes=len(wire),maxRx=age,dualReads=len(dual),maxDual=max(dual),
                highReads=len(active),maxHigh=max(active,default=None))


def overlap(d,state,*,shutdown=(1,0)):
    # Reconstruct nesting independently of the interrupted PC observation.
    rows=d['rows']
    starts=[start for _,start,_ in rows['17']]
    chosen=[(s,e) for _,s,e in rows['26'] if s>d['sender'][1][0]]
    nested=critical=with_rx=0
    trace=[row for row in d['txSelections'] if row[0]>d['sender'][1][0]]
    for (s,e),(t,pc,outer) in zip(chosen,trace,strict=True):
        j=bisect_right(starts,s)-1
        inside=j>=0 and s<rows['17'][j][-1]
        assert s==t and outer==(17 if inside else 26)
        if inside:
            assert e<=rows['17'][j][-1]
            nested+=1
            if pc==0xec26:
                critical+=1
                with_rx+=any(s<=end<=e for end,_,_ in d['reads'])
    # Match each controller pass with two real PWM proposals, two CLI
    # entries, two compare writes and the ensuing TIMSK3 renewals.
    controls=d['controllers']
    offers=d['offers']
    assert shutdown in ((1,0),(0,1))
    assert [row[2:] for row in offers]==[[0,250],[1,255]]*len(controls)+[[ch,0] for ch in shutdown]
    times=[t for t,_ in d['leaseMask']]
    counts=[0,0]
    temps=d['temperatures']
    for i,((offer,_,ch,_),(t,_,mask,_,_)) in enumerate(zip(offers[:-2],temps,strict=True)):
        grants=d[('grants','bedGrants')[ch]]
        written=grants[counts[ch]][0]
        renewed,bits=d['leaseMask'][bisect_right(times,t)]
        assert controls[i//2][0]<offer<t<written<renewed<offers[i+1][0]
        assert state(t)[0]==mask and bits==mask|(2<<ch)
        counts[ch]+=1
    assert counts==[len(d['grants']),len(d['bedGrants'])]
    return dict(grants=counts,nestedTx=nested,nestedAtEC26=critical,rxAtEC26=with_rx,
                maxTxAtController=max(count for _,count in controls),
                maxTxAtCli=max(tx for _,tx,*_ in temps),
                empty=sum(depth==0 for *_,depth,enable in temps),
                armedE=sum(bool(enable&2) for *_,enable in temps),
                emptyAndE=sum(depth==0 and bool(enable&2) for *_,depth,enable in temps))


def check(d):
    assert d['mode']=='bed' and d['bank']==BANK and d['adc13']==107 and not d['adcLost']
    clocks(d)
    both,state=power(d)
    stats=serial(d,state)
    stats.update(overlap(d,state))
    tx=d['tx']
    assert tx.count('ok 0\r\n')==11
    assert not any(key in tx for key in ('Error:','Resend','Skip'))
    for part in ('TargetExtr0:210','TargetBed:60','TargetBed:0','TargetExtr0:0'):
        assert tx.count(part+'\r\n')==1
    assert 'T:190.0 /210 @:250 B:23.0 /60 B@:255' in tx
    assert 'X:3.22 Y:0.00 Z:0.20 E:0.50\r\n' in tx
    assert 'X:12.00 Y:0.00 Z:0.20 E:0.50\r\n' in tx
    cmd=d['commands']
    assert len(cmd)==11 and all(a<b for a,b in zip(cmd,cmd[1:]))
    assert [row[:2] for row in d['checkpoints']]==list(map(list,enumerate(cmd,1)))
    assert d['checkpoints'][8][2:6]==[1829,0,256,140]
    states=d['states']
    assert [s['commands'] for s in states]==[0,1,1,3,3,6,6,9,9,11,11]
    for (first,_),s,wait in zip(d['sender'],states[::2][:-1],(0,0,8_000_000,4_000_000,0),strict=True):
        assert first==s['at']+10_000+wait
    assert not any(s['loss'] or s['terminal'] for s in states)
    last=states[-1]
    assert not (last['lines'] or last['queued'] or last['e'])
    assert last['xyz']==[1829,0,256] and d['finalE']==140
    assert state(cmd[3])[0]==6 and state(cmd[6])[0]==6
    step=[t for t,sign,high,n in d['extruder'] if high]
    during=[read-end for end,read,_ in d['reads'] if step[0]<read<step[-1]]
    first=d['sender'][3][0]
    assert step[0]<first<cmd[6]<step[-1]<cmd[8]
    assert len(during)==len(EXPECTED[3])
    assert all(state(t)==(6,6) for _,t,_ in d['reads'] if step[0]<t<step[-1])
    stats.update(bothHighCycles=both,readsDuringExtrusion=len(during),maxMoving=max(during))
    assert stats==dict(bytes=90,maxRx=658,dualReads=67,maxDual=380,highReads=67,maxHigh=380,
                       grants=[11,11],nestedTx=50,nestedAtEC26=0,rxAtEC26=0,
                       maxTxAtController=0,maxTxAtCli=0,empty=10,armedE=2,emptyAndE=0,
                       bothHighCycles=15797999,readsDuringExtrusion=15,maxMoving=208),stats
    return stats


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=2:
        raise SystemExit('Supply the trace JSON with assertions enabled')
    print(json.dumps(check(json.loads(Path(sys.argv[1]).read_text())),sort_keys=True))
