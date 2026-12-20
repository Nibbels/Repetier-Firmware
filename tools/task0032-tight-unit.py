"""Complete the two tight V2 restarts through the added command's ACK.

In each *specific* maximum first-read gap, try every integer arrival
that leaves less than the reference's 92 clocks of FIFO2 slack. These
are isolated schedules, not a universal latency or hardware certificate.
The optional centered control keeps the absolute arrival times from
RF2000v2 at OCR0B=64 and checks the new reads and credits separately.
Use one POSIX child at a time to replay the shared AVR prefix without
copying or synthesizing CPU state. A failure or missing result is fatal.
"""
from collections import deque
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from unittest.mock import patch
from zipfile import ZipFile

import g1_stream_linked as stream
import late_frontier as lf
from nested_e_linked import receiver_result
from usart_tx import UsartTx
from warmup_observer import observe_warmups


# Prior G1 count, first completion, first UDR read end, queued at,
# ACKs still open at wire start, final ACK, prefix payload hash.
CASES = {
    'RF2000v2': (16, 6422386, 6423658, 1989824, 0, 6451648,
        'fe135f00390bcccace58ebdfc65460dcc6a2dc2ccd286a24d2ac0c41b44ce41c'),
    'RF2000': (48, 3669999, 3671189, 3657665, 6, 3994240,
        '9be8eca493f4ddbceb5114508c1d62e85130691633ce81b036ba39f1a667fa8e'),
}


class SweepDone(Exception):
    pass


