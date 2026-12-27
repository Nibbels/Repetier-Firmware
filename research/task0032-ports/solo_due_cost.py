"""Reconcile each X interval with actual comparison, dispatch and nested IRQs.

Usage: python3 solo_due_cost.py AVR_OBJDUMP BUILD_DIR ROUTE_DIR/{ramp,wet}.json
One JSON per invocation. Both 20 mm X+E plateaux and 80 mm steady windows.
No assumption of equal IRQ load on modified schedules.
"""
from bisect import bisect_left
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch

from solo_due_run import IMAGES
from solo_group_long_check import inspect
from solo_rate_check import cfg, Clock, audit

TRACE = {
    ('ahead','wet'): 'e3697594b78fb55e215fbecb0c82e5dd69118de7ef03d1096cb2e5a80dfa2dfa',
    ('level','wet'): 'dc546c0fcb9f2375632ea50c572b0ed09de2120755d8380f9d29fcf4ff8e8042',
    ('level','ramp'): 'fe36ca510f00114d22dfb17ccb981c9f0bc9a2ce4a22f1f406404420d9fa3641',
    ('ahead','ramp'): 'dc490ec4e9c2e15bc3bd72251dacdf73b042f3306c572d68d7c24a041adfef66',
}
PERIOD = 1072


# One selected path per image, settled X+E, no nominal E booking this
# visit, no pending Timer0 gate and no Z error. Byte PCs identify taken
# branches/skips. All remaining conditions fall through. The equal-cost
# compare at 0xe90a falls through when the requested TOP has enough room.
TAKEN = """
e602 e610 e62c e6be e6d8 e716 e884 e8b2 e8b6 e8f4 ecec ecf4
2d226 2d2c8 2d2f8 2d300 2d308 2d310 2d314 2d48c 2d5ba
"""
SPECIFIC = {
    'level':"""2d848 2d862 2d876 2d886 2dbd6 2dbde 2dbe6 2dbee 2dc9e 2dce6
               2dcee 2dd44 2dd6e 30e56 30e5e 30e68 30e90 30f48 31514 31530""",
    'ahead':"""2d844 2d85e 2d872 2d882 2dbc8 2dbd0 2dbd8 2dbe0 2dc90 2dcd8
               2dce0 2dd24 2dd2c 2dd72 2dd9c 30e84 30e8c 30e96 30ebe 30f76 31542 3155e""",
}


def basic(ins,name):
    node,graph=cfg.explore(ins)
    taken={int(pc,16) for pc in (TAKEN+SPECIFIC[name]).split()}
    t=5+cfg.clocks(ins,68,node[0])
    seen=set()
    at={}
    while True:
        assert node not in seen
        seen.add(node)
        pc=node[0]
        at[pc]=t
        edges=graph[node]
        if not edges:
            assert node==(0xe6a2,()) and ins[pc][1]=='reti'
            t+=cfg.clocks(ins,pc,None)
            break
        if pc in taken:
            assert len(edges)==2 and edges[1][0]!=pc+ins[pc][0]
        node=edges[int(pc in taken)]
        t+=cfg.clocks(ins,pc,node[0])
    assert taken<=at.keys()
    fall,advance,total=(0x2d83a,0x2d87e,1004) if name=='level' else (0x2d834,0x2d87a,1039)
    assert [at[p] for p in (0xe796,0x2d1f0,0x2d23c,0x2d318,0x2d58a,fall)]==[160,313,359,465,522,648]
    assert at[advance+4]-at[advance]==63
    assert at[0xe916]==total-78 and t==total
    return (at[0x2d58a],at[fall]-at[0x2d58a],at[0xe916]-at[0x2d58a],t)


