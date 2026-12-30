"""X44 #2995. Queue transitions after N237 and the warm-up barrier at 500 ms."""
from bisect import bisect_right
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_actual as actual, wait_job as job, wait_rxlastcut as prior

C=prior.p.C
TAIL=1919
SOURCE='21ea0ccfb90106342c2439a854c2c810b1794e41d80ea37bd3731e65bba1b987'
# Last completed Timer1 RETI before byte 4975, X, E, queue front, depth, end of burst.
START={0:(23146906,6792,637,191,40,238),200:(26345173,7733,745,221,15,243),
       275:(27547073,8086,786,233,3,243),500:(31146025,8168,780,None,0,244)}


def anchors(source):
    names=('CompareDeadline.h','ExtrusionOutput.h','HAL.cpp','Motion.cpp','MoveQueue.h','StepExecutor.cpp')
    raw={name:(source/'Repetier'/name).read_bytes() for name in names}
    if sha256(b''.join(raw.values())).hexdigest()!=SOURCE:
        raise ValueError('Different Timer1 or queue source')
    files={k:v.decode() for k,v in raw.items()}
    ordered=lambda n,*s:job.mesh.ordered(files,n,*s)
    ordered('ExtrusionOutput.h','return !relaxTicks_;','relaxTicks_ = 70;','void onIdleTick()',
            '--relaxTicks_;','setLeadSteps(0);')
    ordered('Motion.cpp','!queue.count() && Printer::extrusionOutput.relaxDelayElapsed() && pathOptimize',
            'if (warmup) PrintLine::publishWarmup();','void PrintLine::publishWarmup()',
            'uint8_t w = MoveQueue::warmupLines;','while (w--)','p->flags = FLAG_WARMUP;',
            'p->setWaitForXLinesFilled(w);','queue.publish(true)')
    ordered('MoveQueue.h','warmupLines = 4;','warmupDelayTicks = 100000L;')
    ordered('StepExecutor.cpp','if (move->isWarmUp())','queue.count() <= move->getWaitForXLinesFilled()',
            'queue.releaseFront();','return 2000;','queue.retireFront();','return MoveQueue::warmupDelayTicks;')
    ordered('HAL.cpp','CompareDeadline::firstTop(delay, correction)','CompareDeadline::remaining(delay, actual',
            'uint32_t remaining = stepperWait;','uint32_t delay = 3000U;','if (remaining)',
            'StepExecutor::serviceCorrectionBetweenSlots();','delay = remaining - 1U;',
            'Printer::extrusionOutput.onIdleTick();','setMotionTimer(delay, remaining != 0);')
    ordered('CompareDeadline.h','longThreshold = 65280;','longChunk = 32768;',
            'nominalTop < longThreshold ? uint16_t(nominalTop) : longChunk',
            'if (pending)','return nominalTop + 1UL;',
            'nominalTop > programmedTop ? nominalTop - programmedTop : 0;')


def chunks():
    """Unclamped CTC sequence with no intervening correction or pending flag."""
    left=100001
    out=[]
    while left:
        top=left-1 if left-1<65280 else 32768
        out.append(top+1)
        left=split(left-1,top,False)
    assert out==[32769,32769,34463]
    return out


def split(top,actual_top,pending):
    """Elapsed ticks plus continuation cannot shorten the requested interval."""
    if type(top) is not int or type(actual_top) is not int or not (0<=top<=100000 and 0<=actual_top<=65535):
        raise ValueError('Different Timer1 TOP')
    left=top+1 if pending else max(0,top-actual_top)
    elapsed=0 if pending else actual_top+1
    assert elapsed+left>=top+1
    return left


def barrier(first,end,age=3001):
    # The first new publication needs the last byte of N238. The servicing
    # compare flag could already be old. Its age is a separate premise.
    if end!=first+153*640+TAIL:
        raise ValueError('Expected the entire seven-packet burst and tail')
    if type(age) is not int or not 0<=age<=13601:
        raise ValueError('Insufficient age bound for the warm-up flag')
    earliest=first+21*640-age
    gap=earliest+sum(chunks())-end
    assert gap>0
    return dict(maxAge=age,earliestFlag=earliest,margin=gap,firstPossibleNext=earliest+sum(chunks()))


def line(ms,n):
    """Logical queue number to the last G1 in that slot, including the repeated pair."""
    if ms not in START or type(n) is not int or not 190<=n<=260:
        raise ValueError('Outside the observed queue range')
    if ms==500 and 236<=n<=239:
        return None
    return n+1+int(n>=221)-4*int(ms==500 and n>=240)


