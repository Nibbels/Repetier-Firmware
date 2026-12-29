"""X44. Bound all three TCNT1 probes of a pulse-free wait before compare 17."""
from itertools import product
from pathlib import Path
import json
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from joint import wait_cadence as c, wait_bridge as bridge

z = bridge.z
A,B,SERIAL,GAP = z.A,c.release.span.s.BMAX,84,381
SKEW,TAIL = c.deadline.SKEW,113
M15,M16 = (c.release.span.MATCHES[k] for k in (15,16))
STATES = (15,*c.NEGATIVE)


def own(delta,same,fallback):
    """Own ticks from vector selection in the unmodified waiting path."""
    s = z.slots(delta)
    places = (*s[:-5],*(t+3*same for t in s[-5:]))
    probes = (290+delta,753+delta+3*same,928+delta+6*same+7*fallback)
    return places,probes


def envelope(gap=GAP,serial=SERIAL,pwm=B):
    """Include a whole A or UART service carried into the match."""
    rows = [own(d,s,f) for (_,_,d),s,f in product(z.MODES,(0,1),(0,1))]
    count = max(len(p) for p,_ in rows)
    # One carry plus at most one selection per opening, until the
    # first repetition of A or B. O is outside this part of the grid.
    assert 0<serial<=min(pwm,A) and gap>=0
    lag = gap+A+pwm+(1+count-2)*serial
    probes = [max(r[i] for _,r in rows)+lag for i in range(3)]
    latest = max(p[-1] for p,_ in rows)+lag
    tail = max(r[-1]+TAIL-p[-1] for p,r in rows)
    return dict(count=count,lag=lag,last=latest,probes=probes,tail=tail,reti=probes[-1]+TAIL)


def handoff(tail,gap=GAP):
    """If B misses #15, its flag cannot precede the penultimate slot."""
    inside = 1+A+SERIAL+tail+gap
    outside = 1+2*SERIAL+tail+gap+A+gap
    return inside,outside


def bounds():
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    assert (M15,M16,M16+z.PERIOD)==(-5962,-2961,40)
    assert (A,B,SERIAL,GAP,SKEW)==(231,423,84,381,4)
    grid = z.grid()
    f15 = grid['pwm'][-1]
    f16 = f15+4096
    overflow = grid['overflow']+16384
    assert (f15,f16,overflow)==(-5376,-1280,2752)
    r = envelope()
    assert (r['count'],r['lag'],r['tail'])==(11,1875,619)
    # An A in progress at the match returns no earlier than the match.
    # This conservative comparison even keeps its full price.
    assert r['last']==2312<bridge.A_SPACE
    assert M15+r['last']<f16 and M16+r['last']<min(f16+4096,overflow)
    # A newly saturated age costs three extra ticks before 61000.
    assert max(A,SERIAL)+410+163+SKEW<c.SHORT
    assert r['probes']==[2167,2633,2818] and r['reti']==2931<-M16<z.PERIOD
    assert TAIL+SKEW<128
    p,q,t = [v+SKEW for v in r['probes']]
    assert p<q<2999 and t<2872
    # The only age-dependent forks before eligibility are sign,
    # saturation and idle reset. Nonnegative B and a pulse-free
    # visit force 0 < B + TCNT1 < 2 * Kmax at both level decisions.
    assert min(own(d,0,0)[1][0] for _,_,d in z.MODES)>SKEW
    rough = max(A,SERIAL)+410+r['count']*B+758+SKEW
    assert q<rough<61000
    assert c.LEVELS[-1]+rough<2*c.LEVELS[-1]<c.stamp.MAX
    # If #15 is present, the last two places are one own tick apart.
    # At RETI, B at f15 is due even for the shortest path.
    for (_,_,d),same,late in product(z.MODES,(0,1),(0,1)):
        places,probes = own(d,same,late)
        assert places[-1]-places[-2]==1<bridge.A_SPACE
        assert M15+places[-2]<f15<M15+probes[-1]
    waits = handoff(r['tail'])
    assert waits==(1316,1781) and max(waits)<bridge.A_SPACE
    old_b = max(M15+r['last'],f15+max(waits)+B)
    assert old_b==-3172<M16
    # A wider foreground bound works if the attempted repeat itself
    # is not charged. Before it at most ten openings have been used.
    wide = envelope(410)
    assert wide['last']-SERIAL==2257<bridge.A_SPACE
    assert M15+wide['last']<f16 and M16+wide['last']<min(f16+4096,overflow)
    assert wide['reti']==2960<-M16
    assert wide['probes'][-1]+SKEW==2851<2872
    assert wide['probes'][1]+SKEW==2666<2999
    assert max(handoff(wide['tail'],410))<bridge.A_SPACE
    assert f15+max(handoff(wide['tail'],410))+B==-3114<M16
    # If B16 is smaller than one period the desired bound is already
    # true at any level. Otherwise #15, when present, has B15 >= 0.
    limits = [c.window(i) for i in range(16)]
    assert z.PERIOD<min(limits)==3002
    assert limits[-2:]==[45016,48017]
    assert c.no_edge(16,debt=321)['first']>max(limits)
    return dict(**r,matches=[M15,M16],flags=[f15,f16,overflow],handoff=waits,oldB=old_b,
                counterMax=[p,q,t],credit16Max=limits,gap410=wide)


