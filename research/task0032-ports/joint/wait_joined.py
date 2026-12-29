"""X44. Interrupt the actual N17 foreground and activate its own slot in the same AVR."""
from collections import Counter
from functools import lru_cache, partial
from pathlib import Path
import json
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_fresh as f

d,a = f.d,f.a
TX,T1 = 4*26,4*17
E = a.hand.E


class Joined(d.Loop):
    def setup(self,*args):
        super().setup(*args)
        self.top,self.minimum,self.stamps = [],[],[]
        assert self.get(0x428,4,True)==-2**31 and self.get(0x42c,4)==0
        # Awake axes at the nominal Z of the prepared N17 input, E quiet.
        for addr,v,n in ((0x78b,1,1),(0x88,3000,2),(0x672,13,1),(0x673,13,1),(0x100,2,1),
                         (0x484,320,2),(0x46a,self.diff,4),(0x462,256,4),(0x45e,256,4),
                         (0x20d,15,1),(0x20e,255,1),(0x208,0,4),(0x482,1664,2),
                         (E,0,2),(E+2,0,2),(E+5,36,4),(E+13,-1,1),(E+15,1,1),
                         (0x22,0,1),(0x6e,5,1),(0x6f,2,1),(0x46,158,1),(0x47,157,1)):
            self.put(addr,v,n)

    def read(self,addr):
        value = super().read(addr)
        if addr==0x84:
            assert self.start is not None and self.back is None
            assert self.get(0x84,2)==self.cy-self.start<self.get(0x88,2)
            self.stamps.append(self.cy-self.start)
        return value

    def write(self,addr,v):
        if self.active and addr in (0x35,0x36):
            v = self.get(addr)&~v
        super().write(addr,v)
        if self.active and addr==0x88:
            self.top.append((self.cy-self.start,self.get(0x88,2)))
        if self.active and addr in (0x42b,0x42f):
            self.minimum.append((self.trace[-1][0],self.get(addr-3,4)))

    def boundary(self,pc):
        if self.active and pc==self.target:
            if self.start is None and len(self.grants)==self.channel:
                assert self.flag(7) and self.get(0x6f)==2 and self.get(0x88,2)==3000
                assert d.p.column.chain.prior.eligible(*self.img.code[self.trace[-1][0]][1:3],True)
                assert self.get(d.COUNT)==1 and self.get(d.ACTIVE,2)==self.symget('stepperWait',4)==0
                assert self.slot==bytes(self.mem[d.QUEUE:d.QUEUE+65])
                assert (self.get(0x428,4),self.get(0x42c,4))==(0,1280)
                assert self.get(0x46a,4,True)-self.get(0x466,4,True)==self.diff
                self.saved = self.context()
                self.before = a.hand.Cpu.state(self)
                self.start = self.cy
                self.entry_counter = -self.cy
                self.pre = self.snapshot()
                self.setflag(7,False)
                self.pushreturn(pc)
                self.cy += 5
                self.pc = T1
                return True
            if self.start is not None and self.back is None:
                assert self.context()==self.saved
                assert a.hand.Cpu.state(self)==self.before
                assert self.get(d.ACTIVE,2)==d.QUEUE and self.get(d.COUNT)==1
                assert self.get(0x88,2)==f.NOMINAL and self.get(d.QUEUE+60,4)==30
                assert self.get(0x208,4)==3001 and self.get(a.RATE,2)==0
                assert self.get(0x466,4)==0 and self.get(0x46a,4,True)==self.diff
                assert self.get(0x428,4)==256 and self.get(0x462,4)==256
                assert not self.get(0x36)&2 and self.get(0x6f)==2
                self.back = self.cy
                self.post = self.snapshot()
        return super().boundary(pc)

    def run_at(self,candidates,dual,lag,target=None,channel=0,diff=0):
        self.target,self.channel,self.diff = target,channel,diff
        self.start,self.back = None,None
        self.candidates = candidates
        return self.stream(320,lag,dual)


def cases():
    for dual in (False,True):
        for lag in (1999,2000):
            for channel,sites in ((0,d.HOT),(1,d.SENSOR if dual else ())):
                for target in sites:
                    for diff in (-16,0,16):
                        yield dual,lag,target,channel,diff


def reprice(c,tr,cost):
    """Price all linked instruction edges, including each return into Timer1."""
    resume = c.resume|{c.start+5:c.target}
    for (p,t,_),(q,u,_) in zip(tr,tr[1:]):
        if q in (T1,TX):
            assert q==(T1 if u==c.start+5 else TX)
            q,u = resume[u],u-5
        assert u-t==cost(p,q),(hex(p),hex(q),u-t,cost(p,q))
    assert sum(p==T1 for p,t,_ in tr)==1
    assert sum(p==TX for p,t,_ in tr)==len(c.resume)
    assert c.top==[(160,61000),(c.back-c.start-99,47338)]
    assert len(c.stamps)==(3 if c.diff else 1)


def nested(c,tr):
    """Return interrupted Timer1 PCs, selection times and completed ISR lengths."""
    ends = iter(t+5 for p,t,_ in tr if p==0x29f30)
    calls = [(c.resume[t+5],t-c.start,u-t) for t,u in zip(c.starts,ends,strict=True)
             if c.start<t<c.back]
    assert all(cy in (61,74) for _,_,cy in calls)
    assert sum(cy==74 for _,_,cy in calls)==c.post[1]-c.pre[1]
    assert sum(cy==61 for _,_,cy in calls)==((c.pre[3]-c.post[3])>>5)
    assert c.pre[2]==c.post[2]
    return calls


