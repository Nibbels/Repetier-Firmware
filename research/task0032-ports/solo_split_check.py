"""Independent queue, motion and UART checks on the local probes."""
from pathlib import Path
from unittest.mock import patch
import sys
import solo_guard_check as c
from solo_split_run import IMAGES
b=c.checks
SITES={'split':(0x1795e,0x24d28),'double':(0x290be,0x135c8)}
RECORDS={'double':'734683e7c0cb60824ede3061cffc7d557c971049d29b5846821ceb7f7c11a475',
         'split':'683553a5021e6cf07b1927ffbe0fa1c77698d707a20db8f6cc209cfed67af88a'}
SITES["compact3"]=(0x17950,0x24d28)
RECORDS["compact3"]="8a2346417e0e87c5efc696c9672046b39d4afd9a968657c08e0dc4fce85cf1f9"
if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 5:
        raise SystemExit('Supply OBJDUMP build-dir run-dir booking.json')
    with patch.dict(c.IMAGES,IMAGES),patch.dict(b.IMAGES,IMAGES),patch.dict(b.SITES,SITES), \
             patch.dict(b.RECORDS,RECORDS),patch.object(b,'ceiling',c.ceiling), \
             patch.object(b,'inspect',c.verify):
        b.check(*(Path(x).resolve() for x in sys.argv[1:]))
