"""X44. Project signed Z ages and a positive E balance into the continuous controller."""
from collections import Counter
from hashlib import sha256
from itertools import product
from pathlib import Path
import json
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from joint import wait_compare as grid

c,p = grid.c,grid.p
# Stage, credit AFTER #16. Each path is projected at -3090.
PHASES = ((10,33006),(11,35993),(14,45011))


def inputs_for(stage,credit):
    lo,hi = grid.w.window(stage)
    if type(credit) is not int or not lo<=credit<=hi:
        raise ValueError('Need a pulse at #17 after TOP 3000 at #16')
    return 128+stage,credit-3001


class Follow(grid.Clock):
    continuing = False

    def boundary(self,pc):
        if not self.continuing:
            return super().boundary(pc)
        # As in wait_suffix. The first RX stop returned immediately
        # after a verified RETI, before appending the resumed instruction.
        self.continuing = False
        now = self.cy-p.ZERO
        prev,t = self.trace[-1]
        _,op,args,_ = self.img.code[prev]
        assert op=='reti' and not p.eligible(op,args,self.defer)
        assert self.services[-1]==(25,now-82,82,pc) and self.flag(7) and not self.irq
        assert now-t==self.cost(prev,pc)==5
        assert self.timer.now==self.rx.last_cycle==self.cy
        assert not self.rx.pending and self.rx.snapshot is None
        self.trace.append((pc,now))

    def follow(self,code,stage,credit,take):
        phase,before = inputs_for(stage,credit)
        self.firstFlag = grid.flag(code)
        self.ties,self.take = {},take
        assert self.timer.now==0 and not self.timer.pending and not self.timer.flags
        self.timer = type(self.timer)(8,64,0,213-p.ZERO//64,(code,192))
        self.put(p.E,2,2)
        self.put(p.E+13,1)
        self.put(0x22,0x44)
        self.put(0x47,code)
        self.put(0x20d,phase)
        self.put(0x208,before,4)
        self.put(0x46a,-322,4)
        self.replay()
        if not self.rx.snapshot:
            self.continuing = True
            self.replay()
        assert not self.continuing and not self.waiting and not self.irq
        assert (p.g.BEGIN,6) in self.trace and (17,-2932,1046,0x3ba3c) in self.services
        assert [(t,pc) for n,t,d,pc in self.services if n==17]==[(-2932,0x3ba3c),(40,0xe408)]
        assert self.get(0x168b,2)==self.get(0x168f)==self.get(p.E,2)==0
        assert self.get(0x46e,4,True)==-1 and self.get(0x45e,4)==999 and self.get(0x20d)==phase-1
        assert self.get(0x88,2)==3000 and self.get(0x7ec)==250 and self.get(0x71)==2
        assert not any(self.timer.coalesced.values())
        first,second = [t for n,t,d,pc in self.services if n==21 and d==231]
        assert self.timer.events=={1:[],2:[p.ZERO+self.firstFlag,p.ZERO+grid.following(first)],4:[p.ZERO-1280]}
        assert [(v,t-p.ZERO) for axis,v,t in self.edges if axis=='E0']==[
            (v,start+k) for start in (first,second) for v,k in ((1,115),(0,146))]
        up,down = [t-p.ZERO for axis,v,t in self.edges if axis=='Z']
        assert down==up+84 and 40<up<down
        assert c.fifo.check_start(self.rx,original=False)==1
        assert not self.rx.pending_read and not self.rx.pending and not self.rx.shift
        assert not self.rx.dor and not self.rx.dropped and not any(q['status'] for q in self.rx.reads)
        assert self.cy<self.rx.frames[9]['complete'] and [q['id'] for q in self.rx.reads]==list(range(9))
        expected = p.packet.QUEUED+p.packet.pkt.PACKET[:4]
        assert self.get(0x627)==134 and self.get(0x626)==134+len(expected)
        assert self.mem[0x526+134:0x526+134+len(expected)]==expected
        return [q['readComplete']-p.ZERO for q in self.rx.reads[5:]]


def evaluate(root,inputs):
    begin = c.setup(root,inputs)
    counts,bycode,trace = Counter(),Counter(),sha256()
    reads,late = [],[]
    for x,defer,order in product(p.OFFSETS,c.FLAGS,c.FLAGS):
        start = begin(Follow,x,False,defer,order)
        for (stage,credit),code in product(PHASES,grid.BAND):
            pending,seen = [0],set()
            while pending:
                take = pending.pop()
                a = start.clone()
                times = a.follow(code,stage,credit,take)
                k = tuple((b,bool(b&take)) for b in a.ties)
                assert k not in seen
                seen.add(k)
                for b in reversed(a.ties):
                    if b&take:
                        break
                    pending.append(take|b)
                counts[stage] += 1
                bycode[code] += 1
                reads.append(times)
                late.extend(t for n,t,d,pc in a.services if n==26 and pc==0xec26)
                c.fifo.record(trace,a,[x,defer,order,code,stage,credit,take,a.ties,a.trace,
                                       a.services,a.edges,a.sends,a.rx.reads,a.rx.snapshot])
    assert len(set(counts.values()))==1
    return dict(cases=sum(counts.values()),groups=dict(counts),codes=dict(bycode),tx=dict(Counter(late)),
                reads=[[min(q),max(q)] for q in zip(*reads,strict=True)],trace=trace.hexdigest())


def check(root,*paths,jobs=4):
    rows = p.pair.collect(root,*paths,jobs=jobs,evaluate=evaluate)
    assert len(rows)==4 and all(r==rows[0] for r in rows)
    first,pcs = rows[0]
    assert {0xec26,0xe408,0xe438,0xda80,0xecd6,0xecda}<=set(pcs)
    return dict(builds=list(p.pair.ORDER),distinctFetchedAddresses=len(pcs),perImage=first,
                conditional=True,prepared=True,fifthStartObserved=True,fifthComplete=False,
                simultaneousOrderProved=False,runHistory=False,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
