"""X44. Empty queue and an E pulse at an actual grant on either powered channel."""
from collections import Counter
from functools import lru_cache
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import runpy
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from joint import wait_bed as bed, wait_phaselevel as level, wait_overlap as wire, wait_suffix as fifo

p,g = level.p,wire.g
GAPS = (61,74,78,84)
FLAGS = (False,True)
REP = (-16,-15,15,16)  # signed Z remainder AFTER the pulse
COST = (381,392)
DATA = b'N234'


def predict(ch,rest,tx,relax=0,defer=True,later=False):
    """Time at the second TX, measured from entry to the heater. Read time from TX."""
    if (any(type(v) is not int for v in (ch,rest,tx,relax)) or ch not in (0,1)
            or not 1<=abs(rest)<=320 or tx not in GAPS or relax not in range(71)
            or type(defer) is not bool or type(later) is not bool or later and tx!=74):
        raise ValueError('Expected a powered heater, idle remainder and tested TX/COMPA order')
    # The braking test occurs once before and once after the physical step.
    own = 598+12*(rest>0)+7*(abs(rest)+1<16)
    prior,shift = g.wait_train.plan('idle',tx,63,own={'idle':own})
    at = 40+shift+640
    tail = 586-6*(rest>0)+7*(abs(rest)<16)-int(bool(relax))
    grant = COST[ch]-2*(not defer)
    opening = tx+tail+grant
    first = opening+33+233*(not later)
    return dict(prior=prior,at=at,tail=tail,grant=grant,first=first,
                strictFrom=max(1,first-1279),modelFrom=max(1,first-1311))


def cases():
    for rest,tx,order in product(REP,GAPS,FLAGS):
        for x in range(1,tx+1):
            yield 'phase',rest,tx,x,order,0,True,False
    for rest in range(-320,321):
        if rest and rest not in REP:
            yield 'distance',rest,74,1,True,0,True,False
    for relax,order in product(range(1,71),FLAGS):
        yield 'counter',-15,74,1,order,relax,True,False
    for x,order in product(range(1,75),FLAGS):
        yield 'out',-15,74,x,order,0,False,False
        yield 'later',-15,74,x,order,0,True,True


