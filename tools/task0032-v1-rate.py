"""Measure actual arrival and ACK spans separately on the heated #2943 replay.

This negative control must fail on an improved trace that no longer misses
the target, so the shortfall is reviewed instead of becoming a release gate.
The wire data is real. The server timing, prior state and AVR are modelled.
"""
import json
from pathlib import Path
import runpy
import sys
from unittest.mock import patch

import g1_stream_linked as stream

CLOCK = 16_000_000
TARGET = 20_000
SIZE = 19
PERIOD = SIZE * CLOCK // TARGET


def measure(row):
    h = row['hostCredit']
    commands, acks, work = h['commands'], h['acknowledgements'], row['commandExecutionCosts']
    assert len(commands) == len(acks) == len(work) == 256
    assert row['plannedOfferedBytesPerSecond'] == TARGET
    assert row['actualRx']['udrReads'] == row['actualRx']['softwareRingConsumedBytes'] == 256*SIZE
    assert h['minimumFrameStartPeriodCycles'] == PERIOD and h['fixedTailRelease'] is None
    assert h['limit'] == 127 and h['peakReservedBytes'] == 6*SIZE
    assert row['inputFrameSha256'] == '5099457754f6dcf076016d4302b2875794c3ed37436b1a0df6ba0bcb56ecbff7'
    rx = [c['lastFrameComplete'] for c in commands]
    ack = [a['receivedAt'] for a in acks]
    dispatch = [w['end'] for w in work]
    for i, c in enumerate(commands):
        assert c['bytes'] == SIZE and c['line'] == acks[i]['line'] == i+1
        assert work[i]['line'] == i+15
        assert rx[i] == c['wireStart'] + SIZE*640 - 24
        assert rx[i] < ack[i] and rx[i] < dispatch[i]
        if i >= 6:
            assert c['wireStart'] > ack[i-6]
    for series in (rx, ack, dispatch):
        assert all(x < y for x, y in zip(series, series[1:]))
    # Completion-to-completion intervals. The first 64 and last 64
    # commands contribute no payload to the middle 128.
    def rate(n, cycles):
        return round(n * SIZE * CLOCK / cycles, 2)

    def span(series):
        return series[191] - series[63]

    first = commands[0]['wireStart']
    assert rx[-1] - first > 256*PERIOD
    assert span(rx) > 128*PERIOD
    assert span(ack) > 128*PERIOD
    # Exclusive work of the same 128 commands, measured between two
    # dispatch returns. IRQ cost and queue stalls are not inferred.
    own = sum(w['ownCycles'] for w in work[64:192])
    assert 0 < own <= span(dispatch)
    # Partition exactly N79..N206, not the longer ACK span. Count
    # foreground-only helper time. A distinct refill measurement is
    # impossible where the compiler has inlined it into preparation.
    calls = row['actualPlanner']['completedCalls']
    parts = {'prepare': 0, 'lookahead': 0}
    count = dict.fromkeys(parts, 0)
    names = {'MotionPlanner::prepareCheckedMove(': 'prepare',
             'MotionPlanner::updateLookahead(': 'lookahead'}
    for command in work[64:192]:
        selected = sorted((c for c in calls if c['line'] == command['line']
                           and c['kind'] in names), key=lambda c: c['start'])
        cursor = command['start']
        assert sum(c['kind'] == 'MotionPlanner::prepareCheckedMove(' for c in selected) == 1
        for c in selected:
            assert cursor <= c['start'] < c['end'] <= command['end']
            cursor = c['end']
            key = names[c['kind']]
            parts[key] += c['ownBodyCycles']
            count[key] += 1
    assert count['prepare'] == 128 and count['lookahead'] > 0
    residual = own - sum(parts.values())
    assert residual >= 0
    costs = stream.attribute_window(row['actualForeground'], row['actualCommands'],
                                    row['irqSpans'], dispatch[63], dispatch[191])['exclusiveObservedCycles']
    assert costs['g1Execution'] == own and sum(costs.values()) == span(dispatch)
    print('MIDDLE', json.dumps(dict(board=row['board'], calls=count, own=parts,
          otherG1=residual, partition=costs, total=span(dispatch),
          budget=128*PERIOD, releaseProof=False), sort_keys=True), flush=True)
    detail = runpy.run_path(str(Path(__file__).with_name('task0032-v1-detail.py')))
    detail['measure'](row, parts, residual, costs)
    gaps = [b-a-PERIOD for a,b in zip(rx,rx[1:])]
    assert min(gaps) >= 0 and sum(gaps) == rx[-1] - rx[0] - 255*PERIOD
    fastest = min(rx[i+32]-rx[i] for i in range(224))
    print('RATE', json.dumps(dict(board=row['board'], bytes=256*SIZE,
          fullRxBps=rate(256, rx[-1]-first), fullAckBps=rate(256, ack[-1]-first),
          middleRxBps=rate(128, span(rx)), middleAckBps=rate(128, span(ack)),
          middleDispatchBps=rate(128, span(dispatch)), middleG1Own=own,
          middleBudget=128*PERIOD, middleRxCycles=span(rx),
          fastest32RxBps=rate(32, fastest), delayedFrames=sum(g>0 for g in gaps),
          creditDelayCycles=sum(gaps), releaseProof=False),sort_keys=True), flush=True)


if __name__ == '__main__':
    if not __debug__ or sys.argv[-1] not in ('all60', 'all75'):
        raise SystemExit('Require assertions and a full trace')
    original = stream.trial
    checked = []

    def inspect(*args, **kwargs):
        row = original(*args, **kwargs)
        helper = runpy.run_path(str(Path(__file__).with_name('task0032-v1-balance.py')))
        helper['report'](row, sys.argv[-1])
        if sys.argv[-1] == 'all75':
            measure(row)
        checked.append(row['board'])
        return row

    # Only the v2 trace publishes exactly one requested E step on
    # every line. Its short X segments project gain on the unrounded
    # X distance. Keep the existing ELF-pinned oracle and pulse checks.
    replay = 'task0032-v1-series.py'
    if sys.argv[-2:] == ['RF2000v2', 'all75']:
        replay = 'task0032-v1-reverse.py'
    with patch.object(stream, 'trial', inspect):
        runpy.run_path(str(Path(__file__).with_name(replay)), run_name='__main__')
    assert checked and set(checked) == {sys.argv[-2]}