def shift(depth,old,new,pc):
    if old!=depth or not 0<=new<=40 or (new-old,pc) not in ((-1,0x28484),(1,0x1707a)):
        raise ValueError('Unexpected occupancy or queue writer')
    return new


def check_warmup(first,end,events,timers):
    bound=barrier(first,end)
    first_five=events[:5]
    if [(a,b) for _,a,b,_ in first_five]!=[(k,k+1) for k in range(5)]:
        raise ValueError('Missing warm-up or first motion')
    assert first_five[0][0]>=first+21*640
    retire=[t for t,a,b,_ in events if b<a][:4]
    assert len(retire)==4
    flags=[t for t,_,_ in timers]
    starts=[]
    for t in retire:
        i=bisect_right(flags,t)-1
        assert i>=0 and t<timers[i][2]
        dates=flags[i:i+4]
        assert [b-a for a,b in zip(dates,dates[1:])]==chunks()
        starts.append(dates[0])
    assert all(b-a==100001 for a,b in zip(starts,starts[1:]))
    assert starts[0]>=bound['earliestFlag'] and starts[0]<end<starts[1]
    return bound|dict(flags=starts,retire=retire,firstFive=[e[0] for e in first_five])


def branch(data,ms,xs):
    ret,step,net,front,depth,burst=START[ms]
    packets=[(k,a-C,b-C) for k,a,b in data['packets'][223:]]
    assert [k for k,_,_ in packets]==list(range(238,274))
    first=packets[0][1]+640
    assert first==23147637+16000*ms
    assert all((a==b)==(k<=burst) and a>=b for (_,_,b),(k,a,_) in zip(packets,packets[1:]))
    end=packets[burst-238][2]+TAIL
    limit=packets[-1][2]+TAIL
    assert [t-C for t,_ in data['received'][4974:]]==[t for k,a,b in packets for t in range(a+640,b+1,640)]
    rows=[(a-C,b-C,c-C) for a,b,c in data['rows']['17'] if a-C>=prior.CUTS[-1]]
    assert max(c for _,_,c in rows if c<first)==ret
    # Positive X since the common home reference. Count physical pulses,
    # including a pulse before its queue retirement in the same vector.
    steps=[t-C for t,axis,sign,up,*_ in data['pulses'] if t>C and axis==0 and sign and up]
    xpos=lambda t:1402+bisect_right(steps,t)
    assert xpos(ret)==step and sum(s for t,s,up,_ in data['extruder'] if up and t-C<=ret)==net
    assert not any(t-C>prior.CUTS[-1] and axis==0 and not sign and up and t-C<=limit
                   for t,axis,sign,up,*_ in data['pulses'])
    events=[(t-C,a,b,pc) for t,a,b,pc in data['depths'] if prior.CUTS[-1]<t-C<=limit]
    index,q=190,40
    history=[(prior.CUTS[-1],index,q)]
    exits=[]
    for t,a,b,pc in events:
        assert t>history[-1][0]
        q=shift(q,a,b,pc)
        if b<a:
            packet=line(ms,index)
            expected=xs[(packet or 237)-14]+1372
            assert xpos(t)==expected
            exits.append((t,index,packet,expected))
            index+=1
        history.append((t,index,q))
    times=[t for t,_,_ in history]
    def state(t):
        _,i,q=history[bisect_right(times,t)-1]
        return [i if q else None,q,xpos(t)]
    assert state(ret)==[front,depth,step]
    z=248+sum(1 if sign else -1 for t,axis,sign,up,*_ in data['pulses']
              if prior.CUTS[-1]<t-C<=ret and axis==2 and up)
    assert z=={0:248,200:250,275:251,500:251}[ms]
    remaining=None
    if front:
        packet=line(ms,front)
        assert xs[packet-15]+1372<=step<xs[packet-14]+1372
        remaining=xs[packet-14]+1372-step
        assert remaining=={0:5,200:8,275:21}[ms]
    frames=[]
    for k,a,b in packets:
        sizes=[state(a)[1]]+[q for t,_,q in history if a<t<=b]
        frames.append([k,*state(a),min(sizes),max(sizes)])
    changes=[(t,a,b) for t,a,b,_ in events if ret<t<=end]
    sizes=[depth]+[b for _,_,b in changes]
    part=[r for r in rows if ret<r[0]<=end]
    out=dict(at=ret,x=step,z=z,remaining=remaining,netE=net,head=front,depth=depth,first=first,through=end,lastPacket=burst,
             bytes=22*(burst-237),nextT=part[0][0],timerFlags=len(part),changes=changes,
             low=min(sizes),high=max(sizes),lastX=xpos(end),frames=frames,
             exits=[row for row in exits if ret<row[0]],minimum=min([depth]+[q for t,_,q in history if t>ret]))
    if ms==500:
        after=[e for e in events if e[0]>ret]
        idle=[a for a,_,_ in rows if max(t for t,_,q in history if t<=ret and not q)<a<after[0][0]]
        assert data['commands'][230]-C>=first+21*640 and data['commands'][230]-C<after[0][0]
        assert len(idle)>71 and all(b-a==3001 for a,b in zip(idle,idle[1:]))
        assert not any(ret<t-C<=end and up for t,_,_,up,*_ in data['pulses'])
        assert not any(ret<t-C<=end and up for t,_,up,_ in data['extruder'])
        warm=check_warmup(first,end,after,rows)
        assert idle[-1]+3001==warm['flags'][0] and warm['flags'][0]>=after[0][0]-3001
        out['warmup']=warm|dict(idleFlags=len(idle))
    return out


