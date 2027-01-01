"""X44 V1. Last admissible burst tail and the fourth start across an ACK boundary."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from joint import solo_window as window, wait_powered as thermal
from .windows import FRAME, profile

# Decoded ACK_RAW in 53128846559 / 164520533550, shared with joint.solo_window_check.
BEFORE = 'abd732075792a2d7ef758ddafb785729ab334478f62f684501697252944d6ced'
AFTER = {'ack': '6c0aa3c336d7cd9f6166b33b695024cfd9c443d9c1a2dd490b025595909a1a60',
         'gap': 'ebfbabe4462f0695013d4e1a300d0eee4d4e7d441054903387b26ba316d0173a'}


def horizon(work, charge_rx):
    """First possible TX and latest last RX excluding three fresh completions.

    Both endpoints are treated as uncharged. Monotone iteration reaches
    the least s satisfying s >= work + prior service in the open interval.
    """
    if type(work) is not int or work <= 0 or type(charge_rx) is not bool:
        raise ValueError('Positive work and explicit RX grid choice required')
    s = work
    while True:
        t = work + (s - 1) // 4096 * 232 + ((s - 1) // FRAME * 66 if charge_rx else 0)
        if t == s:
            return s, s + 2 * FRAME - 1
        assert t > s
        s = t


def bursts(last):
    """Until the *next* credit, late ACK or retry. No inference of a USB delay."""
    buffered = profile()
    rows = {}
    for n in (58, 109, 160, 211):
        assert buffered[n][4] == 105
        rows[n] = []
        for count in (5, 6, 7):
            size = sum(len(buffered[k]) for k in range(n, n + count))
            rows[n].append((size, size * FRAME - last))
    after = {}
    for name in AFTER:
        seq = window.commands(name)
        earlier = b''.join(seq[33:39])
        later = b''.join(seq[39:45])
        assert sha256(earlier).hexdigest() == BEFORE and len(earlier) == 102
        assert sha256(later).hexdigest() == AFTER[name]
        after[name] = len(later), len(later) * FRAME - last
    return dict(polls=rows, afterWait=after)


def ends(remaining, x, lf=None, reaction=FRAME):
    """Earliest four RX ends from TX at 0. Bytes through 'remaining' already credited.

    The next one grant supplies a whole packet, length at least seven. No
    such grant is needed for remaining >= 4. lf is the granting *wire* end.
    """
    if (type(remaining) is not int or not 1 <= remaining <= 127 or
            type(x) is not int or not 1 <= x <= 84 or
            type(reaction) is not int or reaction < 0 or
            lf is not None and (type(lf) is not int or lf < 0)):
        raise ValueError('Invalid RX count, first offset or ACK timing')
    result = [x]
    while len(result) < 4:
        start = result[-1]
        if len(result) == remaining:
            if lf is None:
                break
            start = max(start, lf + reaction)
        result.append(start + FRAME)
    return result


def compare(times, read):
    """The third end tests the strict deadline. The fourth start tests loss."""
    strict = len(times) < 3 or read < times[2]
    fourth = times[3] - 608 if len(times) == 4 else None
    outcome = ('clear' if fourth is None or fourth > read else
               'tie' if fourth == read else 'drop')
    return strict, outcome


def preceding(tx2, x, service):
    """Minimum idle clocks *between* bytes to finish the previous ISR by Timer1.

    tx2 is relative to Timer1. A previous completion in (0,165] would
    already outrank the first TX. An older active RX cannot nest Timer1.
    """
    if any(type(t) is not int for t in (tx2, x, service)) or not (
            1 <= x <= 84 and service in (66, 82) and 0 < tx2 + x - FRAME <= 165):
        raise ValueError('Not the two-TX prefix before any RX in Timer1')
    return tx2 + x - FRAME + service


def gap_before_ack(length, remaining, ack_size, x, idle=0):
    """Lower bound on extra elapsed time between the two LF completions.

    Second TX at zero starts shifting that next ACK's LF. Grant reaction
    is one frame. 'x' ends byte i including at least 'idle' gap clocks.
    """
    i = length - remaining + 1
    if not (1 <= i <= length and ack_size in (7, 8) and 1 <= x <= 84 and idle >= 0):
        raise ValueError('Bad packet position')
    first = x - i * FRAME - idle
    latest_lf = first - FRAME
    return FRAME - latest_lf - ack_size * FRAME


def prefixes():
    timings = [thermal.predict(1, r, tx)['at'] - 40
               for r in (-16, -15, -14, 14, 15, 16) for tx in thermal.GAPS]
    relative = [p + x - FRAME for p in timings for x in range(1, 85)]
    assert min(relative) == 33 and max(relative) == 139
    p = thermal.predict(1, -15, 74)['at'] - 40
    assert p == 672
    minimum = [preceding(p, 1, duration) for duration in (66, 82)]
    assert minimum == [99, 115]
    packet = profile()[63]
    assert len(packet) == 19
    needed = gap_before_ack(len(packet), 3, len(b'ok 59\r\n'), 13)
    assert needed == 7667
    # Charge the gap required before RX1 only if the previous healthy RX
    # has to finish before Timer1. x cancels from the bound in this case.
    joint = {gap_before_ack(len(packet), 3, 7, x, preceding(p, x, 82))
             for x in range(1, 14)}
    assert joint == {7794}
    return dict(previousConservative=[min(relative), max(relative)],
                minIdleForX1=minimum, minExtraTxBeforeLF59=needed, withPreviousRX=joint.pop())


def verify_fifo(root):
    """Independent pinned USART event machine, both equal-cycle orders."""
    receiver = thermal.g.receiver(root)
    read = thermal.predict(1, -15, 74)['first']
    assert read == 1325
    packets = profile()
    totals = {}
    origin = FRAME
    for remaining in (1, 2, 3, 4):
        for lf in (None, FRAME, FRAME + 13, FRAME + 14):
            counts = dict(clear=0, tie=0, drop=0, strict=0)
            for x in range(1, 75):
                times = ends(remaining, x, lf)
                strict, state = compare(times, read)
                counts[state] += 1
                counts['strict'] += strict
                values = packets[63][-remaining:] + packets[64]
                for peripheral in (False, True):
                    rx = receiver([(origin + t - 608, origin + t, values[i])
                                   for i, t in enumerate(times)], peripheral_first=peripheral)
                    assert rx.begin_read(origin + read - 1, origin + read) == values[0]
                    rx.advance(origin + read)
                    loss = state == 'drop' or (peripheral and state == 'tie')
                    assert rx.dropped == ([(origin + times[3] - 608, 2)] if loss else [])
            totals[remaining, lf] = counts
    assert totals[3, None] == dict(clear=74, tie=0, drop=0, strict=29)
    assert totals[3, FRAME] == totals[4, None] == dict(clear=61, tie=1, drop=12, strict=29)
    assert totals[3, FRAME + 13]['tie'] == 13 and totals[3, FRAME + 14]['clear'] == 74
    return dict(cases=len(totals) * 74 * 2, read=read, threeWithoutGrant=totals[3, None],
                threeWithLF640=totals[3, FRAME], threeWithLF653=totals[3, FRAME + 13])


def check(root):
    prefix = min(thermal.predict(0, r, tx)['at'] - 40
                 for r in thermal.REP for tx in thermal.GAPS)
    assert prefix == 672
    grid, free = (horizon(6698 + prefix, regular) for regular in (True, False))
    assert grid == (8692, 9971)
    return dict(prefix=prefix, grid=grid, noRXCharge=free,
                windows=bursts(grid[1]), prefixes=prefixes(), fifo=verify_fifo(root),
                conditional=True, prepared=True, runHistory=False, releaseProof=False)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit('Supply the c48c392c source with assertions enabled')
    print(json.dumps(check(Path(sys.argv[1]).resolve()), sort_keys=True))
