"""X44 #2995. From N19 through the next two ADC publications to the temperature tick."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxcredit as credit

late,v,n,poll = credit.late,credit.v,credit.n,credit.poll
batch = n.batch
END = 373465
PIN = 'b15de45ffd4a31719af728e9b5a9656fb7d942d3b25b5e26a467f08aea4da843'


def prior(raw):
    rows = [r for r in raw.splitlines(keepends=True) if r.startswith(b'WAIT_RXCREDIT ')]
    if len(rows)!=1 or sha256(rows[0]).hexdigest()!=PIN:
        raise ValueError('Expected the checked N19 departure')
    data = json.loads(rows[0].split(b' ',1)[1])
    assert data['cut']==80400 and data['build']==2995 and data['releaseProof'] is False
    return data['departure']


def warmup(archive,sources):
    files = n.w.job.sense.sources(sources)
    order = n.w.job.mesh.ordered
    order(files,'StepExecutor.cpp','if (move->isBlocked())','queue.releaseFront();',
          'return 2000;', 'if (move->isWarmUp())','if (queue.count() <= move->getWaitForXLinesFilled())',
          'queue.retireFront();','return MoveQueue::warmupDelayTicks;')
    order(files,'MotionPlanner.cpp','void MotionPlanner::updateLookahead(',
          'tail.queueTaskId()==QueueTask::None && !tail.isWarmUp()', '&& !tail.isBlocked()')
    order(files,'MoveQueue.cpp','bool MoveQueue::storeRepeat()', 'if (a.flags || b.flags ||',
          'FLAG_WARMUP|FLAG_QUEUE_TASK|FLAG_ABORT_AT_ENDSTOPS|FLAG_BLOCKED',
          'if ((a.flags & FLAG_QUEUE_TASK) || !(a.joinFlags & FLAG_JOIN_GRID)) break;')
    order(files,'Motion.h','FLAG_WARMUP = 1;', 'FLAG_BLOCKED = 128;', 'FLAG_JOIN_GRID = 64;')
    img = batch.a.tx.w.cold_boot.linked.Image(archive,batch.a.tx.w.image.BOARD)
    assert batch.publish(img)==440
    count = 0
    for index in range(40):
        cpu = batch.Piece(img)
        for k in range(4):
            addr = batch.QUEUE+65*index
            for j,b in enumerate((7,1,3-k,0)):
                cpu.put(addr+j,b)
            cpu.put(addr+64,0)
            for size in range(4-k,41):
                cpu.put(batch.READ,index)
                cpu.put(batch.WRITE,(index+size)%40)
                cpu.put(batch.COUNT,size)
                cpu.pushreturn(0xe8d0)
                cpu.part(0x313ca,0xe802,0xe8f8)
                assert [pc for pc in cpu.steps if pc in (0x31422,0x31456,0x31462,0x31464)]==[
                    0x31422,0x31456,0x31462,0x31464]
                assert cpu.pc==0xe802 and int.from_bytes(cpu.r[12:16],'little')==batch.WARM
                assert not cpu.get(batch.FRONT,2) and cpu.get(batch.COUNT)==size-1
                assert cpu.get(batch.READ)==(index+1)%40
                count += 1
    assert count==6160
    return count


def calendar(tick,wrap):
    assert tick==299 and v.C+END+1567<wrap
    flags = list(range(v.BP,END+1,poll.GRID))
    assert len(flags)==91 and tick+len(flags)==v.tick.EVERY-1
    assert flags[-1]+poll.GRID==END+1 and v.B+len(flags)==26978
    pubs = []
    for i,f in enumerate(flags,v.B+1):
        key = bool((2*i)&4)
        assert i%128!=1 and (i%125 in (0,62))==(i==26937)
        if i%32==0:
            assert not key
            pubs.append(f)
        elif i==26937:
            assert f==201434 and not key and (f-v.BP)%poll.WRAP
        elif (f-v.BP)%poll.WRAP==0:
            assert not key
    assert pubs==[99034,230106,361178]
    over = list(range(v.OP,END+1,poll.WRAP))
    assert len(over)==23 and max((i-1)*3%125 for i,_ in enumerate(over,v.O+1))<122
    return pubs


def intervals(cut,limits,steps,pubs):
    assert steps==[[100001,32768],[67232,32768],[34463,34462]]
    wall = limits['wall']+limits['lag']
    assert wall+128<32768
    assert limits['b']==1398 and limits['o']==1479 and limits['b']+poll.WARM<poll.GRID
    assert max(limits['b'],limits['o'])+1919<poll.GRID-64
    start = cut['flag']
    active = [(start,cut['retiredBy'])]
    assert active==[(71150,71976)]
    flags = []
    for k in range(4):
        flags.append(start)
        for i,(rem,top) in enumerate(steps):
            assert batch.remaining(rem,top,False)==(steps[i+1][0] if i<2 else 0)
            if k+i:
                assert start>active[-1][1]
                if start<=END:
                    active.append((start,min(END,start+wall)))
            start += top+1
    assert flags==[71150,171151,271152,371153] and start==471154
    assert active[1][0]==cut['nextFlag'] and flags[1]==cut['earliestSecond']
    windows = []
    for flag in pubs:
        a,b = flag-(1919-v.READ),flag+limits['b']+1919
        assert b<END and all(end<a or begin>b for begin,end in active)
        windows.append([a,b])
    return dict(retirementFlags=flags,windows=windows,wall=wall)


def latency(prices,fee):
    assert prices==[799,800,803,1070,1072] and fee==poll.QUIET[2]==517
    assert poll.QUIET[:2]==(286,355) and n.h.TX==74
    regular,adc = [],[]
    for k in range(3):
        base = n.h.TX+k*v.RX+v.READ
        regular.append(base+max(prices[k],prices[k+1]+355,prices[k+2]+286+80))
        adc.append(base+max(n.null.CURVE[:k+3])+fee+80)
        assert max(regular[-1],adc[-1])<=min(k*v.FRAME+poll.LIMIT,3*v.FRAME-1)
    return dict(regular=regular,publication=adc)


def run(root,archive,sources,traces,report):
    if not __debug__:
        raise ValueError('Enable assertions')
    cut = prior(report.read_bytes())
    checks = warmup(archive,sources)
    paths,slots = late.timer(root,archive,sources)
    prices = [n.latency(paths,k) for k in range(5)]
    with patch.object(late,'PRICE',poll.QUIET[2]):
        limits = late.horizon(paths,slots)
    pubs = calendar(v.B%v.tick.EVERY,127771904)
    spans = intervals(cut,limits,late.samples(archive),pubs)
    times = latency(prices,poll.QUIET[2])
    last = END-poll.LIMIT
    for ms,(pin,_) in v.host.actual.PINS.items():
        data = v.host.actual.load(traces/f'pause-{ms}.json',pin)
        assert data['wrap']+6*poll.T3==127771904
        assert credit.first(data,5178)==cut
        packets = [(i,f-v.C,t-v.C) for i,f,t in data['packets'][:14]]
        assert [i for i,f,t in packets]==list(range(15,29))
        assert packets[-2][2]==370772<=last<packets[-1][1]+640
        timesIn = [t-v.C for t,b in data['received'][68:] if t-v.C<=last]
        assert timesIn==[f+j*640 for _,f,t in packets[:-1] for j in range(1,23)]
    return dict(build=2995,through=END,lastEnd=last,checks=checks,timer=spans,age=times,
                observedBytes=len(timesIn),observedLast=27,conditional=True,physicalAcceptance=False,
                releaseProof=False)


if __name__=='__main__':
    print('WAIT_RXPERIODS',json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
