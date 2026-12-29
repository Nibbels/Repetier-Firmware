"""X44 scheduling experiment on the taken Z-wait edge, no firmware build."""
import argparse
from copy import deepcopy
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_overlap as overlap

erx,g,pair = overlap.erx,overlap.g,overlap.pair
SITE = 0xecda
# Reuse existing SEI, NOP(s), CLI instructions as local timing templates.
WINDOW = {1:0xe7b6,2:0xec0e}


def branch(prev,pc,masked,enabled):
    if (prev,pc,masked,enabled)!=(0xecd6,SITE,True,False):
        raise ValueError('Expected only the taken compensation wait edge')


def expected(tx,late,slots):
    """Independent clocks from the last TX selection to first UDR and old RETI."""
    if tx not in (74,84) or late not in (0,1) or slots not in (0,1,2):
        raise ValueError('Unknown experiment')
    work = (0,3,4)[slots]
    if not slots:
        read = tx+611+392+(0 if late else 231+2)+33
        nested = 0
    elif late:
        read = tx+137+2+33
        nested = 82
    elif slots==1:
        read = tx+611+work+231+392+33
        nested = 231
    else:
        read = tx+137+2+231+1+33
        nested = 231+82
    return read,tx+611+work+nested


class Fork(erx.Active):
    def clone(self):
        return deepcopy(self,{id(self.img):self.img})

    def boundary(self,pc):
        if self.in_timer and pc==SITE:
            branch(self.trace[-1][0],pc,not self.get(0x6f)&2,bool(self.flag(7)))
            assert self.cy==self.start_tx+self.tx+137 and self.r[24]==self.r[1]==0
            self.snapshot = self.clone()
        if not self.in_timer and self.target==g.CLI and getattr(self,'suffix',False):
            if pc==g.CLI:
                raise g.base.cold_boot.Done
            assert not self.flag(7) and self.cy-self.due<self.top
            self.visited.append((pc,self.cy))
            return
        return super().boundary(pc)

    def read(self,a):
        if a==0x84 and getattr(self,'suffix',False):
            # In the replay the clock is absolute from heater entry.
            assert self.target==g.CLI and self.cy-self.due<self.top
            self.put(a,self.cy-self.due,2)
            self.samples.append((self.visited[-1][0],self.get(a,2)))
            return self.get(a)
        return super().read(a)

    def run_case(self,*args,**kwargs):
        self.suspended = self.context()
        return super().run_case(*args,**kwargs)

    def ready(self):
        self.timer.advance(self.cy)
        self.rx.advance(640+self.cy-self.origin)
        if self.cy-self.origin>=640:
            self.put(g.STATUS,g.tx.READY)
        assert not self.timer.flags&5 and self.cy-self.due<2996
        assert self.get(g.ENABLE)==0xb8 and not self.get(0x38)&self.get(0x71)&6

    def choose(self):
        self.ready()
        t = self.cy-self.origin
        assert self.flag(7) and not self.rx.pending_read
        if self.timer.flags&2:
            self.services.append(('A',t))
            self.paths.append(self.compare(231))
        elif self.rx.pending:
            self.services.append(('R',t))
            self.paths.append(self.receive())
        else:
            assert not self.get(g.STATUS)&g.tx.READY
            self.services.append(('-',t))

    def insert(self,slots):
        assert self.pc==SITE and not self.flag(7) and not self.get(0x6f)&2
        if not slots:
            return
        begin = self.cy
        start = self.pc = WINDOW[slots]
        self.paths.append(self.execute(start+4))
        for _ in range(slots):
            self.choose()
            self.paths.append(self.execute(self.pc+2))
        assert not self.flag(7) and self.pc==start+4+2*slots
        costs = {'A':231,'R':82,'-':0}
        assert self.cy-begin==slots+2+sum(costs[k] for k,t in self.services)
        self.pc = SITE

    def replay(self,rx,slots,offset,order):
        assert self.in_timer and self.return_stack==[g.CLI]
        self.in_timer,self.suffix = False,True
        self.cy += self.due
        self.edges = [(axis,v,t+self.due) for axis,v,t in self.edges]
        self.origin = self.due+self.start_tx
        self.paths,self.services,self.reads,self.samples = [],[],[],[]
        frames = [(t-608,t,b) for i,b in enumerate((*g.THREE,0x34))
                  for t in (640+offset+i*640,)]
        self.rx = rx(frames,peripheral_first=order)
        self.ready()
        assert self.rx.pending and len(self.rx.fifo)==1 and self.get(g.STATUS)==0
        self.insert(slots)
        at = self.cy
        self.paths.append(self.execute(g.CLI))
        reti = self.cy-self.origin
        assert self.cy-at==474 and not self.return_stack
        self.return_stack = list(self.suspended[4])
        assert self.context()==self.suspended and self.get(0x6f)==2
        assert self.get(0x88,2)==self.top==3000 and not self.get(0x36)&2
        assert self.get(0x208,4,True)==self.site['clock'] and self.get(0x45e,4)==999
        assert [p for p,t in self.samples]==[0x31008,0xe83c]
        assert self.samples[-1][1]+128<self.top
        self.ready()
        at = self.cy
        self.paths.append(self.execute(g.GAP))
        self.grant(1,3,'current',self.cy-at)
        for i in range(4):
            self.ready()
            if not self.rx.pending:
                break
            if i:
                self.paths.append(self.execute(self.pc+2))
            self.choose()
        self.ready()
        end = self.cy-self.origin
        read,old = expected(self.tx,self.before,slots)
        assert (self.reads[0],reti)==(read,old)
        wire = self.rx
        assert end<1920 and not self.timer.flags and not wire.pending and wire.shift is None
        assert wire.frames[3]['start']<=640+end<wire.frames[3]['complete']
        assert self.reads==[r['readComplete']-640 for r in wire.reads]
        assert self.reads==[t+33 for label,t in self.services if label=='R']
        kind = overlap.classify(read,offset,order)
        lost = kind=='dropped'
        assert wire.dropped==([(wire.frames[3]['start'],2)] if lost else [])
        assert wire.dor is lost and not any(r['status'] for r in wire.reads)
        assert not self.get(g.tx.FLAGS) and self.get(0x627)==0
        n = 2 if lost else 3
        assert self.get(0x626)==n and tuple(self.mem[0x526:0x526+n])==g.THREE[:n]
        assert [r['id'] for r in wire.reads]==list(range(n))
        assert [k for k,t in self.services].count('A')==1
        if slots==2:
            assert kind=='strict' and not wire.max_shift_hold
            assert all(t<offset+(i+2)*640 for i,t in enumerate(self.reads))
        return dict(first=read,reti=reti,lastSample=self.samples[-1][1],
                    renew=self.renew,end=end,reads=self.reads,services=self.services,
                    edges=self.edges,stack=0x21ff-self.minsp),kind


