"""X44 paired builds, execute Timer0 COMPA before RX1 or RX2 in the prepared Z wait."""
from functools import lru_cache
import argparse
from hashlib import sha256
import json
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_grant_trace as g, wait_early as early, wait_grant_pair as pair

E = early.e.E
STATES = {'idle':(0,0),'wait36':(1,36),'wait40':(1,40),'step':(1,0)}
COMPARE = (225,241)
DURATION = 84


def condition(mode,before):
    if mode not in STATES or type(before) is not int or before not in (0,1):
        raise ValueError('Invalid E state or RX order')
    kind = {'step':'any','idle':'idle'}.get(mode,'wait')
    row = early.line(DURATION,611,early.COST[kind],'early')
    return early.COST[kind],max(1,row['third']-1280) if not before else 1


class Active(g.core(g.wait_train.Train)):
    incoming = g.THREE
    own = dict(negative=598)
    ready_mask = 12
    deadlines = (14400,7000)

    def trial(self,tx,direction,enabled,base,state):
        assert direction==-1 and enabled==1 and base==61001
        # The negative request starts from the reset cadence.
        return super().trial(tx,direction,enabled,51017,15)

    def prepare(self,*args):
        super().prepare(*args)
        pending,remaining = STATES[self.mode]
        self.put(E,pending,2)
        self.put(E+4,70)
        self.put(0x78b,1)
        self.put(E+5,36,4)
        self.put(E+9,remaining,4)
        self.put(E+13,1)
        self.put(E+15,1)
        # Awake and ready Z and E0, positive E0 direction, step outputs low.
        self.put(0x672,self.ready_mask)
        self.put(0x673,self.ready_mask)
        self.put(0x462,1000,4)
        self.put(0x21,0x54)
        self.put(0x22,0x44)
        self.put(0x107,1)
        self.put(0x108,1)
        self.put(0x30,8)
        self.put(0x6e,7)
        self.put(0x47,COMPARE[self.before])
        self.timer = self.device(8,64,0,213,(COMPARE[self.before],0))

    def now(self):
        return self.cy+(self.due if self.in_timer else 0)

    def read(self,a):
        if a in (0x35,0x46,0x47):
            self.timer.advance(self.now())
            self.put(0x35,self.timer.flags)
            self.put(0x46,self.timer.counter)
            assert self.get(0x47)==self.timer.ocr[0]
        return super().read(a)

    def write(self,a,v):
        assert a not in (0x44,0x45,0x46,0x48)
        if a==0x35:
            assert v==2
            self.timer.clear(v,self.now(),'W1C')
            v = self.timer.flags
        if a==0x47:
            self.timer.write_ocr(0,v,self.now())
        super().write(a,v)

    def compare(self,price):
        pc,t = self.pc,self.cy
        assert self.timer.flags==2 and self.flag(7) and self.get(0x6e)==7
        assert self.get(E+5,4)==36 and (self.get(E,2),self.get(E+9,4))==STATES[self.mode]
        assert not self.get(0x38)&self.get(0x71)&6 and not self.get(E+16)
        self.timer.clear(2,t,'vector')
        saved = self.context()
        self.setflag(7,False)
        self.pushreturn(pc)
        self.cy += 5
        self.pc = early.e.VECTOR
        path = self.execute(pc)
        assert self.context()==saved and self.cy-t==price
        assert path[1]==(0xd8cc,t+8) and path[-2][0]==0xda16
        assert self.get(0x6e)==(5 if self.mode=='idle' else 7)
        assert self.get(E,2)==int(self.mode.startswith('wait'))
        assert self.get(E+9,4)==0
        assert self.get(0x672)==self.get(0x673)==12
        assert self.get(0x22)==0x44 and self.get(0x108)&1
        assert self.get(0x45e,4)==999 and self.get(0x462,4)==1000
        assert [x for axis,x,_ in self.edges if axis=='E0']==([1,0] if self.mode=='step' else [])
        return path

    def serve(self,device,rx,mode,before,offset,duration=DURATION):
        price,_ = condition(mode,before)
        assert duration in (74,84) and 1<=offset<=duration
        self.mode,self.before,self.device = mode,before,device
        paths,z,own = self.opening('negative',duration,1,3,'current',rx,offset)
        extra = 4 if duration==84 else 0
        assert own==392 and z['old']==611 and self.origin==712+extra
        assert self.cy-self.origin==duration+611+392 and z['counter']==672+extra
        assert (0xe7b2,246+extra) in self.trace and (0xe7b4,247+extra) in self.trace
        assert z['firstShift']==32+extra and z['clock']==-583-extra
        assert self.timer.due(2)-self.origin==(120,1144)[before]-extra
        assert [self.timer.due(i)-self.origin for i in (1,4)]==[2040-extra,2104-extra]
        services = []
        for i in range(4):
            self.timer.advance(self.cy)
            t = self.cy-self.origin
            assert self.get(0x6f)==2 and z['counter']+t<2996
            assert self.flag(7) and self.timer.flags&5==0
            self.rx.advance(640+t)
            assert self.rx.pending and self.rx.pending_read is None
            if self.timer.flags&self.get(0x6e)&2:
                services.append(('A',t))
                assert i==before
                paths.append(self.compare(price))
            else:
                services.append(('R',t))
                paths.append(self.receive())
                self.rx.advance(640+self.cy-self.origin)
                if not self.rx.pending:
                    break
            if i<3:
                at = self.cy
                paths.append(self.execute(self.pc+2))
                assert self.cy-at==2
        end = self.cy-self.origin
        self.timer.advance(self.cy)
        self.rx.advance(640+end)
        assert not self.timer.flags and z['counter']+end<2996
        assert self.get(0x627)==0 and not self.get(g.tx.FLAGS)
        assert [b['readComplete']-640 for b in self.rx.reads]==self.reads
        assert self.reads==[t+33 for label,t in services if label=='R']
        return paths,dict(services=services,reads=self.reads,end=end)

    def dispatch(self,device,rx,mode,before,offset):
        _,minimum = condition(mode,before)
        assert minimum<=offset<=DURATION
        paths,row = self.serve(device,rx,mode,before,offset)
        assert self.get(0x626)==3
        assert tuple(self.mem[0x526:0x529])==g.THREE
        assert not self.rx.unfinished and not self.rx.dor and not self.rx.dropped
        assert not any(b['status'] for b in self.rx.reads) and self.rx.max_fifo==2
        assert all(t<offset+(i+2)*640 for i,t in enumerate(self.reads))
        assert row['end']<1920 and self.rx.max_shift_hold==0
        return paths,row


