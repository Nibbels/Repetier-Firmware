"""X44. Check the five earlier pulse-free Timer1 invocations used for ACK16."""
from argparse import ArgumentParser
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_chain as chain

g,pair = chain.g,chain.pair
END = g.base.RETURN
PROBES = (0x31128,0x31008,0xe83c)
SEGMENTS = ((PROBES[0],0xec1a),(PROBES[1],PROBES[2]),(PROBES[2],END))
PERIOD = 3001
CUTS = (-15196,-15174)
CREDITS = tuple(n*PERIOD for n in range(11,16))
# Mask, flag at the optional test, offset from the old no-flag path.
MODES = ((5,0,-2),(7,0,0),(7,2,2))
# Maximum cost until RETI of a single interfering service.
A,B,O,R = 231,691,111,82
GAP = 163


def slots(delta):
    if type(delta) is not int or delta not in (-2,0,2):
        raise ValueError('Bad Timer0 path')
    before = (165,166,167,176) if delta==2 else (165,166,167)
    return before+tuple(t+delta for t in (230,231,428,429,430,431,432))


def latest(delta):
    # TCNT1 at 0xe83c plus 128 must not exceed the requested TOP.
    return PERIOD-1-128-(slots(delta)[-1]+496)


def limits():
    all_slots = [slots(d) for _,_,d in MODES]
    last = max(x[-1] for x in all_slots)
    count = max(map(len,all_slots))
    assert (last,count)==(434,11) and R>=74
    # Charge one old service plus all nested selections. Before the
    # first repeat the slowest three are A, B and O, in any order.
    lag = GAP+A+B+O+(1+count-3)*R
    assert lag==1934<min(latest(d) for _,_,d in MODES)
    horizon = lag+last
    assert horizon-A==2137<2321  # from previous A return
    assert lag+160<PERIOD-1      # temporary TOP 61000
    elapsed = lag+1042
    assert elapsed==2976<PERIOD
    # At most three older finished RX bytes. A seventh would need
    # four completions, even if the first is immediately available.
    tenth = max(z[9]-z[0] for z in all_slots)+A+B+O+6*R
    assert tenth==1793<3*chain.FRAME
    return dict(lag=lag,last=horizon,reti=elapsed,tenth=tenth)


def grid():
    lim = limits()
    # Timer1 selection at +40 in the heater function is credit 17.
    matches = tuple(40+(i-17)*PERIOD for i in range(11,16))
    assert matches==(-17966,-14965,-11964,-8963,-5962)
    overflow = (0-213)*64
    flags = tuple(overflow+64+k*4096 for k in range(-1,3))
    assert flags==(-17664,-13568,-9472,-5376)
    assert overflow==-13632 and overflow-matches[0]>lim['last']
    # Assume no older B at the first match. An old O, if present,
    # and every B already pending at a match must win within three
    # slots. No other higher priority service than A or B can precede O.
    for _,_,delta in MODES:
        z = slots(delta)
        assert z[2]==167 and z[-5]>=426
        assert flags[0]-matches[0]==302<z[-5]
        assert z[-1]+608==1040+delta
    # At 11 the first B must be complete because it is due by the last
    # five slots. At 12 the next B may carry into 13, whose second B
    # cannot arrive during its openings. Likewise from 13 to 14.
    assert flags[1]-matches[0]>lim['last']
    assert flags[2]-matches[1]>lim['last']
    assert flags[1]<matches[2] and flags[2]-matches[2]==2492>lim['last']
    assert flags[2]<matches[3] and flags[3]-matches[3]==3587>lim['last']
    # At 15 the B from 14 is finished, the following B can occur once.
    assert flags[3]+4096-matches[4]>lim['last']
    # At TIMER1 #11 an old O has at most A and B ahead of it. B at
    # +302 is always due by the last five slots and can lose only to A.
    oldest_o = matches[0]+lim['lag']+max(slots(d)[2] for _,_,d in MODES)
    oldest_b = matches[0]+lim['reti']-608
    assert (oldest_o,oldest_b)==(-15865,-15598)
    carry = []
    for cut in CUTS:
        assert oldest_o<oldest_b==matches[0]+lim['last']<cut<matches[1]
        assert matches[0]+lim['reti']<matches[1]
        assert flags[0]<cut<flags[1] and overflow-16384<cut<overflow
        assert flags[-1]<chain.prior.START<flags[-1]+4096
        carry.append(matches[0]+lim['reti']-cut)
    assert carry==[206,184] and max(carry)<608
    return dict(matches=matches,overflow=overflow,pwm=flags,cuts=CUTS,carry=carry,
                oldO=oldest_o,oldB=oldest_b,**lim)


def state(c):
    # Ignore the two no-longer-read Timer0 inputs, the external counter
    # and popped stack bytes. Retain all live stack bytes and registers.
    assert 0x2000<=c.sp<=0x21ff
    mem = c.mem[:0x2000]
    mem[0x35] = mem[0x6e] = mem[0x84] = mem[0x85] = 0
    return bytes(c.r),c.sreg,c.sp,tuple(c.return_stack),bytes(mem),bytes(c.mem[c.sp+1:])


