#!/usr/bin/env python3
"""Independent empty-ring restart observation using the Canonical 2880 AVR.

Invoke from the isolated checkout. No simulated insertion or removal of
queue entries. The raw GPIO/queue observer covers the restart. The full
energy oracle in g1_ratio_matrix is intentionally a distinct, warm test.
"""
import argparse
import json
from pathlib import Path
from unittest.mock import patch

import g1_stream_linked as stream
import g1_queue_witness as queue
import printline_layout as pl
from g1_ratio_matrix import SHA,DIGEST,BOARDS
from usart_tx import replay_store_orders

RESUME=1070*16000
CUT=1060*16000


class Host(stream.CreditHost):
    def __init__(self,*args,**kw):
        assert not kw['burst_ms']
        super().__init__(*args,**kw,tail_release=(72,RESUME))


class Trace(queue.ManifestPlannerForeground):
    """The warm geometry observer ends at idle. Then record the raw ring."""
    restart=False

    def observe_lookahead_count_read(self,address):
        if self.restart:
            return self.lookahead_original_read(address)
        return super().observe_lookahead_count_read(address)

    def start_capture(self):
        c,q=self.c,self.queue
        assert self.retirements[-1]['generation']==72 and len(self.retirements)==75
        assert len(self.fg.commands.executed)==72 and not self.count and not self.fifo
        assert self.read_index==self.write_index==c.get(q+2)==c.get(q+3)
        assert not c.get(q,2) and not c.get(q+4)
        assert not c.symget(stream.OUTPUT,2) and not c.symget(stream.OUTPUT,2,2)
        assert len(self.physical_edges)==2*(3*144+72*8)
        self.start_pos=self.positions()
        self.start_slot=self.read_index
        self.restart=True
        self.events=[]
        self.edges=[]
        self.first_draft=None
        self.select=[]
        self.pointer=set()

    def enter(self,row):
        if not self.restart:
            super().enter(row)

    def returned(self,row):
        if not self.restart:
            super().returned(row)

    def store(self,address,value):
        if not self.restart:
            return super().store(address,value)
        c,q=self.c,self.queue
        now=self.clock.now()
        irq=self.clock.vector
        if self.base<=address<q and irq is None and self.first_draft is None:
            self.first_draft=(now,(address-self.base)//pl.SLOT_SIZE,c.get(q+4),self.current_line())
        if address==q+4:
            assert irq in (None,17) and not c.flag(7)
            self.count+=1 if irq is None else -1
            assert 0<=self.count==value<=pl.QUEUE_CAPACITY
            slot=((c.get(q+3) if irq is None else c.get(q+2))-1)%pl.QUEUE_CAPACITY
            self.events.append(dict(cycle=now,line=self.current_line() if irq is None else None,
                                    count=value,irq=irq,snap=self.snapshot(slot)))
        if address in (q,q+1):
            assert irq==17 and address not in self.pointer and not c.flag(7)
            self.pointer.add(address)
            if len(self.pointer)==2:
                self.pointer.clear()
                ptr=c.get(q,2)
                if ptr:
                    index=c.get(q+2)
                    assert ptr==self.base+index*pl.SLOT_SIZE
                    self.select.append((now,self.snapshot(index)))
        if address not in self.gpio_shadow:
            return
        old=self.gpio_shadow[address]
        self.gpio_shadow[address]=value
        for (port,bit),axis in self.step_pins.items():
            if port!=address or not (old^value)&(1<<bit):
                continue
            assert irq==17 and axis=='X'
            dp,db,inv=self.direction_pins[axis]
            assert bool(c.mem[dp]&(1<<db))^inv
            self.edges.append((now,(value>>bit)&1,c.get(q,2)))


class EndOfCapture(Exception):
    pass


class Restart(stream.Foreground):
    """Preserve the processor, outstanding deadlines, RX/TX and all IRQs."""
    def run_until_interrupt(self,now,t1_due,may_finish):
        if now<CUT:
            return super().run_until_interrupt(now,t1_due,may_finish)
        assert now<RESUME
        p=self.planner
        p.start_capture()
        c,clock=self.c,self.clock
        host=self.mesh_service.observe_wire.__self__
        assert len(host.received)==72
        flow=self.mesh_service.store.__self__
        assert len(flow.sensor.conversions)>5 and flow.sensor.next_raw==0
        e=[]
        def done():
            return (clock.now()>=1620*16000 and self.commands.can_finish() and
                    len(host.received)==128 and not clock.rx.unfinished and
                    not clock.tx.unfinished and not c.mem[0xc1]&0x20 and
                    clock.due is None and self.peripherals.select() is None and
                    t1_due>clock.now() and self.peripherals.twi.transaction is None)
        while True:
            vector,now=super().run_until_interrupt(now,t1_due,done)
            if vector is None:
                break
            before=c.get(0x88,2)
            elapsed=now-t1_due if vector==17 else 0
            if vector==17:
                assert 0<=elapsed<=before and c.mem[0x6f]&2
                # Start a new locked-setter observation for each Timer1 ISR.
                # All nonzero pressure conversions precede the idle cut.
                flow.setter=None
                c.mem[0x36]=0
            now=clock.run(vector,now,elapsed,interrupted=True)
            if vector==17:
                top,high=before,before>>8
                for stamp,address,value in c.timer_writes:
                    if address in (0x88,0x89):
                        assert stamp+elapsed<=top
                        if address==0x89:
                            high=value
                        else:
                            top=high*256+value
                            assert stamp+elapsed<=top
                assert top==c.get(0x88,2) and now-t1_due<=top
                t1_due+=top+1
            for event in clock.records:
                if event['rise'] is not None:
                    (_,delta),=event['stores']
                    assert delta in (-1,1) and event['fall']-event['rise']>=31
                    e.append((event['rise'],-delta))
        q=p.queue
        assert c.get(q+4)==c.get(q,2)==0 and c.get(q+2)==c.get(q+3)
        assert not c.symget(stream.OUTPUT,2) and not c.symget(stream.OUTPUT,2,2)
        assert not p.pointer and len(self.commands.executed)==128
        report=host.report()
        assert report['commands'][72]['wireStart']==RESUME and len(report['acknowledgements'])==128
        assert bytes(v['value'] for v in self.rx_reads)==b''.join(host.frames)
        assert not clock.rx.dropped
        assert flow.sensor.next_raw==0 and flow.trace
        assert len(host.received)==128
        raise EndOfCapture(dict(slot=p.start_slot,endSlot=c.get(q+2),first=p.first_draft,
                        events=p.events,select=p.select,edges=p.edges,e=e,
                        retired72=p.retirements[-1]['cycle'],start=p.start_pos,end=p.positions(),
                        received=len(self.rx_reads),ack73=report['acknowledgements'][72]['receivedAt']))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive',type=Path,required=True)
    parser.add_argument('--evidence',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--board',choices=BOARDS,required=True)
    parser.add_argument('--advance',choices=('off','on'),required=True)
    args=parser.parse_args()
    if not __debug__:
        raise RuntimeError('Assertions required')
    args.out.unlink(missing_ok=True)
    source=stream.file_digest(Path(__file__))
    assert stream.file_digest(args.archive)==DIGEST
    mod,image,summary,irq,link,_=stream.load_inputs(args.evidence,args.archive,args.board)
    assert summary['sha']==SHA
    def capture(tx):
        try:
            stream.trial(mod,image,irq,link,'xe-eight-128-ratios-'+args.advance,tx)
        except EndOfCapture as stop:
            return stop.args[0]
        raise AssertionError('missing cut')
    with patch.object(stream,'Foreground',Restart),patch.object(stream,'CreditHost',Host), \
            patch.object(queue,'ManifestPlannerForeground',Trace):
        rows=replay_store_orders(capture)
    assert stream.file_digest(Path(__file__))==source
    args.out.write_text(json.dumps(dict(board=args.board,advance=args.advance,rows=rows,
                                       captureSource=source,elf=summary['targets'][args.board]['elf_sha256'],
                                       testedMerge=SHA,archiveSha256=DIGEST,releaseProof=False)))
    for r in rows:
        print(args.board,args.advance,r['first'],len(r['edges']),r['start'],r['end'])


if __name__=='__main__':
    main()
