"""X44. Follow the empty queue across the last waiting Z step at the N21 grant."""
from collections import Counter
from functools import lru_cache
from hashlib import sha256
from itertools import product
from pathlib import Path
import json
import runpy
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from joint import wait_suffix as fifo, wait_writers as source
p,w = fifo.p,fifo.h.w
LIMIT = source.sense.WAIT
FLAGS = (False,True)


def cut(steps,relax):
    """The first invocation waits, only the second emits."""
    if type(steps) is not int or steps not in (LIMIT+1,LIMIT+2):
        raise ValueError('Expected the two neighboring starting distances')
    if type(relax) is not int or relax not in range(71):
        raise ValueError('Expected a regular relaxation counter')
    idle = steps-1<=LIMIT
    return (25+bool(relax) if idle else 0),max(0,relax-idle)


def forecast(steps,relax,x,turn,defer,order):
    """Count from the original heater entry. The early RX when PL1 turns is unchanged."""
    if any(type(f) is not bool for f in (turn,defer,order)):
        raise ValueError('Expected three binary controls')
    read,_ = p.predicted(x,defer,order,turn)
    gain,left = cut(steps,relax)
    fifth = p.frames(x)[9][0]-p.ZERO
    read -= 0 if turn else gain
    return dict(read=read,loss=read>fifth or (read==fifth and order),left=left,
                duration=(1764 if turn else 1439)-gain,start=fifth,margin=fifth-read)


def bounds():
    if not __debug__:
        raise ValueError('Active assertions required')
    assert LIMIT==320 and p.OFFSETS==range(1,11)
    rows = {}
    for amount in (321,322):
        for relax in (0,1,70):
            cases = [forecast(amount,relax,*q) for q in product(p.OFFSETS,FLAGS,FLAGS,FLAGS)]
            rows[f'{amount}/{relax}'] = dict(losses=sum(r['loss'] for r in cases),
                latest=max(r['read'] for r in cases),minimum=min(r['margin'] for r in cases))
    assert rows['321/0']==dict(losses=0,latest=2088,minimum=19)
    assert rows['321/1']==rows['321/70']==dict(losses=0,latest=2087,minimum=20)
    assert all(rows[f'322/{v}']==dict(losses=22,latest=2113,minimum=-6) for v in (0,1,70))
    return rows


def setup(root,inputs):
    _,img,ins,irq,edge = inputs
    path = root/'tools/task0032/avr_peripherals.py'
    p.g.base.verify(path,p.g.wait_window.c.TIMER)
    device = runpy.run_path(str(path))['NormalTimer']
    rx = fifo.observer(p.g.receiver(root))
    @lru_cache(None)
    def cost(i,j):
        return edge(ins,irq['cost'],irq['target'],(i,),(j,))
    fg = p.Hotend(img)
    tr = fg.profile('first')
    target = fg.starts[0]-40
    assert target==5757 and target-706 in set(p.ack.eligible(img,tr)) and fg.callsizes==[(0,250)]
    def start(cls,x,turn,defer,order):
        a = cls(img)
        a.openings,a.probes = [],[]
        a.prepare_slice(target,device,rx,x,order,turn,defer,cost)
        assert a.get(0x168b,2)==a.get(0x168d)==a.get(p.E+2,2)==0
        assert a.get(0x168e)==a.get(0x168f)==1
        a.put(0x168e,0)
        a.put(0x168f,0)
        return a
    return start


def run(a,amount,relax,x,turn,defer,order):
    r = forecast(amount,relax,x,turn,defer,order)
    a.put(0x46a,-amount,4)
    a.put(p.E+4,relax)
    a.replay()
    assert a.get(0x168b,2)==a.get(0x168d,2)==a.get(0x168f)==0
    assert a.get(p.E,2)==a.get(p.E+2,2)==0 and a.get(p.E+4)==r['left']
    assert a.get(0x45e,4)==999 and a.get(0x46e,4,True)==-1 and a.get(0x46a,4,True)==-amount
    assert a.get(0x88,2)==3000 and a.get(0x6f)==2 and a.get(0x6e)==7
    assert (p.g.BEGIN,0) in a.trace and (p.g.CLI,40+r['duration']) in a.trace
    assert a.get(0x7ec)==250 and a.get(0x7ed)==0 and a.get(0x71)==2
    assert [(t,d,pc) for n,t,d,pc in a.services if n==17]==[
        (-2932,1040,0x3ba3c),(40,r['duration'],p.g.CLI)]
    assert [(t,d) for n,t,d,pc in a.services if n==22]==[(-1279,333)]
    assert [t for n,t,d,pc in a.services if n==21 and d==231][0]==-1733
    assert [q for q in a.trace if q[0]==0xecda]==[(0xecda,-2363),(0xecda,40+r['duration']-474)]
    assert [t for pc,t in a.trace if pc==0xebec]==([] if amount==322 else [1270 if turn else 945])
    assert (0xed04 in dict(a.trace))==(amount==321 and not relax)
    assert not any(pc==0xed0a for pc,t in a.trace)
    assert ((26,794,74,0xec26) in a.services)==(not turn)
    assert [q['readComplete']-p.ZERO for q in a.rx.reads[5:7]]==[238,r['read']]
    assert a.rx.snapshot[0]==p.ZERO+r['start']
    assert fifo.check_start(a.rx,original=True)==2+r['loss']
    assert a.rx.dor==r['loss'] and not a.rx.pending and not a.rx.pending_read and not a.rx.shift
    assert [q['id'] for q in a.rx.reads]==list(range(9-int(r['loss'])))
    assert not any(q['status'] for q in a.rx.reads) and a.cy<a.rx.frames[9]['complete']
    expect = p.packet.QUEUED+p.packet.pkt.PACKET[:4-int(r['loss'])]
    assert a.get(0x627)==134 and a.get(0x626)==134+len(expect)
    assert a.mem[0x526+134:0x526+134+len(expect)]==expect
    if amount==322:
        assert a.verify(x,order,turn)==r['loss']
    return r


def evaluate(root,inputs):
    start = setup(root,inputs)
    counts,losses,trace = Counter(),Counter(),sha256()
    for args in product(p.OFFSETS,FLAGS,FLAGS,FLAGS):
        base = start(w.Slice,*args)
        for amount,relax in product((321,322),(0,1,70)):
            a = base.clone()
            r = run(a,amount,relax,*args)
            k = f'{amount}/{relax}'
            counts[k] += 1
            losses[k] += r['loss']
            fifo.record(trace,a,[args,amount,relax,a.trace,a.services,a.edges,a.sends,a.rx.reads,a.rx.snapshot])
    table = bounds()
    assert counts=={k:80 for k in table} and dict(losses)=={k:v['losses'] for k,v in table.items()}
    return dict(cases=sum(counts.values()),groups=dict(counts),losses=dict(losses),trace=trace.hexdigest())


def check(root,*paths,jobs=4):
    rows = p.pair.collect(root,*paths,jobs=jobs,evaluate=evaluate)
    assert len(rows)==4 and all(r==rows[0] for r in rows)
    first,pcs = rows[0]
    assert {0xec26,0xe438,0xebec,0xed04,0xec08,0xecd6,0xecda}<=set(pcs)
    return dict(builds=list(p.pair.ORDER),distinctFetchedAddresses=len(pcs),perImage=first,
                bounds=bounds(),conditional=True,prepared=True,fifthStartObserved=True,
                fifthComplete=False,runHistory=False,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
