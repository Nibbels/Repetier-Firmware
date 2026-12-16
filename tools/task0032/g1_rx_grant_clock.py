#!/usr/bin/env python3
"""Independent cross-check of the two #14 LDS times using the AVR instruction path."""
from pathlib import Path
import re
import sys
import subprocess
from g1_rx_grant_occupancy import CASES, digest

ELF={'RF1000':'5e4c7dc91843394646129b0829dc044bfbb1935511ea9d190d628b7a3ae5f6ec',
     'RF2000v2':'59de5958ceeec5fe878655e55a5c963dce8f17e4dc77fca83aa202bd96804a6e'}
OPS='lds adiw ldd sbiw and breq ldi adiw std sbiw cpi brcc adiw std sbiw adiw ldd ldd sbiw subi sbci movw adiw ldd sbiw movw subi sbci movw call'.split()

def check(folder):
    for board, (_, pc, address, _, _, _, reti, read, geometry, _) in CASES.items():
        elf=folder/board/'build/Repetier.ino.elf'
        assert digest(elf)==ELF[board]
        data=subprocess.check_output(['avr-objdump','-d','-C','-z','--start-address='+hex(pc),
                                      '--stop-address='+hex(pc+64),elf], text=True)
        assert '<PrintLine::prepareQueueMove(' in data
        ins=[]
        for line in data.splitlines():
            m=re.match(r'^\s*([0-9a-f]+):\t((?:[0-9a-f]{2} )+)\s*\t(\w+)\s*(.*)$',line)
            if m:
                a=int(m[1],16)
                assert a==pc+sum(w for _,w,_,_ in ins)
                ins.append((a,len(bytes.fromhex(m[2])),m[3],m[4]))
        assert [op for _,_,op,_ in ins]==OPS
        assert ins[0][3].startswith('r16, 0x%04X'%address)
        assert ins[10][3].startswith('r16, 0x0A')
        assert all('r16' not in a for _,_,_,a in ins[1:10])
        assert ins[5][3].startswith('.+12') and ins[11][3].startswith('.+6')
        assert 'PrintLine::setSegmentGeometry(' in ins[-1][3]
        # On the ATmega2560 CALL is 5 cycles. At both candidate counts
        # (6 and 7) CPI against 10 takes the fall-through arm. Earlier
        # BREQ taken, or a high count, would only shorten this path.
        clocks=sum(2 if op in ('lds','adiw','sbiw','ldd','std') else 5 if op=='call' else 1 for op in OPS)
        # The AVR interpreter issues the read after charging cycle 1 of LDS.
        assert geometry-reti > clocks == 51 and geometry-read == clocks-1
        print(board,hex(pc),'RETI-to-geometry',geometry-reti,'max path',clocks,
              'LDS read',geometry-clocks+1,'after RETI by',read-reti)
if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    check(Path(sys.argv[1]))
