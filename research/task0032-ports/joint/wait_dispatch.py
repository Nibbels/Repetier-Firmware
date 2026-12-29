"""X44. Intersect the checked interrupt table with the actual N17 foreground."""
from functools import lru_cache, partial
from itertools import product
from pathlib import Path
import json
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import accept, wait_preheat as p, wait_directrx as directrx

ack,g,pair = p.ack,p.ack.g,p.pair
QUEUE,ACTIVE,COUNT,STORE = 0xc63,0x168b,0x168f,0x17076
PLANNER = (0x22b14,0x22b16)
SENSOR = (0x1f412,0x1f414)
GRANT = (0xe432,0xe436,0xe438)
HOT = SENSOR+GRANT
BED = SENSOR+(0xe432,0xe434,0xe436,0xe438)
AFTER = HOT+BED


def pairs(row):
    rows = row['timerBounds']['byPair']
    data = {(int(a,16),int(b,16)):v for a,b,v,_ in rows}
    assert len(data)==len(rows) and all(0<v<=10196 for v in data.values())
    assert row['open']==[len(data),sum(data.values())]
    return data


def sites(report):
    return {b for model in report['models'] for name in ('regular','conditionalZ15')
            for _,b in pairs(model[name])}


class Loop(p.Watch):
    """Continue through both actual grants, observing every candidate PC."""
    def until(self,pc,end):
        assert pc==p.ENTRY and end==ack.START
        self.retry,self.next = True,self.phase
        self.sent,self.shot = bytearray(),{}
        self.rows,self.grants,self.lengths,self.pubs = [],[],[],[]
        return p.Probe.until(self,pc,g.GAP)

    def boundary(self,pc):
        if not self.active:
            return super().boundary(pc)
        self.end = -1  # stop at GAP only after the final controller
        if super().boundary(pc):
            return True
        self.visited = self.trace
        if pc in self.candidates:
            assert self.flag(7)
            self.rows.append((pc,*self.snapshot()[1:],self.get(COUNT)))
        if pc==ack.PID_CALL:
            assert self.r[24]==len(self.grants) and self.r[22]>0
            self.renew = None
        if pc==g.CLI:
            assert self.get(0x88c+len(self.grants))==31
            self.grants.append(self.cy)
        if pc==g.GAP:
            assert self.renew is not None and self.flag(7)
            self.lengths.append(self.cy-self.grants[-1])
            if len(self.lengths)==1+self.dual:
                self.end = pc
                raise p.Stop

    def write(self,a,v):
        if self.active and a==COUNT:
            assert self.trace[-1][0]==STORE and not self.get(COUNT)
            self.slot = bytes(self.mem[QUEUE:QUEUE+65])
        if self.active and a in (COUNT,0x66a):
            self.pubs.append((self.trace[-1][0],a,v,self.cy))
        if self.active and a==0x38:
            v = self.get(a)&~v
        return super().write(a,v)


def foreground(tr,cost):
    """Strip only entire TX services. Reprice the uninterrupted foreground."""
    time,inside = 0,False
    out = []
    for pc,t,on in tr:
        if pc==4*26:
            assert not inside
            inside = True
        if inside:
            if pc==0x29f30:
                inside = False
            continue
        if out:
            time += cost(out[-1][0],pc)
        out.append((pc,time,on))
    assert not inside
    return out


def competitors(own,writes,extra=3200):
    """Allow extra Timer1 work, keeping the count and required first opening."""
    if type(extra) is not int or extra<0 or type(own) is not int or own<0:
        raise ValueError('Bad surplus or duration')
    return directrx.direct(own+extra,writes)


def pressure(img,trace):
    """From the last return out of armTransmit through entry to the bed grant."""
    start = max(i for i,row in enumerate(trace) if row[0]==0x2a0cc)
    stop = max(i for i,row in enumerate(trace) if row[0]==g.BEGIN)
    elapsed = trace[stop][1]-trace[start][1]
    points = [t-trace[start][1] for t in ack.eligible(img,trace[start:stop]) if t-trace[start][1]>640]
    missing = ack.missed(points,19,608)
    calls = [p.column.bound(elapsed,n,'mixed')[1] for n in range(20)]
    through = next(n for n,v in enumerate(missing) if v<=calls[n])-1
    larger = [competitors(elapsed,n) for n in range(20)]
    assert through==18 and len(points)==8007 and elapsed==13536
    assert min(missing[i]-larger[i][2] for i in range(19))==35
    assert missing[19]<=larger[19][2]
    return dict(own=elapsed,points=len(points),miss18=missing[18],calls18=calls[18],
                extra=3200,mixedExtra18=larger[18],mixedExtra19=larger[19],
                through=through,miss19=missing[19],calls19=calls[19])


