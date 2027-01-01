"""Implication of A's published assertions, not a local execution of A's ELF."""
from hashlib import sha256
import json
from pathlib import Path
import sys

REV = '7543151c46e834291941f5fb9332509438c41246'
FILES = {
    'solo_timer_chunks.py':'b7fb4d747a83cb97bec027a60b5c4bc77f972496986453ef1d594f3034b1a93f',
    'reloc_timer.py':'9b464c8a0bcaaaaa450eb2cb15db9eb2e151559bb5c99d5e14794e1d99e9e2c9',
    'reloc_17.py':'d2d5455c0d0af8503c845b359cc97f5b1d367d64ed4e4239e2fdd3065d87ef5b',
    'reloc_17.md':'1d9e7c31cb01039bc6831dd705e548a4a1a48ed45f4d90e62ae31481aaf3377c',
    'reloc_timer.md':'15bf43cdea0c6bbeed90efe4ee7f04fb4ba61a90ad2cd584850e400457958e8f',
}
ELF = '9c95d83b6f60111159ab09180e8d5e2f6fdc7f74720c48c096e717f2be4af375'


def transfer(ticks=16, *, peak=992, fragment=2030, old_four=3967,
             prior=3453, ack=15851, h=16000):
    """Reuse only results independent of the old spacing arithmetic."""
    if ticks not in (15,16,17) or peak!=992 or old_four<3967:
        raise ValueError('published constants required')
    first = 101+64*(ticks+1)+1
    after = first-101-48
    later = min(175+64*(ticks+1)+1,119+41*64+1,110+first)
    if peak+2>=after or fragment>=2*after:
        raise ValueError('gate or suffix')
    # A.bound.direct(4,base-111+127+3*236) on the published E17 input.
    other = old_four-((111+6+112)-111+127+3*236)
    if 6+other>=3*after:
        raise ValueError('fourth A')
    def count(window):
        return 2+(window+262-first)//later
    if not ack<h<=16384 or prior+4096>=8128 or count(8128)>7 or count(h)>13:
        raise ValueError('window')
    return dict(first=first,after=after,later=later,overhead=6+other,
                priorA=count(8128),ackA=count(h),ackHorizon=h,direct=3946,
                prior=prior,ack=ack)


def run(root):
    if not __debug__:
        raise ValueError('assertions required')
    directory = root/'parallel/a'
    for name,pin in FILES.items():
        source = root if name=='solo_timer_chunks.py' else directory
        if sha256((source/name).read_bytes()).hexdigest()!=pin:
            raise ValueError(f'not the published {name}')
    assert all(ELF in (directory/name).read_text() for name in ('reloc_17.md','reloc_timer.md'))
    return dict(evidence=REV,pilot=ELF,conditional=True,verifiedPilotHere=False,
                releaseProof=False,ticks16to254=transfer())


if __name__ == '__main__':
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True))
