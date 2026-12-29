"""X44: five consecutive V2 bytes with RX and two TX in the old Timer1."""
import argparse
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import runpy
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_overlap as overlap
from solo_endpoint_binary import packets

erx,g,pair = overlap.erx,overlap.g,overlap.pair
tx,train = g.tx,g.wait_train
FIRST = train.FIRST
PACKET = packets()[21-15]
PRE = PACKET[0]
PRICES = {74:82,84:66}


def credit(offset):
    """Five-slot sender. N21 requires complete N16 ACK plus one reaction frame."""
    row=plan(74,offset)
    first_end=row['shift']+offset
    start_ack17=row['shift']-640
    latest_ack16=first_end-640-640
    assert start_ack17-latest_ack16==640-offset
    return latest_ack16,start_ack17-latest_ack16


def plan(duration,offset):
    """Offset of byte 1 after the second TX. Byte 0 ends one frame earlier."""
    if duration not in PRICES or not 1<=offset<=duration:
        raise ValueError('Expected the 74- or 84-cycle TX and an offset inside it')
    price=PRICES[duration]
    prior,shift=train.plan('negative',duration,63,own=dict(negative=598+price))
    rx_first=shift+offset<=165
    rx_at=165 if rx_first else 166+prior
    tx_at=166+price if rx_first else 165
    assert 0<shift<165 and shift+offset<=rx_at
    assert tx_at+42<shift+640
    return dict(shift=shift,rx=rx_at,first=tx_at,second=shift+640,
                price=price,prior=prior,rxFirst=rx_first)