def run(inputs,device,rx):
    _,img,ins,irq,edge = inputs
    @lru_cache(None)
    def cycles(p,q):
        return edge(ins,irq['cost'],irq['target'],(p,),(q,))
    rows = {}
    total,trace = 0,sha256()
    for mode in STATES:
        for before in (0,1):
            price,first = condition(mode,before)
            key = mode+("-before-RX2" if before else "-before-RX1")
            for offset in range(first,DURATION+1):
                cpu = Active(img)
                paths,row = cpu.dispatch(device,rx,mode,before,offset)
                view = SimpleNamespace(**(vars(cpu)|dict(cy=cpu.start_tx+DURATION+611)))
                g.wait_train.verify_tx(view,ins,irq,edge)
                for path in paths:
                    for (p,t),(q,u) in zip(path,path[1:]):
                        assert u-t==cycles(p,q),(hex(p),hex(q),u-t,cycles(p,q))
                assert row==rows.setdefault(key,row)
                seq = paths+[cpu.trace,cpu.prior_trace,cpu.tx_trace]
                trace.update(json.dumps([key,offset,row,seq,cpu.edges,cpu.minsp],
                                        sort_keys=True,separators=(',',':')).encode()+b'\n')
                trace.update(bytes(cpu.r)+bytes(cpu.mem))
                total += 1
            assert row['reads'][0]==1120+(0 if before else price+2)
            assert row['end']==1087+price+3*82+3*2
    assert total==599
    return dict(cases=total,trace=trace.hexdigest(),rows=rows,prepared=True,firstGapOnly=True,conditional=True,
                physicalAcceptance=False,runHistory=False,releaseProof=False)


def evaluate(root,inputs):
    result = early.e.evaluate(root,inputs)
    path = root/'tools/task0032/avr_peripherals.py'
    g.base.verify(path,g.wait_window.c.TIMER)
    data = run(inputs,runpy.run_path(str(path))['NormalTimer'],g.receiver(root))
    return dict(early=data,compare=result)


def check(root,*paths,jobs=4):
    rows = pair.collect(root,*paths,jobs=jobs,evaluate=evaluate)
    return merge(rows)


def merge(rows):
    assert len(rows)==len(pair.ORDER) and all(row==rows[0] for row in rows)
    first,pcs = rows[0]
    assert {0xe438,0xec26,0x29f80,0xe7b2,0xd8cc,0xd990,0xda80}.issubset(pcs)
    assert first['early']['cases']==599 and first['compare']['prices']==early.e.PRICES
    return dict(builds=list(pair.ORDER),distinctFetchedAddresses=len(pcs),perImage=first,
                conditional=True,runHistory=False,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source')
    parser.add_argument('images',nargs=4,metavar='ZIP')
    parser.add_argument('--jobs',type=int,default=4)
    args = parser.parse_args()
    print(json.dumps(check(args.source,*args.images,jobs=args.jobs),sort_keys=True))
