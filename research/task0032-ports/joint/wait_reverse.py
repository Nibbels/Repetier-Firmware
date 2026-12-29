"""X44: signed E balance at the waiting heater grant, including a held reversal."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_overlap as wire

e,g,pair = wire.erx,wire.g,wire.pair
E = e.E
# P, DIR, draining. Advance enabled, lead and cooldown both zero.
STATES = dict(reverse=(-1,-1,0),held=(-1,1,0),turn=(-2,1,0),
              drain=(-1,1,1),forward=(1,1,0),empty=(0,1,0))
COST = dict(reverse=231,held=168,turn=183,drain=186,forward=231,empty=145)


def outcome(state):
    p,d,drain = STATES[state]
    assert d in (-1,1) and drain in (0,1)
    if p*d>0:
        return p-d,d,7,'step'
    if p and (abs(p)>1 or drain):
        return p,-d,7,'turn'
    return p,d,5,'stop'


class Signed(e.Active):
    def prepare(self,*args):
        super().prepare(*args)
        p,d,drain = STATES[self.state]
        self.put(E,p,2)
        self.put(E+13,d)
        self.put(E+14,drain)
        self.put(0x22,4+(64 if d>0 else 0))

    def compare(self,price):
        pc,t = self.pc,self.cy
        assert price==231 and self.timer.flags==2 and self.flag(7) and self.get(0x6e)==7
        assert not self.get(0x38)&self.get(0x71)&6 and not self.get(E+16)
        assert not self.get(0x809) and not self.get(0xaa2)
        assert self.get(E+5,4)==36 and self.get(E+9,4)==0 and self.get(E+2,2)==0
        assert self.get(E+15)==1 and self.get(0x672)==self.get(0x673)==12
        assert (self.get(E,2,True),self.get(E+13,1,True),self.get(E+14))==STATES[self.state]
        self.timer.clear(2,t,'vector')
        saved = self.context()
        self.setflag(7,False)
        self.pushreturn(pc)
        self.cy += 5
        self.pc = e.early.e.VECTOR
        path = self.execute(pc)
        assert self.context()==saved and self.cy-t==COST[self.state]
        assert path[1]==(0xd8cc,t+8) and path[-2][0]==0xda16
        p,d,mask,op = outcome(self.state)
        assert (self.get(E,2,True),self.get(E+13,1,True),self.get(0x6e))==(p,d,mask)
        assert self.get(E+9,4)==0 and self.get(E+14)==STATES[self.state][2]
        assert self.get(0x22)==4+(64 if d>0 else 0)
        assert self.get(0x45e,4)==999 and self.get(0x462,4)==1000
        assert [(v,k-t) for axis,v,k in self.edges if axis=='E0' and k>=t]==(
            [(1,115),(0,146)] if op=='step' else [])
        pcs = {a for a,_ in path}
        assert (0xda80 in pcs)==(op=='step') and (0xdae8 in pcs)==(op=='turn')
        assert (0xdaf2 in pcs)==(op=='stop')
        return path


def expected(first,tx,order):
    counts = dict(dropped=0,retained=0,strict=0)
    for x in range(1,tx+1):
        counts[wire.classify(first,x,order)] += 1
    return counts


def run(inputs,timer,rx,state,tx,before,order,*,cpu_type=Signed):
    _,img,ins,irq,edge = inputs
    counts = dict(dropped=0,retained=0,strict=0)
    def stream(events):
        start,end,_ = events[-1]
        return rx([*events,(start+640,end+640,0x34)],peripheral_first=order)
    first = tx+611+392+33+(0 if before else COST[state]+2)
    digest = sha256()
    for x in range(1,tx+1):
        cpu = cpu_type(img)
        cpu.state = state
        paths,row = cpu.serve(timer,stream,'step',before,x,duration=tx)
        view = SimpleNamespace(**(vars(cpu)|dict(cy=cpu.start_tx+tx+611)))
        g.wait_train.verify_tx(view,ins,irq,edge)
        for path in paths:
            for (p,t),(q,u) in zip(path,path[1:]):
                assert u-t==edge(ins,irq['cost'],irq['target'],(p,),(q,))
        r = cpu.rx
        assert row['reads'][0]==first and r.reads[0]['readComplete']==640+first
        assert not r.pending and r.shift is None and r.pending_read is None
        assert r.max_fifo==2 and r.frames[3]['complete']>640+row['end']
        assert r.frames[3]['start']<=640+row['end']
        assert r.dor==bool(r.dropped)
        assert r.dropped==([(r.frames[3]['start'],2)] if r.dor else [])
        n = 2 if r.dor else 3
        assert [v['id'] for v in r.reads]==list(range(n)) and not any(v['status'] for v in r.reads)
        assert tuple(cpu.mem[0x526:0x526+n])==g.THREE[:n] and cpu.get(0x626)==n
        assert row['end']==tx+611+392+COST[state]+n*84
        kind = 'dropped' if r.dor else ('strict' if first<x+1280 else 'retained')
        assert kind==wire.classify(first,x,order)
        counts[kind] += 1
        proof = [x,paths,cpu.trace,cpu.tx_trace,cpu.prior_trace,cpu.edges,
                 row,r.reads,r.dropped,r.dor,r.max_shift_hold]
        digest.update(json.dumps(proof,sort_keys=True,separators=(',',':')).encode()+b'\n')
        digest.update(bytes(cpu.r)+bytes(cpu.mem))
    assert counts==expected(first,tx,order)
    return dict(first=first,**counts),digest.digest()


def evaluate(root,inputs):
    e.early.e.evaluate(root,inputs)
    path = root/'tools/task0032/avr_peripherals.py'
    g.base.verify(path,g.wait_window.c.TIMER)
    device = runpy.run_path(str(path))['NormalTimer']
    rx = g.receiver(root)
    rows,proof = {},sha256()
    for state in STATES:
        for tx in (74,84):
            for before in (0,1):
                for order in (False,True):
                    row,h = run(inputs,device,rx,state,tx,before,order)
                    assert row['dropped']==(tx-44+int(order) if not before and
                                             state in ('reverse','forward') else 0)
                    assert not before or row['strict']==tx
                    rows[f'{state}-{tx}-before-RX{1+before}-{int(order)}'] = row
                    proof.update(h)
    return dict(cases=len(STATES)*632,rows=rows,trace=proof.hexdigest())


def check(root,*paths,jobs=4):
    rows = pair.collect(root,*paths,jobs=jobs,evaluate=evaluate)
    assert len(rows)==len(pair.ORDER) and all(r==rows[0] for r in rows)
    first,pcs = rows[0]
    assert {0xe438,0xec26,0x29f80,0xda44,0xda52,0xda80,0xdae8,0xdaf2}<=set(pcs)
    return dict(builds=list(pair.ORDER),distinctFetchedAddresses=len(pcs),perImage=first,
                conditional=True,prepared=True,firstGapOnly=True,runHistory=False,
                physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('source')
    parser.add_argument('images',nargs=4,metavar='ZIP')
    parser.add_argument('--jobs',type=int,default=4)
    args = parser.parse_args()
    print(json.dumps(check(args.source,*args.images,jobs=args.jobs),sort_keys=True))
