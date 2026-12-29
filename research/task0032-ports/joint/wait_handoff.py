"""X44. Two local dispatch assumptions at one simultaneous COMPB event."""
from functools import lru_cache
from hashlib import sha256
from itertools import product
from pathlib import Path
import json
import runpy
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from joint import wait_phaselevel as w

p = w.p
TIE = p.ZERO+w.BFLAG
PRICES = {21:231,25:82,26:74}


def handoff(lag):
    """Zero means next opening. Positive values delay the ACK of a vector taken now."""
    if type(lag) is not int or lag not in range(6):
        raise ValueError('Expected next opening (0) or an entry tick (1 to 5)')
    return w.BFLAG+int(not lag),w.BFLAG+max(1,lag)


def predict(x,turn):
    """Five final open instructions with at most one arrival per source."""
    if type(x) is not int or x not in p.OFFSETS or type(turn) is not bool:
        raise ValueError('Expected an original frame offset and PL1 polarity')
    due = {21:832,25:794+x,26:800}
    now = 793+12*turn
    times,places = {},[]
    for pc in w.FIVE:
        places.append(now)
        n = next((v for v in sorted(due) if due[v]<=now),None)
        if n is not None:
            times[n] = (now,pc)
            now += PRICES[n]
            del due[n]
        now += 1
    reti = now-1+611
    a = times.get(21,(reti+2,))[0]
    read = times.get(25,(a+231+1,))[0]+33
    return dict(places=places,services=[(n,t,PRICES[n],pc) for n,(t,pc) in times.items()],
                reti=reti,secondA=a,read=read)


def bounds():
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    assert TIE==2816 and TIE%64==0
    assert handoff(0)==(-1279,-1279)
    assert all(handoff(d)==(-1280,-1280+d) for d in range(1,6))
    # Foreground work up to heater entry, then to the second vector.
    begin = p.START+706+1046+231+333+5*(82+74)
    assert begin==6 and 40-begin==34 and w.ledger(1046,333)==(774,[])
    rows = [predict(x,False) for x in p.OFFSETS]
    assert [r['read'] for r in rows]==[828,829,830]+[1675]*7
    assert [r['reti'] for r in rows]==[1795,1721,1490]+[1408]*7
    turned = predict(1,True)
    assert all(predict(x,True)==turned for x in p.OFFSETS)
    assert turned['read']==838 and turned['reti']==1807
    for x in p.OFFSETS:
        f = p.frames(x)
        assert f[6][1]-p.ZERO==794+x and f[7][1]-p.ZERO>max(turned['places'])
        assert f[3][1]>TIE+6 and f[3][0]<TIE
    return dict(heater=begin,pc='0xe408',at=40,space=-480,
                noTurn=rows[:4],turn=turned)


