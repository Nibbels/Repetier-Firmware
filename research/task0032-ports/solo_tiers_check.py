"""Check linked interrupted credit, join decisions, service and physical pulses."""
from pathlib import Path
import sys
from unittest.mock import patch
import solo_reserve_check as checks
from solo_tiers_run import IMAGES, SITES


def ceiling(n,q,rate,count,name):
    if q<32 or q>=38 or not count or not rate or n==15:
        return checks.checks_original(n,q,rate,count)
    v=checks.checks_original(n,q,0,0)[0]
    size=checks.checks.position(n)-checks.checks.position(n-1)
    limit=max(rate,size*8)
    limit+=limit//16
    return (limit,'boost') if limit<v else (v,'feed')


RECORDS={'tiers': '33fb3d224b654d59acd50d4276d23c031680d7d2132cbbdb0b48ec401856036f'}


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
    if not __debug__ or len(sys.argv) not in (4,5):
        raise SystemExit('Supply OBJDUMP build-dir run-dir booking.json or --inventory checkout build-dir')
    with patch.dict(checks.IMAGES,IMAGES),patch.dict(checks.SITES,SITES), \
         patch.dict(checks.RECORDS,RECORDS),patch.object(checks,'ceiling',ceiling), \
         patch.object(checks,'inspect',verify):
        if sys.argv[1]=='--inventory':
            checks.inventory(*(Path(x).resolve() for x in sys.argv[2:]))
        else:
            checks.check(*(Path(x).resolve() for x in sys.argv[1:]))
