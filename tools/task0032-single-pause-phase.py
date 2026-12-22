"""Shift only the unsent command 33 by -320 to +319 cycles before resuming.

Use the 34-command heated replay, stopping the interpreter at the end of
the eighteenth UDR read of command 33. Probe both TX orderings when tied.
An optional fourth argument (100, 99, 98, 90 in tenths of a mm/s)
instead shifts both contiguous final frames around that feed's first
read minimum and runs the unshifted parent through the last ACK.
This is a finite service test for that prefix, not a whole-job guarantee.
"""
from collections import deque
import json
import os
from pathlib import Path
import runpy
import sys
from unittest.mock import patch

RESUME = runpy.run_path(str(Path(__file__).with_name('task0032-single-resume.py')))
RUN = RESUME['run']
AT = 6422282
START = AT - 616
INDEX = 32 * 18
OFFSETS = range(-320, 320)


class Collected(Exception):
    pass


def move(host, delta, start, burst):
    rx = host.rx
    assert len(rx.frames) == 34*18 and len(host.scheduled) == 34
    assert len(rx.reads) == INDEX and not (rx.pending_read or rx.fifo or rx.shift or rx.dropped)
    assert 27 <= len(host.received) <= 32 and host.outstanding == 18*(34-len(host.received))
    assert host.credit == 127 and host.peak == 126
    assert host.frame_period == (18*640 if burst else 18*800)
    if not burst:
        assert len(host.received) == 32 and host.scheduled[33]['wireStart'] == 8000000
    assert host.tail_release == (32, start)
    assert rx.frames[INDEX-1]['complete'] < rx.last_cycle < start+delta
    assert host.scheduled[31]['wireStart']+18*800 <= start+delta
    host.tail_release = (32, start+delta)
    pending = list(rx.events)
    assert len(pending) == 72
    width = 36 if burst else 18
    for j in range(width):
        t = start+j*640
        i = INDEX+j
        row = rx.frames[i]
        assert row['start'] == t and row['complete'] == t+616 and row['value'] == host.frames[i//18][i%18]
        assert pending[2*j:2*j+2] == [(t, 'start', i), (t+616, 'complete', i)]
        row.update(start=t+delta, complete=t+delta+616)
    for k in range(width//18):
        cmd = host.scheduled[32+k]
        assert cmd['wireStart'] == start+k*18*640 and cmd['queued'] < rx.last_cycle
        cmd['wireStart'] += delta
        cmd['lastFrameComplete'] += delta
    rx.events = deque([(t+delta, k, i) for t,k,i in pending[:2*width]] + pending[2*width:])
    if burst:
        host.next_start += delta
        assert rx.events[-1][0] == host.scheduled[-1]['lastFrameComplete'] == host.next_start-24
    else:
        assert rx.events[-37][0] == host.scheduled[32]['lastFrameComplete'] < rx.events[-36][0] == 8000000


def probe(late, tx, replay, *, start=START, burst=False):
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
            if samples or cycle < start-2048:
                return
            assert host.rx is rx and cycle < start-320 and rx.peripheral_first
            for delta in OFFSETS:
                read, write = os.pipe()
                pid = os.fork()
                if pid == 0:
                    os.close(read)
                    active = (delta, write)
                    move(host, delta, start, burst)
                    return
                os.close(write)
                child, status = os.waitpid(pid, 0)
                data = os.read(read, 4096)
                os.close(read)
                assert child == pid and status == 0 and data, (delta, status)
                samples.append(json.loads(data))
            if burst:
                return
            raise Collected
        delta, write = active
        assert cycle < start+50000
        assert not rx.dropped, (delta, rx.dropped)
        if len(rx.reads) == INDEX+(36 if burst else 18):
            rows = rx.reads[INDEX:]
            for j, r in enumerate(rows):
                assert r['id'] == INDEX+j and r['complete'] == start+616+delta+j*640 and r['status'] == 0
            slack, index = min((rows[j+2]['complete']-r['readComplete'], j+1)
                               for j,r in enumerate(rows[:-2]))
            data = [slack, delta, index, rx.max_shift_hold]
            if burst:
                gaps = [rows[j+2]['complete']-r['readComplete'] for j,r in enumerate(rows[:-2])]
                data.extend([gaps[0], min(gaps[1:]), min(gaps[16:18]), min(gaps[18:]),
                             max(r['readComplete']-r['complete'] for r in rows[-2:])])
            os.write(write, json.dumps(data).encode())
            os._exit(0)

    try:
        with patch.object(late, '_fill', remember), patch.object(UsartRx, 'advance', visit):
            full = replay(tx)
            if burst:
                assert len(samples) == len(OFFSETS)
                return samples, full
    except Collected:
        return samples
    finally:
        if active is not None:
            os._exit(1)
    raise AssertionError('missing RX branch')


# Minimum slack at the first byte, bytes 2..34, bytes 17/18,
# bytes 19..34, maximum latency at 35/36, peak pending in the full run.
EXPECTED = {
    'RF2000-Single': {100:(21,259,1039,680,336,5), 99:(109,347,1243,831,52,5),
                      98:(214,535,1243,828,108,7), 90:(109,347,1197,831,107,5)},
    'RF2000-X44': {100:(291,736,1197,736,320,6), 99:(206,525,1243,819,37,5),
                   98:(202,523,1243,819,42,7), 90:(97,335,1197,820,94,5)},
}


def paired(harness, evidence, board, feed):
    expected = EXPECTED[board][feed]
    if feed == 100:
        at = 6422182 if board == 'RF2000-Single' else 8388554
    else:
        at = RESUME['FEEDS'][board, feed][2]

    def observe(late, tx, replay):
        return probe(late, tx, replay, start=at-616, burst=True)

    results = RUN(harness, evidence, board, 34, at if feed == 100 else 0, 0,
                  observe, feed10=feed, burst=True)
    assert len(results) == (2 if board == 'RF2000-Single' and feed == 100 else 1)
    for trials, full in results:
        assert [x[1] for x in trials] == list(OFFSETS)
        assert all(x[0] == min(x[4], x[5]) > 0 and x[3] == 0 for x in trials)
        assert min(trials)[:4] == [expected[0], 0, 1, 0]
        measured = tuple(min(x[j] for x in trials) for j in range(4,8))
        assert measured + (max(x[8] for x in trials), full[1]) == expected
        assert full[0] == expected[0] and full[4] > at+35*640
        print('BURST', board, feed, len(trials), expected, full, 'releaseProof=false')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) not in (4,5):
        raise SystemExit(__doc__)
    board = sys.argv[3]
    if len(sys.argv) == 5:
        paired(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), board, int(sys.argv[4]))
        raise SystemExit(0)
    results = RUN(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), board, 34, AT, 8000000, probe)
    assert len(results) == (2 if board=='RF2000-Single' else 1)
    expected = ([21, -100, 1, 0] if board == 'RF2000-Single' else [374, 246, 1, 0])
    for result in results:
        assert [x[1] for x in result] == list(OFFSETS)
        assert all(slack > 0 and shift == 0 for slack,delta,j,shift in result)
        assert min(result) == expected
        print(board, len(result), 'center', result[320], 'worst', min(result), 'releaseProof=false')
