"""Re-encode the same M105 and G1 windows in V2 as a receiver control."""
from pathlib import Path
from struct import pack
import sys

from . import recovery
from .recovery_bounds import CAP, CREDIT, SYNC, TICK, discarded, first_overflow, marker
from .windows import frames, profile


def v2(v1):
    assert len(v1) in (7,15,19) and v1[4] in (1,105)
    assert v1 == frames.encoded(v1[:-2])
    flags = int.from_bytes(v1[:2],'little')
    assert not flags & 0x1000
    return frames.encoded(pack('<HH',flags | 0x1000,0)+v1[2:5]+b'\0'+v1[5:-2])


def windows():
    data = profile()
    for n, count in ((58,5),(58,6),(91,5)):
        original = [data[i] for i in range(n-1,n+count)]
        assert all(p[2] == i and p[3] == 0 for i,p in enumerate(original,n-1))
        packets = list(map(v2,original))
        assert all(len(p)==22 for p in packets[2:])
        assert len(packets[1]) == (10 if n==58 else 22)
        yield packets


def bounds(samples):
    assert 5*22 <= CREDIT < 6*22
    result = []
    for group in samples:
        first = group[1]
        amount = sum(map(len,group[1:]))
        rest = amount-len(first)
        assert amount <= CREDIT and rest + SYNC + len(first) <= CAP
        need = max(0,rest + SYNC + amount - CAP)
        latest = None
        if need:
            tick = marker(first[4])
            latest = tick-(need+2)*TICK-1
            if latest < 0:
                assert discarded(tick,rest,0) < need
                latest = None
            else:
                assert discarded(tick,rest,latest) >= need > discarded(tick,rest,latest+1)
        result.append((first[4],amount,rest,need,latest,first_overflow(rest)*TICK))
    assert result == [(58,98,88,0,None,107520),(58,120,110,39,None,93440),
                      (91,110,88,7,15359,107520)]
    return result


def run(root):
    samples = list(windows())
    details = bounds(samples)
    # Recheck the original V1 suite after sharing its receiver fixture.
    groups = list(recovery.windows()) + samples
    jobs = list(recovery.cases(groups))
    assert len(groups) <= 10 and len(jobs)==570+381
    recovery.replay_cases(root,groups,jobs,(recovery.HERE/'recovery.inc').read_text())
    print('V1 570 and conditional V2 381 PASS',details,'releaseProof=False')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)!=2:
        raise SystemExit(__doc__)
    run(Path(sys.argv[1]).resolve())
