"""X44. Relate the two late waiting credits to the preceding stationary X exit."""
from itertools import product
from math import isqrt
from pathlib import Path
import json
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from joint import wait_deadline as deadline, wait_release as release, wait_example as example

stamp = deadline.stamp
pair = release.end.pair
PERIOD = release.span.Z.PERIOD
energy = release.end.end
GAP = energy.ceil(2*energy.CLOCK,isqrt(energy.G))
SHORT = 1000
AGE16 = 16*PERIOD
NEGATIVE = range(128,143)  # all possible post-edge states for a negative pulse
LEVELS = deadline.cadence()


def last_top(phase):
    if type(phase) is not int or not 0<=phase<61001:
        raise ValueError('Expected TCNT1 under the temporary TOP')
    return max(SHORT,phase+160)


def split(delay,top,pending,skip):
    """Credit paid and nominal budget retained for the following service."""
    if not 0<=delay<2**31-1 or not 0<=top<=65535 or (skip and not pending):
        raise ValueError('Skipped credit requires preservation of the full delay')
    return stamp.account(0,top,skip),delay+1 if pending else max(0,delay-top)


def no_edge(k,top=SHORT,debt=0):
    """Minimum credit on first wait. Debt bounds -(stored age + penultimate X anchor)."""
    if k not in (15,16) or not SHORT<=top<=65535 or not 0<=debt<=65535:
        raise ValueError('Expected first wait 15 or 16 and valid timing bounds')
    age = GAP + top + 1 - debt
    return dict(first=age,required=k*PERIOD,margin=age-k*PERIOD)


def emitted(level):
    if type(level) is not int or not 0<=level<=15:
        raise ValueError('Expected correction level 0 to 15')
    return 128+max(0,level-1)


def prior_target(amount,drop):
    """Highest earlier target measured from the present applied correction."""
    if type(amount) is not int or type(drop) is not int or amount<322 or drop<0:
        raise ValueError('Expected a waiting negative correction and a nonnegative drop bound')
    return drop-amount


def window(level):
    # A pulse-free #16 with both flag tests clear and a strictly
    # sub-3000 clamp can use TOP 3000 only via the future deadline.
    return LEVELS[level]-deadline.NOMINAL


def bounds():
    if not __debug__:
        raise ValueError('Use active assertions')
    cases = release.bounds()['remaining']
    assert cases=={12:[],13:[],14:[],15:[(3,2)],16:[(2,1),(3,1)]}
    assert (GAP,PERIOD,AGE16)==(47338,3001,48016)
    assert LEVELS[-2:]==[48016,51017]
    # The prepared #16 reads well below the inactivity reset. A
    # larger age (including saturation) would already allow any level.
    assert AGE16<LEVELS[-1] and LEVELS[-1]+2872<2*LEVELS[-1]
    # The last pulse before entry cannot have led from a-1 to a.
    # After it no zero residual can reset the cadence at a.
    for amount in (322,400):
        assert prior_target(amount,amount-1)==-1<prior_target(amount,amount)==0
    assert set(map(emitted,range(16)))==set(NEGATIVE)
    assert all(LEVELS[state&15]<=AGE16 for state in NEGATIVE)
    plain = {k:no_edge(k) for k in (15,16)}
    assert [r['margin'] for r in plain.values()]==[3324,323]
    assert no_edge(16,3000)['first']==50339
    assert (window(14),window(15))==(45016,48017)
    assert no_edge(16,debt=321)['first']>window(15)
    assert [last_top(t) for t in (2839,2840,2841)]==[2999,3000,3001]
    for delay,top,flags in product((0,1000,47338,65535,65536,32065535),
                                  (128,1000,3000,32768,47338,65535),
                                  ((False,False),(True,False),(True,True))):
        assert sum(split(delay,top,*flags))>=delay+1
    return dict(cases=cases,noEdge=plain,afterEdgeMax=LEVELS[14],
                credit16=AGE16,nominalLimits=[window(14),window(15)])


