"""Check linked interrupted credit, join decisions, service and physical pulses."""
from pathlib import Path
import sys
from unittest.mock import patch
import solo_reserve_check as checks
from solo_guard_run import IMAGES, SITES


def ceiling(n,q,rate,count,name):
    return checks.checks_original(n,q,rate,count)


RECORDS={'first': 'a02ddf969b0af07c6965a97d1f15c4db0daca54b845678f840d3cadd1b31d060', 'four': 'b43ee49ee4381543e36134cfa773a2f868588841491e27c35376466baf544bee'}


def verify(d,ref,ms,linked,guards,name,pc,timing):
    assert name in IMAGES
    assert 'maskedCompare' not in d
    basic=checks.checks.inspect

    def full(*args,**kwargs):
        s=basic(*args,**kwargs)
        with patch.object(checks.checks,'ceiling',lambda *a:ceiling(*a,name)):
            checks.checks.test(d,s)
        return s

    with patch.object(checks.checks,'inspect',full):
        probe(d,ref,ms,linked,guards,name,pc,timing)


probe=checks.inspect
if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=5:
        raise SystemExit('Supply OBJDUMP build-dir run-dir booking.json')
    with patch.dict(checks.IMAGES,IMAGES),patch.dict(checks.SITES,SITES), \
         patch.dict(checks.RECORDS,RECORDS),patch.object(checks,'ceiling',ceiling), \
         patch.object(checks,'inspect',verify):
        checks.check(*(Path(x).resolve() for x in sys.argv[1:]))
