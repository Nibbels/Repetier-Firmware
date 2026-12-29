"""X44. Observe the actual start event of N21 byte five on both CPU paths."""
from collections import Counter
from functools import lru_cache
from hashlib import sha256
from itertools import product
from pathlib import Path
import json
import runpy
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from joint import wait_handoff as h
p = h.p
PREFIX = 'cfa62addfdccafb5ad865cbfd47da4dd0d82f433f75fbf4daa9c2b041a12ad7b'


def timing(x,turn,defer):
    if type(x) is not int or x not in p.OFFSETS or type(turn) is not bool or type(defer) is not bool:
        raise ValueError('Expected an original frame offset, direction and OUT control')
    cli = 1969 if turn else 1957 if x<=3 else 1883
    read = cli+366+2*defer+33
    return dict(cli=cli,read=read,stop=read+49)


def bounds():
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    counts = Counter()
    for x,turn,defer,order in product(p.OFFSETS,(False,True),(False,True),(False,True)):
        f = p.frames(x)
        fourth,fifth = (f[8][1]-p.ZERO,f[9][0]-p.ZERO)
        assert (fourth,fifth)==(2074+x,2106+x)
        old,lost = p.predicted(x,defer,order,turn)
        assert lost==(old>fifth or (old==fifth and order))
        counts[2+int(lost)] += 1
        z = timing(x,turn,defer)
        assert z['cli']<fourth<fifth<z['read']<z['stop']<f[9][1]-p.ZERO
        assert z['stop']<2690<2752
    assert counts=={2:58,3:22}
    return dict(original=dict(counts),changed=1,clis=[1883,1957,1969],
                read4=sorted({timing(x,t,d)['read'] for x,t,d in
                              product(p.OFFSETS,(False,True),(False,True))}))


def observer(base):
    class Observed(base):
        snapshot = None

        def inventory(self):
            # Receiver ids 5..9 correspond to N21 bytes 1..5.
            fifo = tuple(q['id']-4 for q in self.fifo)
            shift = None if self.shift is None else self.shift['id']-4
            return fifo,shift,len(self.reads)-5,self.pending_read,self.dor

        def event(self,cycle,kind,i):
            if (kind,i)!=('start',9):
                return super().event(cycle,kind,i)
            assert cycle==self.frames[9]['start'] and self.snapshot is None
            before = self.inventory()
            super().event(cycle,kind,i)
            self.snapshot = (cycle,before,self.inventory())
    return Observed


def check_start(rx,*,original):
    t,pre,post = rx.snapshot
    assert t==rx.frames[9]['start'] and t-rx.frames[8]['complete']==32
    assert tuple(q['id'] for q in rx.reads[:5])==tuple(range(5))
    if not original:
        assert pre==post==((4,),None,3,None,False)
        return 1
    if not rx.dropped:
        assert pre==post==((3,4),None,2,None,False)
        return 2
    assert rx.dropped==[(t,8)]
    read = rx.reads[6]['readComplete']
    assert read>t or (read==t and rx.peripheral_first)
    pending = (t,t-1,6) if read==t else None
    assert pre==((2,3),4,1,pending,False)
    assert post==((2,3),None,1,pending,True)
    return 3


class Suffix(h.Replay):
    continuing = False

    def boundary(self,pc):
        if not self.continuing:
            return super().boundary(pc)
        # p.Slice stopped inside boundary() after checking this RETI,
        # popping its context and advancing all devices. The sole
        # remaining action on that boundary is the trace append.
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

    def extend(self,x,turn):
        assert self.rx.frames[8]['complete']>self.cy and len(self.rx.reads)==8
        self.continuing = True
        self.replay()
        assert not self.continuing and not self.irq
        at = timing(x,turn,self.defer)
        assert (p.g.CLI,at['cli']) in self.trace
        assert self.services[-1]==(25,at['read']-33,82,0xe414 if self.defer else 0xe456)
        assert self.rx.reads[-1]['readComplete']==p.ZERO+at['read']
        assert self.cy==p.ZERO+at['stop']<self.rx.frames[9]['complete']
        assert check_start(self.rx,original=False)==1
        assert not self.rx.pending_read and not self.rx.pending and not self.rx.shift
        assert not self.rx.dor and not self.rx.dropped and not any(q['status'] for q in self.rx.reads)
        assert [q['id'] for q in self.rx.reads]==list(range(9))
        expected = p.packet.QUEUED+p.packet.pkt.PACKET[:4]
        assert self.get(0x627)==134 and self.get(0x626)==134+len(expected)
        assert self.mem[0x526+134:0x526+134+len(expected)]==expected
        assert self.timer.events=={1:[],2:[p.ZERO-1792,p.ZERO+832],4:[h.TIE]}
        assert self.get(0x7ec)==250 and self.get(0x7ed)==0 and self.get(0x71)==2
        assert self.get(0x4fe)==1 and self.get(0x98,2)==14508


