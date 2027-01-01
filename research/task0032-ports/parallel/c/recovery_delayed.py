"""Both delayed V1 windows at N48, joint storage limit under one-line replay."""
from hashlib import sha256
from pathlib import Path
import sys
from unittest.mock import patch

from . import recovery, source_contract
from .recovery_bounds import CAP, SYNC, TICK, marker, discarded
from .windows_tail import BEFORE, AFTER


def cases():
    packets, jobs = [], []
    for i,name in enumerate(('gap','ack')):
        w = recovery.window.commands(name)[32:45]
        packets.append(w)
        assert [p[2] for p in w]==list(range(47,60))
        assert sha256(b''.join(w[1:7])).hexdigest()==BEFORE
        assert sha256(b''.join(w[7:])).hexdigest()==AFTER[name]
        assert len(w[1])==len(w[2])==19
        assert all(len(b''.join(group))<=127 for group in (w[2:8],w[8:]))
        for lost in (False,True):
            stale = len(b''.join(w[2+lost:]))
            demand = stale + SYNC + len(w[1])
            assert demand == ((264,245),(252,233))[i][lost]
            for keep in range(stale+1):
                prefix = str(i)+('L' if lost else 'C')
                jobs.append(prefix+'N'+str(keep))
                if keep+83>CAP:
                    assert not i and not lost and 75<=CAP-keep+1<=83
                    jobs.append(prefix+'P'+str(keep))
    assert len(jobs)==675 and sum(x[2]=='P' for x in jobs)==9
    return packets,jobs


def check():
    # Keep at most 172 of 181. Byte 11 must finish strictly before
    # the earliest possible marker, allowing two unserved bytes.
    assert marker(48)==21120 and marker(48)-11*TICK-1==14079
    for wait in range(14081):
        assert (discarded(marker(48),181,wait)>=9)==(wait<=14079)
    assert 181-discarded(marker(48),181,0)+83==234
    assert (CAP-181+1)*TICK==48000


def run(repo):
    check()
    packets,jobs=cases()
    for rev,(trees,_,_) in source_contract.REVISIONS.items():
        with patch.multiple(recovery, FW=rev, TREES=trees):
            recovery.replay_cases(repo, packets, jobs, (recovery.HERE/'recovery_delayed.inc').read_text())
        print(rev,len(jobs),'nine conditional stops, nine early-visit controls PASS releaseProof=False',flush=True)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)!=2:
        raise SystemExit(__doc__)
    run(Path(sys.argv[1]).resolve())
