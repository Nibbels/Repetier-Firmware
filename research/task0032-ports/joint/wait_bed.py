"""X44. Check the same two waiting distances with an earlier bed duty present."""
from collections import Counter
from hashlib import sha256
from itertools import product
from pathlib import Path
import json
import sys
import struct
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from joint import wait_compare as grid, wait_hotonly as h, wait_align as align

c,p = grid.c,grid.p
BED = 91


class Dual(align.Follow):
    def setup(self,history):
        super().setup(history)
        # Restore the prepared bed values from wait_ack.Controller.
        self.put(0x71,6)
        self.put(0x4fe,3)
        self.put(0x7ed,BED)
        self.put(0x45c,0x7878,2)
        self.mem[0x358+10:0x358+14] = struct.pack('<f',60)
        assert self.get(0x9a,2)==7000


def latch(bed):
    if type(bed) is not int or not 1<=bed<=255:
        raise ValueError('Expected positive bed duty byte')
    return bed&254


def forecast(amount,relax,x,turn,defer,order,bed=BED):
    base = c.forecast(amount,relax,x,turn,defer,order)
    read = base['read']+(0 if turn else 381-368)
    if latch(bed)==12 and not turn:
        # Interrupt at 0xe432. Two instructions are now available
        # before the CLI. Pulse, then RX, regardless of SREG delay.
        read = 40+base['duration']+2+231+1+33
    margin = base['start']-read
    return dict(base,read=read,margin=margin,loss=margin<0 or (margin==0 and order))


def cases(args):
    """Both signs on the original phase. Positive E on the remaining band."""
    for amount,relax,sign in product((321,322),(0,1,70),(-1,1)):
        yield BED,amount,relax,184,sign
    if not args[1]:
        for code,amount in product(range(185,201),(321,322)):
            yield BED,amount,0,code,1
    for amount in (321,322):
        if args!=(1,False,True,False):
            yield 12,amount,0,184,-1
    if args==(1,False,True,False):
        for bed,amount in product(range(1,256),(321,322)):
            if bed!=BED:
                yield bed,amount,0,184,-1


