"""X44 c48c392c. Interrupt an M400 drain before/after DIR on both CI images."""
from collections import Counter
from itertools import product
import json
from pathlib import Path
import sys

from .images import hand, load

M400, AFTER, PUMP, AGAIN = 0xb346, 0xb352, 0xa038, 0xa03c
CLI, CANCEL, DRAIN = 0x9fe0, 0xa006, 0x2eeb0
RECALC, RECHECK, EXIT = 0xb372, 0xb376, 0xaffa


def resume(c, pc, *stops):
    """Continue on the original foreground stack, skipping a call at its site."""
    assert c.flag(7)
    c.trace, c.events, c.samples, c.cy, c.stop = [], [], [], 0, set(stops)
    try:
        c.run(pc, 6000)
    except hand.Exit:
        pass
    assert c.pc in stops and c.flag(7)


def poll(c, z, start=AGAIN):
    """Inject movable Z error at a pump boundary. Check the actual wait decision."""
    q, h, relax, w, d, _, mask = c.state()
    assert h == 0
    c.put(0x46a, z, 4)
    if start == M400:
        c.execute(M400, stop=(PUMP, AFTER))
    else:
        resume(c, start, PUMP, AFTER)
    at = {pc: t for pc, t, _ in c.trace}
    assert (DRAIN in at, CANCEL in at) == (not z, bool(z))
    assert not any(a == 0x22 for _, a, _, _ in c.events)
    if start != RECHECK:
        assert at[CLI] == (83 if start == M400 else 31)
    if z or mask == 7 or not q:
        assert not c.samples and not any(a in (0x35, 0x47, 0x6e) for _, a, _, _ in c.events)
    else:
        old = (c.mem[0x47] - c.mem[0x46]) % 256
        # The calling fixture leaves the previous target at equality, one
        # tick ahead or further away. Only a rewrite can consume the wait.
        rewrite = any(a == 0x47 for _, a, _, _ in c.events)
        if rewrite:
            assert old == (w + 1 if w else 2)
            w = 0
        else:
            assert old in (0, 1)
        mask = 7
    if not z:
        assert at[DRAIN] - at[CLI] in (89, 91)
    assert c.state() == (q, 0, relax, w, d, int(bool(q) and not z), mask)
    assert c.pc == (PUMP if z or q else AFTER)
    assert c.get(0x4b8) == int(bool(z or q))
    if c.pc == AFTER:
        assert c.r[24] == 1


def compare(c, expected, stats):
    """Independently check the two PORTA writes, signed amount and next OCR."""
    q, h, relax, w, d, grant, mask = c.state()
    assert mask == 7 and not h
    s = 1 if q > 0 else -1
    level = 64 if s > 0 else 0
    c.vector(21)
    assert c.cy <= 262
    pins = [(v, t) for _, a, v, t in c.events if a == 0x22]
    if expected == 'step':
        assert not w and q and d == s and [v for v, _ in pins] == [level+16, level]
        assert pins[1][1] - pins[0][1] == 31
        q -= s
        offset = c.get(hand.E+5, 4) + 1
    elif expected == 'dir':
        assert not w and q and d != s and (grant or abs(q) >= 2)
        assert [v for v, _ in pins] == [level]
        d, offset = s, 41
    elif expected == 'wait':
        assert not pins and w
        offset = w+1
    else:
        assert expected == 'off' and not pins and not w
        assert not q or (abs(q) == 1 and d != s and not grant)
        mask, offset = 5, None
    if offset is not None:
        assert (c.mem[0x47] - c.mem[0x46]) % 256 == offset
    assert c.state() == (q, 0, relax, 0, d, grant, mask)
    stats[expected] += 1


def prepare(img, q, d, interval, w, armed, delta):
    c = hand.Cpu(img, q=q, direction=d, armed=armed, delta=delta)
    c.put(hand.E+5, interval, 4)
    c.put(hand.E+9, w, 4)
    for a, v in ((0x673, 4), (0x26, 64), (0x100, 2), (0x488, 1)):
        c.put(a, v)
    return c


def finish(c, stats):
    """Let the final correction require one further wait. No second E step."""
    assert not c.state()[0]
    poll(c, 0)
    resume(c, AFTER, RECALC)
    poll(c, 1, RECHECK)
    compare(c, 'off', stats)
    poll(c, 0)
    resume(c, AFTER, RECALC)
    resume(c, RECHECK, EXIT)
    assert c.state()[0:2] == (0, 0) and c.state()[-2:] == (0, 5)
    stats['finished'] += 1


def held(img, stats, s, d, i, w, armed, delta):
    c = prepare(img, s, d, i, w, armed, delta)
    poll(c, 0, M400)
    poll(c, 0)
    if c.state()[3]:
        compare(c, 'wait', stats)
    # Opposite singleton loses permission before DIR. A granted poll
    # alone cannot prove progress if a later Z wait cancels the grant.
    for z in (-1, 1):
        poll(c, z)
        compare(c, 'off', stats)
        assert c.state()[0] == s and c.state()[4] == d
        stats['held'] += 1
        poll(c, 0)
    compare(c, 'dir', stats)
    # After DIR a renewed cancellation cannot remove the pulse.
    poll(c, -1)
    compare(c, 'step', stats)
    finish(c, stats)


def executable(img, stats, s, d, i, n):
    c = prepare(img, s*n, d, i, 0, True, 1)
    poll(c, 0, M400)
    poll(c, 1)
    if d != s:
        compare(c, 'dir', stats)
    for _ in range(n):
        compare(c, 'step', stats)
    finish(c, stats)


def run(img):
    assert img.find('ExtrusionOutput::drain(') == DRAIN
    assert img.code[PUMP][1:3] == ('call', ('0x9df2',))
    assert img.code[RECALC][1:3] == ('call', ('0x7442',))
    stats = Counter()
    for i, s in product(range(36, 41), (-1, 1)):
        for d, w, (armed, delta) in product((0, -s), sorted({0, i, 40}),
                ((False, 0), (False, 1), (False, 2), (True, 1))):
            held(img, stats, s, d, i, w, armed, delta)
        for d, n in product((-1, 0, 1), (1, 2, 3, 4, 6, 7, 11, 39, 111)):
            if n > 1 or d == s:
                executable(img, stats, s, d, i, n)
    assert stats['finished'] == 474 and stats['held'] == 448
    return stats


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit('Use -m parallel.b.drain 3000.zip 1436.zip with assertions')
    a, b = [run(load(Path(path), n)) for n, path in zip((3000, 1436), sys.argv[1:])]
    assert a == b
    print(json.dumps(dict(perImage=a, releaseProof=False), sort_keys=True))
