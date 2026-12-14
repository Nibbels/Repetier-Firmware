#!/usr/bin/env python3
"""Inject a foreground stall before the second watchdog decision, IRQs live.

This is an external fault in the CPU model. Keep the image, peripherals,
interrupt arbitration, PWM and both independent deadlines intact. No
hardware action. Capture ends before the unsupported TIMSK3 store.
"""
from argparse import ArgumentParser, Namespace
from hashlib import sha256
import json
from pathlib import Path
import zlib

from g1_combined import Work, Cut, SHA, DIGEST, BOARDS, trial, load_inputs, replay_store_orders
from g1_combined_check import cutoff, reject


class Stalled(Work):
    def setup(self, fg, spans, pulses, publications):
        super().setup(fg, spans, pulses, publications)
        per = fg.peripherals
        clock = fg.clock
        original = fg.boundary
        self.stall = dict(start=None, idlePairs=0)

        def boundary(pc):
            original(pc)
            if pc != fg.feed or len(per.watchdog_resets) != 1:
                return
            # At the linked feed entry, the first pass has completed,
            # the second grant is live, and its feed has not executed.
            assert fg.c.flag(7) and len(per.power.grants) == 2
            assert fg.active[-1]['function'] == fg.feed
            if self.stall['start'] is None:
                self.stall.update(start=clock.now(), pc=hex(pc),
                                  mask=fg.c.mem[0x71], duty=fg.c.mem[per.power.duty])
            # Replace only this foreground instruction with successive
            # two-cycle waits. Reapply the post-RETI deferral on reentry.
            fg.boundary = original
            try:
                while True:
                    fg.c.cy += 2
                    self.stall['idlePairs'] += 1
                    clock.previous = False
                    clock.boundary(pc)
            finally:
                fg.boundary = boundary

        fg.boundary = boundary


def check(p, stall):
    cut = cutoff(p)
    assert (stall['mask'], stall['duty']) == (2, 255)
    assert len(p['watchdog']) == len(p['deadlines']) == 1
    assert len(p['grants']) == 2
    assert cut['lastWdr'] < cut['lastGrant'] <= stall['start'] < cut['deadline']
    assert 199 * 16000 < cut['deadline'] - cut['lastWdr'] <= 200 * 16000
    assert cut['pinLow'] - cut['deadline'] < 34 * 16000
    assert sum(b - max(a, stall['start']) for a,b in p['foreground']
               if b > stall['start']) == 2 * stall['idlePairs'] > 0
    return cut


def run(archive, evidence, board, out, feed=75):
    assert sha256(archive.read_bytes()).hexdigest() == DIGEST
    mod,image,summary,irq,link,_ = load_inputs(evidence, archive, board)
    assert summary['sha'] == SHA
    args = Namespace(kind='track', advance='on', start=65536, finish=840,
                     feed=feed, power=True, credit=127)

    def capture(tx):
        work = Stalled(args)
        try:
            trial(mod,image,irq,link,work.name,tx,credit=127,workload=work)
        except Cut as exc:
            return dict(cut=exc.args[0],stall=work.stall)
        raise AssertionError('missing cut')

    row, = replay_store_orders(capture)
    elf = summary['targets'][board]['elf_sha256']
    row.update(board=board,feed=feed,elf=elf,sha=SHA,digest=DIGEST,
               source=sha256(Path(__file__).read_bytes()).hexdigest())
    out.write_bytes(zlib.compress(json.dumps(row,separators=(',',':')).encode(),2))
    return verify(out,board,feed,elf)


def verify(out,board,feed,elf):
    data = out.read_bytes()
    saved = json.loads(zlib.decompress(data))
    assert (saved['board'],saved['feed'],saved['elf'],saved['sha'],saved['digest']) == (
        board,feed,elf,SHA,DIGEST)
    assert saved['source'] == sha256(Path(__file__).read_bytes()).hexdigest()
    p, stall = saved['cut'], saved['stall']
    test = lambda: check(p, stall)
    result = test()
    rejected = sum(reject(test, p, k, v) for k,v in (
        ('duty',255), ('flag5',p['flag5'] & ~2), ('flag3',p['flag3'] | 2),
        ('fault',0), ('heaterEdges',p['heaterEdges'][:1]),
        ('watchdog',p['watchdog']*2)))
    rejected += reject(test, stall, 'idlePairs', stall['idlePairs']+1)
    assert rejected == 7
    return dict(board=board,feed=feed,sha=SHA,digest=DIGEST,
                elf=elf,cut=result,stall=stall,
                captureSha256=sha256(data).hexdigest(),rejected=rejected,releaseProof=False)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('--archive',type=Path,required=True)
    parser.add_argument('--evidence',type=Path,required=True)
    parser.add_argument('--board',choices=BOARDS,required=True)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--feed',type=int,choices=(75,150),default=75)
    a=parser.parse_args()
    print(json.dumps(run(a.archive,a.evidence,a.board,a.out,a.feed)))
