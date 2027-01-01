"""Optional arithmetic observer for the same Long run as reloc_speed.py.
Use the same arguments. Writes PATH.profile besides the original files.
"""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
from unittest.mock import patch

import reloc_speed as speed

ARM,START,INIT,STEP=0x366ae,0x368dc,0x369c2,0x37384
CALLS={0x3664a:28,0x36652:27,0x368ca:28,0x36864:27}
POINTS={ARM,START,INIT,STEP,*CALLS,*(pc+4 for pc in CALLS)}


def run(args):
    out=args.paths[-1]
    result=Path(str(out)+'.profile')
    assert not result.exists()
    events=[]
    original=speed.Long.boundary

    def observe(self,pc):
        action=original(self,pc)
        if not action and self.sent and pc in POINTS:
            assert self.irq and self.irq[-1][0]==17
            events.append((self.cy,pc,self.pair(22)+(self.pair(24)<<16)))
        return action

    with patch.object(speed.Long,'boundary',observe):
        speed.run(*(x.resolve() for x in args.paths),args.pins)
    meta=json.loads(Path(str(out)+'.json').read_bytes())
    assert meta['trace']==sha256(out.read_bytes()).hexdigest()
    result.write_text(json.dumps(dict(trace=meta['trace'],elf=meta['image']['ELF'],
                                      events=events),separators=(',',':'))+'\n')
    print('PROFILE',len(events),sha256(result.read_bytes()).hexdigest(),flush=True)


if __name__=='__main__':
    if not __debug__:raise SystemExit('active assertions required')
    arg=ArgumentParser(description=__doc__)
    arg.add_argument('paths',nargs=7,type=Path)
    mode=arg.add_mutually_exclusive_group(required=True)
    mode.add_argument('--pilot',action='store_true')
    mode.add_argument('--pins',nargs=3)
    run(arg.parse_args())
