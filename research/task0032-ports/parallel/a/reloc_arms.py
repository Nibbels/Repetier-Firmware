"""Like reloc_capture, also retain TIMSK0 writes within the six print jobs.

The .arms sidecar belongs to the actual recorded history only. No injected
bytes, memory reads through IO callbacks, or CPU/controller state changes.
"""
import json
import struct
import sys
from unittest.mock import patch

import reloc_capture as capture
import restart

observe=restart.Observe
write,record=observe.write,observe.record


def trace(cpu,a,v):
    if a==0x6e and getattr(cpu,'idx',None)==3:
        if not hasattr(cpu,'e_mask_writes'):
            cpu.e_mask_writes=[]
        p,h,relax,interval,remaining,direction,draining,advance,inhibit=struct.unpack_from(
            '<hhBIIbBBB',cpu.mem,0xa3d)
        z=struct.unpack_from('<5i',cpu.mem,0x466)
        cpu.e_mask_writes.append([cpu.cy,cpu.pc,cpu.mem[a],v,p,h,relax,interval,
            remaining,direction,draining,advance,inhibit,*z,cpu.mem[0x1697],
            len(cpu.fifo),cpu.mem[0xc1],(cpu.mem[0x672]-cpu.mem[0x673])%64,
            int(cpu.flag(7))])
    return write(cpu,a,v)


def save(cpu,bank):
    data=record(cpu,bank)
    target=restart.pair.Branch.out/(cpu.profile+'.arms')
    target.write_text(json.dumps(getattr(cpu,'e_mask_writes',[]))+'\n')
    return data


def run(args):
    with patch.object(observe,'write',trace),patch.object(observe,'record',save):
        capture.run(args)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)<9:
        raise SystemExit(__doc__)
    run(sys.argv[1:])
