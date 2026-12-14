#!/usr/bin/env python3
"""500 ms of paced RX traffic during already accepted 512:64 X/E moves."""
import argparse
import hashlib
import json
from pathlib import Path
import zlib

from g1_combined import Work, Cut
from g1_stream_linked import trial, load_inputs
from g1_ratio_matrix import SHA,DIGEST,BOARDS
from usart_tx import replay_store_orders


class Long(Work):
    def host(self,rx,frames):
        # Keep the six identical real G1s. Only change the subsequent
        # transport train after the actual command ACKs have been received.
        if self.name=='control':
            return super().host(rx,frames)
        assert self.name=='long'
        self.name='rx'
        host=super().host(rx,frames)
        self.name='long'
        host.transport_only=self.tail=b';xxxxxx\n'*1250
        return host


def main():
    if not __debug__:
        raise RuntimeError('Assertions required')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive',type=Path,required=True)
    parser.add_argument('--evidence',type=Path,required=True)
    parser.add_argument('--board',choices=BOARDS,required=True)
    parser.add_argument('--advance',choices=('off','on'),required=True)
    parser.add_argument('--kind',choices=('control','long'),required=True)
    parser.add_argument('--feed',type=float,default=30)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    args.out.unlink(missing_ok=True)
    assert hashlib.sha256(args.archive.read_bytes()).hexdigest()==DIGEST
    mod,image,summary,irq,link,_=load_inputs(args.evidence,args.archive,args.board)
    assert summary['sha']==SHA

    def identity():
        return {name:hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
                for name in ('g1_combined_long.py','g1_combined.py','g1_stream_linked.py',
                             'mesh_host_credit.py','mesh_powered.py')}
    sources=identity()

    def capture(tx):
        work=Long(argparse.Namespace(start=65536,credit=127,finish=940,feed=args.feed,
                                    advance=args.advance,power=True,kind='track'))
        work.name=args.kind
        try:
            row=dict(trial(mod,image,irq,link,work.name,tx,workload=work),status='completed')
        except Cut as stop:
            row=dict(status='progress-cut',cut=stop.args[0])
        return work.case,row
    results=replay_store_orders(capture)
    assert sources==identity() and all(case==results[0][0] for case,_ in results)
    doc=dict(sources=sources,work=results[0][0],kind=args.kind,credit=127,board=args.board,
             advance=args.advance,rows=[r for _,r in results],
             elf=summary['targets'][args.board]['elf_sha256'],testedMerge=SHA,
             archiveSha256=DIGEST,releaseProof=False)
    args.out.write_bytes(zlib.compress(json.dumps(doc,separators=(',',':')).encode(),2))
    print(args.board,args.advance,args.kind,[r['status'] for _,r in results])


if __name__=='__main__':
    main()
