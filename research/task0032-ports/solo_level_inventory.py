"""Keep the original IRQ rejection and check the Timer0 bounds independently."""
from hashlib import sha256
from pathlib import Path
import re
import runpy
import sys
from unittest.mock import patch
from solo_cruise_inventory import Local,BOARD
from solo_due_inventory import timer0
from solo_level_run import IMAGES,group

SITES={'levelreuse':(0x24e2c,0x25532),'levelinline':(0xa2fe,0xaa04)}


def inventory(checkout,folder,name):
    tools=checkout/'tools'
    for tool,digest in [('timer1_path_budget.py','df6a08187f62c3882bf644dada6eb96a72bb50c6ca6da4fa9edb7cf94e4a21f0'),
                        ('timer1_own_budget.py','f4785fd3cb09f904703c13c883d4e7d8533a965c50b0b3e091d88c064ef9ba3a'),
                        ('irq-mask-cfg.py','dfa3482acfc1f0b71446a759515f7cddaf0795065699e7f69aa8967aa0c49f56')]:
        assert sha256((tools/'task0034'/tool).read_bytes()).hexdigest()==digest
    sys.path[:0]=[str(tools/n) for n in ('task0034','task0032')]
    irq=runpy.run_path(str(tools/'task0034/irq-mask-cfg.py'))
    z=Local(folder)
    _,size,digest=IMAGES[name]
    assert sha256(z.read(BOARD+'/build/Repetier.ino.elf')[148:148+size]).hexdigest()==digest
    try:
        regular=irq['inventory'](z,BOARD,constant_pwm=True,timer1_budget=True)
    except AssertionError as error:
        assert 'queuedOnRamp=false' in str(error),error
        print(name,'regular inventory rejected',str(error)[:250],flush=True)
    else:
        raise AssertionError(('unexpected inventory result',name,regular[17]['states']))

    step,scan=SITES[name]
    asm=(folder/BOARD/'disassembly.txt').read_text()
    for pc,ins in [(step,r'14 9a\s+sbi\s+0x02, 4'),(scan-4,r'82 ff\s+sbrs\s+r24, 2'),
                   (scan,r'df b6\s+in\s+r13, 0x3f')]:
        assert re.search(rf'^\s*{pc:x}:\s+{ins}\b',asm,re.M)
    timer0(irq,z,name,step,scan)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit('Supply checker-source and local image directory')
    checkout,folder=(Path(x).resolve() for x in sys.argv[1:])
    with patch.dict(group.HEX,{key:v[0] for key,v in IMAGES.items()}):
        name=group.identify(folder)
    assert name in IMAGES
    inventory(checkout,folder,name)