def anchors(root):
    files = release.motion.sense.sources(root)
    order = release.motion.mesh.ordered
    release.motion.anchors(files)
    order(files,'StepExecutor.cpp','primaryAnchor=TCNT1;',
          'directAnchor=primaryAnchor?primaryAnchor:TCNT1;',
          'if (energyQueued) {','if (finished) {',
          'return finishQueuedSegment(*move,directAnchor);','return delay+directAnchor;')
    order(files,'HAL.cpp','const uint16_t earliest = TCNT1 + 128U + serviceTicks;',
          'OCR1A = top;', 'ZMotion::observeTopWrite();',
          'if (!serviceContinuation && delay < 3000U)', 'setTimer(uint16_t(delay), 32);',
          'stepperWait = delay + 1U;', 'stepperWait = CompareDeadline::remaining(',
          'ZMotion::accountCompare(OCR1A);','OCR1A = 61000;', 'delay = remaining - 1U;',
          'setMotionTimer(delay, remaining != 0);')
    order(files,'CompareDeadline.h','if (pending)','return nominalTop + 1UL;',
          'return nominalTop > programmedTop ? nominalTop - programmedTop : 0;')
    order(files,'ComparePhaseClock.h','if (skipCompare_)','skipCompare_ = false;',
          'ageAtEpoch_ + int32_t(previousTop) + 1;', 'next > maxAge ? maxAge : next;',
          'ageAtEpoch_ = -int32_t(phase);')
    order(files,'ZMotion.cpp','int32_t ZMotion::stepCorrection()','if (!pending)',
          'correctionCadence_.reset();','if (TIFR1 & _BV(OCF1A))','elapsedLowerBound(phase, false)',
          'if (elapsed < CmpCadence::ticks(level))','if (correctionLimited(pending > 0))',
          'correctionCadence_.reset();','startPulse(direction);','appliedCorrection_ += direction;',
          'correctionCadence_.emitted(pending, level);')
    order(files,'CmpCadence.h','slow = 15;', 'idleTicks = 3001;',
          'idleResetTicks = 2UL * slowestTicks;', 'if ((state_ & negative) != dir || elapsed >= idleResetTicks)',
          'pending >= -int32_t(slow) && pending <= int32_t(slow)',
          'state_ = dir | (admittedLevel ? admittedLevel - 1U : 0U);')
    order(files,'ZMotion.cpp','bool ZMotion::correctionLimited(bool positive) const',
          'return isHomed() ? atMinOvertravel() : minSwitchHit();',
          'bool ZMotion::correctionDelaysQueue() const',
          'const int32_t pending = target - appliedCorrection_;',
          'RMath::absolute(pending) <= queueWaitSteps_', 'return !correctionLimited(pending > 0);')
    order(files,'ZMotion.h','atMinOvertravel() const { return motorSteps_ <= -int32_t(minOvertravel_); }',
          'int32_t pendingCorrection() const { return correctionTarget_ - appliedCorrection_; }')
    assert files['ZMotion.cpp'].count('correctionCadence_.reset();')==3


class Credit(example.Probe):
    """Timer1 from vector selection through RETI. No inserted interrupt."""
    entry_counter = 0

    def read(self,a):
        if a==0x84:
            self.samples[self.trace[-1][0]] = self.cy
        return super().read(a)

    def boundary(self,pc):
        if pc==0xe632:
            self.accounted = self.get(0x208,4,True)
            assert self.get(0x20c)==0
        return super().boundary(pc)

    def visit(self,before,state,amount,inputs,*,skip=False,top=3000):
        self.tx,self.top = 0,top
        self.trace,self.site,self.phase,self.samples = [],None,None,{}
        for a,v in ((0x6f,2),(0x6e,7),(0x672,12),(0x673,12),(0x100,2),(0x107,1),
                    (0x108,1),(0x30,8),(0x487,1),(0x488,1),(0x20c,int(skip)),
                    (0x20d,state),(0x168e,1),(0x168f,1),(0x78b,1)):
            self.put(a,v)
        for a,v in ((0x88,self.top),(0x484,320),(0x482,1664)):
            self.put(a,v,2)
        for a,v in ((0x208,before),(0x45e,1000),(0x462,1000),(0x46a,-amount),
                    (0x46e,0),(0x47e,256000)):
            self.put(a,v,4)
        sp = self.sp
        self.cy = 5
        self.pushreturn(example.RETURN)
        try:
            self.run(17*4,6000)
        except example.cold_boot.Done:
            pass
        example.verify_cost(self,*inputs[2:])
        assert self.trace[1]==(0xe5ba,8) and self.trace[-1][0]==0xe6a2
        assert self.sp==sp and not self.return_stack and self.flag(7)
        assert self.get(0x6f)==2 and not self.get(0x36)&2 and self.get(0x168f)==1
        assert self.accounted==stamp.account(before,top,skip)
        assert {0xec26,0xecda,0xe854}<=set(dict(self.trace))
        assert set(self.samples)>={0x31128,0x31008,0xe83c}
        elapsed = self.accounted+self.samples[0x31128]
        level = 15 if state<128 or elapsed>=2*LEVELS[-1] else state&15
        pulse = elapsed>=LEVELS[level]
        assert [x for axis,x,_ in self.edges if axis=='Z']==([1,0] if pulse else [])
        assert self.site['remaining']==-amount+int(pulse) and self.get(0x45e,4)==1000-int(pulse)
        assert self.site['state']==(emitted(level) if pulse else state)
        age = -self.samples[0x3121c] if pulse else self.accounted
        assert self.site['clock']==age==self.get(0x208,4,True)
        post = self.site['state']&15 if self.site['state']>=128 else 15
        due = deadline.retry(age,self.samples[0x31008],post)
        assert self.top==max(self.samples[0xe83c]+128,deadline.first(due))
        return self.accounted,pulse,self.site['state'],self.top


