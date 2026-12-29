"""X44. Separate the two prepared Timer1 visits with a negative cadence state."""
from copy import deepcopy
from functools import lru_cache
from hashlib import sha256
from itertools import product
from pathlib import Path
import json
import runpy
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from joint import wait_prior as p, wait_cadence as c

FIVE = tuple(range(0xec1e,0xec28,2))
LEVELS = range(15)
FRAME = 640
SAMPLE = 446
BFLAG = -1280


def window(level):
    if type(level) is not int or level not in LEVELS:
        raise ValueError('Expected a negative post-pulse level from 0 to 14')
    return c.LEVELS[level]-c.PERIOD-SAMPLE,c.window(level)


def unoccupied(rows):
    """Remove nested service times from the last five opening timestamps."""
    result,spent = [],0
    for _,t,duration in rows:
        result.append(t-spent)
        spent += duration
    return result


def ledger(timer1,compb):
    """Conditional cycle budget for completing the old path up to the CLI."""
    room = 40-p.START-(706+40)-timer1-231-compb
    counts = [(r,t) for r in range(room//82+1) for t in range(room//74+1)
              if 82*r+74*t==room]
    return room,counts


def bounds():
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    assert (c.PERIOD,SAMPLE)==(3001,290+82+74)
    ages = 0
    for level in LEVELS:
        k = c.LEVELS[level]
        lo,hi = window(level)
        assert lo>=0 and hi-lo+1==448
        for b in range(lo-1,hi+2):
            assert c.stamp.account(b-3001,3000,False)==b
            assert b+319<b+785<k and 963+128<2999
            due = c.deadline.retry(b,785,level)
            assert due==k-b and c.deadline.first(due)==(3000 if b<=hi else 2999)
            elapsed = c.stamp.account(b,3000,False)+SAMPLE
            assert elapsed<2*c.LEVELS[-1]
            assert (elapsed>=k)==(b>=lo)
            ages += int(lo<=b<=hi)
    assert ages==6720
    # In the absence of an intervening service a pending TX wins
    # at the first open NOP. The last of five is three ticks later.
    last = 794+3
    shift = last-2*FRAME
    earliest = -1760+2*FRAME
    assert (shift,earliest)==(-483,-480)
    assert ledger(1040,333)==(780,[(5,5)])
    assert ledger(1046,333)==(774,[])
    assert ledger(1046,327)==(780,[(5,5)])
    return dict(windows=[window(i) for i in LEVELS],ages=ages,
                original=-486,required=shift,earliest=earliest,last=last)


class Cut(Exception):
    pass


class Slice(p.Slice):
    cut = None

    def read(self,a):
        v = super().read(a)
        if self.active and a==0x84:
            self.probes.append((self.trace[-1][0],self.get(a,2)))
        return v

    def boundary(self,pc):
        if self.active:
            at = self.cy-p.ZERO
            if self.cut=='entry' and (pc,at)==(p.g.CLI,40):
                raise Cut
            if self.cut=='miss' and pc==0x3119c and at>40:
                raise Cut
        return super().boundary(pc)

    def choose(self):
        if self.pc in FIVE:
            assert self.irq[-1][0]==17
            self.openings.append((self.pc,self.cy-p.ZERO))
        return super().choose()

    def clone(self):
        # The image is shared for the address check. Copy the lists of
        # immutable records cheaply and keep all peripheral states private.
        memo = {id(self.img):self.img}
        for seq in (self.trace,self.calls,self.visited):
            memo[id(seq)] = seq.copy()
        return deepcopy(self,memo)

    def stop(self,where):
        self.cut = where
        try:
            self.run(self.pc,6000)
        except Cut:
            self.cut = None
        else:
            raise AssertionError('Expected a prepared split point')

    def places(self,second):
        rows = []
        for pc,t in self.openings:
            if (t>0)==second:
                occupied = [d for _,s,d,site in self.services if t==s and pc==site]
                assert len(occupied)<=1
                rows.append((pc,t,sum(occupied)))
        assert [pc for pc,_,_ in rows]==list(FIVE)
        return rows

    def prefix(self,level,b):
        self.put(0x20d,128+level)
        self.put(0x208,b-3001,4)
        # Keep NormalTimer's original rejection. Do not select either
        # order at the first same-bit event/clear coincidence.
        try:
            self.run(self.pc,6000)
        except AssertionError as issue:
            if issue.args!=(('coincident same-bit event/clear outside model',
                             p.ZERO+BFLAG,4,'vector'),):
                raise
        else:
            raise AssertionError('Missing B tie')
        assert (self.cy-p.ZERO,self.pc)==(BFLAG,0x2c17a) and not self.irq
        assert self.timer.flags==4 and self.timer.events[4]==[self.cy]
        assert self.timer.pending[4]==self.cy and self.get(0x6e)==7
        assert self.get(0x208,4,True)==b and self.get(0x20d)==128+level
        assert self.get(0x88,2)==min(3000,c.LEVELS[level]-b)
        assert self.get(0x45e,4)==1000 and not any(a=='Z' for a,_,_ in self.edges)
        assert (17,-2932,1046,0x3ba3c) in self.services and (21,-1727,231,0x3ba42) in self.services
        assert self.places(False)==list(zip(FIVE,range(-2501,-2496),[0]*5,strict=True))
        assert [(a,t) for a,t in self.trace if a in (0x31128,0x31008,0xe83c)]==[
            (0x31128,-2643),(0x31008,-2177),(0xe83c,-1999)]
        assert self.probes==[(0x31128,319),(0x31008,785),(0xe83c,963)]
        assert self.sends==[(-3048,-2450,10),(-1760,-1760,111),(-1370,-1120,107)]
        assert not self.rx.dropped
        return dict(first=-2501,last=-2497,reti=-1886,o=-1760,k=-1120,stop=BFLAG)

    def entry(self):
        self.stop('entry')
        assert (self.pc,self.cy-p.ZERO)==(p.g.CLI,40) and not self.irq
        assert self.trace[-1]==(0xe436,39) and (p.g.BEGIN,0) in self.trace
        assert self.get(0x20d)==15 and self.get(0x208,4)==48016
        assert self.get(0x88,2)==3000 and self.match==40
        assert self.probes==[(0x31128,319),(0x31008,782),(0xe83c,957)]
        assert [s for _,s,_ in self.sends]==[-2450,-1766,-1126,-486,154]
        assert self.places(False)==list(zip(FIVE,range(-2504,-2499),[0]*5,strict=True))

    def suffix(self,level,b,turn):
        # Independent prepared entry at +40, keeping both wire streams,
        # timer devices, processor registers and live stack unchanged.
        self.put(0x20d,128+level)
        self.put(0x208,b,4)
        lo,_ = window(level)
        if b<lo:
            assert b==lo-1
            self.stop('miss')
            assert self.get(0x208,4)+SAMPLE==c.LEVELS[level]-1
            assert self.probes[3:]==[(0x31128,SAMPLE)]
            assert (0x31128,485) in self.trace
            assert not any(a=='Z' for a,_,_ in self.edges)
            return
        self.replay()
        assert self.get(0x20d)==c.emitted(level)
        assert self.get(0x208,4,True)==-668-12*turn
        assert self.probes[3:]==[(0x31128,SAMPLE),(0x3121c,668+12*turn),
                                (0x31008,1465+12*turn),(0xe83c,1643+12*turn)]
        assert self.get(0x45e,4)==999 and self.get(0x46e,4,True)==-1
        assert self.get(0x88,2)==3000 and self.get(0x6f)==2 and self.get(0x6e)==7
        assert self.get(p.E,2)==0 and not self.get(0x10b)&2
        assert self.timer.events=={1:[],2:[p.ZERO-1792,p.ZERO+832],4:[p.ZERO-1280]}
        assert (0x31128,485) in self.trace and (0x311e8,680+12*turn) in self.trace
        assert (0x3121c,707+12*turn) in self.trace
        assert (17,40,1755+12*turn,p.g.CLI) in self.services
        steps = [(25,205,82,0xe7a4),(26,288,74,0xe7a6)]
        steps += ([(25,805,82,0xec1e),(21,888,231,0xec20),(26,1120,74,0xec22)]
                  if turn else [(26,794,74,0xec20),(21,869,231,0xec22),(25,1101,82,0xec24)])
        assert [(n,t,d,a) for n,t,d,a in self.services if n!=17 and 40<t<1795]==steps
        places = self.places(True)
        first = 793+12*turn
        assert unoccupied(places)==list(range(first,first+5))
        assert places[-1][1]==1184+12*turn
        assert [(v,t-p.ZERO) for a,v,t in self.edges if a=='Z']==[(1,682+12*turn),(0,766+12*turn)]
        assert [s for _,s,_ in self.sends]==[-2450,-1766,-1126,-486,154,794,1434]
        assert bytes(v for _,_,v in self.sends)==b'\nok 17\r'
        read = 838 if turn else 1134
        assert [r['readComplete']-p.ZERO for r in self.rx.reads[5:7]]==[238,read]
        assert not self.rx.dropped and not self.rx.dor and not self.rx.pending and not self.rx.pending_read
        assert self.rx.frames[-1]['complete']>self.cy and not self.rx.shift
        assert [r['id'] for r in self.rx.reads]==list(range(9)) and all(not r['status'] for r in self.rx.reads)
        expected = p.packet.QUEUED+p.packet.pkt.PACKET[:4]
        assert self.get(0x627)==134 and self.get(0x626)==134+len(expected)
        assert self.mem[0x526+134:0x526+134+len(expected)]==expected
        return dict(first=first,lastWithoutServices=first+4,actualLast=places[-1][1],
                    tx=1120 if turn else 794,read=read,reti=1795+12*turn)


def evaluate(root,inputs):
    _,img,ins,irq,edge = inputs
    path = root/'tools/task0032/avr_peripherals.py'
    p.g.base.verify(path,p.g.wait_window.c.TIMER)
    device = runpy.run_path(str(path))['NormalTimer']
    rx = p.g.receiver(root)
    @lru_cache(None)
    def cost(i,j):
        return edge(ins,irq['cost'],irq['target'],(i,),(j,))
    h = p.Hotend(img)
    tr = h.profile('first')
    target = h.starts[0]-40
    assert target==5757 and target-706 in set(p.ack.eligible(img,tr)) and h.callsizes==[(0,250)]
    digest = sha256()
    def record(a):
        data = (a.trace,a.services,a.sends,a.edges,a.openings,a.rx.reads,a.rx.dropped,a.minsp)
        digest.update(json.dumps(data,sort_keys=True,separators=(',',':')).encode())
        digest.update(bytes(a.r)+bytes(a.mem))
    total,baseline,dropped,controls = 0,0,0,0
    reports = {}
    for turn,defer,order,x in product((False,True),(False,True),(False,True),p.OFFSETS):
        start = Slice(img)
        start.openings,start.probes = [],[]
        start.prepare_slice(target,device,rx,x,order,turn,defer,cost)
        entry = start.clone()
        entry.entry()
        for level in LEVELS:
            lo,hi = window(level)
            credits = (hi-1,)
            if not (turn or defer or order) and x==1:
                # All 448 consecutive ages at the same fixed wire phase.
                credits = range(lo,hi+1)
                above,below = start.clone(),entry.clone()
                above.prefix(level,hi+1)
                below.suffix(level,lo-1,turn)
                assert above.get(0x88,2)==2999
                record(above)
                record(below)
                controls += 2
            for b in credits:
                left,right = start.clone(),entry.clone()
                a = left.prefix(level,b)
                z = right.suffix(level,b,turn)
                record(left)
                record(right)
                for key,value in (('prefix',a),('turn' if turn else 'same',z)):
                    assert reports.setdefault(key,value)==value
                total += 1
        # Resume without edits for the original continuous control.
        entry.replay()
        dropped += int(entry.verify(x,order,turn))
        record(entry)
        baseline += 1
    assert (baseline,dropped,total,controls)==(80,22,7905,30)
    return dict(original=baseline,originalDrops=dropped,eachSide=total,neighbours=controls,
                trace=digest.hexdigest(),**reports)


def check(root,*paths,jobs=4):
    proof = bounds()
    rows = p.pair.collect(root,*paths,jobs=jobs,evaluate=evaluate)
    assert len(rows)==len(p.pair.ORDER) and all(row==rows[0] for row in rows)
    first,pcs = rows[0]
    assert {0x3ba38,0xe438,0xec26,0x29f80,0xde98,0xda80,0x311d6,0x311e8}<=set(pcs)
    return dict(builds=list(p.pair.ORDER),proof=proof,distinctFetchedAddresses=len(pcs),perImage=first,
                conditional=True,prepared=True,continuousModifiedRun=False,firstGapOnly=True,
                runHistory=False,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