class Powered(level.Slice):
    channels = 2
    setup = p.ack.Controller.setup

    def boundary(self,pc):
        if not self.active:
            if pc==g.BEGIN and len(self.callsizes)==self.ch+1:
                raise p.Start
            return p.ack.Controller.boundary(self,pc)
        return super().boundary(pc)

    def read(self,a):
        # Keep the controller's clocks running across the new local time origin.
        if self.active and a in (0x94,0x124):
            self.put(a,2000+(self.origin+self.cy-p.ZERO)//256,2)
            if self.trace[-1][0]==0xe4d4:
                assert a==0x94 and self.renew is None
                self.renew = self.get(a,2)
            return p.Raw.read(self,a)
        return super().read(a)

    def prepare(self,ch,cost):
        self.ch = ch
        try:
            self.profile('first')
        except p.Start:
            pass
        assert self.pc==g.BEGIN and self.flag(7) and self.get(0x88c+ch)==31
        assert self.callsizes==[(0,255),(1,208)][:ch+1] and self.renew is None
        assert self.get(0x71)==6 and self.get(0x4fe)==3 and self.get(0x9a,2)==7000
        self.origin,self.cy = self.cy,p.ZERO
        self.other = self.get(0x9a-2*ch,2)
        self.trace,self.irq,self.services,self.sends,self.edges = [],[],[],[],[]
        self.active,self.cost,self.match = True,cost,40
        self.openings,self.probes = [],[]
        for pin in (0x23,0x100,0x103,0x109,0x32):
            self.put(pin,255)
        # One forward step, no lead, inactive queue and initially reset Z level.
        for a,v in ((0x21,0x54),(0x22,0x44),(0x107,1),(0x108,1),(0x30,8),
                    (0x10a,2),(0x10b,0),(0x6e,7),(0x48,0),(0x6f,2),
                    (0x672,12),(0x673,12),(0x78b,1),(p.E+13,1),(p.E+15,1),
                    (0x487,1),(0x488,1),(0x20d,15)):
            self.put(a,v)
        for a,v in ((p.E,1),(0x88,3000),(0x484,320),(0x482,1664)):
            self.put(a,v,2)
        for a,v in ((p.E+5,36),(0x45e,1000),(0x462,1000),(0x47e,256000),
                    (0x46e,0),(0x208,48016)):
            self.put(a,v,4)
        assert self.get(0x168b,2)==self.get(0x168f)==self.get(p.E+2,2)==0
        assert self.get(0x7ec)==(255 if ch else 91) and self.get(0x7ed)==91

    def visit(self,timer,rx,rest,tx,x,order,relax,defer,later):
        row = predict(self.ch,rest,tx,relax,defer,later)
        at,prior,tail = (row[k] for k in ('at','prior','tail'))
        self.defer = defer
        sign = 1 if rest>0 else -1
        self.put(0x46a,rest+sign,4)
        self.put(p.E+4,relax)
        code = 240 if later else 225
        self.put(0x47,code)
        self.timer = timer(8,64,0,213-p.ZERO//64,(code,0))
        self.uart(tx,63)
        self.ready = p.ZERO+at-640
        start = p.ZERO+at
        self.rx = rx([(t-608,t,b) for i,b in enumerate(DATA)
                      for t in (start+x+640*i,)],peripheral_first=order)
        self.replay()
        assert self.openings==list(zip(level.FIVE,range(at-4,at+1)))
        assert self.sends==[(247,at,g.wait_train.PREFIX[tx][1])]+(
            [] if tx==61 else [(at+42,at+640,p.tx.DATA[tx][0])])
        assert self.services[:3]==[(26,205,prior,0xe7a4),(26,at,tx,0xec26),
                                   (17,40,at+tx+tail-40,g.CLI)]
        assert self.get(0x168b,2)==self.get(0x168f)==self.get(p.E,2)==self.get(p.E+2,2)==0
        assert self.get(0x88,2)==3000 and self.get(p.E+4)==max(0,relax-1)
        assert self.get(0x45e,4)==1000+sign and self.get(0x46e,4,True)==sign
        assert self.get(0x46a,4,True)==rest+sign and self.get(0x20d)==14+128*(rest<0)
        assert self.get(0x208,4,True)+at-40==89 and at-40<=1523
        assert (g.CLI,at+tx+tail) in self.trace and (0xec26,at+tx) in self.trace
        assert 0xebec in dict(self.trace) and 0xed0a not in dict(self.trace)
        assert self.get(0x71)==6 and self.get(0x4fe)==3 and self.get(0x88c+self.ch)==5
        assert self.get(0x98+2*self.ch,2)==self.renew+12500 and self.get(0x9a-2*self.ch,2)==self.other
        assert self.get(0x7ec)==255 and self.get(0x7ed)==(208 if self.ch else 91)
        first = at+tx+tail+row['grant']
        assert self.services[3]==(25 if later else 21,first,82 if later else 231,
                                  g.GAP if defer else 0xe456)
        pulse = first+84*later
        assert [t for n,t,d,pc in self.services if n==21 and d==231]==[pulse]
        assert self.edges==[('Z',1,start-115),('Z',0,start-31),
                            ('E0',1,p.ZERO+pulse+115),('E0',0,p.ZERO+pulse+146)]
        assert self.timer.events=={1:[],2:[p.ZERO+(1792 if later else 832)],4:[]}
        assert not self.timer.flags and not any(self.timer.coalesced.values())
        assert g.clocks(timer,at,self.cy-start)==tuple(self.timer.due(bit)-start for bit in (1,4))
        assert not self.rx.pending and not self.rx.pending_read and self.rx.shift is None
        r = self.rx
        assert r.frames[3]['start']<=self.cy<r.frames[3]['complete'] and r.max_fifo==2
        assert r.dor==bool(r.dropped) and not any(q['status'] for q in r.reads)
        assert r.dropped==([(start+x+1312,2)] if r.dor else [])
        n = 3-int(r.dor)
        assert [q['id'] for q in r.reads]==list(range(n))
        stride = 68 if tx==78 else 84
        reads = [row['first']+stride*i+233*(later and i>0) for i in range(n)]
        assert [q['readComplete']-start for q in r.reads]==reads
        assert self.cy-start==reads[-1]+stride-35 and reads[-1]-33<=1470
        assert self.get(p.tx.FLAGS)==128*(tx==78) and self.get(0x627)==0
        size = 0 if tx==78 else n
        assert self.get(0x626)==size and self.mem[0x526:0x526+size]==DATA[:size]
        kind = 'dropped' if r.dor else 'strict' if reads[0]<x+1280 else 'retained'
        assert kind==wire.classify(row['first'],x,order)
        return kind


def edge_control(root,inputs):
    """Previous Timer1 and falling PWM edges at fixed OCR0A, as a separate timeline."""
    begin = bed.c.setup(root,inputs)
    counts,reads,digest = Counter(),[],sha256()
    for x,defer,order in product(p.OFFSETS,FLAGS,FLAGS):
        base = begin(bed.Dual,x,False,defer,order)
        for stage,fire,hot,plate,relax in product((10,14),FLAGS,(12,91),(12,91),(0,1,70)):
            # Use two projected ages. At one step closer the braking level rises.
            delta = stage-15-fire
            state,age = bed.align.inputs_for(stage,dict(bed.align.PHASES)[stage])
            falls = (hot==12)+(plate==12)
            shift = -5-int(bool(relax))+3*falls
            for take in ((0,) if relax else (0,4)):
                a = base.clone()
                a.firstFlag,a.ties,a.take = bed.grid.flag(184),{},take
                for port,mask in ((0x25,16),(0x2e,4)):
                    for register in (port-2,port-1,port):
                        a.put(register,a.get(register)|mask)
                for i,v in enumerate((hot,plate)):
                    a.put(0x7ec+i,v)
                    a.put(0x4f8+i,bed.latch(v))
                a.put(0x20d,state)
                a.put(0x208,age,4)
                a.put(0x46a,delta,4)
                a.put(p.E+4,relax)
                a.put(p.E,2,2)
                a.put(p.E+13,1)
                a.put(0x22,0x44)
                a.replay()
                if not a.rx.snapshot:
                    a.continuing = True
                    a.replay()
                assert set(a.ties)==(set() if relax else {4}) and not a.waiting
                assert (g.BEGIN,shift) in a.trace
                assert [d for n,t,d,pc in a.services if n==22]==[333+3*falls]
                assert bool(a.get(0x25)&16)==(hot!=12) and bool(a.get(0x2e)&4)==(plate!=12)
                assert a.get(0x7ec)==250 and a.get(0x7ed)==plate and a.get(0x71)==6
                first,second = [(t,d,pc) for n,t,d,pc in a.services if n==17]
                assert first==(-2932,1035-bool(relax),0x3ba3c)
                if falls==2:
                    assert second[::2]==(40,g.CLI if relax else 0xe436)
                else:
                    assert (g.CLI,shift+40) in a.trace
                    assert second[::2]==(shift+419+2*defer,g.GAP if defer else 0xe456)
                assert sum(pc==0xebec for pc,t in a.trace)==2
                assert not any(n==26 and pc==0xec26 for n,t,d,pc in a.services)
                assert a.get(0x88,2)==3000 and a.get(0x46e,4,True)==-fire and a.get(0x20d)==state-fire
                assert a.get(p.E,2)==0 and a.get(p.E+4)==max(0,relax-2)
                assert [v for axis,v,t in a.edges if axis=='Z']==[1,0]*fire
                assert [v for axis,v,t in a.edges if axis=='E0']==[1,0,1,0]
                t,pre,post = a.rx.snapshot
                assert t==a.rx.frames[9]['start'] and pre==post and a.cy<a.rx.frames[9]['complete']
                assert not a.rx.pending and not a.rx.dropped and not a.rx.dor and not a.rx.shift
                assert [q['id'] for q in a.rx.reads]==list(range(9))
                assert not any(q['status'] for q in a.rx.reads)
                expected = p.packet.QUEUED+p.packet.pkt.PACKET[:4]
                assert a.get(0x627)==134 and a.get(0x626)==134+len(expected)
                assert a.mem[0x526+134:0x526+134+len(expected)]==expected
                counts[hex(second[2])] += 1
                reads.append(a.rx.reads[6]['readComplete']-p.ZERO)
                spec = [x,defer,order,stage,fire,hot,plate,relax,take]
                fifo.record(digest,a,[spec,a.trace,a.services,a.edges,a.sends,a.rx.reads,a.rx.snapshot])
    assert counts=={'0xe414':960,'0xe456':960,'0xe436':320,'0xe438':320}
    return dict(cases=sum(counts.values()),timer1=dict(counts),read2=[min(reads),max(reads)],
                fifthStartObserved=True,trace=digest.hexdigest())


def evaluate(root,inputs):
    control = edge_control(root,inputs)
    _,img,ins,irq,edge = inputs
    path = root/'tools/task0032/avr_peripherals.py'
    g.base.verify(path,g.wait_window.c.TIMER)
    timer = runpy.run_path(str(path))['NormalTimer']
    rx = g.receiver(root)
    @lru_cache(None)
    def cost(i,j):
        return edge(ins,irq['cost'],irq['target'],(i,),(j,))
    digest,counts,rows = sha256(),Counter(),{}
    for ch in (0,1):
        base = Powered(img)
        base.prepare(ch,cost)
        for group,*args in cases():
            a = base.clone()
            kind = a.visit(timer,rx,*args)
            rest,tx,x,order,relax,defer,later = args
            key = f'{ch}/{group}'
            if group=='phase':
                key += f'/{rest}/{tx}/{int(order)}'
            counts[group] += 1
            rows.setdefault(key,Counter())[kind] += 1
            fifo.record(digest,a,[ch,args,a.trace,a.services,a.edges,a.sends,a.rx.reads,a.rx.dropped])
    assert counts==dict(phase=4752,distance=1272,counter=280,out=296,later=296)
    assert all(rows[f'{ch}/later']=={'strict':148} for ch in (0,1))
    assert [rows[f'{ch}/phase/-15/74/{order}']['dropped']
            for ch,order in product((0,1),(0,1))]==[1,2,12,13]
    return dict(main=dict(cases=sum(counts.values()),groups=dict(counts),outcomes=rows,
                          trace=digest.hexdigest()),control=control)


def check(root,*paths,jobs=4):
    chain = g.wait_window.g.f.chain
    assert chain.COMMON.bit_count()==10196
    assert all(not chain.COMMON&chain.phase.visible(tag,1531) for tag in (2,4))
    assert tuple(g.base.GAPS)==GAPS
    rows = p.pair.collect(root,*paths,jobs=jobs,evaluate=evaluate)
    assert len(rows)==4 and all(r==rows[0] for r in rows)
    first,pcs = rows[0]
    assert {g.BEGIN,0xec26,g.CLI,0xdbfc,0xebec,0xecda,0x29f80,0xda80}<=set(pcs)
    return dict(builds=list(p.pair.ORDER),distinctFetchedAddresses=len(pcs),perImage=first,
                conditional=True,prepared=True,firstGapOnly=True,fourthStartObserved=True,
                simultaneousOrderProved=False,runHistory=False,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