def evaluate(root,inputs):
    anchors(root)
    _,img,ins,irq,_ = inputs
    deadline.anchors({p:(n,op,v.replace(',',', ')) for p,(n,op,v) in ins.items()},irq)
    # Reuse both linked suffixes. Feed 1000 from finishQueuedSegment
    # to the short branch and check the clamped and split long branch.
    phases = (0,839,840,841,2839,2840,2841,60000)
    plans = ((0,0),(1000,1000),(47338,3000),(47338,47338),(65536,32768))
    for phase,pending in product(phases,(0,1)):
        c = release.hand.Cpu(img)
        c.setpair(22,SHORT)
        c.setpair(24,0)
        c.put(0x84,phase,2)
        c.put(0x36,2*pending)
        c.execute(0xe8e4,masked=True,stop=(0xe93e,))
        assert c.pc==0xe93e and c.get(0x88,2)==last_top(phase)
        assert c.get(0x20c)==pending and c.get(0x4ff,4)==pending*(SHORT+1)
        for delay,request in plans:
            c = release.hand.Cpu(img)
            c.setpair(12,delay&65535)
            c.setpair(14,delay>>16)
            c.setpair(18,request)
            c.put(0x84,phase,2)
            c.put(0x36,2*pending)
            c.execute(0xe83c,masked=True,stop=(0xe93e,))
            actual = max(phase+128,request)
            assert c.pc==0xe93e and c.get(0x88,2)==actual
            assert c.get(0x20c)==pending and c.get(0x4ff,4)==split(delay,actual,pending,pending)[1]
    n = 0
    for amount,state in product((322,400),NEGATIVE):
        result = Credit(img).visit(45015,state,amount,inputs)
        assert result==(48016,True,emitted(state&15),3000)
        n += 1
    controls = []
    for amount in (322,400):
        for age,state,skip,top in ((48016,15,False,3000),(48016,142,True,3000),
                                   (48017,15,False,3000),(48018,15,False,3000),
                                   (45016,142,False,3000),(45017,142,False,3000),
                                   (48339,15,False,1000),(50339,15,False,3000),
                                   (51017,15,False,3000),(stamp.MAX+1,142,False,3000)):
            controls.append(Credit(img).visit(age-top-1,state,amount,inputs,skip=skip,top=top))
    assert controls[:10]==controls[10:]
    assert controls[:10]==[(48016,False,15,3000),(45015,False,142,3000),
                          (48017,False,15,3000),(48018,False,15,2999),
                          (45016,False,142,3000),(45017,False,142,2999),
                          (48339,False,15,2678),(50339,False,15,1063),
                          (51017,True,142,3000),(stamp.MAX,True,142,3000)]
    return dict(pulses=n,controls=controls[:10],visits=n+len(controls),shortTops=2*len(phases),
                longTops=2*len(phases)*len(plans))


def check(root,*paths,jobs=4):
    proof = bounds()
    rows = pair.collect(root,*paths,jobs=jobs,evaluate=evaluate)
    assert len(rows)==len(pair.ORDER) and all(row==rows[0] for row in rows)
    first,pcs = rows[0]
    assert {0xe62e,0xe6e2,0xe912,0xec26,0x311e8,0x31248,0x31294}<=set(pcs)
    return dict(builds=list(pair.ORDER),proof=proof,perImage=first,distinctFetchedAddresses=len(pcs),
                conditional=True,prepared=True,runHistory=False,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