def offsets(ins,name):
    # The simulator timestamps pin and OCR stores after the instruction.
    # An LDS samples TCNT1L one cycle after instruction start, and a TOP
    # expires after TOP+1 clocks in the model. Both timestamps include +2.
    assert ins[0x2d588][1:] == ('sbi','0x11, 0\t; 17')
    assert ins[0x2d5b2][1]=='cli' and ins[0x2d5ba][1]=='cpse'
    assert ins[0xe8f8][1]=='cli' and ins[0xe90a][1]=='brcc'
    assert all(ins[p][1]=='lds' and '0x0084' in ins[p][2] for p in (0x2d5be,0xe8fa))
    assert ins[0xe912][1]=='sts' and ins[0xe912][2].startswith('0x0088,')
    assert ins[0xe902][2].startswith('r24, 0x60') and ins[0xe904][2].startswith('r25, 0xFF')

    def ticks(pc,end,jump=None):
        total=0
        while pc<end:
            width=ins[pc][0]
            nxt=pc+width
            if pc==jump:
                nxt+=ins[nxt][0]
            total+=cfg.clocks(ins,pc,nxt)
            pc=nxt
        assert pc==end
        return total

    open_time=ticks(0x2d58a,0x2d5b2)
    sample=ticks(0x2d58a,0x2d5be,0x2d5ba)+2
    tail=ticks(0xe8fa,0xe916)
    assert tail==ticks(0xe8fa,0xe916,0xe90a)
    reserve=128+32+2-tail
    assert (open_time,sample,reserve)==(20,29,148)
    prefix=0
    if name=='ahead':
        assert ins[0x2dd38][2].startswith('r16, 0x40') and ins[0x2dd3a][2].startswith('r17, 0x01')
        prefix=320
    return open_time,sample,reserve,prefix


def ledger(d,settings,nominal,ramp):
    open_time,sample,reserve,prefix=settings
    if ramp:
        ref=audit(d,'wet',1)
        ref.update(time=ref['wall'],own=ref['timer1'])
        window=slice(488,2559)
        count=2070
    else:
        ref=inspect(d)['core']
        window=slice(1000,-1000)
        count=10190
    clock=Clock(d['rows'])
    x=[(t,p) for t,a,s,r,p,n in d['pulses'] if t>d['commands'][7] and a==0 and r][window]
    assert len(x)==count+1 and all(p==0x2d58a for t,p in x)
    falls=[t for t,a,s,r,p,n in d['pulses'] if t>d['commands'][7] and a==0 and not r][window]
    assert len(falls)==len(x)
    tops={}
    for t,p,val in d['tops']:
        tops.setdefault(clock.irq(t),[]).append((t,p,val))

    def overlap(a,b):
        # A compare becoming due may split a different ISR. Clip exactly.
        left=max(0,bisect_left(clock.when,a)-1)
        right=bisect_left(clock.when,b)
        cnt=Counter()
        for u,v,k in clock.extra[left:right]:
            if v>a:
                cnt[k]+=min(v,b)-max(u,a)
        return cnt

    components=Counter()
    all_irq=Counter()
    anchor_irq=Counter()
    entry_irq=Counter()
    delay_irq=Counter()
    rises=Counter()
    tails=Counter()
    clamped=0
    after_irq=Counter()
    gap_irq=Counter()
    gap_free=0
    own=0
    for (a,_),low,(b,_) in zip(x[:-1],falls[:-1],x[1:],strict=True):
        i=clock.irq(a)
        assert i+1==clock.irq(b) and b-a>=PERIOD
        due,start,end=clock.calls[i]
        q,next_start,_=clock.calls[i+1]
        (r,pr,_),(t,pt,val)=tops[i]
        assert (pr,pt)==(0xe796,0xe916) and start<r<a<t<end<=q<=next_start<b
        assert ((q-due-1)&255)==val
        assert clock.own(start,r)==160 and clock.own(t,end)==78
        rise=clock.own(next_start,b)
        tail=clock.own(a,t)
        width=clock.own(a,low)
        assert width>=nominal[1]
        # The first full-speed return is not reused. The next still has
        # a slower Advance path. Keep both visits in the ramp accounts.
        transition=0
        if ramp and a==x[0][0]:
            transition=363 if prefix else 391
        if ramp and a==x[1][0]:
            transition=77
        assert tail-nominal[2]==width-nominal[1]+transition
        # Entering the plateau sets the phase before the first reuse.
        credit=0 if ramp and a==x[0][0] else prefix
        own+=tail+78+rise
        rises[rise]+=1
        tails[tail]+=1

        # A nested service may start as late as the boundary before CLI.
        first=Counter()
        for u,v,k in clock.extra[bisect_left(clock.when,a):bisect_left(clock.when,t)]:
            if u-a-sum(first.values())<=open_time:
                first[k]+=v-u
        anchor=sum(first.values())
        requested=a+PERIOD+sample-credit+anchor
        earliest=t+reserve
        assert q==max(requested,earliest), (i,q,requested,earliest)
        clamp=q-requested
        clamped+=int(clamp>0)
        # Separate the part of the floor already implied by Timer1's own
        # tail from the additional delay when service intervenes after CLI.
        floor_own=max(0,tail+reserve-(PERIOD+sample-credit))
        assert clamp>=floor_own
        after=overlap(a,t)-first
        assert sum(after.values())==t-a-tail-anchor
        after_irq.update(after)
        gap=overlap(end,q)
        gap_irq.update(gap)
        gap_free+=q-end-sum(gap.values())

        late=overlap(q,next_start)
        nested=overlap(next_start,b)
        assert sum(nested.values())+rise==b-next_start
        dispatch=next_start-q-sum(late.values())
        assert dispatch>=0
        all_irq.update(overlap(a,b))
        anchor_irq.update(first)
        entry_irq.update(nested)
        delay_irq.update(late)
        parts=dict(sample=sample,prefixCredit=-credit,anchorIRQ=anchor,
                   floorOwn=floor_own,floorIRQ=clamp-floor_own,
                   dispatchIRQ=sum(late.values()),dispatchOther=dispatch,
                   riseOwn=rise,riseIRQ=sum(nested.values()))
        assert b-a==PERIOD+sum(parts.values())
        components.update(parts)

    assert min(rises)==nominal[0] and min(tails)==nominal[2]
    assert ref['time']==PERIOD*count+sum(components.values())
    assert own==ref['own'] and all_irq==ref['services']
    assert ref['time']==own+sum(all_irq.values())+ref['free']
    assert all_irq==anchor_irq+after_irq+gap_irq+delay_irq+entry_irq
    assert ref['free']==gap_free+components['dispatchOther']
    return dict(base=nominal,elapsed=ref['time'],target=PERIOD*count,over=sum(components.values()),
                timer1=own,others=all_irq,free=ref['free'],components=components,
                clamps=clamped,afterAnchorIRQ=after_irq,anchorIRQ=anchor_irq,gapIRQ=gap_irq,
                dispatchIRQ=delay_irq,riseIRQ=entry_irq,riseOwn=rises,tailOwn=tails)