def verify(c,tr,cost,baseline,expected,slot,lag,timers):
    reprice(c,tr,cost)
    assert c.slot==slot and c.minimum==[(0x22bdc,1280),(0x22c0e,0),(0x2c858,256)]
    assert c.lengths==([381,392] if c.dual else [368])
    assert c.get(d.ACTIVE,2)==d.QUEUE and c.get(d.COUNT)==1 and c.get(d.QUEUE+60,4)==30
    assert c.get(0x88,2)==f.NOMINAL and c.get(0x428,4)==256
    assert c.get(0x6e)==5 and a.hand.Cpu.state(c)==c.before
    assert [r[:3] for r in c.pubs]==[(d.p.HEAD-4,0x66a,14),(d.STORE,d.COUNT,1)]+(
        [(0x2a09e,0x66a,i) for i in range(15,33)] if lag==2000 else [])
    wire = d.p.A16+d.p.A17+(d.p.BUSY if lag==2000 else b'')
    assert bytes(c.sent)==wire[:len(c.sent)] and len(c.sent)==c.get(0x66b)
    assert bytes(c.mem[d.p.TX:d.p.TX+len(wire)])==wire
    # Compare every foreground instruction, own time and I bit, not just the grant durations.
    outer = [r for r in tr if not c.start<=r[1]<c.back]
    assert d.foreground(outer,cost)==baseline
    timer = [r for r in tr if c.start<=r[1]<c.back]
    assert timer[0]==(T1,c.start+5,False) and timer[-1][1]+5==c.back
    assert c.img.code[timer[-1][0]][1]=='reti'
    own = d.foreground(timer,cost)
    cycles = own[-1][1]+10
    calls = nested(c,tr)
    assert c.back-c.start==cycles+sum(k for p,t,k in calls)
    assert cycles==(3289 if c.diff else 2889)<=f.ACTIVATE
    index = len(d.PLANNER)+(len(d.HOT) if c.channel else 0)+d.HOT.index(c.target)
    _,l,h,b,z = c.pre
    assert expected['sites'][index]==[c.target,h-l,b==0xb8,z if b==0xb8 else None]
    assert not any(p in timers for p,t,k in calls)
    if lag==1999:
        assert not calls and h==l==14
    elif c.channel:
        assert [k for p,t,k in calls]==[74,61]
    elif c.target in d.GRANT:
        assert [k for p,t,k in calls]==[74]*(3-c.dual)+[61]
    else:
        assert [k for p,t,k in calls]==[74]*5 and c.post[2]-c.post[1]==8
    return cycles,calls


def evaluate(root,values,candidates,timers,reference):
    _,img,ins,irq,edge = values
    @lru_cache(None)
    def cost(u,v):
        return edge(ins,irq['cost'],irq['target'],(u,),(v,))
    @lru_cache(None)
    def baseline(dual,lag):
        ref = d.Loop(img)
        ref.candidates = candidates
        tr = ref.stream(320,lag,dual)
        d.p.reprice(ref,tr,cost)
        return d.foreground(tr,cost)
    counts,old,prices = Counter(),Counter(),Counter()
    slot = bytes.fromhex(reference['slot'])
    runs = []
    for dual,lag,target,channel,diff in cases():
        c = Joined(img)
        tr = c.run_at(candidates,dual,lag,target,channel,diff)
        expected = reference['rows'][str(lag)+'/'+str(int(dual))]
        cycles,calls = verify(c,tr,cost,baseline(dual,lag),expected,slot,lag,timers)
        counts.update(k for p,t,k in calls)
        old.update(p for p,t,k in calls)
        prices.update([cycles])
        runs.append([dual,lag,channel,target,diff,c.back-c.start,calls])
    assert len(runs)==72 and counts=={61:24,74:111}
    assert prices=={2889:24,3289:48} and len(old)==56 and set(old).isdisjoint(timers)
    return dict(cases=len(runs),prices=dict(prices),nested=dict(counts),sites=dict(old),
                oldPositions=len(timers),oldMatches=0,runs=runs)


def check(root,progress,dispatch,*paths,jobs=4):
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    report,parent = f.inputs(Path(progress).read_bytes(),Path(dispatch).read_bytes())
    assert d.p.sources(Path(root).resolve())==parent['source']
    timers = {u for m in report['models'] for label in ('regular','conditionalZ15') for u,v in d.pairs(m[label])}
    assert len(timers)==14
    examine = partial(evaluate,candidates=d.sites(report),timers=timers,reference=parent['perImage'])
    rows = d.pair.collect(root,*paths,jobs=jobs,evaluate=examine)
    assert len(rows)==4 and all(v==rows[0] for v in rows)
    per,pcs = rows[0]
    assert {T1,TX,d.p.ENTRY,d.STORE,d.g.CLI,0x22bd0,0x22c02,0x2c84c,0x1ee12}<=set(pcs)
    return dict(source=parent['source'],builds=parent['builds'],dispatch=f.DISPATCH,progress=parent['progress'],
                perImage=per,distinctFetchedAddresses=len(pcs),prepared=True,conditional=True,
                firstActivationOnly=True,unconditionalPairReduction=0,
                runHistory=False,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