class Arrival(erx.Active):
    channel,mask = 1,3
    rx_tail,backlog = 0,b''

    def prepare(self,*args):
        super().prepare(*args)
        assert len(self.backlog)+4<256
        self.put(0x627,self.rx_tail)
        self.put(0x626,(self.rx_tail+len(self.backlog))&255)
        for i,b in enumerate(self.backlog):
            self.put(0x526+((self.rx_tail+i)&255),b)

    def verify_ring(self,received):
        data = self.backlog+received
        assert self.get(0x627)==self.rx_tail
        assert self.get(0x626)==(self.rx_tail+len(data))&255
        assert bytes(self.get(0x526+((self.rx_tail+i)&255)) for i in range(len(data)))==data

    def uart(self,duration,tail):
        super().uart(duration,tail)
        if duration==74:
            # Suffix of an ordinary numbered response. 'o' is in the shifter.
            self.put(tx.UDR,ord('k'))
            for i,b in enumerate(b' 17\r\n'):
                self.put(tx.RING+((tail-1+i)&63),b)

    def select_tx(self):
        assert self.cy==self.first_shift+640 and self.get(tx.A)==0
        assert self.prior_writes==[(42,32 if self.tx==74 else 13)]
        assert self.get(tx.UDR)==self.prior_writes[0][1]
        assert self.get(tx.TAIL)==self.second_tail
        tx.Nested.select_tx(self)

    def preceding(self):
        assert self.cy==self.schedule['rx'] and self.get(tx.A)==(tx.READY if self.rx_first else 0)
        # Reuse the foreground receive interpreter within Timer1. The clock
        # and stack stay in place. The RX handler has no timer accesses.
        self.origin=self.first_shift
        self.incoming=(PRE,)
        self.reads=[]
        self.rx=self.receiver([(32+self.offset,640+self.offset,PRE)])
        self.in_timer=False
        self.lead=self.receive()
        self.in_timer=True
        self.rx.advance(640+self.cy-self.origin)
        assert not self.rx.unfinished and not self.rx.dor
        assert self.cy==self.schedule['rx']+self.price
        self.verify_ring(PACKET[:int(self.request==74)])
        assert self.get(tx.FLAGS)==(0 if self.request==74 else 128)
        assert self.reads==[self.schedule['rx']+33-self.origin]
        self.incoming=PACKET[1:4]

    def boundary(self,pc):
        if not self.in_timer or (self.lead and self.prior_trace):
            return super().boundary(pc)
        if self.in_tx:
            if pc!=self.tx_pc:
                return self.inside_tx()
            self.leave_tx(self.first_at,self.prior)
            self.prior_trace,self.tx_trace = self.tx_trace,[]
            self.prior_writes,self.writes_tx = self.writes_tx,[]
        else:
            if not self.shifted and self.cy>=self.first_shift:
                assert self.trace[-1][1]<self.first_shift
                assert self.get(tx.A)==0 and self.get(tx.UDR)==(107 if self.request==74 else 49)
                self.put(tx.A,tx.READY)
                self.shifted=True
            if pc in (FIRST,FIRST+2):
                if pc==FIRST:
                    assert self.trace[-2:]==[(0xe7a0,163),(0xe7a2,164)]
                    assert self.cy==165 and self.shifted and self.get(tx.A)==tx.READY
                else:
                    assert self.trace[-1]==(FIRST,self.cy-1)
                if pc==self.tx_pc:
                    assert self.cy==self.schedule['first']
                    self.first_at=self.start_tx=self.cy
                    return self.enter_tx(pc)
                self.preceding()
            else:
                assert not self.flag(7) or pc==0xe7a2
        return tx.Nested.boundary(self,pc)

    def sequence(self,device,rx,duration,offset,order):
        self.schedule=plan(duration,offset)
        self.receiver,self.offset=rx,offset
        self.price,self.rx_first=self.schedule['price'],self.schedule['rxFirst']
        self.tx_pc=FIRST+2 if self.rx_first else FIRST
        self.own=dict(negative=598+self.price)
        self.lead=[]
        def stream(frames):
            assert [b for _,_,b in frames]==list(g.THREE)
            return rx([(32+offset+i*640,640+offset+i*640,b) for i,b in enumerate(PACKET[1:5])],
                      peripheral_first=order)
        self.mode,self.before,self.device='step',0,device
        paths,z,own=self.opening('negative',duration,self.channel,self.mask,'current',stream,offset)
        assert own==g.COSTS[self.channel][self.mask] and z['old']==611 and self.origin==40+self.schedule['second']
        assert self.cy-self.origin==duration+611+own and z['counter']==self.schedule['second']
        assert z['firstShift']==self.schedule['shift'] and z['clock']+z['counter']==89
        assert self.timer.due(2)==832>self.origin
        assert [self.timer.due(i) for i in (1,4)]==[2752,2816]
        self.timer.advance(self.cy)
        assert self.timer.flags==2
        paths.append(self.compare(231))
        for _ in range(3):
            at=self.cy
            paths.append(self.execute(self.pc+2))
            assert self.cy-at==2
            self.timer.advance(self.cy)
            assert not self.timer.flags and self.get(0x6f)==2 and self.get(0x6e)==7
            paths.append(self.receive())
            self.rx.advance(640+self.cy-self.origin)
            if not self.rx.pending:
                break
        end=self.cy-self.origin
        self.timer.advance(self.cy)
        assert not self.timer.flags and z['counter']+end<2996
        assert not self.get(tx.FLAGS)
        assert [b['readComplete']-640 for b in self.rx.reads]==self.reads
        first=duration+611+own+231+2+33
        kind=overlap.classify(first,offset,order)
        lost=kind=='dropped'
        n=2 if lost else 3
        assert self.reads==[first+84*i for i in range(n)]
        assert end==duration+611+own+231+n*(2+82)
        expect=PACKET[int(duration==84):1+n]
        self.verify_ring(expect)
        # Offer five frames to one receiver and replay the reads to the first gap.
        wire=rx([(32+offset+i*640,640+offset+i*640,b) for i,b in enumerate(PACKET[:5])],
                peripheral_first=order)
        lead=640+self.schedule['rx']+33-self.first_shift
        for t,b in zip([lead,*[1280+r for r in self.reads]],PACKET[:1+n],strict=True):
            assert wire.begin_read(t-1,t)==b
        wire.advance(1280+end)
        assert wire.dropped==([(1280+offset+1312,3)] if lost else [])
        assert wire.dor is lost and not wire.pending and not wire.shift and not wire.pending_read
        assert self.rx.dropped==([(640+offset+1312,2)] if lost else [])
        assert self.rx.dor is lost and not self.rx.pending and not self.rx.shift
        assert not any(b['status'] for b in wire.reads)
        return paths,kind


