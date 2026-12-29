"""X44. Move the old COMPA flag across the continuous, empty-queue heater replay."""
from collections import Counter
from hashlib import sha256
from itertools import product
from pathlib import Path
import json
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from joint import wait_crossing as c

p,w = c.p,c.w
CODES = range(173,202)
BAND = range(184,201)


def leaves(code):
    """Number of distinct decision paths observed per fixed phase and direction."""
    flag(code)
    return 4 if code>=200 else 2 if code==189 or code>=192 else 1


def flag(code):
    if type(code) is not int or code not in CODES:
        raise ValueError('Expected old OCR0A in the tested interval')
    return (code+1-213)*64


def following(first):
    return ((first+184)//64+38)*64


def predicted(code,x,defer,order):
    flag(code)
    _,at = p.predicted(x,defer,order,False)
    return code in BAND and at


class Clock(w.Slice):
    waiting = 0

    def choose(self):
        timer = self.timer
        f = timer.flags & self.get(0x6e)
        b = 2 if f&2 else 4 if f&4 else 0
        if b and timer.pending[b]==self.cy and not self.get(0x36)&self.get(0x6f)&2:
            assert self.flag(7) and not self.irq and self.cy==timer.now
            assert self.cy-p.ZERO in (self.firstFlag,-1280)
            assert self.cy<self.ready and not self.rx.pending and self.rx.next_event>self.cy+5
            assert b not in self.ties
            self.ties[b] = (self.cy-p.ZERO,self.pc)
            if self.take&b:
                self.waiting = b
                return 21 if b==2 else 22
            return None
        return super().choose()

    def boundary(self,pc):
        if self.waiting:
            b = self.waiting
            assert pc==4*(21 if b==2 else 22) and not self.flag(7)
            assert self.ties[b]==(self.cy-p.ZERO-5,self.irq[-1][2])
            self.timer.clear(b,self.cy-4,'vector')
            self.waiting = 0
        return super().boundary(pc)

    def visit(self,code,sign,take,x,defer,order):
        self.firstFlag = flag(code)
        self.ties,self.take = {},take
        assert self.timer.now==0 and not self.timer.pending and not self.timer.flags
        assert sign in (-1,1) and take in (0,2,4,6)
        self.timer = type(self.timer)(8,64,0,213-p.ZERO//64,(code,192))
        assert self.timer.next_flag(2)-p.ZERO==self.firstFlag
        self.put(p.E,2*sign,2)
        self.put(p.E+13,sign)
        self.put(0x22,0x44 if sign>0 else 4)
        self.put(0x47,code)
        self.put(0x46a,-322,4)
        self.replay()
        assert self.get(0x168b,2)==self.get(0x168f)==self.get(p.E,2)==0
        assert self.get(p.E+13,1,True)==sign and not self.waiting
        assert self.get(0x46e,4,True)==-1 and self.get(0x45e,4)==999
        assert self.get(0x88,2)==3000 and self.get(0x7ec)==250 and self.get(0x71)==2
        assert (p.g.BEGIN,0) in self.trace and (17,-2932,1040,0x3ba3c) in self.services
        assert any(n==17 and t==40 and pc==p.g.CLI for n,t,d,pc in self.services)
        assert not any(pc==0xebec for pc,t in self.trace)
        assert not any(self.timer.coalesced.values())
        first,second = [t for n,t,d,pc in self.services if n==21 and d==231]
        assert [q['readComplete']-p.ZERO for q in self.rx.reads[5:6]]==[238]
        nextFlag = following(first)
        assert self.timer.events=={1:[],2:[p.ZERO+self.firstFlag,p.ZERO+nextFlag],4:[p.ZERO-1280]}
        assert [(v,t-p.ZERO) for axis,v,t in self.edges if axis=='E0']==[
            (v,start+k) for start in (first,second) for v,k in ((1,115),(0,146))]
        takeTX = (26,794,74,0xec26) in self.services
        assert takeTX==(code>=184)
        ch = self.rx.reads[6]['readComplete']-p.ZERO
        if code in BAND:
            assert 794<nextFlag<=1845 and second==1845+2*defer
            assert ch==2111+2*defer and (17,40,1439,p.g.CLI) in self.services
        elif code<184:
            assert nextFlag<794 and ch<1280
        else:
            assert nextFlag>1847 and ch==1878+2*defer
        lost = predicted(code,x,defer,order)
        assert self.rx.dor==lost and bool(self.rx.dropped)==lost
        assert not self.rx.pending and not self.rx.pending_read and not self.rx.shift
        assert self.cy<self.rx.frames[9]['complete'] and self.rx.snapshot
        assert [q['id'] for q in self.rx.reads]==list(range(9-int(lost)))
        assert not any(q['status'] for q in self.rx.reads)
        expected = p.packet.QUEUED+p.packet.pkt.PACKET[:4-int(lost)]
        assert self.get(0x627)==134 and self.get(0x626)==134+len(expected)
        assert self.mem[0x526+134:0x526+134+len(expected)]==expected
        if lost:
            assert c.fifo.check_start(self.rx,original=True)==3
        if code==184 and sign==-1:
            assert self.verify(x,order,False)==lost
        return first,nextFlag,lost


def evaluate(root,inputs):
    begin = c.setup(root,inputs)
    counts,loss,trace = Counter(),Counter(),sha256()
    timings = {code:set() for code in CODES}
    for x,defer,order in product(p.OFFSETS,c.FLAGS,c.FLAGS):
        start = begin(Clock,x,False,defer,order)
        for code,sign in product(CODES,(-1,1)):
            # Explore a binary tree. A second coincidence can depend on
            # the decision made at the first one.
            pending,seen = [0],set()
            while pending:
                take = pending.pop()
                a = start.clone()
                first,nextFlag,lost = a.visit(code,sign,take,x,defer,order)
                k = tuple((b,bool(b&take)) for b in a.ties)
                assert k not in seen
                seen.add(k)
                # Every run defaults to late choices after the last early one.
                # Fork exactly those choices. Each prefix has one parent.
                for b in reversed(a.ties):
                    if b&take:
                        break
                    pending.append(take|b)
                counts[code] += 1
                loss[code] += lost
                timings[code].add((first,nextFlag))
                c.fifo.record(trace,a,[x,defer,order,code,sign,take,a.ties,a.trace,a.services,a.rx.snapshot])
            assert len(seen)==leaves(code)
    assert counts=={q:80*leaves(q) for q in CODES}
    assert loss=={q:44*leaves(q)*int(q in BAND) for q in CODES}
    assert {q for q in CODES if loss[q]}==set(BAND)
    return dict(cases=sum(counts.values()),groups=dict(counts),lost=dict(loss),
                selections={k:sorted(v) for k,v in timings.items()},trace=trace.hexdigest())


def check(root,*paths,jobs=4):
    rows = p.pair.collect(root,*paths,jobs=jobs,evaluate=evaluate)
    assert len(rows)==4 and all(r==rows[0] for r in rows)
    first,pcs = rows[0]
    assert {0xec26,0xe438,0xda80,0xecd6,0xecda}<=set(pcs)
    return dict(builds=list(p.pair.ORDER),distinctFetchedAddresses=len(pcs),perImage=first,
                conditional=True,prepared=True,fifthStartObserved=True,fifthComplete=False,
                simultaneousOrderProved=False,runHistory=False,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