def tie_check(ins,d):
    # The two Timer0 histories are retained by the masked-start model.
    # Require the post-instruction addresses in this exact linked image.
    for pc,port in ((0x2ee3c,0x15),(0x2ee96,0x27),(0x2ee9a,0x15)):
        size,op,ops=ins[pc]
        assert (size,op)==(2,'out') and int(ops.split(',')[0],0)==port
    pair=d['tie']
    at=pair['at']
    assert (at,pair['old'],pair['counter'])==(134272241,83,84)
    assert pair['ocr']==((pair['counter']+2)&255)
    assert [pair[k]-at for k in ('change','clear','next')]==[22,24,192]
    assert pair['previous']==at
    assert pair['histories']==[[dict(bit=2,firstPending=at,cycle=t,reason='W1C')]
                               for t in (at,at+24)]


def main(objdump,folder,trace):
    raw=trace.read_bytes()
    digest=sha256((folder/'RF2000-X44/build/Repetier.ino.hex').read_bytes()).hexdigest()
    name,=[k for k in ('level','ahead') if IMAGES[k][0]==digest]
    assert (name,trace.stem) in TRACE
    assert sha256(raw).hexdigest()==TRACE[name,trace.stem]
    with patch.dict(cfg.TEXT,{1:IMAGES[name][1:]}):
        ins=cfg.read(objdump,folder,1)
    d=json.loads(raw)
    if name=='ahead' and trace.stem=='wet':
        tie_check(ins,d)
    else:
        assert 'tie' not in d
    result=ledger(d,offsets(ins,name),basic(ins,name),trace.stem=='ramp')
    print(name,trace.stem,json.dumps(result,sort_keys=True))


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    main(*map(Path,sys.argv[1:]))