class Replay(w.Slice):
    waiting = False

    def write(self,a,v):
        if self.active and a==0x35:
            assert not v&4  # No firmware W1C to the B flag.
        super().write(a,v)

    def collision(self):
        # The timer has just advanced to the edge. All other candidates
        # are absent and no second peripheral event crosses either entry.
        t = self.timer
        assert self.pc==0x2c17a and self.flag(7) and not self.irq
        assert self.cy==t.now==TIE and self.get(0x6e)==7 and self.get(0x6f)==2
        assert self.match==40 and not self.get(0x36)&2
        assert not self.rx.pending and self.rx.next_event>TIE+6
        assert self.ready==p.ZERO-1120>TIE+6
        assert (t.prescale,t.phase,t.counter,t.ocr)==(64,0,193,[225,192])
        assert t.flags==4 and t.pending=={4:TIE}
        assert t.events=={1:[],2:[p.ZERO-1792],4:[TIE]}
        assert not any(t.coalesced.values())
        assert [t.next_flag(bit)-p.ZERO for bit in (1,2,4)]==[2752,832,15104]
        assert t.counter_at(TIE-1)==192 and t.counter_at(TIE+6)==193

    def choose(self):
        if self.cy==TIE:
            self.collision()
            if self.lag:
                # The vector wins here. Ordinary clear() is performed
                # at its own later tick during the masked entry.
                self.waiting = True
                return 22
            # This one decision cannot yet see the just-arrived B.
            # The flag stays set. Run the next foreground instruction.
            return None
        if not self.lag and self.cy==TIE+1:
            assert self.pc==0x2c17c and self.timer.pending=={4:TIE}
            n = super().choose()
            assert n==22
            return n
        return super().choose()

    def boundary(self,pc):
        if self.waiting:
            assert self.cy==TIE+5 and pc==22*4 and not self.flag(7)
            assert self.irq[-1][:3]==(22,w.BFLAG,0x2c17a)
            t = self.timer
            assert t.now==TIE and t.flags==4 and t.pending=={4:TIE}
            assert TIE<TIE+self.lag<=self.cy
            t.clear(4,TIE+self.lag,'vector')
            assert t.now==TIE+self.lag and t.counter==193 and not t.flags and not t.pending
            self.waiting = False
        if self.active and pc==0xe632:
            self.credits.append((self.get(0x208,4,True),self.get(0x20d)))
        if self.active and pc==p.g.BEGIN:
            assert self.cy==p.ZERO+6 and not self.irq
            self.heater = (self.context(),bytes(self.mem[:0x2000]),bytes(self.mem[self.sp+1:]),
                           self.ready,self.match,tuple(self.timer.ocr),self.timer.flags)
        return super().boundary(pc)

    def trial(self,level,b,lag,x,turn):
        select,ack = handoff(lag)
        self.lag,self.credits,self.heater = lag,[],None
        self.put(0x20d,128+level)
        self.put(0x208,b-3001,4)
        self.replay()
        assert self.credits==[(b,128+level),(b+3001,128+level)]
        assert self.heater and not self.waiting
        assert self.timer.events=={1:[],2:[p.ZERO-1792,p.ZERO+832],4:[TIE]}
        assert not any(self.timer.coalesced.values())
        assert not self.timer.pending and not self.timer.flags
        assert [q for q in self.timer.clears if q['bit']==4]==[
            dict(bit=4,firstPending=TIE,cycle=p.ZERO+ack,reason='vector')]
        old = [(n,t,d,a) for n,t,d,a in self.services if t<40]
        assert [(t,d,a) for n,t,d,a in old if n==22]==[(select,333,0x2c17a if lag else 0x2c17c)]
        assert [(t,d,a) for n,t,d,a in old if n==17]==[(-2932,1046,0x3ba3c)]
        assert [(t,d) for n,t,d,a in old if n==21]==[(-1727,231)]
        assert sorted((n,d) for n,t,d,a in old if n>=25)==[(25,82)]*5+[(26,74)]*5
        assert p.START+706+sum(d for n,t,d,a in old)==6
        assert (p.g.BEGIN,6) in self.trace and (0xe406,39) in self.trace
        assert (4*17,45) in self.trace and not any(pc==p.g.CLI for pc,_ in self.trace)
        assert [s for _,s,_ in self.sends[:6]]==[-2450,-1760,-1120,-480,160,800]
        assert self.get(0x88,2)==3000 and self.get(0x6f)==2 and self.get(0x6e)==7
        assert self.get(0x4cd)==7 and self.get(0x4fb)==14 and self.get(0x4f7)==7
        assert self.get(0x45e,4)==999 and self.get(0x46e,4,True)==-1
        assert self.get(0x20d)==w.c.emitted(level) and self.get(p.E,2)==0
        assert self.probes[:5]==[(0x31128,319),(0x31008,785),(0xe83c,963),
                                 (0x31128,446),(0x3121c,668+12*turn)]
        r = predict(x,turn)
        assert (17,40,r['reti']-40,0xe408) in self.services and (0xe408,r['reti']) in self.trace
        assert [(n,t,d,a) for n,t,d,a in self.services if 40<t<r['reti']]==[
            (25,205,82,0xe7a4),(26,288,74,0xe7a6),*r['services']]
        assert [t for pc,t,d in self.places(True)]==r['places']
        a,z = r['secondA'],682+12*turn
        assert [(axis,v,t-p.ZERO) for axis,v,t in self.edges]==[
            ('E0',1,-1612),('E0',0,-1581),('Z',1,z),('Z',0,z+84),
            ('E0',1,a+115),('E0',0,a+146)]
        assert [q['readComplete']-p.ZERO for q in self.rx.reads[5:7]]==[238,r['read']]
        assert not self.rx.dor and not self.rx.pending and not self.rx.dropped
        assert not self.rx.shift and not self.rx.pending_read
        assert [q['id'] for q in self.rx.reads]==list(range(8))
        assert not any(q['status'] for q in self.rx.reads)
        assert self.rx.frames[8]['complete']>self.cy and self.cy-p.ZERO>1800
        expected = p.packet.QUEUED+p.packet.pkt.PACKET[:3]
        assert self.get(0x627)==134 and self.get(0x626)==134+len(expected)
        assert self.mem[0x526+134:0x526+134+len(expected)]==expected
        return self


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
    # Retain the strict-model negative control unchanged.
    strict = w.Slice(img)
    strict.openings,strict.probes = [],[]
    strict.prepare_slice(target,device,rx,1,False,False,False,cost)
    assert strict.prefix(14,45015)['stop']==w.BFLAG
    counts,digest = [0]*6,sha256()
    for turn,defer,order,x in product((False,True),(False,True),(False,True),p.OFFSETS):
        start = Replay(img)
        start.openings,start.probes = [],[]
        start.prepare_slice(target,device,rx,x,order,turn,defer,cost)
        for level in w.LEVELS:
            lo,hi = w.window(level)
            extra = not (turn or defer or order) and x==1
            for b in ((lo,hi-1,hi) if extra else (hi-1,)):
                reference = None
                for lag in (range(6) if extra and b==hi-1 else (0,1)):
                    a = start.clone().trial(level,b,lag,x,turn)
                    if reference is None:
                        reference = a.heater
                    assert reference==a.heater
                    data = [level,b,lag,x,turn,defer,order,a.trace,a.services,a.sends,a.edges,
                            a.rx.reads,a.timer.clears,a.minsp]
                    digest.update(json.dumps(data,sort_keys=True,separators=(',',':')).encode())
                    digest.update(bytes(a.r)+bytes(a.mem))
                    counts[lag] += 1
    assert counts==[1230,1230,15,15,15,15]
    return dict(strictStop=w.BFLAG,visitsByLag=counts,continuous=sum(counts),trace=digest.hexdigest())


def check(root,*paths,jobs=4):
    proof = bounds()
    rows = p.pair.collect(root,*paths,jobs=jobs,evaluate=evaluate)
    assert len(rows)==len(p.pair.ORDER) and all(row==rows[0] for row in rows)
    first,pcs = rows[0]
    assert {0x3ba38,0x2c17a,0x2c17c,0xe408,0xec26,0x29f80,0xde98,0xda80,0x311e8}<=set(pcs)
    return dict(builds=list(p.pair.ORDER),proof=proof,distinctFetchedAddresses=len(pcs),perImage=first,
                conditional=True,prepared=True,continuousModifiedRun=True,firstGapOnly=True,
                runHistory=False,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
