"""Small V1 start-time shifts across the N55 release. Same arguments as refill.

The default starts are independent examples, not a monotone binary search.
Ends after the N57/N59 join, without checking the remainder of this job.
"""
import json
from pathlib import Path
import sys
from unittest.mock import patch

from . import refill

ZERO=144000000
STARTS=tuple(ZERO+n for n in (0,24000,30000,34000,38000,42000,46000,50000,55000,60000,74000))
END=147100000


class Nearby(refill.Refill):
    def boundary(self,pc):
        if self.cy>=END:
            assert self.img.flash.reads>0 and len(self.retired)>=46
            start=int(self.profile)
            assert self.sent[43][1]==start and self.sent[44][2]==start+16640
            data=dict(start=start,stop=self.cy,pc=pc,reads=self.reads[857:],
                      commands=self.commands[50:],acks=self.acked[43:],
                      packets=self.sent[43:],retired=self.retired[42:46])
            for name in ('depths','guards','storage','txevents','pulses'):
                data[name]=[r for r in getattr(self,name) if r[0]>=ZERO]
            data['extruder']=[r for r in self.e_edges if r[0]>=ZERO]
            data['rows']={k:[r for r in self.rows[k] if r[1]>=ZERO] for k in (17,21,22,23,25,26)}
            assert data['reads'][0][0]==start+640
            (self.out / self.profile).write_text(json.dumps(data,separators=(',',':'))+'\n')
            raise refill.pair.Finished
        return super().boundary(pc)


def run(kind,source,previous,loader,objdump,arduino,native,out,starts):
    assert all(ZERO<=s<=ZERO+100000 for s in starts)
    with patch.multiple(refill, CUT=ZERO-100, Refill=Nearby):
        refill.run(kind,source,previous,loader,objdump,arduino,native,out,starts)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)<9:
        raise SystemExit(__doc__)
    run(sys.argv[1], *(Path(x).resolve() for x in sys.argv[2:9]),
        tuple(map(int,sys.argv[9:])) or STARTS)
