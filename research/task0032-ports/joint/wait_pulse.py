"""X44. Linked Timer1 queue waits with a negative Z pulse or a waking motor."""
from itertools import product
from pathlib import Path
import json
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from joint import wait_clamp as clamp

c,z = clamp.c,clamp.z
MAX,IDLE = c.stamp.MAX,2*c.LEVELS[-1]
STATES = (*range(16),*c.NEGATIVE)
MOTORS = ('ready','wake','pending','start')
PROBES = (0x31128,0x3121c,0x31008,0xe83c)


def shift(before,top):
    """Cost relative to normal compare credit. Equality still writes the sum."""
    if not -65535<=before<=MAX or not 1000<=top<61000:
        raise ValueError('Bad old Z age or Timer1 TOP')
    return -24 if before==MAX else 3*int(before+top+1>MAX)


def own(d,motor,state,before,top,turn,lag=0,extra=0):
    """Eligible places, own TCNT1 probes and post-edge state. No skipped credit."""
    if motor not in MOTORS or state not in STATES or turn not in (0,1) or min(lag,extra)<0:
        raise ValueError('Expected a normal waiting path and nonnegative delays')
    h = shift(before,top)
    b = c.stamp.account(before,top,False)
    if b<0:
        raise ValueError('Nonnegative credited Z age required')
    early = tuple(t+h for t in z.slots(d)[:-5])
    if motor in ('pending','start'):
        # No Z or retry sample if Z stays unready.
        last = 510+d+h+7*(motor=='start')
        return motor,early+tuple(range(last-4,last+1)),(last+292,),state
    wake = 216*(motor=='wake')
    first = 290+d+h+wake
    elapsed = b+first+lag
    same = state>=128
    level = state&15 if same and elapsed<IDLE else 15
    if elapsed<c.LEVELS[level]:
        late = b+753+d+3*same+wake+lag+extra>=c.LEVELS[level]
        places,probes = clamp.own(d,same,late)
        assert h==0
        return motor+'Wait',early+tuple(t+wake for t in places[-5:]),tuple(t+wake for t in probes),state
    # 0x31164 caps the elapsed value independently of the earlier
    # credit. 0x28406 takes the short branch for a direction reset.
    cadence = (5 if elapsed>=IDLE else 3) if same else 0
    stamp = first+219+cadence+4*(elapsed>MAX)+12*turn
    slots = early+tuple(range(stamp+85,stamp+90))
    return motor,slots,(first,stamp,stamp+410,stamp+588),c.emitted(level)


def cases():
    # Every persistent cadence state on either side of the pulse
    # threshold. Hardware DIR and software cadence vary independently.
    for (_,_,d),motor,state,turn in product(z.MODES,MOTORS[:2],STATES,(0,1)):
        p = 290+d+216*(motor=='wake')
        k = c.LEVELS[state&15 if state>=128 else 15]
        for elapsed in (k-1,k):
            yield d,motor,state,elapsed-p-1001,1000,turn,0,0
        if state not in (0,15,128,142):
            continue
        # Both endpoints of the idle reset and the elapsed-age cap.
        # Charge 84 at entry and a separate delay after the Z sample.
        for elapsed in (IDLE-1,IDLE,MAX,MAX+1):
            yield d,motor,state,elapsed-p-84-3001,3000,turn,84,423
        for before in (MAX-1001,MAX-1000,MAX-1,MAX):
            yield d,motor,state,before,1000,turn,0,0
        # Future retry and the final clamp at equality and both sides.
        yield d,motor,state,1000,1000,turn,0,0
        before = k-p-1001
        t = own(d,motor,state,before,1000,turn)[2][-1]
        for end in (2871,2872,2873):
            yield d,motor,state,before,1000,turn,0,end-t
    for (_,_,d),motor,before in product(z.MODES,MOTORS[2:],(0,MAX-1001,MAX-1000,MAX)):
        yield d,motor,15,before,1000,0,0,0


def bounds():
    if not __debug__:
        raise ValueError('Use active assertions')
    rows = {}
    for args in cases():
        kind,places,probes,_ = own(*args)
        assert 10<=len(places)<=11
        assert places[1]==places[0]+1 and places[-6]==places[-7]+1
        assert 155<places[-6]<=places[0]+90
        rows.setdefault(kind,[]).append((places,probes))
    result = {}
    for kind,values in rows.items():
        slots,probes = zip(*values)
        result[kind] = dict(first=max(p[0] for p in slots),last=min(p[-1] for p in slots),
            latest=max(p[-1] for p in slots),gap=max(b-a for p in slots for a,b in zip(p,p[1:])),
            count=max(map(len,slots)),own=min(q[-1]+112 for q in probes),
            sample=max(q[-1] for q in probes))
    assert result['ready']==dict(first=168,last=576,latest=624,gap=384,count=11,own=1187,sample=1123)
    assert result['wake']==dict(first=168,last=792,latest=840,gap=600,count=11,own=1403,sample=1339)
    assert set(result)=={*MOTORS,'readyWait','wakeWait'}
    return result


