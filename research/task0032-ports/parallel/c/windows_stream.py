"""X44 V1. Exclude one prepared two-TX prefix by the end times on both wires.

The previous TX byte ends at t-F and the candidate RX byte at t+x.
No assumptions about the identity or contents of those TX bytes.
"""
from collections import Counter
import json

from joint import solo_txturn, wait_xdrain
from .windows import FRAME, geometry, profile
from .windows_tail import thermal

WIDTH = 5
OPEN = 165
LAST = max(thermal.GAPS)


def phase(delay, idle=0, width=LAST):
    """S = Q + F + delay. Total TX idle from grant LF Q to shift edge t-F.

    Return the only possible (x, count of TX completions after Q through
    t-F). No assertion that any of these completions actually occurs.
    """
    if any(type(n) is not int or n < 0 for n in (delay, idle, width)) or not 1 <= width < FRAME:
        raise ValueError('Expected nonnegative delays and a sub-frame width')
    k, x = divmod(delay - idle, FRAME)
    return (x, k + 1) if k >= 0 and 1 <= x <= width else None


def coverage(held=()):
    """Classify each post-start byte once, without choosing numerical ACK times."""
    data = profile()
    assert WIDTH * max(map(len, data.values())) == 95 < 127
    held = set(held)
    if not held <= set(range(20, 233)):
        raise ValueError('Only model extra holds at credited starts after the initial window')
    counts = Counter()
    for n, packet in data.items():
        for i in range(len(packet)):
            if i:
                counts['inside'] += 1
            elif n == 15:
                counts['startup'] += 1
            elif n < 15 + WIDTH:
                counts['firstWindowAdjacent'] += 1
            elif n in held:
                counts['extraHold'] += 1
            else:
                counts['adjacentOrAfterLF'] += 1
    assert sum(counts.values()) == 3980
    covered = counts['inside'] + counts['firstWindowAdjacent'] + counts['adjacentOrAfterLF']
    return dict(counts, excludedByPrefix=covered)


def old_wait():
    """Conditional on solo_focus.waitHead (depth 12 at command 50) and no later output."""
    depth = 12
    axes = geometry(profile())
    assert [axes[n] for n in range(52, 58)] == [
        ('X', 80), ('Y', 63), ('Y', 62), ('Y', 62), ('Z', None), ('X', 80)]
    # At worst a partial front OR all four warmups. N52..57 consume
    # at most six physical slots, even if repeat folding is allowed.
    complete = depth - max(1, solo_txturn.queue.WARM)
    assert complete == 8 and complete >= len(range(52, 58))
    # Charge even a whole 63-byte last publication. Discard its
    # final charged window before counting later complete X gaps.
    charged = max(wait_xdrain.bound(63, 1, 13), wait_xdrain.bound(63, 63, 7))
    assert charged == 72
    gaps = axes[52][1] - (charged + 1)
    # Use only the 383 clocks from the next Timer1 entry to the next X rise.
    slack = gaps * 383 - 2 * FRAME - (FRAME - 1)
    assert gaps == 7 and slack == 762
    return dict(completeSlots=complete, txOffAfterWindows=charged,
                laterXGaps=gaps, minWireLeadAtI55Minus639=slack)


def check():
    # wait_powered: the TX interrupt writing at +207 is the first
    # nested interrupt. UDR already holds a byte at Timer1 entry.
    offsets = {thermal.predict(1, rest, tx)['at'] - 40
               for tx in thermal.GAPS for rest in (-16, -15, -14, 14, 15, 16)}
    assert (min(offsets), max(offsets), LAST) == (672, 695, 84)
    for p in offsets:
        assert 0 < p - FRAME < OPEN < OPEN + 42 < p
        for x in range(1, LAST+1):
            # Previous adjacent RX outranks the first TX. At a credit
            # pause the previous TX would end less than F after the LF.
            assert 0 < p + x - FRAME < OPEN
            assert 0 < FRAME - x < FRAME
    assert phase(0) is None
    ordinary, held = coverage(), coverage([58])
    assert ordinary['excludedByPrefix'] == 3979 and held['excludedByPrefix'] == 3978
    return dict(ordinary=ordinary, hold58=held, oldWait=old_wait(),
                conditional=True, runHistory=False, releaseProof=False)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Use assertions')
    print(json.dumps(check(), sort_keys=True))
