"""Linked upper own-cycle bound from WDR call through return.
Arguments: objdump and old A/N, final A/N ELF-identical archives.
Conditional on normal interrupt admission on return, no other IRQ
arriving, and intact memory/stack; not proof of such admission.
"""
from functools import cache
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import reloc_reg_head as head
import reloc_reg_queue as reg

ONE=set('and andi bld bst cpi eor in ldi lsr mov or ori out sbc sbci sub subi wdr cli'.split())
TWO=set('cbi lds sts pop push st std sbiw'.split())
SKIP={'cpse','sbic','sbis','sbrs'}

def proof(d):
    nodes=reg.walk(d,[0x2c794])
    assert len(nodes)==203
    assert {pc for pc in nodes if d[pc][1]=='cli'}=={0x2c79e}
    assert {pc for pc in nodes if d[pc][1]=='out' and d[pc][2].startswith('0x3f,')}=={0x2c878}
    assert d[0x2c79c][1:] == ('in','r16, 0x3f\t; 63')
    assert d[0x2c878][2].startswith('0x3f, r16')
    assert d[reg.WATCH][1]=='call' and d[reg.WATCH][2].startswith('0x2c794')
    assert d[reg.WATCH+4][1]=='lds'
    active=set()
    @cache
    def cycles(pc):
        assert pc in nodes and pc not in active
        active.add(pc)
        w,op,args=d[pc];n=pc+w
        if op=='ret':v=5
        elif op in ('call','jmp','rcall','rjmp') or op.startswith('br'):
            t=int(re.search(r';\s*0x([a-f0-9]+)',args)[1],16)
            if op in ('jmp','rjmp'):v=(3 if op=='jmp' else 2)+cycles(t)
            elif op in ('call','rcall'):v=(5 if op=='call' else 4)+cycles(t)+cycles(n)
            else:v=max(2+cycles(t),1+cycles(n))
        elif op in SKIP:
            v=max(1+cycles(n),1+d[n][0]//2+cycles(n+d[n][0]))
        else:
            assert op in ONE|TWO,op
            v=(1 if op in ONE else 2)+cycles(n)
        active.remove(pc)
        return v
    result=(cycles(0x2c794),cycles(0x2b432),cycles(0x2ab0c))
    assert result==(331,79,25)
    assert cycles.cache_info().currsize==len(nodes)
    # A cycle mutation is prohibited, not silently bounded.
    return result


def run(dump,oa,on,fa,fn):
    head.archive_pair(dump,(oa,on),(fa,fn))
    for f in (fa,fn):
        with ZipFile(f) as z,TemporaryDirectory() as tmp:
            p=Path(tmp)/'X44.elf'
            p.write_bytes(z.read('RF2000-X44/build/Repetier.ino.elf'))
            d=reg.parse(subprocess.check_output([dump,'-zCd',p],text=True))
            print('own WDR/lease/live',proof(d))
            bad=dict(d);bad[0x2c79c]=(2,'rjmp','; 0x2c79c')
            try:proof(bad)
            except AssertionError:pass
            else:raise AssertionError('mutated cycle accepted')
    print('conditional age bound',132+5+331+2+82,'next byte',640)
    print('releaseProof=False')

if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=6:raise SystemExit(__doc__)
    run(*map(Path,sys.argv[1:]))
