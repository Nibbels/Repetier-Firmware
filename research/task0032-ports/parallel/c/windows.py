"""X44 V1. Latest credited wire ends relative to a running XY move.

Use from research/task0032-ports with assertions. No credit for an unissued
ACK, another move, end braking, planner work, or an earlier empty UART.
"""
import json
from struct import pack, unpack

from joint import solo_host_frames as frames

FRAME = 640
CAPACITY = 63
# Minimum *interior* spacing under the period and timer hypotheses.
# Plain path, no E-bit assumption, continued queued primary axis only.
GAP = {'X': 1072 + 383 + 27, 'Y': 1072 + 388 + 25}
SPAN = 22


def profile():
    """Buffered PTY sequence and the extra M140 of the heated replay."""
    limit, rows = frames.make('buffer')
    assert limit == 5
    rows.append(frames.encoded(pack('<HHBi', 0x483, 232, 140, 0)))
    assert len(rows) == 218 and sum(map(len, rows)) == 3980
    return dict(enumerate(rows, 15))


def steps(v):
    def f32(x):
        return unpack('<f', pack('<f', x))[0]
    return int(f32(f32(v) * f32(152.38)) + 0.5)


def geometry(packets):
    """Movement step counts by N. Keep M105 in the credit sequence."""
    xy = {'X': steps(9.4), 'Y': 0}
    moves, polls = {}, []
    for n in range(16, 229):
        raw = packets[n]
        if raw == frames.encoded(pack('<HHB', 0x83, n, 105)):
            polls.append(n)
            continue
        i = len(moves)
        assert frames.host.verify_move(raw, n, i) == 1
        axis, value, _ = frames.host.MOVES[i]
        edges = None
        if axis in xy:
            dest = steps(value / 100)
            edges = abs(dest - xy[axis])
            xy[axis] = dest
        moves[n] = (axis, edges)
    assert len(moves) == 209 and polls == [58, 109, 160, 211]
    assert packets[229] == b'N229 M400*46\n'
    return moves


def credit_edges(packets, width):
    """Each full window fits separately, also at M400 and across N99/N100."""
    if type(width) is not int or width not in (5, 6):
        raise ValueError('Expected five credits or the six-credit sensitivity')
    spans = {}
    for first in packets:
        total = sum(len(packets[i]) for i in range(first, min(first + width, 233)))
        if total > 127:
            raise ValueError('Byte limit binds before packet limit')
        spans[first] = total
    return spans


def bound(packets, n, edges, gap, width, depth=CAPACITY, reaction=FRAME):
    """Min. clocks remaining to the last edge when each later packet ends.

    An older ACK still in software must precede all later ACK bytes through
    n. Count at most one occupied UDR on entry and one TX per complete
    ledger, then leave two full frames for UDR and shifter. A nonpositive
    margin does not establish a late arrival.
    """
    if not all(type(v) is int for v in (n, edges, gap, width, depth, reaction)) or not (
            16 <= n <= 228 and 2 <= edges and gap > FRAME + SPAN and width in (5, 6)
            and len(b'ok %d\r\n' % n) <= depth <= CAPACITY and reaction >= 0):
        raise ValueError('Invalid interval or credit')
    end = (edges - 1) * gap
    rows = {}
    for j in range(n + 1, min(n + width, 232) + 1):
        ack = j - width
        if ack >= 15:
            later = sum(len(b'ok %d\r\n' % k) for k in range(ack + 1, n + 1))
            old = max(0, depth - later)
            w = old + 1 if old else 0
            if w >= edges:
                break
            before = (edges - w) * gap - SPAN if w else (edges - 1) * gap
            end = min(end, before - 2 * FRAME - reaction)
        end -= len(packets[j]) * FRAME
        rows[j] = end
    return rows


def running(width):
    data = profile()
    moves = geometry(data)
    spans = credit_edges(data, width)
    margins = {'X': [], 'Y': []}
    by_axis = {'X': [], 'Y': []}
    next_move = []
    for n, (axis, edges) in moves.items():
        if axis in GAP:
            anchor = n
            row = bound(data, n, edges, GAP[axis], width)
            margins[axis].append((row, n))
            after = next((j for j in moves if j > n and moves[j][0] in GAP), 229)
            by_axis[axis].append((row[after], n, after))
        # For a Z change the last XY already supplied this next command.
        target = next((j for j in moves if j > n), 229)
        next_move.append((row[target], anchor, target))
    result = {}
    for axis, items in margins.items():
        count = min(sum(v > 0 for v in r.values()) for r, _ in items)
        end = min((r[n + count], n, n + count) for r, n in items)
        result[axis] = dict(lines=len(items), guaranteed=count, margin=end,
                            nextXY=min(by_axis[axis]))
    assert len(next_move) == 209 and min(next_move)[0] > 0
    return dict(fullWindows=len(data) - width + 1, peak=max(spans.values()),
                commandOrM400=min(next_move), **result)


def check():
    five, six = running(5), running(6)
    assert five['commandOrM400'] == (6688, 108, 111)
    assert six['commandOrM400'] == (18568, 108, 111)
    assert five['X']['nextXY'] == (40732, 57, 59)
    return dict(buffer=five, sixSensitivity=six,
                conditional=True, runHistory=False, releaseProof=False)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Assertions required')
    print(json.dumps(check(), sort_keys=True))
