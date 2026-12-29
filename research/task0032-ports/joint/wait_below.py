"""X44. Empty queue from the first of two Timer1 calls, signed Z distances 1..320."""
from collections import Counter
from hashlib import sha256
from itertools import product
from pathlib import Path
import json
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from joint import wait_crossing as c

p,w = c.p,c.w
TIE = c.fifo.h.TIE
PROBE = (-320,-16,-15,-8,-2,-1,1,2,15,16,17,38,320)


def earlier(delta,relax):
    if type(delta) is not int or not 1<=abs(delta)<=c.LIMIT:
        raise ValueError('Nonzero open correction up to the queue threshold required')
    gain,left = c.cut(321,relax)
    return 14*int(abs(delta)<=15)-gain,left


def times(delta,relax,defer):
    shift,left = earlier(delta,relax)
    t = 406+shift+2*defer
    cli = 40+shift
    assert cli<40<t
    return dict(first=1040+shift,firstE=-1733+shift,heater=shift,cli=cli,second=t,
                pc=0xe414 if defer else 0xe456,left=max(0,left-1))


def cases(args):
    """Cover both COMPB orders throughout. Add all distances on one fixed input."""
    for d,relax,lag in product(PROBE,(0,1,70),(0,1)):
        yield d,relax,lag
    if args==(1,False,False,False):
        for d in range(-c.LIMIT,c.LIMIT+1):
            if d and d not in PROBE:
                yield d,70,1
        for d,relax,lag in product((-16,-1,1,16),(0,70),range(2,6)):
            yield d,relax,lag


class Slice(w.Slice):
    waiting = False
    simultaneous = None

    def choose(self):
        if self.cy==TIE:
            timer = self.timer
            assert self.flag(7) and not self.irq and timer.now==TIE
            assert self.get(0x6e)==7 and self.get(0x6f)==2 and self.match==40
            assert not self.get(0x36)&2 and not self.rx.pending and self.rx.next_event>TIE+6
            assert self.ready>TIE+6 and timer.pending=={4:TIE} and timer.flags==4
            assert timer.ocr==[225,192] and self.simultaneous is None
            self.simultaneous = self.pc
            if self.lag:
                self.waiting = True
                return 22
            # Admit only after one ordinary instruction with the flag still set.
            return None
        return super().choose()

    def boundary(self,pc):
        if self.waiting:
            assert self.cy==TIE+5 and pc==4*22 and not self.flag(7)
            assert self.irq[-1][:3]==(22,w.BFLAG,self.simultaneous)
            assert 1<=self.lag<=5 and self.timer.pending=={4:TIE}
            self.timer.clear(4,TIE+self.lag,'vector')
            self.waiting = False
        return super().boundary(pc)

    def visit(self,delta,relax,lag):
        r = times(delta,relax,self.defer)
        self.lag = lag
        self.put(0x46a,delta,4)
        self.put(p.E+4,relax)
        self.replay()
        assert self.simultaneous is not None and not self.waiting
        now, = [t for n,t,d,pc in self.services if n==22 and d==333]
        if lag:
            assert now==w.BFLAG
        else:
            assert now==w.BFLAG+self.cost(self.simultaneous,self.simultaneous+self.img.code[self.simultaneous][0])
        assert [q for q in self.timer.clears if q['bit']==4]==[
            dict(bit=4,firstPending=TIE,cycle=TIE+lag if lag else now+p.ZERO,reason='vector')]
        assert self.timer.events=={1:[],2:[p.ZERO-1792,p.ZERO+832],4:[TIE]}
        assert not any(self.timer.coalesced.values())
        t1 = [(t,d,pc) for n,t,d,pc in self.services if n==17]
        assert len(t1)==2 and t1[0]==(-2932,r['first'],0x3ba3c)
        assert t1[1][::2]==(r['second'],r['pc']) and t1[1][1]>0
        assert [(t,d) for n,t,d,pc in self.services if n==21][0]==(r['firstE'],231)
        assert [q for q in self.trace if q[0] in (p.g.BEGIN,p.g.CLI)]==[
            (p.g.BEGIN,r['heater']),(p.g.CLI,r['cli'])]
        assert sum(pc==0xebec for pc,t in self.trace)==2
        assert all(pc not in (0xecd6,0xed0a) for pc,t in self.trace)
        assert self.get(p.E,2)==self.get(p.E+2,2)==0 and self.get(p.E+4)==r['left']
        assert self.get(0x168b,2)==self.get(0x168f)==0 and self.get(0x88,2)==3000
        step = 1 if delta>0 else -1
        assert self.get(0x45e,4)==1000+step and self.get(0x46e,4,True)==step
        assert self.get(0x46a,4,True)==delta and self.get(0x20d)==14+128*(delta<0)
        pulses = [(t,d,pc) for n,t,d,pc in self.services if n==21]
        assert len(pulses)==2 and all(d==231 for t,d,pc in pulses)
        assert len(self.edges)==6
        assert [(v,t-p.ZERO) for a,v,t in self.edges if a=='E0']==[
            (v,start+k) for start,d,pc in pulses for v,k in ((1,115),(0,146))]
        up,down = [t-p.ZERO for a,v,t in self.edges if a=='Z']
        assert [(v,t-p.ZERO) for a,v,t in self.edges if a=='Z']==[(1,up),(0,up+84)]
        assert t1[1][0]<up<down<sum(t1[1][:2])
        assert pulses[1][0]+231<up or pulses[1][0]>down
        assert self.get(0x7ec)==250 and self.get(0x7ed)==0 and self.get(0x71)==2
        assert c.fifo.check_start(self.rx,original=False)==1
        assert self.cy<self.rx.frames[9]['complete'] and not self.rx.pending and not self.rx.dor
        assert not self.rx.shift and not self.rx.pending_read and not self.rx.dropped
        assert not any(q['status'] for q in self.rx.reads)
        assert [q['id'] for q in self.rx.reads]==list(range(9))
        expected = p.packet.QUEUED+p.packet.pkt.PACKET[:4]
        assert self.get(0x627)==134 and self.get(0x626)==134+len(expected)
        assert self.mem[0x526+134:0x526+134+len(expected)]==expected
        return now,pulses[1][0]<up


