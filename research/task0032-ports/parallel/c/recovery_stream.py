"""One isolated intervention per heated V1 model history, test receiver only.

Supply the c48c392c Git checkout. An alternate M400 is a conditional
receiver control and does not change the PTY server observations.
"""
from pathlib import Path
from struct import pack
import sys

from . import recovery
from .windows import profile, frames


def run(root):
    packets = profile()
    assert packets[229] == b'N229 M400*46\n'
    assert all(bool(p[0] & 128) == (n != 229) for n,p in packets.items())
    # V2 encoding independently follows joint.solo_contour_job.packets().
    alt = frames.encoded(pack('<HHHH',0x1083,0,229,400))
    assert len(alt) == 10
    histories = [list(packets.values()), [alt]]
    cases = ['duplicates','end']
    for n in packets:
        cases.append('checksum-'+str(n))
        if n < max(packets):
            cases.append('missing-'+str(n))
    cases += [f'v2-{event}-{n}' for event in ('checksum','missing') for n in (228,229,230)]
    recovery.replay_cases(root, histories, cases, (recovery.HERE/'recovery_stream.inc').read_text())
    print('V1 incl. ASCII M400 and supplementary M140, missing 213/217 repaired,',
          'checksum 215/218 repaired, 218 immediate duplicates skipped,',
          'V2 controls 6/6 repaired, cases',len(cases),'PASS releaseProof=False')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit(__doc__)
    run(Path(sys.argv[1]).resolve())