def run(img,cost,candidates,phase,lag,dual):
    c = Loop(img)
    c.candidates = candidates
    tr = c.stream(phase,lag,dual)
    p.reprice(c,tr,cost)
    assert c.lengths==([381,392] if dual else [368])
    assert c.shot[p.ACCEPT][1:4]==(14,14,0x98)
    assert c.get(COUNT)==1 and not c.get(ACTIVE,2)
    assert [r[:3] for r in c.pubs]==[(p.HEAD-4,0x66a,14),(STORE,COUNT,1)]+(
        [(0x2a09e,0x66a,i) for i in range(15,33)] if lag==2000 else [])
    assert [r[0] for r in c.rows]==list(PLANNER+HOT+BED*dual),c.rows
    assert [r[-1] for r in c.rows]==[0,0]+[1]*len(HOT+BED*dual)
    assert all(r[1:4]==(14,14,0x98) for r in c.rows[:2])
    expected = p.A16+p.A17+(p.BUSY if lag==2000 else b'')
    assert bytes(c.mem[p.TX:p.TX+len(expected)])==expected
    assert bytes(c.sent)==expected[:len(c.sent)]
    after = c.pubs[1][-1]
    charges = [(t,b+5-t) for t,b in zip(c.starts,(u for pc,u,f in tr if pc==0x29f30),strict=True)]
    assert all(k in (61,74) for _,k in charges)
    def own(t):
        return t-after-sum(k for u,k in charges if after<=u<t)
    row = dict(through=[own(t) for t in c.grants],published=own(c.pubs[-1][-1]),
               sites=[[pc,h-l,b==0xb8,d if b==0xb8 else None] for pc,l,h,b,d,n in c.rows])
    assert all(b in (0x98,0xb8) for _,l,h,b,d,n in c.rows)
    assert c.slot==bytes(c.mem[QUEUE:QUEUE+65])
    fg = foreground(tr,cost)
    assert fg[-1][1]==tr[-1][1]-sum(k for t,k in charges)
    if lag==2000 and dual:
        row['bed'] = pressure(img,fg)
    return row,c.slot


def evaluate(root,inputs,candidates):
    _,img,ins,irq,edge = inputs
    @lru_cache(None)
    def cost(u,v):
        return edge(ins,irq['cost'],irq['target'],(u,),(v,))
    assert img.code[STORE][:3]==(4,'sts',('0x168F','r25'))
    assert img.code[0x2a0cc][1]=='ret'
    rows,slots = {},set()
    for lag,dual in product((1999,2000),(False,True)):
        group = []
        for phase in (1,320,640):
            row,slot = run(img,cost,candidates,phase,lag,dual)
            group.append(row)
            slots.add(slot)
        assert all(v==group[0] for v in group)
        rows[str(lag)+'/'+str(int(dual))] = group[0]
    slot, = slots
    return dict(rows=rows,slot=slot.hex())


def count(data,group):
    numbers = [n for (a,b),n in data.items() if b in group]
    return [len(numbers),sum(numbers)]


def project(report,active):
    groups = []
    for model in report['models']:
        for name in ('regular','conditionalZ15'):
            data = pairs(model[name])
            groups.append(dict(model=model['model'],case=name,original=model[name]['open'],
                               visited=count(data,PLANNER+AFTER),enabled=count(data,active),
                               sensor=count(data,SENSOR),grant=count(data,GRANT)))
    return groups


def check(root,progress,*paths,jobs=4):
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    digest = p.sources(Path(root).resolve())
    report = accept.checked(Path(progress).read_bytes(),accept.p.sources())
    candidates = sites(report)
    assert len(candidates)==65
    rows = pair.collect(root,*paths,jobs=jobs,evaluate=partial(evaluate,candidates=candidates))
    assert len(rows)==4 and all(v==rows[0] for v in rows)
    per,pcs = rows[0]
    active = {pc for row in per['rows'].values() for pc,n,on,d in row['sites'] if on}
    assert active==set(HOT),active
    for name,row in per['rows'].items():
        assert row['through']=={'1999/0':[6770],'1999/1':[7277,13918],
                                '2000/0':[8122],'2000/1':[8629,15270]}[name]
        assert row['published']==(1679 if name.startswith('2000') else 0)
        expected = [0]*len(row['sites'])
        if name.startswith('2000'):
            expected[2:7] = [13,13]+[3-int(name[-1])]*3
            if name.endswith('1'):
                expected[7:9] = [1,1]
        assert [n for pc,n,on,d in row['sites']]==expected
        assert all((n>0)==on==(d is not None) for pc,n,on,d in row['sites'])
    groups = project(report,active)
    assert len(groups)==24
    assert all(r['enabled']==[x+y for x,y in zip(r['sensor'],r['grant'])] for r in groups)
    assert [(r['visited'][0],r['enabled'][0]) for r in groups
            if r['case']=='regular' and r['model'][1:]==[84,1]]==[(52,41)]*2
    return dict(source=digest,builds=list(pair.ORDER),progress=accept.RESULT,perImage=per,
                candidates=len(candidates),groups=groups,distinctFetchedAddresses=len(pcs),
                conditional=True,prepared=True,firstGapOnly=True,unconditionalPairReduction=0,
                runHistory=False,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
