"""Shift only the unsent command 33 by -320 to +319 cycles before resuming.

Use the 34-command heated replay, stopping the interpreter at the end of
the eighteenth UDR read of command 33. Probe both TX orderings when tied.
This is a finite service test for that prefix, not a whole-job guarantee.
"""
from collections import deque
import json
import os
from pathlib import Path
import runpy
import sys
from unittest.mock import patch

RUN = runpy.run_path(str(Path(__file__).with_name('task0032-single-resume.py')))['run']
AT = 6422282
START = AT - 616
INDEX = 32 * 18
OFFSETS = range(-320, 320)


class Collected(Exception):
    pass


def move(host, delta):
    rx = host.rx
    assert len(rx.frames) == 34*18 and len(host.scheduled) == 34
    assert len(rx.reads) == INDEX and not (rx.pending_read or rx.fifo or rx.shift or rx.dropped)
    assert len(host.received) == 32 and host.outstanding == 36 and host.peak == 126
    assert host.credit == 127 and host.frame_period == 18*800
    cmd = host.scheduled[32]
    assert cmd['wireStart'] == START and cmd['queued'] < rx.last_cycle < START+delta
    assert host.scheduled[33]['wireStart'] == 8000000
    assert rx.frames[INDEX-1]['complete'] < rx.last_cycle
    pending = list(rx.events)
    assert len(pending) == 72
    for j in range(18):
        t = START + j*640
        i = INDEX + j
        row = rx.frames[i]
        assert row['start'] == t and row['complete'] == t+616 and row['value'] == host.frames[32][j]
        assert pending[2*j:2*j+2] == [(t, 'start', i), (t+616, 'complete', i)]
        row.update(start=t+delta, complete=t+delta+616)
    assert host.tail_release == (32, START)
    host.tail_release = (32, START+delta)
    cmd['wireStart'] += delta
    cmd['lastFrameComplete'] += delta
    rx.events = deque([(t+delta, k, i) for t,k,i in pending[:36]] + pending[36:])
    assert rx.events[-37][0] == cmd['lastFrameComplete'] < rx.events[-36][0] == 8000000


def probe(late, tx, replay):
    from usart_rx import UsartRx
    fill, advance = late._fill, UsartRx.advance
    host = active = None
    samples = []

    def remember(self, now):
        nonlocal host
        host = self
        fill(self, now)

    def visit(rx, cycle):
        nonlocal active
        advance(rx, cycle)
        if active is None:
            if cycle < START-2048:
                return
            assert host.rx is rx and cycle < START-320 and rx.peripheral_first
            for delta in OFFSETS:
                read, write = os.pipe()
                pid = os.fork()
                if pid == 0:
                    os.close(read)
                    active = (delta, write)
                    move(host, delta)
                    return
                os.close(write)
                child, status = os.waitpid(pid, 0)
                data = os.read(read, 4096)
                os.close(read)
                assert child == pid and status == 0 and data, (delta, status)
                samples.append(json.loads(data))
            raise Collected
        delta, write = active
        assert cycle < START+50000
        assert not rx.dropped, (delta, rx.dropped)
        if len(rx.reads) == INDEX+18:
            rows = rx.reads[INDEX:]
            for j, r in enumerate(rows):
                assert r['id'] == INDEX+j and r['complete'] == AT+delta+j*640 and r['status'] == 0
            slack, index = min((rows[j+2]['complete']-r['readComplete'], j+1)
                               for j,r in enumerate(rows[:-2]))
            data = [slack, delta, index, rx.max_shift_hold]
            os.write(write, json.dumps(data).encode())
            os._exit(0)

    try:
        with patch.object(late, '_fill', remember), patch.object(UsartRx, 'advance', visit):
            replay(tx)
    except Collected:
        return samples
    finally:
        if active is not None:
            os._exit(1)
    raise AssertionError('missing RX branch')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit(__doc__)
    board = sys.argv[3]
    results = RUN(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), board, 34, AT, 8000000, probe)
    assert len(results) == (2 if board=='RF2000-Single' else 1)
    expected = ([21, -100, 1, 0] if board == 'RF2000-Single' else [374, 246, 1, 0])
    for result in results:
        assert [x[1] for x in result] == list(OFFSETS)
        assert all(slack > 0 and shift == 0 for slack,delta,j,shift in result)
        assert min(result) == expected
        print(board, len(result), 'center', result[320], 'worst', min(result), 'releaseProof=false')
