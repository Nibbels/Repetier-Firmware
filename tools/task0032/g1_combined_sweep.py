#!/usr/bin/env python3
"""RF2000 paced comment-load sweep on the same six accepted straight moves."""
import argparse
import hashlib
import json
from pathlib import Path
import zlib

from g1_combined import Cut
from g1_combined_long import Long
from g1_stream_linked import trial, load_inputs
from g1_ratio_matrix import SHA,DIGEST
from usart_tx import replay_store_orders


class RxStop(Exception):
    """First ISR loss store, before subsequent recovery."""


class Sweep(Long):
    def __init__(self,args):
        super().__init__(argparse.Namespace(start=65536+args.offset,credit=127,finish=940,feed=args.feed,
                                           advance=args.advance,power=True,kind='track'))
        self.name='sweep'

    def host(self,rx,frames):
        assert self.name=='sweep'
        self.name='long'
        host=super().host(rx,frames)
        self.name='sweep'
        assert self.tail==b';xxxxxx\n'*1250
        self.credit_host=host
        return host

    def setup(self,fg,spans,pulses,publications):
        super().setup(fg,spans,pulses,publications)
        store=fg.mesh_service.store
        c=fg.c
        loss=c.img.addr('UsbSerial::lossFlags_')
        clock=fg.clock
        per=fg.peripherals

        def observe(addr,value):
            store(addr,value)
            if addr==loss and value:
                assert clock.rx_active is not None and not c.flag(7)
                base=fg.rx_base
                raise RxStop(dict(cycle=clock.now(),pc=hex(clock.instruction_pc),
                    flags=value,head=c.mem[base+128],tail=c.mem[base+129],
                    reads=clock.rx.reads,consumed=fg.rx_reads,acks=self.credit_host.received,
                    commands=self.credit_host.scheduled,activations=fg.planner.activations,
                    drops=clock.rx.dropped,grants=per.power.grants,
                    powered=bool(c.mem[0x25]&16),watchdog=per.watchdog_resets,
                    fault=per.get('heaterLeaseFailed'),main=fg.rounds,
                    xyzEdges=fg.planner.physical_edges,pulses=pulses))
        fg.mesh_service.store=observe


def main():
    if not __debug__:
        raise RuntimeError('Assertions required')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive',type=Path,required=True)
    parser.add_argument('--evidence',type=Path,required=True)
    parser.add_argument('--advance',choices=('off','on'),required=True)
    parser.add_argument('--feed',type=int,required=True)
    parser.add_argument('--offset',type=int,choices=(0,640,4096,16000),default=0)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    args.out.unlink(missing_ok=True)
    assert hashlib.sha256(args.archive.read_bytes()).hexdigest()==DIGEST
    board='RF2000'
    mod,image,summary,irq,link,_=load_inputs(args.evidence,args.archive,board)
    assert summary['sha']==SHA

    def identity():
        return {name:hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
                for name in ('g1_combined_sweep.py','g1_combined_long.py','g1_combined.py','g1_stream_linked.py',
                             'mesh_host_credit.py','mesh_powered.py')}
    sources=identity()

    def capture(tx):
        work=Sweep(args)
        try:
            row=dict(trial(mod,image,irq,link,work.name,tx,workload=work),status='completed')
        except Cut as stop:
            row=dict(status='progress-cut',cut=stop.args[0])
        except RxStop as stop:
            row=dict(status='rx-loss',loss=stop.args[0])
        return work.case,row
    results=replay_store_orders(capture)
    assert sources==identity() and all(case==results[0][0] for case,_ in results)
    doc=dict(sources=sources,work=results[0][0],kind='sweep',credit=127,board=board,
             advance=args.advance,rows=[r for _,r in results],
             elf=summary['targets'][board]['elf_sha256'],testedMerge=SHA,
             archiveSha256=DIGEST,releaseProof=False)
    args.out.write_bytes(zlib.compress(json.dumps(doc,separators=(',',':')).encode(),2))
    print(board,args.advance,args.feed,[r['status'] for _,r in results])


if __name__=='__main__':
    main()