class Wait(chain.Waiting):
    def read(self,a):
        if a==0x6e:
            assert self.trace[-1][0]==0xe7aa
            self.put(a,self.mask)
        if a==0x35:
            assert self.trace[-1][0]==0xe7b2
            self.put(a,self.ocf)
        if a==0x84:
            self.samples.append((self.trace[-1][0],self.cy))
        assert a<0x2000
        return super().read(a)

    def write(self,a,v):
        if a==0x88:
            self.tops.append((self.trace[-1][0],self.cy,self.get(0x89)*256+v))
        assert a<0x2000
        super().write(a,v)

    def boundary(self,pc):
        if pc in (*PROBES,0xec1a,END):
            assert pc not in self.states
            self.states[pc] = state(self)
        if pc!=END and self.flag(7) and self.img.code[self.trace[-1][0]][1]!='sei':
            assert not self.get(0x6f)&2
            self.sites.append(pc)
        return super().boundary(pc)

    def replay(self,credit,mode,lag,inputs):
        _,_,ins,irq,edge = inputs
        self.credit,self.entry_counter = credit,lag
        self.mask,self.ocf,d = mode
        self.samples,self.tops,self.sites,self.states = [],[],[],{}
        row = self.run_case('reverse',0)
        g.tx.verify_tx(self,ins,irq,edge)
        assert tuple(self.openings)==slots(d)
        extra = [0xe7ba] if self.ocf else []
        assert self.sites==[0xe7a4,0xe7a6,0xe7a8,*extra,0xec12,0xec14,
                            0xec1e,0xec20,0xec22,0xec24,0xec26]
        assert row['clock']==credit and row['remaining']==-400 and row['state']==15
        assert not row['pulse'] and not row['fallback'] and row['level']==15
        assert row['elapsed']==1040+d and row['old']==608 and not self.get(0x36)&2
        assert self.get(0x6f)==2 and self.get(0x4ff,4)==0 and self.get(0x20d)==15
        assert self.samples==list(zip(PROBES,[290+d,753+d,928+d]))
        assert self.tops==[(0xe792,160,61000),(0xe854,941+d,3000+max(0,lag-latest(d)))]
        assert row['top']==self.tops[-1][-1]
        self.trace.append((END,self.cy))
        return self

    def segment(self,begin,end):
        t = dict(self.trace)[begin]
        u = dict(self.trace)[end]
        return tuple((p,v-t) for p,v in self.trace if t<=v<=u)


class Part(g.base.cold_boot.boot_cpu()):
    """Vary a single sampled TCNT1 value in a complete linked instruction range."""
    def read(self,a):
        assert a<0x2000 and a not in (0x35,0x6e)
        if a in (0x84,0x85):
            self.loads.append(a)
        return super().read(a)

    def write(self,a,v):
        assert a<0x2000 and a not in (0x35,0x6e,0x84,0x85)
        super().write(a,v)

    def boundary(self,pc):
        self.trace.append((pc,self.cy))
        if pc==self.end:
            raise g.base.cold_boot.Done

    def sweep(self,begin,end,initial,expected,normal,equality):
        self.end = end
        r,sreg,sp,stack,mem,live = initial
        for sample in range(2873):
            self.cy,self.sreg,self.sp = 0,sreg,sp
            self.r[:] = r
            self.mem[:0x2000],self.mem[sp+1:] = mem,live
            self.return_stack = list(stack)
            self.loads,self.trace,self.calls = [],[],[]
            self.put(0x84,sample,2)
            try:
                self.run(begin,300)
            except g.base.cold_boot.Done:
                pass
            assert self.loads==[0x84,0x85] and state(self)==expected,(begin,sample)
            path = equality if begin==0xe83c and sample==2872 else normal
            assert tuple(self.trace)==path,(begin,sample)


def evaluate(root,inputs):
    _,img,_,_,_ = inputs
    seen = set()
    part = Part(img)
    counts = dict.fromkeys(PROBES,0)
    for credit in CREDITS:
        for mode in MODES:
            d = mode[-1]
            normal = Wait(img).replay(credit,mode,0,inputs)
            equal = Wait(img).replay(credit,mode,latest(d),inputs)
            Wait(img).replay(credit,mode,latest(d)+1,inputs)
            for begin,end in SEGMENTS:
                # A snapshot can cover several mode/credit combinations
                # only if the inputs, outputs and both traces are identical.
                key = (begin,end,normal.states[begin],normal.states[end],
                       normal.segment(begin,end),equal.segment(begin,end))
                if key not in seen:
                    part.sweep(*key)
                    seen.add(key)
                    counts[begin] += 1
    assert list(counts.values())==[10,5,5]
    return dict(grid=grid(),credits=CREDITS,full=3*len(CREDITS)*len(MODES),
                samples=2873*len(seen),parts=counts,slots=[slots(d) for _,_,d in MODES],
                latest=[latest(d) for _,_,d in MODES])


def check(root,*paths,jobs=4):
    rows = pair.collect(root,*paths,jobs=jobs,evaluate=evaluate)
    assert len(rows)==len(pair.ORDER) and all(row==rows[0] for row in rows)
    first,pcs = rows[0]
    assert {*PROBES,0xe7ba,0xec26,0xecda,0xe850}<=set(pcs)
    return dict(builds=list(pair.ORDER),distinctFetchedAddresses=len(pcs),perImage=first,
                conditional=True,prepared=True,runHistory=False,physicalAcceptance=False,
                releaseProof=False)


if __name__=='__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('source')
    parser.add_argument('images',nargs=4,metavar='ZIP')
    parser.add_argument('--jobs',type=int,default=4)
    args = parser.parse_args()
    print(json.dumps(check(args.source,*args.images,jobs=args.jobs),sort_keys=True))