def check(evidence, archive, board, *, centered=False, matched=False):
    if matched:
        assert board == 'RF2000v2' and not centered
    n, first, read, queued, earlier, ack, frame_hash = CASES[board]
    if centered:
        assert board == 'RF2000v2'
        queued = 1992576
    base_slack = first + 1280 - read
    assert 0 < base_slack < 92
    phases = 92 - base_slack
    assert phases == (84 if board == 'RF2000v2' else 2)
    assert sha256(archive.read_bytes()).hexdigest() == os.environ['ZIP_SHA']
    with ZipFile(archive) as z:
        for path in ('summary.json', 'task0032/irq-cpu.json', 'task0032/linked-transport.json',
                     board+'/symbols.txt', board+'/disassembly.txt'):
            assert (evidence/path).read_bytes() == z.read(path)
    mod, img, summary, irq, transport, _ = stream.load_inputs(evidence, archive, board)
    assert summary['sha'] == os.environ['TARGET_SHA']
    gate = irq['17']['pendingAdvanceGate']
    assert gate['idleCorrectionReturnGate'] and gate['idleCorrectionAdmissionGate']
    assert transport['rx'] and all(r['first_read'] == [33] and r['reads'] == 1 for r in transport['rx'])
    name = 'late-frontier'
    grants = lf.GRANTS[n] + 1
    stream.CASES[name] = dict(count=n+1, xQuantum=256/n, eQuantum=112/n, prefixSlots=144,
        start=85*16000, finishMs=100*grants+50, scopeMs=100*grants+90, thermalPasses=grants)
    fade = lf.TailFade(40, grants)
    results = []
    offset = 18*n

    class Late(lf.CreditHost):
        phase = None

        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs, tail_release=(n, first-616))

        def sweep(self, now):
            # Line n+1 has already spent its credit. Its first start
            # is still in the future. No other wire events remain.
            assert now < first-616 and self.rx.last_cycle < first-616
            assert self.credit == 127 and self.peak == 126 and self.frame_period == 18*800
            assert len(self.scheduled) == n+1
            if matched:
                assert 0 < self.scheduled[n]['queued'] <= now
            else:
                assert self.scheduled[n]['queued'] == queued
            assert self.scheduled[n]['wireStart'] == first-616
            assert self.next_start == first-616+self.frame_period
            assert self.scheduled[n-1]["wireStart"]+self.frame_period <= first-616
            assert len(self.rx.reads) == offset and len(self.rx.frames) == offset+18
            assert not self.rx.pending and self.rx.shift is None and self.rx.pending_read is None
            assert sha256(b''.join(self.frames[:n])).hexdigest() == frame_hash
            assert all(len(f) == 18 for f in self.frames)
            assert list(self.rx.events) == [
                (first+640*i+delta, kind, offset+i)
                for i in range(18) for delta, kind in ((-616, 'start'), (0, 'complete'))]
            for phase in range(phases):
                r, w = os.pipe()
                pid = os.fork()
                if pid:
                    os.close(w)
                    with os.fdopen(r) as pipe:
                        line = pipe.read()
                    assert os.waitpid(pid, 0) == (pid, 0), (board, phase)
                    result = json.loads(line)
                    assert result['phase'] == phase
                    results.append(result)
                    continue
                os.close(r)
                self.pipe = w
                self.phase = phase
                # Delay only the unsent external frame. No writes to the
                # AVR, previous bytes, credit, TX or ACK accounting.
                self.tail_release = (n, first+phase-616)
                self.scheduled[n]['wireStart'] += phase
                self.scheduled[n]['lastFrameComplete'] += phase
                self.next_start += phase
                self.rx.events = deque((t+phase,k,i) for t,k,i in self.rx.events)
                for frame in self.rx.frames[offset:]:
                    frame['start'] += phase
                    frame['complete'] += phase
                return
            raise SweepDone

        def observe(self, now, tx):
            super().observe(now, tx)
            assert not self.rx.dropped and now < first+500000
            if self.phase is None and now >= first-4096:
                self.sweep(now)
            if len(self.received) != n+1:
                return
            at = first + self.phase
            command = self.report()['commands'][n]
            assert command['wireStart'] == at-616 and command['lastFrameComplete'] == at+17*640
            assert sum(r['receivedAt'] > at-616 for r in self.received[:n]) == earlier
            observed_ack = self.received[-1]['receivedAt']
            assert not self.outstanding and self.peak == 126
            assert observed_ack > command['lastFrameComplete']
            if not centered and not matched:
                assert observed_ack == ack
            info = receiver_result(fade.c, fade.clock)
            assert info['udrReads'] == info['softwareRingConsumedBytes'] == offset+18
            assert not info['lostByteIds'] and not info['dorEvents'] and not info['firmwareLossFlags']
            fifo = info['fifo2Certificate']
            assert fifo['sufficient'] and fifo['allOfferedIdsRead']
            assert bytes(x['value'] for x in info['byteReads']) == b''.join(self.frames)
            tail = info['byteReads'][offset:]
            assert [x['complete'] for x in tail] == [at+640*i for i in range(18)]
            slacks = [b['complete']-a['readComplete'] for a,b in zip(tail, tail[2:])]
            assert 0 < fifo['minimumObservedPairSlackCycles'] <= min(slacks)
            if not centered and not matched:
                assert tail[0]['readComplete'] == read
                assert fifo['minimumObservedPairSlackCycles'] == min(slacks) == slacks[0] == base_slack+self.phase
            assert min(slacks[1:]) > 0
            with os.fdopen(self.pipe, 'w') as pipe:
                json.dump(dict(phase=self.phase, slack=slacks[0], later=min(slacks[1:]),
                               ack=observed_ack, fifo=fifo['minimumObservedPairSlackCycles']), pipe)
            os._exit(0)

    # A TX tie is unexpected for these schedules and fails the test.
    with patch.object(stream, 'CreditHost', Late), observe_warmups():
        try:
            stream.trial(mod, img, irq, transport, name, UsartTx(), slope=fade)
        except SweepDone:
            if matched:
                # The input phases are fixed. Queue, read and ACK times are outputs
                # of the new binary. Preserve all per-phase wire and FIFO checks.
                assert len(results) == phases == 84
                assert [r['phase'] for r in results] == list(range(84))
                worst = min(results, key=lambda r: r['slack'])
                assert worst['slack'] > 0
                print('MATCHED84', json.dumps(dict(image=summary['sha'], board=board,
                    first=first, last=first+83, phases=84, worst=worst,
                    laterMin=min(r['later'] for r in results),
                    fifoSlack=min(r['fifo'] for r in results),
                    belowOldFirst=sum(r['slack'] < base_slack+r['phase'] for r in results),
                    digest=sha256(json.dumps(results,sort_keys=True,separators=(',',':')).encode()).hexdigest(),
                    prefixHash=frame_hash, releaseProof=False), sort_keys=True))
                return
            if centered:
                assert len(results) == phases == 84
                for i, row in enumerate(results):
                    assert row['phase'] == i and row['ack'] == 6454016
                    assert base_slack+i < 1243 <= row['slack'] <= 1247
                    assert row['later'] == 854+i and row['fifo'] == 622
                digest = sha256(json.dumps(results,sort_keys=True,separators=(',',':')).encode()).hexdigest()
                assert digest == 'cfa51b12b953622a8f13d7352242aa30aa207967d1c7a656ffbd25315fcedac5'
                print('CENTERED', json.dumps(dict(board=board, n=n, phases=len(results), first=first,
                    last=first+phases-1, minSlack=min(r['slack'] for r in results),
                    maxSlack=max(r['slack'] for r in results), laterMin=results[0]['later'],
                    fifoSlack=results[0]['fifo'], ack=results[0]['ack'], credit=126, queued=queued,
                    bytesPerTrial=offset+18, prefixHash=frame_hash, releaseProof=False), sort_keys=True))
                return
            assert [r['slack'] for r in results] == list(range(base_slack, 92))
            print('TIGHT', json.dumps(dict(board=board, n=n, phases=len(results), first=first,
                last=first+phases-1, read=read, minSlack=base_slack, maxSlack=91,
                laterMin=min(r['later'] for r in results), ack=ack, credit=126,
                bytesPerTrial=offset+18, prefixHash=frame_hash, releaseProof=False), sort_keys=True))
            return
    raise AssertionError('ACK sweep did not run')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    source, archive, board, *args = sys.argv[1:]
    assert args in ([], ['matched'])
    check(Path(source), Path(archive), board, matched=bool(args))