class Probe(c.Credit):
    """Execute real Timer1 code. A synthetic counter offset is not an ISR."""
    def read(self,a):
        if a==0x6e:
            assert self.trace[-1][0]==0xe7aa
            self.put(a,self.mask)
        if a==0x35:
            assert self.trace[-1][0]==0xe7b2
            self.put(a,self.ocf)
        v = super().read(a)
        if a==0x84:
            self.samples[self.trace[-1][0]] += self.entry_counter
        return v

    def write(self,a,v):
        if a==0x88:
            self.tops.append((self.trace[-1][0],self.cy,self.get(0x89)*256+v))
        super().write(a,v)

    def boundary(self,pc):
        if pc==0xec1e:
            self.entry_counter += self.extra
        if pc!=c.example.RETURN and self.flag(7) and self.img.code[self.trace[-1][0]][1]!='sei':
            assert not self.get(0x6f)&2
            self.slots.append((pc,self.cy))
        return super().boundary(pc)

    def check_path(self,inputs,mode,state,amount,remain,offset,top=3000,extra=0):
        self.mask,self.ocf,d = mode
        self.extra = extra
        self.entry_counter,self.tops,self.slots = offset,[],[]
        age = c.LEVELS[state&15]-remain
        assert state in STATES and age>=0
        _,pulse,_,actual = self.visit(age-top-1,state,amount,inputs,top=top)
        same = state>=128
        p,q,_ = own(d,same,False)[1]
        assert pulse==(remain<=p+offset)
        assert self.tops[0]==(0xe792,160,61000)
        if pulse:
            return 'pulse'
        late = remain<=q+offset+extra
        places,probes = own(d,same,late)
        assert self.samples==dict(zip(z.PROBES,[p+offset,q+offset+extra,probes[-1]+offset+extra],strict=True))
        sites = (0xe7a4,0xe7a6,0xe7a8)+((0xe7ba,) if self.ocf else ())
        sites += (0xec12,0xec14,0xec1e,0xec20,0xec22,0xec24,0xec26)
        assert self.slots==list(zip(sites,places,strict=True))
        pcs = [pc for pc,_ in self.trace]
        assert pcs.count(0x28404)==2 and pcs.count(0x28406)==2*(not same)
        assert (0x31090 in pcs)==late and (0x3108e in pcs)!=late
        assert {0x3119c,0x31044,0x31158,0x3116e,0xe858,0xe862}<=set(pcs)
        assert not {0x31156,0x31164,0x31054,0x28430}.intersection(pcs)
        expected = max(probes[-1]+offset+extra+128,min(3000,q+offset+extra+1 if late else remain))
        assert actual==expected and self.tops[1:]==[(0xe854,probes[-1]+13,actual)]
        assert (0xed28 in pcs)==(actual>=3000) and (0xed1e in pcs)==(actual<3000)
        assert self.cy==probes[-1]+112<=probes[-1]+TAIL
        return 'late' if late else 'future'


def evaluate(root,inputs):
    c.anchors(root)
    _,img,ins,irq,_ = inputs
    c.deadline.anchors({p:(n,op,v.replace(',',', ')) for p,(n,op,v) in ins.items()},irq)
    for pc,op,dest in ((0x2842e,'brcc',0x28440),(0x31154,'brlt',0x31158),
                       (0x31162,'brlt',0x3116e),(0x3119a,'brcc',0x3119e),
                       (0x31042,'brge',0x3105c),(0x31052,'brlt',0x3105c),
                       (0x3108c,'brge',0x31090),(0xe836,'brcc',0xe83a)):
        assert ins[pc][1]==op and irq['target'](ins[pc][2])==dest
    counts = dict(future=0,late=0,pulse=0,saturation=0)
    offset_max = envelope()['lag']+SKEW
    for mode,state,amount in product(z.MODES,STATES,(322,400)):
        p,q,t = own(mode[-1],state>=128,False)[1]
        checks = [(r,0,3000) for r in (p,p+1,q,q+1,2999,3000,3001)]
        checks.append((c.LEVELS[state&15],0,1000))  # B = 0, shortest old TOP
        checks.extend((r,offset_max,3000) for r in (q+offset_max,q+offset_max+1,2999))
        # Deliberately pass the bound and straddle the clamp threshold.
        checks.extend((2999,v-t,3000) for v in (2871,2872,2873))
        for r,offset,top in checks:
            cpu = Probe(img)
            counts[cpu.check_path(inputs,mode,state,amount,r,offset,top)] += 1
            if r==2999:
                assert cpu.top==max(2999,t+offset+128)
        # A future deadline when sampled without delays falls behind
        # if enough ticks accrue only at the last group of openings.
        cpu = Probe(img)
        assert cpu.check_path(inputs,mode,state,amount,q+1,0,extra=offset_max)=='late'
        counts['late'] += 1
    for mode,before in product(z.MODES,(c.stamp.MAX-1,c.stamp.MAX)):
        cpu = Probe(img)
        cpu.mask,cpu.ocf,_ = mode
        cpu.tops,cpu.slots,cpu.extra = [],[],0
        assert cpu.visit(before,15,400,inputs,top=1000)[:2]==(c.stamp.MAX,True)
        assert cpu.tops[0][0]==0xe792 and cpu.tops[0][1]<=163 and cpu.tops[0][2]==61000
        counts['saturation'] += 1
    assert counts==dict(future=960,late=384,pulse=96,saturation=6)
    return counts


def check(root,*paths,jobs=4):
    proof = bounds()
    rows = c.pair.collect(root,*paths,jobs=jobs,evaluate=evaluate)
    assert len(rows)==len(c.pair.ORDER) and all(row==rows[0] for row in rows)
    first,pcs = rows[0]
    assert {0xe792,0xe83c,0xe854,0x3108e,0x31090,0x3119c,0x311e8}<=set(pcs)
    return dict(builds=list(c.pair.ORDER),proof=proof,perImage=first,distinctFetchedAddresses=len(pcs),
                conditional=True,prepared=True,runHistory=False,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
