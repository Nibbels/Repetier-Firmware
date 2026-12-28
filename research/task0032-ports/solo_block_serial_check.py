"""Reconcile credited V2 block profiles from the sender down to the E timer."""
from bisect import bisect_left,bisect_right
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys
import solo_block_serial as serial
from solo_block_geometry import geometry,wire
import solo_route_check as route
from solo_endpoint_print_check import motor
from solo_e_check import replay_owner
from solo_clock_feed_check import config
from solo_lead_order import demand
import solo_joint_cpu as cpu

INPUTS,PROFILES,BASED=geometry()
ENDS=[r[0] for r in PROFILES]


def packets(d,feed,extra):
    data,wait=serial.commands(feed)
    wire(feed,INPUTS,data,wait)
    assert len(extra)==4
    for i,ms in zip((33,97,161,225),extra,strict=True):
        wait[i]=40000+16000*ms
    assert [s for t,s in d['sender']]==['G28\n',
        'M104 S210\nM105\nG1 Z0.2 F300\nG1 X10 Y10 F5880\nM400\nM114\nN14 M110*22\n']
    raw=[[t+i*640,v] for t,s in d['sender'] for i,v in enumerate(s.encode())]
    assert len(d['commands'])==266 and len(data)==259
    acks=d['acknowledgements']
    assert all(term not in d['tx'] for term in ('Resend','Skip','Error:'))
    assert [r for r in d['tx'].splitlines() if r.startswith('ok ')]==['ok 0']*7+[
        'ok '+str(n) for n in range(15,274)]
    origin=d['eLog']['begin'][0]+10000
    prior=0
    for i,((n,t,end),(ack,done),block,gap) in enumerate(zip(d['packets'],acks,data,wait,strict=True)):
        assert n==ack==i+15 and end==t+640*len(block) and end<done
        if n>270:
            body=struct.pack('<HHHHi',5251,0,273,104,0) if n==273 else struct.pack('<HHHH',4227,0,n,400 if n==271 else 114)
            assert block[:-2]==body and block[-2]==sum(body)%255
            assert block[-1]==sum((len(body)-j)*b for j,b in enumerate(body))%255
        assert t==max(origin if i<5 else acks[i-5][1]+640,raw[-1][0],prior+gap)
        raw.extend([t+(j+1)*640,v] for j,v in enumerate(block))
        prior=t
    return route.audit_wire(d,raw),len(raw)


def raster(d,bases):
    x=[t for t,axis,sign,rise,*_ in d['pulses'] if t>d['commands'][7] and axis==0 and sign and rise]
    assert len(x)==6392 and len(bases)==734
    timer=d['rows']['17']
    starts=[s for _,s,e in timer]
    for t,x0 in zip(bases,BASED,strict=True):
        j=bisect_right(starts,t)-1
        assert j>=0 and bisect_right(x,t)==x0 and starts[j]<t<x[x0]<timer[j][2],(t,x0,bisect_right(x,t))
    return x


def leads(d,x):
    states=demand(d)
    states[0]=(0,0,0)
    times=sorted(states)
    def state(t):
        return states[times[bisect_right(times,t)-1]][1:]
    calls=[r for r in d['eLog']['entries'] if r[1]==0x2ee78 and r[-1]==17]
    result=[]
    lead=0
    for rate,lock,action in zip(d['rates'],d['locked'],calls,strict=True):
        t,speed,ptr,gain=rate
        u,saldo,old=lock
        v,_,target,mask,irq=action
        assert t<u<v and not mask and lead==old
        pending=saldo-65536 if saldo>=32768 else saldo
        assert state(u)==state(v)==(pending,lead)
        floor,part=divmod(speed*gain,65536)
        expected=floor+int(bool(part) and floor<lead and pending<=0)
        assert target==expected
        if lead!=target:
            assert states[v+12]==(0x2ee90,pending,target)
            assert states[v+22]==(0x2eea4,pending+target-lead,target)
        index=bisect_right(x,t)
        if index==4899:
            result.append((t,u,v,speed,gain,lead,pending,target))
        lead=target
    assert len(result)==1 and result[0][4]==152 and not lead
    return result[0]