def seed(inputs,device,rx,tx,late):
    _,img,ins,irq,edge = inputs
    cpu = Fork(img)
    cpu.mode,cpu.before,cpu.device = 'step',late,device
    paths,row,work = cpu.opening('negative',tx,1,3,'current',rx,1)
    assert row['old']==611 and work==392
    view = SimpleNamespace(**(vars(cpu)|dict(cy=cpu.start_tx+tx+611)))
    g.wait_train.verify_tx(view,ins,irq,edge)
    for path in paths:
        for (p,t),(q,u) in zip(path,path[1:]):
            assert u-t==edge(ins,irq['cost'],irq['target'],(p,),(q,))
    for n,start in WINDOW.items():
        assert [ins[p][1] for p in range(start,start+4+2*n,2)]==['sei']+['nop']*n+['cli']
    return cpu.snapshot


def evaluate(root,inputs):
    _,img,ins,irq,edge = inputs
    erx.early.e.evaluate(root,inputs)
    path = root/'tools/task0032/avr_peripherals.py'
    g.base.verify(path,g.wait_window.c.TIMER)
    device,rx = runpy.run_path(str(path))['NormalTimer'],g.receiver(root)
    @lru_cache(None)
    def cost(p,q):
        return edge(ins,irq['cost'],irq['target'],(p,),(q,))
    rows = {}
    digest = sha256()
    for tx in (74,84):
        for late in (0,1):
            start = seed(inputs,device,rx,tx,late)
            for slots in (0,1,2):
                counts = []
                samples = {}
                for order in (False,True):
                    lost = []
                    for offset in range(1,tx+1):
                        cpu = start.clone()
                        row,kind = cpu.replay(rx,slots,offset,order)
                        for part in cpu.paths:
                            for (p,t),(q,u) in zip(part,part[1:]):
                                assert u-t==cost(p,q),(hex(p),hex(q),t,u)
                        if kind=='dropped':
                            lost.append(offset)
                        assert row==samples.setdefault(kind,row)
                        if slots==0 and offset in (16,tx):
                            reference = erx.Active(img)
                            def stream(events):
                                t,u,_ = events[-1]
                                return rx(events+[(t+640,u+640,0x34)],peripheral_first=order)
                            _,base = reference.serve(device,stream,'step',late,offset,duration=tx)
                            assert base=={k:row[k] for k in base}
                            assert reference.edges==cpu.edges and reference.context()==cpu.context()
                            assert reference.mem==cpu.mem and reference.rx.dropped==cpu.rx.dropped
                        proof = [tx,late,slots,order,offset,row,cpu.paths,cpu.rx.reads,cpu.rx.dropped]
                        digest.update(json.dumps(proof,sort_keys=True,separators=(',',':')).encode()+b'\n')
                        digest.update(bytes(cpu.r)+bytes(cpu.mem))
                    n = 0 if late or slots==2 else tx-44+slots+int(order)
                    assert lost==list(range(1,n+1))
                    counts.append(n)
                assert set(samples)==({'strict'} if late or slots==2 else {'strict','retained','dropped'})
                good = samples['strict']
                assert good['stack']==72 and good['renew']==2006+int(slots>0 and not late)
                assert good['end']==tx+1486+((2 if late else 0) if slots==2 else slots)
                assert good['lastSample']==good['reti']+start.start_tx-112
                rows[f'{tx}-{"late" if late else "early"}-{slots}'] = dict(
                    dropped=counts,strictExample=good)
    return dict(rows=rows,trace=digest.hexdigest(),cases=3*2*2*(74+84))


def check(root,*paths,jobs=4):
    rows = pair.collect(root,*paths,jobs=jobs,evaluate=evaluate)
    assert len(rows)==len(pair.ORDER) and all(row==rows[0] for row in rows)
    first,pcs = rows[0]
    assert {0xecd6,SITE,0xe438,0xec26,0x29f80,0xd8cc,0xe7b6,0xec0e}.issubset(pcs)
    return dict(builds=list(pair.ORDER),distinctFetchedAddresses=len(pcs),perImage=first,
                scheduleExperiment=True,compiledChange=False,prepared=True,runHistory=False,
                physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source')
    parser.add_argument('images',nargs=4,metavar='ZIP')
    parser.add_argument('--jobs',type=int,default=4)
    args = parser.parse_args()
    print(json.dumps(check(args.source,*args.images,jobs=args.jobs),sort_keys=True))
