"""X44. Include Timer3 synchronization at all six N17 foreground sites."""
from functools import partial
from hashlib import sha256
from itertools import product
from pathlib import Path
import json
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_fresh as f, grant_sensor as sensor, grant_clock as grant

d,a = f.d,f.a
PIN = 'ab52c7518b09f14e6971b2bb2459fc4a3ca9986a95beef66b91e047b9f757797'
GATE = (0xe436,0xe438)
CAPS = (145,156,162,231)


def openings(pc,recent):
    if pc not in d.BED or type(recent) is not bool:
        raise ValueError('Bad site or class')
    row = sensor.ticket.cap(pc)
    if recent and pc in GATE:
        cli = tuple(516+2*i for i in range(7))
        row = (1,)+tuple(x+1 for x in cli[:-1]) if pc==grant.PRE else cli
    return row[:4]


def gap(tail,points,tx,price):
    """Stop when RX3 is selected. B/O and Timer1 cannot preempt RX."""
    row = f.bound(tail,points,tx,price)
    last = row['ends'][-1]
    row['select'] = last-82
    row['covered'] = (row['select']<f.QUIET and last<3*640 and
                      all(r<(i+2)*640 for i,r in enumerate(row['reads'])))
    return row


class Compare(a.hand.Cpu):
    def boundary(self,pc):
        if pc==84:
            self.cy = 5
        return super().boundary(pc)


def compare(img,interval,wait,direction,cost):
    c = Compare(img,q=0,direction=direction,armed=True)
    c.put(a.hand.E+4,70,1)
    c.put(a.hand.E+5,interval,4)
    c.put(a.hand.E+9,wait,4)
    c.vector(21)
    assert c.trace[0][:2]==(84,5) and c.trace[-1][0]==a.hand.RETURN
    for (p,t,_),(q,u,_) in zip(c.trace,c.trace[1:]):
        if q==a.hand.RETURN:
            assert img.code[p][1]=='reti' and u==t+5
        else:
            assert u-t==cost(p,q)
    assert c.state()==(0,0,70,0,direction,0,7 if wait else 5) and not c.edges
    if wait:
        assert c.get(0x47)-c.get(0x46)==wait+1 and c.cy==156
        # The comparison itself costs no extra time here. The next match,
        # even starting just before the first tick, is outside the horizon.
        assert wait*64>f.QUIET
    else:
        assert c.cy==145
    return c.cy


def evaluate(root,values):
    _,img,ins,irq,edge = values
    cost = lambda p,q:edge(ins,irq['cost'],irq['target'],(p,),(q,))
    checked = {}
    for i,direction in product(range(36,41),(-1,0,1)):
        for w in (0,*range(i,41)):
            t = compare(img,i,w,direction,cost)
            checked[t] = checked.get(t,0)+1
    assert checked=={145:15,156:45}
    # Count the actual references made in the two path analyses as well.
    class Code(dict):
        def __getitem__(self,key):
            img.code[key]
            return super().__getitem__(key)
    code = Code({pc:(n,op,', '.join(args)+' ; '+comment)
                 for pc,(n,op,args,comment) in img.code.items()})
    bounds = grant.linked(code,irq)
    sample = sensor.linked(code,irq)
    assert bounds==[392,501,516] and sample['single'][0]==[167,296,311]
    assert [sensor.ticket.cap(k)[0] for k in (0x1f414,0xe438)]==[311,537]
    return dict(compare=checked,grant=bounds,sample=sample)


def sweep(row,timer,recent,tx,price):
    others = direct = checked = 0
    rest = []
    attempts = []
    for (timerpc,pc),n in row.items():
        if pc not in d.BED:
            continue
        if timerpc not in timer:
            others+=1
        elif timerpc in f.EARLY:
            direct+=1
            assert timer[timerpc]+tx+231+82<640
        else:
            assert timerpc in f.LATE
            checked+=1
            test = gap(timer[timerpc],openings(pc,recent),tx,price)
            attempts.append(test)
            if not test['covered']:
                rest.append([hex(timerpc),hex(pc),n])
    assert (others,direct,checked)==(23,14 if tx==84 else 13,9)
    assert all(t['select']<1532 and t['ends'][-1]<1920 for t in attempts)
    assert all(int(b,16) in GATE for _,b,_ in rest)
    return dict(split=[others,direct,checked],rest=rest,first=max(t['reads'][0] for t in attempts),
                third=max(t['select'] for t in attempts),last=max(t['ends'][-1] for t in attempts))


def check(root,progress,dispatch,fresh,*paths,jobs=4):
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    report,parent = f.inputs(Path(progress).read_bytes(),Path(dispatch).read_bytes())
    raw = Path(fresh).read_bytes()
    if sha256(raw).hexdigest()!=PIN:
        raise ValueError('Different first activation')
    source = json.loads(raw)
    assert d.p.sources(Path(root).resolve())==parent['source']==source['source']
    assert source['dispatch']==f.DISPATCH
    timer = {int(k):v for k,v in source['perImage']['timer'].items()}
    assert max(timer[a] for a in f.LATE)==485
    rows = d.pair.collect(root,*paths,jobs=jobs,evaluate=evaluate)
    assert len(rows)==4 and all(v==rows[0] for v in rows)
    per,pcs = rows[0]
    groups = {}
    for m in report['models']:
        which,tx,floor = m['model']
        if floor!=1:
            continue
        data = d.pairs(m['regular'])
        groups[which+str(tx)] = {n:sweep(data,timer,which=='recent',tx,n) for n in CAPS}
    clocks = f.deadline(15270+512)
    assert clocks['top']==47005 and f.deadline(15270+845)['reserve']==0
    return dict(source=source['source'],builds=parent['builds'],activation=PIN,perImage=per,
                distinctFetchedAddresses=len(pcs),groups=groups,deadline=clocks,prepared=True,
                conditional=True,firstGapOnly=True,unconditionalPairReduction=0,
                runHistory=False,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