def strict(start):
    """Negative control at the simultaneous B event in the unchanged model."""
    a = start(w.Slice,1,False,False,False)
    a.put(0x46a,-8,4)
    try:
        a.replay()
    except AssertionError as ex:
        assert ex.args==(('coincident same-bit event/clear outside model',TIE,4,'vector'),)
        assert a.cy==TIE
        return True
    raise AssertionError('Strict timer accepted simultaneous clear')


def evaluate(root,inputs):
    start = c.setup(root,inputs)
    assert strict(start)
    bylag,bytime,seen,trace = [0]*6,Counter(),set(),sha256()
    ranges,orders = [],Counter()
    for args in product(p.OFFSETS,c.FLAGS,c.FLAGS,c.FLAGS):
        base = start(Slice,*args)
        for cfg in cases(args):
            delta,relax,lag = cfg
            a = base.clone()
            now,early = a.visit(*cfg)
            orders["beforeZ" if early else "afterZ"] += 1
            bylag[lag] += 1
            bytime[now] += 1
            seen.add(delta)
            ranges.append([q['readComplete']-p.ZERO for q in a.rx.reads[5:]])
            c.fifo.record(trace,a,[args,cfg,a.trace,a.services,a.edges,a.sends,a.rx.reads,a.rx.snapshot])
    assert seen==set(range(-320,321))-{0}
    assert bylag==[3120,3747,8,8,8,8]
    return dict(cases=sum(bylag),lags=bylag,distances=len(seen),pwm=dict(bytime),secondE=dict(orders),
                reads=[[min(q),max(q)] for q in zip(*ranges,strict=True)],trace=trace.hexdigest())


def check(root,*paths,jobs=4):
    rows = p.pair.collect(root,*paths,jobs=jobs,evaluate=evaluate)
    assert len(rows)==4 and all(r==rows[0] for r in rows)
    first,pcs = rows[0]
    assert {0xec26,0xe438,0xebec,0xed04,0xec08,0xecda}<=set(pcs)
    return dict(builds=list(p.pair.ORDER),distinctFetchedAddresses=len(pcs),perImage=first,
                conditional=True,prepared=True,fifthStartObserved=True,fifthComplete=False,
                simultaneousOrderProved=False,runHistory=False,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