def check_cost(cpu,paths,cycles):
    """Price each interruption and each actual instruction separately."""
    rx_pc=FIRST if cpu.rx_first else FIRST+2
    prev=cpu.schedule['rx']
    assert cpu.lead[0]==(25*4,prev+5) and cpu.lead[-1]==(rx_pc,prev+cpu.price)
    assert cpu.prior_trace[0]==(26*4,cpu.first_at+5)
    assert cpu.tx_trace[0]==(26*4,cpu.start_tx+5)
    paths=paths+[cpu.lead,cpu.prior_trace+[(cpu.tx_pc,cpu.first_at+cpu.prior)],
                 cpu.tx_trace+[(g.base.CLI,cpu.start_tx+cpu.tx)]]
    for path in paths:
        for (p,t),(q,u) in zip(path,path[1:]):
            assert u-t==cycles(p,q)
    periods={rx_pc:cpu.price,cpu.tx_pc:cpu.prior,g.base.CLI:cpu.tx}
    assert cpu.trace[0]==(17*4,5)
    end=(g.base.RETURN,cpu.start_tx+cpu.tx+611)
    for (p,t),(q,u) in zip(cpu.trace,cpu.trace[1:]+[end],strict=True):
        assert u-t==cycles(p,q)+periods.pop(q,0)
    assert not periods


def evaluate(root,inputs):
    assert PACKET.hex()=='cd110000150001003333b33f3333b33d00c0b74563ee'
    assert credit(30)==(-1136,610) and credit(31)==(-1135,609)
    path=root/'tools/task0032/avr_peripherals.py'
    g.base.verify(path,g.wait_window.c.TIMER)
    timer=runpy.run_path(str(path))['NormalTimer']
    rx=g.receiver(root)
    _,img,ins,irq,edge=inputs
    @lru_cache(None)
    def cycles(p,q):
        return edge(ins,irq['cost'],irq['target'],(p,),(q,))
    rows={}
    trace=sha256()
    for duration in PRICES:
        for order in (False,True):
            positions=dict(strict=[],retained=[],dropped=[])
            for offset in range(1,duration+1):
                cpu=Arrival(img)
                paths,kind=cpu.sequence(timer,rx,duration,offset,order)
                check_cost(cpu,paths,cycles)
                positions[kind].append(offset)
                seq=paths+[cpu.lead,cpu.trace,cpu.prior_trace,cpu.tx_trace]
                trace.update(json.dumps([duration,order,offset,kind,seq,cpu.edges,cpu.minsp],
                                        sort_keys=True,separators=(',',':')).encode()+b'\n')
                trace.update(bytes(cpu.r)+bytes(cpu.mem))
            assert positions['dropped']==list(range(1,duration-43+int(order)))
            assert positions['strict']==list(range(duration-10,duration+1))
            rows[str(duration)+('-event' if order else '-read')]={k:len(v) for k,v in positions.items()}
    total=sum(sum(counts.values()) for counts in rows.values())
    assert total==316
    return dict(cases=total,rows=rows,trace=trace.hexdigest())


def check(root,*paths,jobs=4):
    rows=pair.collect(root,*paths,jobs=jobs,evaluate=evaluate)
    assert len(rows)==len(pair.ORDER) and all(row==rows[0] for row in rows)
    first,pcs=rows[0]
    assert {0xe438,0xec26,0x29f80,0xe7b2,0xd8cc,FIRST,FIRST+2}.issubset(pcs)
    return dict(builds=list(pair.ORDER),distinctFetchedAddresses=len(pcs),perImage=first,
                prepared=True,conditional=True,firstGapOnly=True,runHistory=False,
                physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source')
    parser.add_argument('images',nargs=4,metavar='ZIP')
    parser.add_argument('--jobs',type=int,default=4)
    args=parser.parse_args()
    print(json.dumps(check(args.source,*args.images,jobs=args.jobs),sort_keys=True))
