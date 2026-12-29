"""X44. First queued activation and the difference between draining and booking."""
from itertools import product
from math import isqrt
from pathlib import Path
import json
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_writers as owners

interval = owners.wait_forward.interval
hand = interval.hand
pair = owners.wait_forward.pair
ACCEL = (228570,914280,1580641,1580642)
QUEUE,ACTIVE,COUNT = 0xc63,0x168b,0x168f
CLOCK,RATE = 0x698+11,0x78c
MOVE = 0x313ca


def expected(n,a,q,gain,extra):
    if n not in (1,30) or a not in ACCEL or q not in (-3,0,1) or gain not in (0,152) or extra not in (0,1):
        raise ValueError('Expected prepared activation')
    end = 0 if n==1 else 2*a
    rate = isqrt(end)
    period = (32000000-1)//isqrt(a)+1 if not end else owners.first_period(a)
    h = (rate*gain)//65536
    return period,end,rate,h,q+1+extra+h


def activate(img,n,a,q,gain,extra,start):
    """Call the queued executor twice. No advance of wall time or hardware between calls."""
    period,end,rate,h,pending = expected(n,a,q,gain,extra)
    d = -1 if q>0 else 1
    c = hand.Cpu(img,q=q,lead=0,direction=d,armed=q<0)
    # Host X+ and E+, awake channels, one published slot, no active owner.
    # The 1:1 line uses E as primary axis, matching setSegmentGeometry.
    for offset,value,width in ((0,0x89,1),(2,3 if n==1 else 0,1),(3,0x99,1),(4,n,4),(16,1 if n==1 else 4,4),
                               (48,a,4),(52,14939,2),(54,start,2),(58,gain,2),(60,n,4)):
        c.put(QUEUE+offset,value,width)
    for address,value,width in ((0x168e,1,1),(COUNT,1,1),(0x78b,1,1),(0x88,1000,2),
                                (0x672,13,1),(0x673,13,1),(0x100,2,1),(0x488,1,1),(0x484,320,2),
                                (0x46a,-1,4),(0x462,1000,4),(0x20d,15,1),(0x208,0,4),
                                (hand.E+4,70,1),(interval.ss.RATIO,extra*interval.AUTO,4),
                                (interval.ss.REM,interval.UNIT-1,4)):
        c.put(address,value,width)
    assert c.get(ACTIVE,2)==0
    before = c.state()
    c.execute(MOVE,masked=True)
    pcs = [pc for pc,*_ in c.trace]
    assert [pc for pc in pcs if pc in (0x30c8a,0x2ceb2,0x312a8,0x3154e,0x2cc84)]==[
        0x30c8a,0x2ceb2,0x312a8,0x3154e,0x2cc84]
    assert c.get(ACTIVE,2)==QUEUE and c.get(QUEUE+60,4)==n and c.get(COUNT)==1
    assert int.from_bytes(c.r[22:26],'little')==period
    assert (c.get(RATE,2),c.get(CLOCK,4),c.get(CLOCK+8,2))==(0,end,rate)
    assert c.state()==before and c.get(interval.ss.REM,4)==interval.UNIT-1
    assert [(addr,v) for _,addr,v,_ in c.events]==[(hand.E+16,0)]  # permit already awake E

    c.execute(MOVE,masked=True)
    assert c.get(QUEUE+60,4)==n-1 and c.get(RATE,2)==rate
    assert c.get(ACTIVE,2)==(QUEUE if n>1 else 0) and c.get(COUNT)==int(n>1)
    assert c.get(interval.ss.REM,4)==(interval.AUTO if extra else interval.UNIT)-1
    # Count the low-byte commits to pendingSteps_. The lead commit is separate.
    writes = [v for _,addr,v,_ in c.events if addr==hand.E]
    values = [q+1]+([q+2] if extra else [])+([pending] if h else [])
    assert writes==[v%256 for v in values]
    assert c.state()==(pending,h,70,0,d,0,7)
    if n==1 and q==1:
        # Counterexample to carrying forward a *previous* stationary exit.
        assert [interval.compare(c,36) for _ in range(pending+2)]==[0]+[1]*pending+[0]
        assert c.state()[-1]==5
    return period


def compare_drain(img,i,p,d,w):
    """Single COMPA from armed state with h=0. Drain changes neither target nor service path."""
    runs = []
    for request in (False,True):
        c = hand.Cpu(img,q=p,direction=d,armed=True,delta=0)
        c.put(hand.E+5,i,4)
        c.put(hand.E+9,w,4)
        if request:
            c.execute(interval.DRAIN,masked=True)
            assert [(a,v) for _,a,v,_ in c.events]==[(hand.E+14,1)]
            assert c.state()==(p,0,0,w,d,1,7)
        pulse = interval.compare(c,i)
        state = c.state()
        assert state[-1]==7 and state[-2]==int(request)
        assert abs(state[0])!=1 or state[0]*state[4]>0
        runs.append((pulse,state[:5],c.events,c.trace))
    assert runs[0]==runs[1]


def evaluate(root,inputs):
    img = inputs[1]
    assert img.addr('PrintLine::queue')==QUEUE and img.addr('StepExecutor::stepClocks')+11==CLOCK
    assert img.addr('StepExecutor::queuedRate')==RATE and img.find('StepExecutor::performQueueMove(')==MOVE
    assert img.find('ExtrusionOutput::drain(')==interval.DRAIN
    cases = list(product((1,30),ACCEL,(-3,0,1),(0,152),(0,1),(0,1000,14939)))
    periods = sorted({activate(img,*case) for case in cases})
    pairs = held = 0
    for i in interval.INTERVALS:
        for sign,d,w in product((-1,1),(-1,0,1),sorted(interval.wait_words(i))):
            for distance in (1,2,3):
                if distance!=1 or sign==d:
                    compare_drain(img,i,distance*sign,d,w)
                    pairs+=1
                else:
                    c = hand.Cpu(img,q=sign,direction=d)
                    c.put(hand.E+5,i,4)
                    c.put(hand.E+9,w,4)
                    assert c.state()[-1]==5
                    c.execute(interval.DRAIN,masked=True)
                    assert [interval.compare(c,i) for _ in range(3)]==[0,sign,0]
                    assert c.state()==(0,0,0,0,sign,1,5)
                    held+=1
    assert (len(cases),pairs,held)==(288,196,56)
    assert periods==[17998,18008,23669,25458,33473,47338,66946]
    return dict(activations=len(cases),periods=periods,pairedDrain=pairs,singletons=held)


def check(root,*paths,jobs=4):
    sources = owners.check(root)
    rows = pair.collect(root,*paths,jobs=jobs,evaluate=evaluate)
    assert len(rows)==len(pair.ORDER) and all(row==rows[0] for row in rows)
    per,pcs = rows[0]
    assert {MOVE,0x2cc84,0x312a8,interval.DRAIN,0xd8cc}<=set(pcs)
    return dict(source=sources['source'],builds=list(pair.ORDER),perImage=per,
                distinctFetchedAddresses=len(pcs),conditional=True,prepared=True,
                runHistory=False,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
