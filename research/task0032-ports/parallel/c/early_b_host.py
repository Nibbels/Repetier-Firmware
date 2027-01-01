"""X44 c48c392c. V1 sender only, D's no-TX early COMPB cut.

Optional argument: the pinned Native #1436 raw trace 146001721.
No claim that varying a host time preserves D's CPU schedule.
"""
from hashlib import sha256
import json
from pathlib import Path
from struct import unpack
import sys

from .windows import FRAME, profile

TRACE = '8c106bb72f0a25e410a53f772e35e8af23906d6c007177d299cbc309b20422e4'
LF = (124378360, 124491274, 124636598, 124758851, 124856946)
START, CALL = 148082040, 148080494
CLI = 13705


def window(read):
    """First N59 start yielding x>=1, FIFO tie, first model-safe, first strict."""
    first = CLI + 1 - 12 * FRAME
    tie = read - 14 * FRAME - 32
    strict = read - 14 * FRAME + 1
    assert first < tie < strict
    return first, tie, tie + 1, strict


def check(path=None):
    if path:
        raw = path.read_bytes()
        assert sha256(raw).hexdigest() == TRACE
        d = json.loads(raw)
        assert d['acks'][38:43] == [[n, t] for n, t in enumerate(LF, 53)]
        assert d['hold'] == LF[0] + FRAME and d['packets'][42][2] < d['hold']
        assert d['packets'][43][1] == 146001721
    packets = profile()
    frames = [packets[n] for n in range(58, 63)]
    assert [len(p) for p in frames] == [7, 19, 19, 19, 19]
    stream = b''.join(frames)
    assert len(stream) == 83 < 127 and frames[0].hex() == '83003a006927a9'
    mask, n, g, _, e, f, _ = unpack('<HHBfffH', frames[1])
    assert (mask, n, g, e, f) == (0x1cd, 59, 1, 0.59375, 5880)
    assert stream[18:22] == frames[1][11:15] == bytes.fromhex('18 3f 00 c0')
    credits = [lf + FRAME for lf in LF]
    s = START - CALL
    assert credits[-1] == 124857586 < CALL and s == 1546
    assert START - credits[0] == 23703040
    offset = 0
    for p, release in zip(frames, credits, strict=True):
        assert max(START + offset, release) == START + offset
        offset += len(p) * FRAME
    # Without a hold and with N57 finished before CALL, LF53 fixes
    # start58. ACK54 must be back-to-back with ACK53 to keep N59 adjacent.
    q = s - FRAME
    earliest54 = q + len(b'ok 54\r\n') * FRAME
    latest54 = s + len(frames[0]) * FRAME - FRAME
    assert q == 906 and 2 * FRAME < earliest54 == latest54 == 5386
    b = max(s + len(frames[0]) * FRAME, credits[1] - CALL)
    ends = [s + (i + 1) * FRAME for i in range(18, 22)]
    assert ends == [13706, 14346, 14986, 15626] and ends[0] == b + 12 * FRAME == CLI + 1
    fourth = ends[3] - 608
    assert fourth == ends[2] + 32 == 15018
    assert window(15047) == (6026, 6055, 6056, 6088)
    assert window(15045) == (6026, 6053, 6054, 6086)
    for read in (15047, 15045):
        first, tie, safe, strict = window(read)
        for start in range(first, strict + 1):
            detected = start + 15 * FRAME - 608
            assert (detected < read, detected == read, detected > read) == (
                start < tie, start == tie, start >= safe)
            assert (read < start + 14 * FRAME) == (start >= strict)
    return dict(credits=credits, end62=s + offset, ends=ends, fourth=fourth, fromTrace=bool(path),
                late=window(15047), early=window(15045), runHistory=False, releaseProof=False)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) > 2:
        raise SystemExit(__doc__)
    print(json.dumps(check(Path(sys.argv[1]) if len(sys.argv) == 2 else None), sort_keys=True))
