"""Resume the queued V1 burst at the observed overlap of first RX, E and Z.

Arguments as for reloc_refill. Original X44 Single pilot only. Retiming
changes the sender schedule, never the AVR or its recorded execution.
"""
import json
from pathlib import Path
import struct
import sys
from unittest.mock import patch

import reloc_refill as replay

FIRST,LAST=134770142,134770268
STARTS=tuple(range(FIRST-641,LAST-638))


class Fork(replay.Prefix):
    def write(self,a,v):
        if a==0x6e and self.idx==3 and self.cy>=replay.CUT:
            self.snap('arm' if v&2 else 'off')
            self.samples[-1].update(old=self.mem[a],new=v,
                zstate=struct.unpack_from('<5i',self.mem,0x466),
                clock=struct.unpack_from('<BIIbBBB',self.mem,0xa41))
        return super().write(a,v)


if __name__=='__main__':
    if not __debug__:raise SystemExit('enable assertions')
    with patch.multiple(replay,Prefix=Fork,CUT=FIRST-1000,STARTS=STARTS):
        replay.run(*(Path(x).resolve() for x in sys.argv[1:]))
