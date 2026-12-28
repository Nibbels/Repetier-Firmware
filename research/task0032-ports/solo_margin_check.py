"""Check linked interrupted credit, join decisions, service and physical pulses."""
from pathlib import Path
import sys
from unittest.mock import patch
import solo_reserve_check as checks
from solo_margin_run import IMAGES, SITES


def ceiling(n,q,rate,count,name):
    if q<32 or not count or not rate or n==15:
        return checks.checks_original(n,q,rate,count)
    v=checks.checks_original(n,q,0,0)[0]
    size=checks.checks.position(n)-checks.checks.position(n-1)
    limit=max(rate,size*8)
    limit=min(limit*9//8,limit+int(name[3:])*size)
    return (limit,'boost') if limit<v else (v,'feed')


RECORDS={'cap8': 'ba343bac152258694a0dce7e2817cf4a2dfcbbda74c3a07f5c6b06fa25324d56', 'cap12': '372d277cb288f4be3d132b7a2c1f26efb3ec3d1709448e5370cc300acb6ea185', 'cap16': 'a0be7b481e42f235662cbcc7cfdd86848b153705b6b6a2d6c311ec5b3f7857ee'}


def verify(d,ref,ms,linked,guards,name,pc,timing):
    assert name in IMAGES
    if name=='cap16':
        assert d['maskedCompare']==dict(at=139213937,change=139213959,ocr=244,
                                        clear=139213961,next=139214129)
    else:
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