class Pulse(clamp.Probe):
    def replay(self,inputs,args,amount):
        d,motor,state,before,top,turn,lag,extra = args
        kind,places,probes,post = own(*args)
        pulse = kind in ('ready','wake')
        active = motor in ('ready','wake')
        self.mask,self.ocf,_ = next(mode for mode in z.MODES if mode[-1]==d)
        self.extra,self.entry_counter,self.top,self.tx = extra,lag,top,0
        self.trace,self.site,self.phase,self.samples = [],None,None,{}
        self.tops,self.slots = [],[]
        # E0 stays awake. Also retain a ready X driver in the 322 case.
        peers = 9 if amount==322 else 8
        # Populated queue waiting for CMP. No active segment,
        # direct move, scan, stop, Timer3 expiry or stepperWait debt.
        for a,v in ((0x6f,2),(0x6e,7),(0x100,2),(0x107,1),(0x108,1),(0x30,8),
                    (0x10a,2),(0x10b,2*turn),(0x487,1),(0x488,1),(0x20d,state),
                    (0x168e,1),(0x168f,1),(0x78b,1),(0x672,peers if motor=='start' else peers|4),
                    (0x673,peers|4 if motor=='ready' else peers)):
            self.put(a,v)
        for a,v in ((0x88,top),(0x484,320),(0x482,1664)):
            self.put(a,v,2)
        for a,v in ((0x208,before),(0x45e,1000),(0x462,1000),(0x46a,-amount),
                    (0x46e,0),(0x47e,256000),(0x66e,100),(0x4a9,126 if motor=='pending' else 127)):
            self.put(a,v,4)
        sp = self.sp
        self.cy = 5
        self.pushreturn(c.example.RETURN)
        try:
            self.run(17*4,6000)
        except c.example.cold_boot.Done:
            pass
        c.example.verify_cost(self,*inputs[2:])
        assert self.trace[1]==(0xe5ba,8) and self.trace[-1][0]==0xe6a2
        assert self.sp==sp and not self.return_stack and self.flag(7)
        assert self.get(0x6f)==2 and not self.get(0x36)&2 and self.get(0x168f)==1
        assert self.accounted==c.stamp.account(before,top,False)
        assert self.get(0x672)==peers|4 and self.get(0x673)==(peers|4 if active else peers)
        assert self.get(0x66e,4)==(127 if motor=='start' else 100)
        pcs = dict(self.trace)
        assert {0xec26,0xecda,0xe854}<=pcs.keys()
        assert (0x30ca2 in pcs)==(motor!='ready') and (0x30d6a in pcs)==(motor=='wake')
        assert (0xe6c0 in pcs)==(before==MAX) and (0xe6da in pcs)==(shift(before,top)==3)
        sites = (0xe7a4,0xe7a6,0xe7a8)+((0xe7ba,) if d==2 else ())
        sites += (0xec12,0xec14,0xec1e,0xec20,0xec22,0xec24,0xec26)
        assert self.slots==list(zip(sites,places,strict=True))
        samples = PROBES if pulse else z.PROBES if active else (0xe83c,)
        expected = {pc:q+lag+extra*(pc in (0x31008,0xe83c)) for pc,q in zip(samples,probes,strict=True)}
        assert self.samples==expected
        assert self.cy==probes[-1]+112
        assert [x for axis,x,_ in self.edges if axis=='Z']==([1,0] if pulse else [])
        assert self.get(0x45e,4)==1000-pulse and self.get(0x462,4)==1000
        assert self.get(0x46e,4,True)==-int(pulse) and self.site['remaining']==-amount+pulse
        assert self.get(0x20d)==post==self.site['state']
        assert self.get(0x10b)&2==2*(turn and not pulse)
        assert (0x312a4 in pcs)==(pulse and turn)
        age = -expected[0x3121c] if pulse else self.accounted
        assert self.site['clock']==age==self.get(0x208,4,True) and self.get(0x20c)==0
        if active:
            elapsed = self.accounted+expected[0x31128]
            assert (0x31164 in pcs)==(elapsed>MAX)
            assert (0x28406 in pcs)==(state<128)
            assert (0x2844c in pcs)==(state<128 or elapsed>=IDLE)
            assert not {0x28430,0x3122e}.intersection(pcs)
        if pulse:
            assert {0x311e8,0x31248,0x31294,0x31298,0x3108e}<=pcs.keys()
            assert pcs[0x311e8]+28==probes[1]
        due = c.deadline.retry(age,expected[0x31008],post&15 if post>=128 else 15) if active else 0
        actual = max(expected[0xe83c]+128,c.deadline.first(due))
        assert self.tops==[(0xe792,160+shift(before,top),61000),(0xe854,probes[-1]+13,actual)]
        assert self.top==actual and (actual>=3000 or active and not pulse)
        assert self.symget('stepperWait',4)==max(0,3000-actual)
        return kind


def evaluate(root,inputs):
    c.anchors(root)
    _,img,ins,irq,_ = inputs
    c.deadline.anchors({p:(n,op,v.replace(',',', ')) for p,(n,op,v) in ins.items()},irq)
    for pc,op,dest in ((0x28410,'brcc',0x2844c),(0x31162,'brlt',0x3116e),
                       (0x311d4,'breq',0x311e8),(0x30d68,'brcs',0x30d6e)):
        assert ins[pc][1]==op and irq['target'](ins[pc][2])==dest
    totals = dict.fromkeys(bounds(),0)
    for args,amount in product(cases(),(322,400)):
        kind = Pulse(img).replay(inputs,args,amount)
        totals[kind] += 1
    assert totals==dict(ready=900,wake=900,readyWait=420,wakeWait=420,start=24,pending=24)
    return totals


def check(root,*paths,jobs=4):
    proof = bounds()
    rows = c.pair.collect(root,*paths,jobs=jobs,evaluate=evaluate)
    assert len(rows)==len(c.pair.ORDER) and all(row==rows[0] for row in rows)
    first,pcs = rows[0]
    assert {0xe6c0,0xe6da,0x30d22,0x30d6a,0x311e8,0x3121c,0x312a4}<=set(pcs)
    return dict(builds=list(c.pair.ORDER),proof=proof,perImage=first,
                distinctFetchedAddresses=len(pcs),conditional=True,prepared=True,
                runHistory=False,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
