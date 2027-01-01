"""Conservative TX-marker and RX storage bounds for a V1 resend handoff."""
from itertools import product

TICK = 640
CAP = 255
SYNC = 64
CREDIT = 127


def marker(line, checksum=True):
    """Minimum UDR transfer time including diagnostic only on the first Fletcher error."""
    assert 10 <= line <= 99
    diagnostic = b'Error:Wrong checksum\r\n'
    prefix = b'\r\nResend:%d\r\n' % line
    assert (len(diagnostic), len(prefix)) == (22, 13)
    # Initially idle transmitter can take two bytes, then one per tick.
    return (len(diagnostic)*checksum + len(prefix) - 2) * TICK


def discarded(min_marker, stale, pause):
    """Count guaranteed drops with at most two complete bytes still in hardware."""
    assert min_marker > 0 and min(stale, pause) >= 0
    before = min(stale, max(0, (min_marker - 1 - pause) // TICK))
    return max(0, before - 2)


def need(lengths):
    assert lengths and set(lengths) <= {7, 15, 19} and sum(lengths) <= CREDIT
    return max(0, sum(lengths[1:]) + SYNC + sum(lengths) - CAP)


def first_overflow(stale):
    """1-based byte index on the retry wire, counting sync, no foreground read."""
    assert 0 <= stale <= CREDIT - 7
    return CAP - stale + 1


def check():
    assert marker(48) == marker(58) == marker(85) == 21120
    # Cancel d bytes for the two high-demand sequences. One more tick makes
    # this proof insufficient, not a witness of actual receiver failure.
    for lengths, d, last in [((7,)+(19,)*5, 6, 15999), ((19,)*6, 18, 8319)]:
        stale = sum(lengths[1:])
        assert need(lengths) == d
        assert first_overflow(stale) == 161
        for pause in range(last + 2):
            # Independent count of the stale bytes strictly before the marker.
            before = sum(i*TICK + pause < 21120 for i in range(1, d+3))
            assert (before == d+2) == (pause <= last)
            assert (discarded(21120, stale, pause) >= d) == (pause <= last)
    assert first_overflow(95)*TICK == 103040
    assert first_overflow(120)*TICK == 87040
    assert discarded(21120, 95, 0) == 30
    # No checksum diagnostic on a sequence gap or repeated request. Old and
    # fresh messages may have different lengths and must be charged separately.
    short = marker(48, False)
    assert short == 7040 and (13+4)*TICK == 10880
    assert discarded(short, 95, 0) == 8
    for wait in range(1921):
        assert (discarded(short, 95, wait) >= 6) == (wait < 1920)
    assert 95-8+SYNC+114-CAP == 10 and first_overflow(95-8)*TICK == 108160
    assert 91+SYNC+19 == 174 and 91-8+SYNC+19 == 166
    # Conditional: only single-line replies, no outstanding original tail.
    assert 3*(SYNC+19) == 249 <= CAP
    assert 2*(SYNC+114) == CAP+101
    rows = []
    for width in range(1, 7):
        # Independent of the actual order of 7, 15 and 19 byte commands.
        for lengths in product((7, 15, 19), repeat=width):
            demand = need(lengths)
            stale = sum(lengths[1:])
            assert demand <= discarded(21120, stale, 8319)
            assert stale + SYNC + lengths[0] <= CREDIT + SYNC
            rows.append((width, demand))
    assert max(n for width,n in rows if width <= 5) == 0
    assert max(n for _,n in rows) == 18
    # Credit alone does not impose a six-command cap.
    assert need((7,)+(19,)*6) == 44 > discarded(21120, 114, 0)
    print('V1 length sequences', len(rows), 'PASS releaseProof=False')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Assertions required')
    check()