def record(digest,a,data):
    digest.update(json.dumps(data,sort_keys=True,separators=(',',':')).encode())
    digest.update(bytes(a.r)+bytes(a.mem))


def evaluate(root,inputs):
    _,img,ins,irq,edge = inputs
    path = root/'tools/task0032/avr_peripherals.py'
    p.g.base.verify(path,p.g.wait_window.c.TIMER)
    device = runpy.run_path(str(path))['NormalTimer']
    rx = observer(p.g.receiver(root))
    @lru_cache(None)
    def cost(i,j):
        return edge(ins,irq['cost'],irq['target'],(i,),(j,))
    fg = p.Hotend(img)
    tr = fg.profile('first')
    target = fg.starts[0]-40
    assert target==5757 and target-706 in set(p.ack.eligible(img,tr)) and fg.callsizes==[(0,250)]
    original,prefix,final = Counter(),sha256(),sha256()
    counts = [0]*6
    for turn,defer,order,x in product((False,True),(False,True),(False,True),p.OFFSETS):
        old = p.Slice(img)
        old.prepare_slice(target,device,rx,x,order,turn,defer,cost)
        old.replay()
        lost = old.verify(x,order,turn)
        n = check_start(old.rx,original=True)
        assert n==2+lost
        original[n] += 1
        record(final,old,[x,turn,defer,order,old.trace,old.rx.snapshot,old.rx.reads,old.rx.dropped])
        start = Suffix(img)
        start.openings,start.probes = [],[]
        start.prepare_slice(target,device,rx,x,order,turn,defer,cost)
        for level in h.w.LEVELS:
            lo,hi = h.w.window(level)
            extra = not (turn or defer or order) and x==1
            for b in ((lo,hi-1,hi) if extra else (hi-1,)):
                for lag in (range(6) if extra and b==hi-1 else (0,1)):
                    a = start.clone().trial(level,b,lag,x,turn)
                    record(prefix,a,[level,b,lag,x,turn,defer,order,a.trace,a.services,a.sends,a.edges,
                                     a.rx.reads,a.timer.clears,a.minsp])
                    cut = len(a.trace)
                    a.extend(x,turn)
                    record(final,a,[level,b,lag,x,turn,defer,order,a.trace[cut:],a.services,a.sends,
                                    a.rx.snapshot,a.rx.reads,a.minsp])
                    counts[lag] += 1
    assert original=={2:58,3:22} and counts==[1230,1230,15,15,15,15]
    assert prefix.hexdigest()==PREFIX
    return dict(originalByOccupancy=dict(original),changedByLag=counts,changedWithOne=sum(counts),
                prefix=prefix.hexdigest(),trace=final.hexdigest())


def check(root,*paths,jobs=4):
    proof = bounds()
    rows = p.pair.collect(root,*paths,jobs=jobs,evaluate=evaluate)
    assert len(rows)==len(p.pair.ORDER) and all(row==rows[0] for row in rows)
    first,pcs = rows[0]
    assert {0x3ba38,0x2c17a,0xe408,0xe438,0xe456,0xe414,0x29f80,0x311e8}<=set(pcs)
    return dict(builds=list(p.pair.ORDER),proof=proof,distinctFetchedAddresses=len(pcs),perImage=first,
                conditional=True,prepared=True,continuousModifiedRun=True,fifthStartObserved=True,
                fifthComplete=False,runHistory=False,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