def check(d,feed,timing,extra=(150,)*4):
    assert d['blockFeed']==feed and not d['adcLost'] and d['adc13']==107
    latency,nbytes=packets(d,feed,extra)
    times,positions=route.path(d,print_count=266)
    etimes,esteps,width=motor(d)
    assert width==31 and esteps[-1]==734
    summary,events,x=replay_owner(d,d['eLog'],timing,path=raster,amount=734,segments=256)
    pivot=leads(d,x)
    reverse=[(t,bisect_right(x,t)) for t,k,v in events if k=='step' and v<0]
    assert len(etimes)==2*(734+2*len(reverse))
    base=[t for t,k,v in events if k=='base'][563]
    assert base<x[4898]<pivot[0]
    early=[(t-base,s) for t,k,s in events if k=='step' and base<t<pivot[1]]
    assert nbytes==5737 and positions[-1]==[7916,1524,254]
    assert d['states'][-1]['xy']==[7916,1524,7916,1524]
    assert d['states'][-1]['z']==[254,256,0,-2,-2]
    # The receipt for N273 may be queued before M114 is executed.
    # Require the entire suffix, preserving all three separate receipts.
    pos='X:51.95 Y:10.00 Z:0.20 E:2.62'
    suffix=d['tx'].split('ok 272\r\n')[-1].splitlines()
    assert suffix in ([pos,'ok 273','TargetExtr0:0'],['ok 273',pos,'TargetExtr0:0'])
    assert max(times[-1],etimes[-1],d['depths'][-1][0])<d['commands'][-2]
    assert all(t<d['commands'][-2] for t in (summary['lastOwner'],summary['lastE']))
    cuts=profiles(d,x)
    pre=d['rateTrace']['pre']
    active=[n for t,n,index,q,depth,old,count,start in pre if q>=32 and old and count]
    readings=[q for t,n,index,q,depth,old,count,start in pre]
    assert len(early)<=1
    t,lock,action,speed,gain,lead,pending,goal=pivot
    measured=cpu.scan(d,expected_bytes=5737)
    assert latency==measured['rx']
    cpu.dense(d,measured)
    # Summaries are diagnostic. Only the exact recorded timing is assessed.
    return dict(feed=feed,reverse=len(reverse),near=[i for t,i in reverse if 4876<i<=4937],
                early=early,base=base,x=x[4898]-base,enter=t-base,locked=lock-base,
                speed=speed,lead=lead,pending=pending,goal=goal,cuts=cuts,
                slot=max(readings),deep=len(active),firstDeep=min(active,default=None),
                active160=readings[159:162],ack=measured['ack'],rx=latency,
                pwm=measured['pwm'],span=measured['span'],outside=measured['outside'],
                busy=measured['longest'][0],free=[r['free'] for r in measured['windows'].values()],
                xTicks=x[-1]-x[0],xTail=x[-1]-x[1523],longest=max(b-a for a,b in zip(x,x[1:])),
                minSetup=summary['setup'],minHold=summary['holdFromRise'],
                minSpace=summary['spacing'],lastE=summary['m114']-summary['lastE'],
                longestLater=summary['longestSubsequent'][0],peak=summary['peak'],
                drains=sum(q==0 for t,p,q,pc in d['depths'])-1)


def profiles(d,x):
    info=d['rateTrace']
    assert [r[1] for r in info['pre']]==list(range(15,271))
    assert [(r[0],r[3]) for r in info['pub']]==[(t,q) for t,q,b,p in d['depths'] if b>q]
    assert all(0<=q<=40 and 0<=b<=40 and abs(b-q)==1 for t,q,b,p in d['depths'])
    pub={n:(t,index) for t,n,index,*_ in info['pub']}
    # A joined final edge may already compute the *next* line's lead.
    # Assign lines by the last activation preceding each physical X step.
    bands=[[] for _ in range(len(x)+1)]
    for r in d['rates']:
        bands[bisect_right(x,r[0])].append(r)
    cuts=[]
    for i,edge in enumerate(x):
        line=bisect_right(ENDS,i)
        n=line+15
        t,k=pub[n] if n in pub else pub[n-1]
        rows=bands[i]
        start,rate,ptr,gain=rows[-1]
        assert t<start<edge and ptr==0xc63+65*k and gain==PROFILES[line][-1]
        if len(rows)>1:
            assert len(rows)==2 and i in ENDS and not rows[0][1] and not rate
            assert rows[0][2:]==bands[i-1][-1][2:]
            cuts.append(n)
        else:
            assert bool(rate)==bool(i)
    assert len(bands[-1])==1 and not bands[-1][0][1]
    return cuts


def controls(d,feed,extra):
    def verify():
        packets(d,feed,extra)
    x=[t for t,axis,sign,rise,*_ in d['pulses'] if t>d['commands'][7] and axis==0 and sign and rise]
    tests=((d['reads'][72],2,verify),(d['received'][72],1,verify),
           (d['packets'][33],1,verify),(d['acknowledgements'][160],0,verify),
           (d['rates'][4899],3,lambda: profiles(d,x)),
           (d['locked'][4899],2,lambda: leads(d,x)),
           (d['extruder'][0],0,lambda: motor(d)))
    for row,i,test in tests:
        row[i]+=1
        try:
            test()
        except AssertionError:
            continue
        else:
            raise AssertionError(('missed fault',feed,row,i))
        finally:
            row[i]-=1
    return len(tests)


def verify(folder,timing):
    digest=sha256()
    rows=[]
    for feed in serial.FEEDS:
        raw=(folder/f'f{feed}.json').read_bytes()
        digest.update(sha256(raw).digest())
        d=json.loads(raw)
        row=check(d,feed,timing)
        assert not row['cuts'] and not row['drains'] and not row['deep'] and not row['near']
        assert row['pending']==0 and row['lead']==row['goal']==(10 if feed==7200 else 11)
        assert len(row['early'])==1 and row['early'][0][1]==1
        assert controls(d,feed,(150,)*4)==7
        rows.append(row)
        print(json.dumps(row),flush=True)
    assert digest.hexdigest()=='6cc921097ef6ad723a4ce80cea5a17ff2f78d1a6ce362d5edfca66cb71c8e698'
    return rows


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=7:
        raise SystemExit('Supply OBJDUMP original-build half-build original-runs half-runs booking.json')
    objdump,original,half,ref,candidate,booking=(Path(x).resolve() for x in sys.argv[1:])
    a=verify(ref,config(objdump,original,'reference',booking)[-1])
    b=verify(candidate,config(objdump,half,'half',booking)[-1])
    assert a==b
    print('16 complete prints, 112 changes rejected, releaseProof=False')
