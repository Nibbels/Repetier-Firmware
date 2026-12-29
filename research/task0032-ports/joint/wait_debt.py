"""X44. Follow a split 3000 request through the correction-only Timer1 call."""
from itertools import product
from pathlib import Path
import json
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from joint import wait_earlier as early

k = early.clamp
c,z = k.c,k.z
N = c.deadline.NOMINAL
PHASE,FINAL = 0x3121c,0xe83c
POST = (0xe7f2,0xe7f4,0xe7f6)


def bounds():
    if not __debug__:
        raise ValueError('Use active assertions')
    samples = [k.own(d,s,l)[1][-1] for (_,_,d),s,l in product(z.MODES,(0,1),(0,1))]
    minimum = min(samples)-k.SKEW+128
    assert (minimum,N,k.B,k.GAP,k.SKEW)==(1050,3000,423,381,4)
    remaining = N-minimum
    assert k.B+k.GAP+192+k.SKEW<minimum
    assert c.LEVELS[-1]+N<2*c.LEVELS[-1]
    # The correction-only call must see at least K+1 and emits.
    # After the pulse its new deadline is beyond all remaining delays.
    assert remaining-1<min(c.LEVELS)==6002
    phase_min = 534-k.SKEW
    nominal = remaining-phase_min
    raised = 447+len(POST)*k.B+2*k.SKEW+128+1
    age = max(nominal,raised)
    first = min(c.LEVELS)-age-z.PERIOD
    assert (nominal,raised,first)==(1420,1853,1148)
    # At match +40 the correction test must precede the last
    # eligible TX boundary. Include the three-cycle phase variant.
    tx = 797
    latest = tx-(k.M16+z.PERIOD)+k.SKEW
    assert latest==761<first
    return dict(minimumTop=minimum,maxRemaining=remaining,edgePhaseMin=phase_min,
                nominal=nominal,raised=raised,credit16Max=age,credit17Max=age+z.PERIOD,
                requiredProbe=first,latestProbe=latest,margin=first-latest)


class Service(k.Probe):
    """Preserve the SRAM, clock, direction and actual remainder from f."""
    post_time = 0

    def boundary(self,pc):
        if pc==POST[0]:
            self.entry_counter += self.post_time
        return super().boundary(pc)

    def follow(self,inputs,mode,state,amount,turn,short,entry,post):
        self.put(0x10a,2)
        self.put(0x10b,2*turn)
        level,d = state&15,mode[-1]
        branch = self.check_path(inputs,mode,state,amount,short,0,top=1000)
        assert not self.edges and self.get(0x20d)==state
        before = c.LEVELS[level]-short
        top = self.top
        assert short<=top<=N
        left = self.symget('stepperWait',4)
        assert left==N-top and self.get(0x208,4,True)==before
        if not left:
            assert short==N
            return 'full'
        assert (branch=='late')==(short<=k.own(d,state>=128,False)[1][1])
        assert 1<=left<=1950
        # The next call is selected on the programmed compare.
        # Only the modeled TCNT1 phase and the observation logs reset.
        self.trace,self.slots,self.tops,self.samples = [],[],[],{}
        self.site,self.phase = None,None
        self.entry_counter,self.post_time = entry,post
        self.cy = 5
        self.setflag(7,False)  # vector entry clears the global interrupt enable
        sp = self.sp
        self.pushreturn(c.example.RETURN)
        try:
            self.run(17*4,6000)
        except c.example.cold_boot.Done:
            pass
        c.example.verify_cost(self,*inputs[2:])
        assert self.sp==sp and not self.return_stack and self.flag(7)
        assert self.get(0x6f)==2 and not self.get(0x36)&2 and self.get(0x20c)==0
        assert self.accounted==before+top+1>=c.LEVELS[level]+1
        assert self.site is None and self.symget('stepperWait',4)==0
        assert self.get(0x45e,4)==999 and self.get(0x46e,4,True)==-1
        assert [x for axis,x,_ in self.edges if axis=='Z']==[1,0]
        assert self.get(0x20d)==c.emitted(level)
        phase = 536+d+3*(state>=128)+12*turn
        sample = phase+447
        assert self.samples=={0x31128:317+d+entry,PHASE:phase+entry,
                              0x31008:phase+269+entry+post,FINAL:sample+entry+post}
        assert self.get(0x208,4,True)==-self.samples[PHASE]
        assert len(self.slots)==10+bool(self.ocf)
        assert [p for p,t in self.slots if t>phase]==list(POST)
        assert all(t<sample for p,t in self.slots)
        assert self.cy==sample+112 and self.tops[0]==(0xe792,192,61000)
        assert self.tops[1:]==[(0xe854,sample+13,max(left-1,self.samples[FINAL]+128))]
        credit = c.stamp.account(-self.samples[PHASE],self.top,False)
        assert 0<credit<=1853
        return branch


def evaluate(root,inputs):
    c.anchors(root)
    files = c.release.motion.sense.sources(root)
    c.release.motion.mesh.ordered(files,'HAL.cpp','uint32_t remaining = stepperWait;',
            'if (remaining) {','StepExecutor::serviceCorrectionBetweenSlots();',
            'delay = remaining - 1U;','setMotionTimer(delay, remaining != 0);')
    counts = dict(full=0,future=0,late=0)
    for mode,state,amount,turn in product(z.MODES,k.STATES,(322,400),(0,1)):
        p,q,_ = k.own(mode[-1],state>=128,False)[1]
        for short in (p+1,q,q+1,1500,2999,3000):
            for entry,post in ((0,0),(k.B+k.GAP,3*k.B)):
                cpu = Service(inputs[1])
                key = cpu.follow(inputs,mode,state,amount,turn,short,entry,post)
                counts[key] += 1
    assert counts==dict(full=384,future=1152,late=768)
    return counts


def check(root,*paths,jobs=4):
    proof = bounds()
    rows = c.pair.collect(root,*paths,jobs=jobs,evaluate=evaluate)
    assert len(rows)==len(c.pair.ORDER) and all(row==rows[0] for row in rows)
    first,pcs = rows[0]
    assert {PHASE,FINAL,*POST,0xe854,0x3108e,0x31090,0xec26}<=set(pcs)
    return dict(builds=list(c.pair.ORDER),proof=proof,perImage=first,
                distinctFetchedAddresses=len(pcs),conditional=True,runHistory=False,
                physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
