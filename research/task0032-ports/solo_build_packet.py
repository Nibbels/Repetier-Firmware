"""One ACK boundary before N238 on both X44 builds.
Use solo_build_print arguments or check 2995.zip FOUR_RUN_FOLDER fifth.json arduino native.
"""
from hashlib import sha256
from pathlib import Path
import sys
from unittest.mock import patch

import solo_tx_packet_gap as packet


def run(name,*args):
    import solo_build_print as build
    observer = packet.sender()
    def trace(*base,ms,folder):
        assert ms == 0 and folder == args[-1]
        return observer(*base,ms=None)
    # Keep each image's own boot, constructor, code and symbols.
    # Only replace the sender that normally forks into four pauses.
    with patch.object(build,'Arrivals',trace):
        build.main(name,*args)


def check(zip2995,folder,fifth,arduino,native):
    packet.check(zip2995,folder,fifth)
    data = fifth.read_bytes()
    assert len(data) == 3993968
    assert sha256(data).hexdigest() == '6d6265c78fe28e3ccb7c6c00b8b2c640d76eba2e12741059336bcc2d57fb7026'
    assert arduino != native
    for target in (arduino,native):
        assert (target/'replay.json').read_bytes() == data
    print('ACK237_PAIR',len(data),sha256(data).hexdigest(),'releaseProof=False')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)<2:
        raise SystemExit(__doc__)
    cmd = sys.argv[1]
    paths = [Path(p).resolve() for p in sys.argv[2:]]
    if cmd == 'check' and len(paths)==5:
        check(*paths)
    elif cmd in ('arduino','native') and len(paths)==8:
        run(cmd,*paths)
    else:
        raise SystemExit(__doc__)