def trial(a,args,spec,take):
    x,turn,defer,order = args
    bed,amount,relax,code,sign = spec
    expect = forecast(amount,relax,*args,bed)
    edge = latch(bed)==12
    assert a.get(0x9a,2)==7000 and a.get(0x7ec)==91 and a.get(0x7ed)==BED and a.get(0x45c,2)==0x7878
    assert a.get(0x71)==6 and a.get(0x4fe)==3
    a.put(0x4f8,90)
    a.put(0x4f9,latch(bed))
    for port,mask,on in ((0x25,16,True),(0x2e,4,latch(bed)>=12)):
        a.put(port-1,a.get(port-1)|mask)
        for register in (port-2,port):
            a.put(register,a.get(register)|mask if on else a.get(register)&~mask)
    a.put(0x7ed,bed)
    a.put(0x46a,-amount,4)
    a.put(p.E+4,relax)
    a.put(p.E,2*sign,2)
    a.put(p.E+13,sign)
    a.put(0x22,0x44 if sign>0 else 4)
    a.firstFlag = grid.flag(code)
    a.ties,a.take = {},take
    assert a.timer.now==0 and not a.timer.pending and not a.timer.flags
    a.timer = type(a.timer)(8,64,0,213-p.ZERO//64,(code,192))
    a.put(0x47,code)
    a.replay()
    if a.rx.snapshot is None:
        assert edge and turn and len(a.rx.reads)==8
        a.continuing = True
        a.replay()
    assert a.get(0x25)&16 and bool(a.get(0x2e)&4)==(latch(bed)>12)
    assert not a.continuing and not a.waiting and not any(a.timer.coalesced.values())
    assert a.get(0x168b,2)==a.get(0x168f)==a.get(p.E,2)==a.get(p.E+2,2)==0
    assert a.get(p.E+4)==expect['left'] and a.get(p.E+13,1,True)==sign
    assert a.get(0x45e,4)==999 and a.get(0x46e,4,True)==-1 and a.get(0x88,2)==3000
    assert a.get(0x71)==6 and a.get(0x4fe)==3 and a.get(0x9a,2)==7000
    assert a.get(0x7ec)==250 and a.get(0x7ed)==bed
    assert (p.g.BEGIN,3*edge) in a.trace and (0xdbfc in dict(a.trace))
    assert [(t,d,pc) for n,t,d,pc in a.services if n==17]==[
        (-2932,1040,0x3ba3c),(40,expect['duration'],0xe432 if edge else p.g.CLI)]
    assert [d for n,t,d,pc in a.services if n==22]==[333+3*edge]
    assert ((26,794,74,0xec26) in a.services)==(not turn)
    assert (0xebec in dict(a.trace))==(amount==321)
    assert a.get(0x4cd)==7 and a.get(0x4fb)==14 and a.get(0x4f7)==7
    first,second = [t for n,t,d,pc in a.services if n==21 and d==231]
    assert a.timer.events=={1:[],2:[p.ZERO+a.firstFlag,p.ZERO+grid.following(first)],4:[p.ZERO-1280]}
    assert [(v,t-p.ZERO) for axis,v,t in a.edges if axis=='E0']==[
        (v,start+k) for start in (first,second) for v,k in ((1,115),(0,146))]
    assert [q['readComplete']-p.ZERO for q in a.rx.reads[5:7]]==[238,expect['read']]
    if not turn:
        assert second==40+expect['duration']+(2 if edge else 379+2*defer)
    lost = expect['loss']
    assert a.rx.dor==lost and bool(a.rx.dropped)==lost
    early = edge and turn
    assert c.fifo.check_start(a.rx,original=not early)==(1 if early else 2+lost)
    assert not a.rx.pending and not a.rx.shift and not a.rx.pending_read
    assert a.cy<a.rx.frames[9]['complete'] and not any(q['status'] for q in a.rx.reads)
    assert [q['id'] for q in a.rx.reads]==list(range(9-int(lost)))
    expected = p.packet.QUEUED+p.packet.pkt.PACKET[:4-int(lost)]
    assert a.get(0x627)==134 and a.get(0x626)==134+len(expected)
    assert a.mem[0x526+134:0x526+134+len(expected)]==expected
    return lost


def evaluate(root,inputs):
    begin = c.setup(root,inputs)
    counts,loss,trace = Counter(),Counter(),sha256()
    for args in product(p.OFFSETS,c.FLAGS,c.FLAGS,c.FLAGS):
        base = begin(Dual,*args)
        for spec in cases(args):
            bed,amount,relax,code,sign = spec
            group = 'edge' if latch(bed)==12 else 'duty' if bed!=BED else 'band' if code!=184 else 'base'
            k = f'{group}/{amount}'
            pending,seen = [0],set()
            while pending:
                take = pending.pop()
                a = base.clone()
                lost = trial(a,args,spec,take)
                path = tuple((b,bool(b&take)) for b in a.ties)
                assert path not in seen
                seen.add(path)
                for b in reversed(a.ties):
                    if b&take:
                        break
                    pending.append(take|b)
                counts[k] += 1
                loss[k] += lost
                c.fifo.record(trace,a,[args,spec,take,a.trace,a.services,a.edges,a.sends,a.rx.reads,a.rx.snapshot])
            assert len(seen)==grid.leaves(code)
    assert counts=={f'{k}/{d}':n for d in (321,322) for k,n in [('base',480),('duty',252),('edge',81),('band',1120)]}
    assert [loss[k+'/322'] for k in ('base','duty','band')]==[240,252,1120] and loss['edge/322']==0
    assert all(not loss[k] for k in counts if k.endswith('321'))
    return dict(cases=sum(counts.values()),groups=dict(counts),lost=dict(loss),trace=trace.hexdigest())


def check(root,*paths,jobs=4):
    assert h.envelope(74,586,381)['first']==1307
    rows = p.pair.collect(root,*paths,jobs=jobs,evaluate=evaluate)
    assert len(rows)==4 and all(r==rows[0] for r in rows)
    first,pcs = rows[0]
    assert {0xec26,0xe438,0xdbfc,0xebec,0xecd6,0xecda}<=set(pcs)
    return dict(builds=list(p.pair.ORDER),distinctFetchedAddresses=len(pcs),perImage=first,
                conditional=True,prepared=True,fifthStartObserved=True,fifthComplete=False,
                simultaneousOrderProved=False,runHistory=False,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