CUTS={
    0:(23146907,'5e853f9707c3af53a106aeb11dcf7e073f05f01f334c6989ff0ef00d1abf3f84'),
    200:(26345994,'4c8be70bd2d9e1dbe6fb87e1176989c15ce2ca45c31e1ebbbecc1276b82e7c8a'),
    275:(27547078,'cff49a66fe2f7a3b5223377d4670db0c67565e279a7ff40df1718059d34d1b00'),
    500:(31146026,'2845628803bfb3e19112da4ae4c6459cbeecbdc3d893692b02f472955381fcc0'),
}


def entry(ms,row,raw):
    at,pin=CUTS[ms]
    if len(raw)!=8736 or sha256(raw).hexdigest()!=pin or not row['at']<at<min(row['first'],row['nextT']):
        raise ValueError('Different Timer1 entry')
    u=lambda a,n=4:int.from_bytes(raw[a:a+n],'little')
    n,q,z,x=row['head'],row['depth'],row['z'],row['x']-1372
    assert u(0x4ff)==u(0xa35,2)==0 and u(0x6e,2)==517
    assert struct.unpack_from('<iiii',raw,0xa46)==(x,0,x,0)
    assert struct.unpack_from('<iiiii',raw,0x45e)==(z,256,0,z-256,z-256)
    queue=struct.unpack_from('<HBBB',raw,0x168b)
    reserve=u(0x792)
    if n is None:
        assert queue==(0,1,1,0) and u(0xa39,1)==u(0xa37,2)==u(0x6ab,2)==u(0x6a3)==reserve==0
        assert u(0x88,2)==3000
        kind='idle'
    else:
        head=(n+5)%40
        slot=0xc63+65*head
        assert queue==(slot,head,(head+q)%40,q)
        dx,de,flags={0:(31,3,0),200:(30,3,96),275:(30,4,0)}[ms]
        assert raw[slot:slot+4]==bytes((207,flags,0,159))
        assert struct.unpack_from('<IIII',raw,slot+4)==(dx,0,0,de)
        assert u(slot+60)==row['remaining'] and u(0x694)==de*row['remaining']%dx
        assert u(slot+40)==reserve==(27885540 if ms==275 else 6080**2)
        assert u(0xa37,2)==14 and u(0x78f,1)==0 and u(0x6ab,2)==u(0x78c,2)==6080
        assert u(0x6a3)==6080**2 and u(0x221)==2632
        kind={0:'steady',200:'repeatDone',275:'limitedExit'}[ms]
    return dict(at=at,memory=pin,kind=kind,lead=u(0xa37,2),rate=u(0x6ab,2),reserve=reserve)


def run(traces,source,snapshots):
    if not __debug__:
        raise ValueError('Assertions required')
    anchors(source)
    xs=job.moves()
    assert prior.STEPS[-1]==6765 and prior.CLOCKS[prior.CUTS[-1]][-1]==40
    assert prior.motion.locate(6765)==(190,0)
    assert xs[207:210]==(6309,6339,6369)
    rows={ms:branch(actual.load(traces/f'pause-{ms}.json',pin),ms,xs) for ms,(pin,_) in actual.PINS.items()}
    for ms,row in rows.items():
        row['entry']=entry(ms,row,(snapshots/f'{ms}-{CUTS[ms][0]}').read_bytes())
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                rxProof=False,source=SOURCE,branches=rows)


if __name__=='__main__':
    print('WAIT_RXFORKX',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
